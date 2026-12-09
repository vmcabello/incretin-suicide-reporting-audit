"""Rebuild the death overlap and attempt-term trace from the frozen ESM_2.zip."""
import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE_HASH = "40639aba0427e478d027e09890b1b6039162765b2f7c9e185759cd9efdf3e805"
AE = "adverse_event_reports"
MORT = "all_cause_mortality_derivation"
COMPLETE = {"complete_direct", "complete_derived"}
TERM_EVIDENCE = {
    "SCALE Maintenance": "Explicit trial-wide safety statement covering attempts.",
    "SCALE Diabetes": "Trial-wide statement covering suicidal ideation or behavior AEs after exposure.",
    "SCALE Sleep Apnoea": "Exhaustive AE account and trial assignment of case narratives.",
    "SCALE Insulin": "Exhaustive prespecified psychiatric AE preferred-term query.",
    "SCALE IBT": "Exhaustive prespecified psychiatric AE preferred-term query.",
    "STEP 1": "Suicide attempt, AE preferred term, NN9536-4373 Table 14.3.1.5 (PDF p. 563). The reported case occurred in the placebo arm.",
    "STEP 3": "Suicide attempt, pooled AE term and trial-specific reports assigning the documented case elsewhere.",
    "STEP 5": "Suicide attempt, AE term in Wadden et al. (2024), eTable 8.",
    "SURMOUNT-1": "Suicide attempt, AE term (Wadden et al. 2026, Table S4). Table 6 identifies two people. In the 15-mg arm, case 16 had preparatory behavior and an interrupted attempt. In the 10-mg arm, case 17 had an aborted attempt followed by a nonfatal attempt. See Table 5 and section 3.2.5. Each contributes once to the AE count.",
    "SURMOUNT-2": "Suicide attempt, pooled AE term in Table S4. Both affected people were in SURMOUNT-1 (Table 6 and FDA review).",
    "SURMOUNT-3": "Suicide attempt, pooled AE term in Table S4. Both affected people were in SURMOUNT-1 (Table 6 and FDA review).",
    "SURMOUNT-OSA": "Suicide attempt, FDA NDA 217806/S-013 Table 36 and NCT05412004 serious-event group table. Both affected people were in GPI1. The AE code alone supplies no structured subtype."
}

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def build(base, dest):
    assert sha256(base.read_bytes()).hexdigest() == BASE_HASH
    with ZipFile(base) as z:
        records = json.loads(z.read("results/current_position_ledger.json"))["records"]
    scoped = defaultdict(list)
    attempts = []
    for row in records:
        if row["component"] == "suicide_death" and row["reference_id"] == "REF_HISTORICAL_TREATED":
            scoped[row["unit_id"]].append(row)
        if row["component"] != "suicide_attempt" or row["source_scoped_status"] not in COMPLETE:
            continue
        assert row["modality"] == AE
        attempts.append({
            k: row[k] for k in ("judgment_id", "unit_id", "trial", "reference_id", "source_scoped_status", "arm_facts")
        } | {"source_label_or_basis": TERM_EVIDENCE[row["trial"]],
             "interpretation": "Distinct participants meeting the source-specific AE term or covered by its documented zero.",
             "original_evidence_locator": row.get("technical_source_evidence") or row["author_proof"]})
    death = []
    for unit_id, rows in scoped.items():
        supported = {r["modality"] for r in rows if r["source_scoped_status"] in COMPLETE}
        for r in rows:
            if r["modality"] in supported:
                assert r["source_scoped_status"] == "complete_derived" and all(a["n"]==0 for a in r["arm_facts"])
        group = {frozenset((AE,MORT)):"both",frozenset((AE,)):"AE only",
                 frozenset((MORT,)):"mortality only",frozenset():"unknown"}[frozenset(supported)]
        death.append(dict(unit_id=unit_id,trial=rows[0]["trial"],group=group,
                          source_positions=[{"id":r["judgment_id"],"modality":r["modality"],"status":r["source_scoped_status"],
                                             "locator":r.get("technical_source_evidence") or r.get("author_proof")} for r in rows if r["modality"] in (AE, MORT)]))
    counts = Counter(r["group"] for r in death)
    assert counts == {"both":16,"mortality only":4,"AE only":2,"unknown":6}
    assert {r["trial"] for r in death if r["group"]=="AE only"} == {"SURMOUNT-1","SURMOUNT-2"}
    assert len(attempts)==47 and len({r["unit_id"] for r in attempts if r["reference_id"]=="REF_HISTORICAL_TREATED"})==13
    assert len({r["judgment_id"] for r in attempts})==len(attempts)
    dest.mkdir(parents=True, exist_ok=True)
    save(dest/"death_overlap_by_population.json", {"baseline_sha256":BASE_HASH, "counts":dict(counts),"populations":death})
    save(dest/"attempt_terms_in_confirmed_positions.json", {"baseline_sha256":BASE_HASH,
         "scope":"Trace of the current frozen counts under the source-specific definition, before independent re-extraction. No new clinical event adjudication.",
         "positions":attempts, "complete_structured_actual_attempt_positions":0,
         "changes_to_AE_counts_from_term_annotation":0})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("esm2", type=Path)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    build(args.esm2, args.output)
