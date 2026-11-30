"""Apply the final 784-position consensus and reproduce the documentary summaries."""
from collections import Counter, defaultdict
from hashlib import sha256
from zipfile import ZipFile
import io
import json

from analysis_core import run

TARGET = ("unit_id", "reference_id", "component", "modality")
RAW_SHA256 = "5930690a78f0368825b4e978905962b8c3f630dedb0a8821d77c56810b39e3c0"
BATCH = "JPH28-20261126-REVISAO-INTEGRAL-784"
EDITION = "JPH28-20261126-CONSENSO-INTEGRAL-784"
PARENT = "JPH28-20261126-CONSENSO-227"
SCOPE = EDITION
FINGERPRINT = "ed68b32f9e75bc1bc0fe4836da353f42f86ea169a9d0f1ced9839064cf543f2a"
LABELS = ("complete_direct", "complete_derived", "bounded_not_complete", "unknown")
REASONS = {"unavailable": "pertinent_source_unavailable_in_audit",
           "unexamined": "relevant_examination_incomplete",
           "insufficient": "examined_evidence_insufficient_for_target",
           "other": "reason_indeterminate"}


def parse(raw):
    def reject_duplicates(items):
        mapping = {}
        for key, value in items:
            if key in mapping:
                raise ValueError(f"Duplicate JSON key: {key!r}")
            mapping[key] = value
        return mapping

    return json.loads(raw, object_pairs_hook=reject_duplicates)


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def proof_state(choice):
    return "complete" if choice in LABELS[:2] else choice


def detailed_label(row):
    if row["analytical_state"] == "complete":
        return row["source_scoped_status"]
    return row["analytical_state"]


def validate_vote(vote, arms):
    choice = vote["choice"]
    assert choice in LABELS and vote["evidence"].strip() and vote["rationale"].strip()
    codes = vote["unknown_reasons"]
    assert isinstance(codes, list) and len(codes) == len(set(codes)) and set(codes) <= REASONS.keys()
    assert (choice == "unknown") == bool(codes)
    assert (choice == "complete_derived") == bool(vote["operation"].strip())
    counts = vote["counts"]
    if choice in LABELS[:2]:
        assert {x["arm"] for x in counts} == arms and len(counts) == len(arms)
        assert all(type(x["N"]) is int and type(x["n"]) is int and 0 <= x["n"] <= x["N"] and x["N"] > 0 for x in counts)
    else:
        assert counts is None or counts == []


def counts_by_arm(vote):
    return {x["arm"]: (x["n"], x["N"]) for x in vote["counts"] or []}


def agreement(paired):
    matrix = {a: {b: 0 for b in LABELS} for a in LABELS}
    for left, right in paired:
        matrix[left][right] += 1
    n = len(paired)
    diag = sum(matrix[k][k] for k in LABELS)
    left_n = {x: sum(matrix[x].values()) for x in LABELS}
    right_n = {y: sum(matrix[x][y] for x in LABELS) for y in LABELS}
    exp = sum(left_n[k] * right_n[k] for k in LABELS) / (n * n)
    observed = diag / n
    return {"N": n, "same_classification": diag, "observed_agreement": observed, "chance_agreement": exp,
            "cohen_kappa_nominal": (observed - exp) / (1 - exp) if exp != 1 else None,
            "matrix_R1_rows_R2_columns": matrix, "marginals_R1": left_n, "marginals_R2": right_n}


def validate(data, index):
    assert data["source_sha256"] == RAW_SHA256 and data["status"] == "final"
    assert data["batch"] == index["batch"] == BATCH and data["fingerprint"] == index["fingerprint"] == FINGERPRINT
    assert digest(canonical(index["populations"])) == FINGERPRINT
    assert data["joint_confirmations"] == {"R1": True, "R2": True}
    roles = data["rater_metadata"]
    old_r1 = roles["R1"]["archival_file_metadata"]
    old_r2 = roles["R2"]["archival_file_metadata"]
    assert old_r1["status"] == "draft" and old_r1["reviewed_without_other_rater"] is False
    assert old_r1["previous_exposure"] == "uncertain"
    assert old_r2["status"] == "final" and old_r2["reviewed_without_other_rater"] is True
    assert old_r2["previous_exposure"] == "no"
    current_r1 = roles["R1"]["current_procedure"]
    assert current_r1["assessment_authorship"] == "first_reviewer_confirmed"
    assert current_r1["draft_label_and_ai_attribution"] == "erroneous_according_to_first_reviewer"
    assert current_r1["separate_assessment_before_viewing_peer_ratings"] == "not_confirmed"
    assert current_r1["previous_exposure_to_proposed_classifications"] == "no_as_declared"
    positions = {}
    for population in index["populations"]:
        assert len(population["positions"]) == 28
        for p in population["positions"]:
            assert p["id"] not in positions
            positions[p["id"]] = (population, p)
    assert len(index["populations"]) == 28 and len(positions) == 784
    assert positions.keys() == data["answers"].keys() == data["comparison"].keys()
    disagreements = Counter()
    agreement_rows = []
    pair_groups = defaultdict(list)
    for jid, (population, p) in positions.items():
        compare = data["comparison"][jid]
        assert (compare["population_id"], compare["population"], compare["registry"]) == (population["id"], population["label"], population["registry"])
        assert all(p[k] == compare[k] for k in ("reference", "component", "modality", "scope"))
        arms = {a["id"] for a in p.get("arms", population["arms"])}
        left, right = compare["original_r1"], compare["original_r2"]
        final = data["answers"][jid]
        for vote in (left, right, final):
            validate_vote(vote, arms)
        lchoice, rchoice = left["choice"], right["choice"]
        expected_difference = ("classification" if lchoice != rchoice else "counts"
                               if counts_by_arm(left) != counts_by_arm(right) else "reasons"
                               if set(left["unknown_reasons"]) != set(right["unknown_reasons"]) else "match")
        assert compare["difference"] == expected_difference
        assert compare["basis"] == ("matching_rating" if expected_difference == "match" else "reexamined_difference")
        if expected_difference == "match":
            assert final == left
        disagreements[expected_difference] += 1
        if lchoice in LABELS[:2] and rchoice in LABELS[:2]:
            disagreements["both_complete"] += 1
            disagreements["counts_differ_among_both_complete"] += counts_by_arm(left) != counts_by_arm(right)
        agreement_rows.append((lchoice, rchoice))
        for dim in ("reference", "component", "modality"):
            pair_groups[dim, p[dim]].append((lchoice, rchoice))
    same = disagreements["match"] + disagreements["counts"] + disagreements["reasons"]
    summary = data["summary"]
    assert summary["total"] == len(positions) and summary["populations"] == len(index["populations"])
    assert summary["same_classification"] == same and summary["same_classification_counts_and_reasons"] == disagreements["match"]
    assert summary["classification_differences"] == disagreements["classification"] and summary["unknown_reason_differences"] == disagreements["reasons"]
    assert summary["positions_with_counts_in_both"] == disagreements["both_complete"]
    assert summary["numeric_differences_between_complete_ratings"] == disagreements["counts_differ_among_both_complete"]
    assert summary["proposed_classifications"] == dict(Counter(v["choice"] for v in data["answers"].values()))
    ag = agreement(agreement_rows)
    assert ag["same_classification"] == same
    return positions, {
        "scope": "Descriptive agreement between the two reviewers’ recorded assessments before joint consensus. "
                 "R1 confirmed authorship and corrected the original AI-assisted-draft label. "
                 "R1 reported no prior exposure to proposed classifications in this review. "
                 "The order of R1’s completion relative to viewing the peer assessment remains unconfirmed. "
                 "R2 affirmed separate completion and reported no prior exposure.",
        "rater_metadata": roles, "original_comparison": dict(disagreements), "overall": ag,
        "strata": [{"dimension": d, "value": k, **agreement(v)} for (d, k), v in sorted(pair_groups.items())]}


def create(root):
    data = parse((root / "data/author_consensus.json").read_bytes())
    targets = parse((root / "evidence/adjudication_targets.json").read_bytes())
    positions, agreements = validate(data, targets)
    votes = data["answers"]
    with ZipFile(root / "history/consensus227_edition.zip") as z:
        earlier = parse(z.read("results/current_position_ledger.json"))["records"]
        previous = parse(z.read("results/current_documentary_results.json"))
        with ZipFile(io.BytesIO(z.read("history/r2_review_edition.zip"))) as r2:
            roster = parse(r2.read("data/frozen_trial_populations.json"))["records"]
            coverage = parse(r2.read("review/subsequent_coverage_check.json"))
            access = parse(r2.read("review/subsequent_retrieval_check.json"))["records"]

    assert {r["judgment_id"] for r in earlier if r["analytical_state"] != "not_applicable"} == positions.keys()
    final, changes, reasons, movements = [], [], [], Counter()
    for old in earlier:
        jid = old["judgment_id"]
        if jid not in positions:
            assert old["analytical_state"] == "not_applicable"
            final.append(old)
            continue
        population, target = positions[jid]
        assert (old["unit_id"], old["reference_id"], old["component"], old["modality"]) == (population["id"], target["reference"], target["component"], target["modality"])
        v = votes[jid]
        choice = v["choice"]
        state = proof_state(choice)
        row = {k: old[k] for k in ("judgment_id", "trial", "program", "required_arm_set", *TARGET)}
        row.update(source_scope_id=SCOPE, source_scoped_status=choice, analytical_state=state,
                   documentary_indicator={"complete": 1, "bounded_not_complete": 0, "unknown": None}[state],
                   target_population=old["reference_id"],
                   target_window={"target_rule": target["scope"], "consensus_qualification": v["rationale"]},
                   rationale=v["rationale"], author_proof=v["evidence"], judgment_provenance="joint_full_scope_author_consensus",
                   arm_facts=v["counts"] or [], evidence_inventory_key=jid,
                   derivation={"operation": v["operation"]} if choice == "complete_derived" else None,
                   unresolved_dimensions=[v["rationale"]] if choice == "unknown" else [],
                   source_scope_closure={"basis": v["rationale"], "sources": v["evidence"]} if choice == "bounded_not_complete" else None)
        before = detailed_label(old)
        movements[before, choice] += 1
        changes.append({k: row[k] for k in ("judgment_id", "trial", *TARGET)} |
                       {"before": before, "after": choice})
        if choice == "unknown":
            reasons.append({k: row[k] for k in ("judgment_id", "trial", *TARGET)} |
                           {"reasons": [REASONS[x] for x in v["unknown_reasons"]], "reason_basis": v["rationale"],
                            "provenance": "joint_full_scope_author_consensus"})
        final.append(row)
    assert len(changes) == len(votes) and len(final) == 1008
    result = run(final, roster)
    for pos in result["population_states"]:
        current = pos["judgment_ids"][0] in votes
        pos["position_provenance"] = "joint_full_scope_author_consensus" if current else "not_applicable"
        pos["technical_not_new_human_vote"] = not current
    result.update(version=EDITION, date="2026-11-26", source_sha256=RAW_SHA256,
                  source_sha256_role="Only new author consensus; compared with the approved 227-position edition.",
                  core_sha256=previous["core_sha256"], new_ratings_generated=False, joint_adjudications_imported=784,
                  analysis_status="all_applicable_positions_covered_by_joint_consensus")
    by_group = defaultdict(Counter)
    totals = Counter()
    for record in reasons:
        group = by_group[tuple(record[k] for k in TARGET[1:])]
        group["unknown"] += 1
        group.update(record["reasons"])
        totals.update(record["reasons"])
    def historic_check(flag_list):
        ids = {p["judgment_id"] for p in flag_list}
        return dict(Counter(r["analytical_state"] for r in final if r["judgment_id"] in ids))
    impact = {
        "parent": PARENT, "edition": EDITION,
        "return_decision_totals": dict(Counter(v["choice"] for v in votes.values())),
        "source_transition_counts": [{"before": a, "after": b, "n": count} for (a, b), count in sorted(movements.items())],
        "all_position_totals": dict(Counter(detailed_label(r) for r in final)),
        "original_122": historic_check(coverage["original_flags"]),
        "original_56": historic_check([r for r in access if r["originally_retrieval_flagged"]]),
        "adjacent_itt": historic_check(coverage["adjacent_itt"]),
        "adjudications": changes,
    }
    return {
        "current_documentary_results": result,
        "current_unknown_reasons": {
            "date": "2026-11-26", "scope": "Latest reason codes in the 784-position author consensus.",
            "total_unknown": len(reasons), "reason_counts": dict(sorted(totals.items())),
            "multiple_recorded_reasons": sum(len(r["reasons"]) > 1 for r in reasons),
            "counts_by_reference_component_modality": [dict(zip(TARGET[1:], k)) | dict(v) for k, v in sorted(by_group.items())],
            "records": reasons},
        "consensus_impact": impact,
        "current_position_ledger": {"edition": EDITION, "records": final},
        "pre_consensus_agreement": agreements,
    }
