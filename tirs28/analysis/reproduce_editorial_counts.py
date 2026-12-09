"""Reproduce the TIRS summary from an extracted Online Resource 2 (Python 3).

python reproduce_editorial_counts.py --root PATH_TO_EXTRACTED_ESM2 > counts.json
python reproduce_editorial_counts.py --root PATH_TO_EXTRACTED_ESM2 --check counts.json
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


COMPLETE = {"complete_direct", "complete_derived"}
TREATED = "REF_HISTORICAL_TREATED"
SAFETY = "REF_SAFETY_SOURCE"
AE = "adverse_event_reports"
MORTALITY = "all_cause_mortality_derivation"
OUTCOMES = ("suicidal_ideation", "suicide_attempt", "suicide_death")
STATUS = "source_scoped_status"


def read(root, path):
    return json.loads((root / path).read_text(encoding="utf-8-sig"))


def group_by_population(rows, ref, outcome):
    populations = defaultdict(list)
    for row in rows:
        if row["reference_id"] == ref and row["component"] == outcome and row[STATUS] != "not_applicable":
            populations[row["unit_id"]].append(row)
    return populations


def disposition(rows):
    positive = [r for r in rows if r[STATUS] in COMPLETE]
    if positive:
        return "reconstructed"
    if any(r[STATUS] == "unknown" for r in rows):
        return "indeterminate"
    return "incomplete_in_examined_sources"


def count_arms(records):
    counts = [a["n"] for r in records for a in r["arm_facts"]]
    if not counts or any(not r["arm_facts"] for r in records) or any(n is None for n in counts):
        raise ValueError("A complete position is missing arm counts")
    return "all_arms_zero" if all(n == 0 for n in counts) else "at_least_one_positive_arm"


def run(root):
    rows = read(root, "results/current_position_ledger.json")["records"]
    windows = read(root, "results/surmount1_safety_window.json")
    followup = read(root, "followup/END_WINDOW_ASSESSMENT.json")["rows"]
    positions = {r["judgment_id"]:r for r in rows}
    labels = {r["unit_id"]: r["trial"] for r in rows}
    if len(positions) != len(rows) or len({(r["unit_id"],r["trial"]) for r in rows}) != len(labels):
        raise ValueError("Ambiguous judgment or population identifier")
    counts = Counter(r[STATUS] for r in rows if r[STATUS] != "not_applicable")
    retained = defaultdict(set)
    historical_ids = {r["judgment_id"] for r in rows if r["reference_id"] == TREATED and r[STATUS] in COMPLETE}
    if {r["position_id"] for r in followup} != historical_ids or len(followup) != len(historical_ids):
        raise ValueError("Full-follow-up audit does not match the set of complete historical positions")
    for item in followup:
        if item["strict_coverage_status"] == "confirmed":
            retained[item["outcome"]].add(item["unit"])
        elif item["strict_coverage_status"] != "indeterminate":
            raise ValueError("Unrecognized strict-coverage status: " + item["strict_coverage_status"])
    focal_id = windows["judgment_id"]
    focal = positions[focal_id]
    if (focal["trial"], focal["component"], focal["reference_id"], focal["modality"]) != ("SURMOUNT-1",OUTCOMES[0],SAFETY,AE):
        raise ValueError("Unexpected window comparison")
    alternative = {**focal, STATUS:"complete_derived", "arm_facts":windows["initial_window_arm_facts"]}
    matched_rows = [alternative if r["judgment_id"] == focal_id else r for r in rows]
    outcomes = {}
    methods = defaultdict(set)
    window_counts = {}
    for outcome in OUTCOMES:
        historical = group_by_population(rows,TREATED,outcome)
        arm_counts = Counter()
        support = defaultdict(set)
        for trial, trial_rows in historical.items():
            confirmed = [r for r in trial_rows if r[STATUS] in COMPLETE]
            if confirmed:
                arm_counts[count_arms(confirmed)] += 1
            for r in confirmed:
                support[r["modality"]].add(trial)
                if outcome == "suicide_death":
                    methods[r["modality"]].add(trial)
        outcomes[outcome] = {
            "populations":len(historical), "reconstructed":sum(arm_counts.values()),
            "all_arms_zero":arm_counts["all_arms_zero"],
            "at_least_one_positive_arm":arm_counts["at_least_one_positive_arm"],
            "complete_by_modality":{m:len(trials) for m,trials in sorted(support.items())},
            "coverage_through_planned_end_confirmed":len(retained[outcome]),
        }
        if outcome == "suicide_death":
            continue
        scenarios = {}
        for label, scenario in (("as_frozen",rows), ("SURMOUNT_1_common_initial_window",matched_rows)):
            groups = group_by_population(scenario, SAFETY, outcome)
            bins = Counter(disposition(g) for g in groups.values())
            scenarios[label]={k:bins[k] for k in ("reconstructed","indeterminate","incomplete_in_examined_sources")}
        window_counts[outcome]=scenarios
    ae, mortality = methods[AE], methods[MORTALITY]
    focal_attempt = [r for r in rows if (r["trial"],r["reference_id"],r["component"],r["modality"]) == ("SURMOUNT-1",SAFETY,OUTCOMES[1],AE)]
    if len(focal_attempt) != 1:
        raise ValueError("Missing or ambiguous attempt row")
    return {
        "applicable_classifications":sum(counts.values()),"classifications":dict(sorted(counts.items())),
        "historical_treated":outcomes,
        "death_support":{"any":len(ae|mortality),"mortality_records":len(mortality),"adverse_event_records":len(ae),
                         "both":len(ae & mortality),"mortality_only":len(mortality-ae),
                         "adverse_events_only":sorted(labels[unit] for unit in ae-mortality)},
        "source_defined_safety":window_counts,
        "SURMOUNT_1":{"frozen_ideation":windows["frozen_target"],"common_window":windows["alternative"],
                      "ideation_initial_arms":alternative["arm_facts"],"attempt_initial_arms":focal_attempt[0]["arm_facts"],
                      "extended_attempt":"Outside the paired extension comparison"},
        "strictly_assessed_historical_positions":len(followup),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--check", type=Path, help="Verify an existing JSON report instead of printing.")
    args = parser.parse_args()
    output = run(args.root)
    if args.check:
        if output != json.loads(args.check.read_text(encoding="utf-8-sig")):
            raise SystemExit("MISMATCH")
        print("All editorial counts match.")
    else:
        print(json.dumps(output, ensure_ascii=True, indent=2))
