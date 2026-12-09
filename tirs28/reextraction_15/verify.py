"""Reproduce the targeted source check against the December 8 classifications."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "analysis"))
from reproduce_editorial_counts import run as editorial_counts


def read(path):
    return json.loads((ROOT / path).read_bytes())


def unique(items):
    by_id = {item["judgment_id"]: item for item in items}
    if len(by_id) != len(items):
        raise ValueError("Duplicate judgment ID")
    return by_id


def pairs(facts):
    result = {}
    for arm in facts:
        name = " ".join(arm["arm"].casefold().split()).replace("milligrams (mg)", "mg")
        n, N = arm["n"], arm["N"]
        if name in result or type(n) is not int or type(N) is not int or not 0 <= n <= N or N == 0:
            raise ValueError("Missing, invalid or duplicate arm count")
        result[name] = [n, N]
    return result


def derive():
    provenance = read("reextraction_15/provenance.json")
    source = read("reextraction_15/returned_records.json")
    targets = unique(read("reextraction_15/issued_positions.json"))
    catalog = read("reextraction_15/source_catalog.json")
    sources = {item["id"] for item in catalog}
    if len(catalog) != 17 or len(sources) != 17:
        raise ValueError("Unexpected number of original sources")
    raw = json.dumps(source["records"], sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    if sha256(raw).hexdigest() != provenance["records_canonical_sha256"]:
        raise ValueError("Extracted records changed")
    ledger = read("results/current_position_ledger.json")
    by_id = unique(ledger["records"])
    changes = unique(read("results/rule_impact.json")["changes"])
    previous = unique(read("reextraction/comparison.json")["rows"])
    records = unique(source["records"])
    consensus = read("source_review/ratification/consensus.json")
    accepted = {
        item["judgment_id"] for decision in consensus["decisions"]
        if decision["id"] != "window" and decision["agreement"] and decision["consensus_decision"] == "accept"
        for item in decision["positions"] if item["previous"] != item["consensus_classification"]
    }
    if not (accepted == changes.keys() == records.keys() == targets.keys() and len(accepted) == 15):
        raise ValueError("The re-extracted set differs from the author-revised set")
    earlier_overlap = sorted(previous.keys() & records.keys())
    entries = []
    count_arms = 0
    matched_arms = 0
    for key, response in records.items():
        frozen, change = by_id[key], changes[key]
        for field in ("component", "reference_id", "trial", "modality"):
            if response[field] != frozen[field] or targets[key][field] != frozen[field]:
                raise ValueError(f"{key}: {field} mismatch")
        if not all(response[k].strip() for k in ("population", "window", "source_locator", "rationale")):
            raise ValueError(f"{key}: incomplete source record")
        refs = set(re.findall(r"\bS\d{2}\b", response["source_locator"]))
        if not refs or not refs <= sources:
            raise ValueError(f"{key}: missing source ID")
        expected, observed = pairs(frozen["arm_facts"]), pairs(response["arm_facts"])
        frozen_class, assigned = frozen["source_scoped_status"], response["classification"]
        if change["after"] != frozen_class or pairs(change["arm_facts"]) != expected:
            raise ValueError(f"{key}: published change and frozen ledger disagree")
        if expected.keys() != observed.keys() or [a["arm"] for a in response["arm_facts"]] != targets[key]["arms"]:
            raise ValueError(f"{key}: arm labels do not match")
        matched = sum(expected[k] == observed[k] for k in expected)
        count_arms += len(expected)
        matched_arms += matched
        entries.append({
            "judgment_id": key, "trial": frozen["trial"], "component": frozen["component"],
            "reference_id": frozen["reference_id"], "modality": frozen["modality"],
            "frozen_class": frozen_class, "returned_class": assigned, "class_matches": assigned == frozen_class,
            "frozen_n_N": expected, "returned_n_N": observed, "matched_pairs": matched, "pairs": len(expected),
            "source_ids_in_returned_locator": sorted(refs)
        })
        frozen["source_scoped_status"] = assigned
        frozen["arm_facts"] = response["arm_facts"]

    baseline = editorial_counts(ROOT)
    if baseline != read("results/reporting_scope.json"):
        raise ValueError("Published counts differ from the original ledger")
    with TemporaryDirectory() as tmp:
        copy = Path(tmp)
        (copy / "results").mkdir()
        (copy / "followup").mkdir()
        for name in ("results/surmount1_safety_window.json", "followup/END_WINDOW_ASSESSMENT.json"):
            shutil.copyfile(ROOT / name, copy / name)
        (copy / "results/current_position_ledger.json").write_text(json.dumps(ledger), encoding="utf-8")
        replacement = editorial_counts(copy)
    summary = {
        "checked_positions": len(entries), "matching_classifications": sum(e["class_matches"] for e in entries),
        "by_component": dict(Counter(e["component"] for e in entries)),
        "by_trial": dict(Counter(e["trial"] for e in entries)),
        "by_returned_class": dict(Counter(e["returned_class"] for e in entries)),
        "position_arm_pairs": count_arms, "matching_n_N_pairs": matched_arms,
        "previous_check_positions": len(previous), "overlap_with_previous_check": earlier_overlap,
        "reporting_totals_identical": replacement == baseline
    }
    return {"summary": summary, "by_position": entries, "frozen_totals": baseline,
            "totals_using_returned_counts": replacement}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    result = derive()
    if args.check and result != read("reextraction_15/comparison.json"):
        raise SystemExit("Mismatch in the third-reviewer comparison")
    print(json.dumps(result["summary"] if args.check else result, indent=2))
