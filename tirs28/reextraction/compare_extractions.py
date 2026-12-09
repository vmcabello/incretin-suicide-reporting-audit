"""Compare an anonymised paired re-extraction with its frozen documentary comparator.

Portable replay: python compare_extractions.py --input comparison_inputs.json --output .
Local build: python compare_extractions.py --project <project_root> --output <directory>
"""
import argparse
from collections import Counter
from hashlib import file_digest
from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile


BASE = Path("outputs/revisao_maior_jph28_seguimento_checagem_2026-12-02")
PRIOR_ESM = Path("outputs/esclarecimento_independencia_jph28_2026-12-02/para_conferencia/ESM_2.zip")
FULL = {"complete_direct", "complete_derived"}
STATES = FULL | {"bounded_not_complete", "unknown"}
STRICT = {"gap": "indeterminate", "insufficient": "indeterminate", "demonstrated": "confirmed", "unexamined": "unexamined"}
SCIENCE = ["sources", "endpoint", "population_window", "losses", "rationale", "classification", "strict", "strict_proof"]
CERTAIN_NOTES = {
    "V08": "The follow-up FDA narrative identifies the polytrauma as a traffic accident involving a passenger. Intent remains unresolved for the hepatic-failure/polysubstance death. The mortality classification remains unknown.",
    "V16": "Two partial arm counts are specified in the return. The numerator remains unresolved for the 10-mg arm, so the position remains unknown. The frozen ledger has no structured counts for this position.",
}
def read(path):
    return json.loads(path.read_bytes())

def digest(path):
    with path.open("rb") as fh:
        return file_digest(fh, "sha256").hexdigest()

def write_json(path, obj):
    path.write_bytes((json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode())

def ensure(condition, message):
    if not condition:
        raise ValueError(message)

def index(rows, field):
    values = {r[field]: r for r in rows}
    ensure(len(rows) == len(values), f"Duplicate {field}")
    return values

def pick(obj, fields):
    return {name: obj[name] for name in fields if name in obj}

def make_input(root):
    files = {
        "selection_key": root / BASE / "coordenacao/selecao/CHAVE_COORDENACAO_NAO_ENVIAR.json",
        "returned_extraction": root / BASE / "coordenacao/recebimento_2026-12-07/REEXTRACAO_FINAL.json",
        "assignment_package": root / BASE / "para_avaliador/REEXTRACAO_CEGA_FONTES_PRIMARIAS.zip",
        "frozen_esm2": root / PRIOR_ESM,
        "strict_follow_up": root / BASE / "coordenacao/seguimento/END_WINDOW_ASSESSMENT.json",
    }
    selected = read(files["selection_key"])
    returned = read(files["returned_extraction"])
    end = read(files["strict_follow_up"])
    ensure(returned["status"] == "final", "Return is not final")
    with ZipFile(files["assignment_package"]) as z:
        form = z.read("01_PREENCHER.html").decode("utf-8")
    payload = re.search(r'<script[^>]+id="assignment"[^>]*>(.*?)</script>', form, re.S)
    ensure(payload is not None, "Assignment payload not found")
    assignment = json.loads(payload[1])
    for field in ("edition", "assignment_id"):
        ensure(returned[field] == assignment[field], f"Mismatched {field}")
    with ZipFile(files["frozen_esm2"]) as z:
        ledger = index(json.loads(z.read("results/current_position_ledger.json"))["records"], "judgment_id")
    key = index(selected["records"], "case_id")
    cases = index(assignment["cases"], "id")
    responses = index(returned["records"], "case_id")
    end_rows = index(end["rows"], "position_id")
    ensure(set(cases) == set(key) == set(responses), "Case IDs differ")
    ensure(len({k["judgment_id"] for k in key.values()}) == len(key), "Selection repeats a position")
    rows = []
    for id_, k in sorted(key.items()):
        old = ledger[k["judgment_id"]]
        form_case = cases[id_]
        for field in ("judgment_id", "trial", "unit_id", "reference_id", "component", "modality", "source_scoped_status", "arm_facts"):
            ensure(k[field] == old[field], f"{id_} archival mismatch {field}")
        ensure(form_case["source_group"] == old["unit_id"].replace(":", "_") and set(form_case["arms"]) == set(old["required_arm_set"]), f"{id_} assignment mismatch")
        fields = responses[id_]["fields"]
        science = {k2: v for k2, v in fields.items() if k2 in SCIENCE or re.fullmatch(r"arm_\d+_[nN]", k2)}
        row = pick(k, ["case_id", "judgment_id", "trial", "unit_id", "reference_id", "component", "modality", "selection_reason"])
        end_row = end_rows.get(k["judgment_id"])
        row.update({
            "form": pick(form_case, ["trial", "source_group", "arms", "historical"]),
            "comparator": pick(old, ["source_scoped_status", "arm_facts", "required_arm_set", "rationale", "author_proof", "technical_source_evidence", "target_window"]),
            "returned_fields": science,
            "end_window_comparator": pick(end_row, ["strict_coverage_status", "other_targeted_locator", "documentation_after_discontinuation", "alternative_route_and_assessment"]) if end_row else None,
        })
        rows.append(row)
    hashes = {name: digest(path) for name, path in files.items()}
    ensure(end["source_esm2_sha256"] == selected["frozen_input_sha256"] == hashes["frozen_esm2"], "Source selection and end-window analysis must use the same frozen ledger")
    return {"schema": "JPH28.paired19.v1", "source_sha256": hashes, "edition": assignment["edition"], "rows": rows}

def numeric(raw):
    if raw is None or raw == "":
        return None
    ensure(str(raw).isdecimal(), f"Invalid count {raw!r}")
    return int(raw)

def compare(data):
    index(data["rows"], "case_id")
    rows = []
    for item in data["rows"]:
        case = item["case_id"]
        fields = item["returned_fields"]
        base = item["comparator"]
        form = item["form"]
        category_a = base["source_scoped_status"]
        category_b = fields["classification"]
        ensure(category_a in STATES and category_b in STATES, f"{case} unrecognised category")
        arms = form["arms"]
        ensure(len(set(arms)) == len(arms) and set(arms) == set(base["required_arm_set"]), f"{case} invalid named arm set")
        old = index(base["arm_facts"], "arm")
        ensure(set(old).issubset(arms), f"{case} unexpected comparator arm")
        expected = {f"arm_{i}_{name}" for i in range(len(arms)) for name in ("n","N")}
        ensure(expected == {k for k in fields if k.startswith("arm_")}, f"{case} bad return arm fields")
        merged = []
        for i, arm in enumerate(arms):
            n, N = (numeric(fields[f"arm_{i}_{name}"]) for name in ("n", "N"))
            ensure(n is None or N is not None and n <= N, f"{case} invalid n/N")
            prior = old.get(arm)
            a = [prior["n"], prior["N"]] if prior is not None else None
            b = [n, N]
            comparable = a is not None and None not in a and None not in b
            merged.append({"arm": arm, "comparator_n_N": a, "returned_n_N": b, "matched": a == b if comparable else None})
        if category_a in FULL or category_b in FULL:
            ensure(all(x["comparator_n_N"] is not None for x in merged) or category_a not in FULL, f"{case} incomplete reference counts")
            ensure(all(None not in x["returned_n_N"] for x in merged) or category_b not in FULL, f"{case} incomplete returned counts")
        strict_reference = item["end_window_comparator"]
        historical = item["reference_id"] == "REF_HISTORICAL_TREATED"
        ensure(historical == form["historical"], f"{case} historical scope mismatch")
        raw = fields.get("strict")
        ensure((historical and raw in STRICT) or (not historical and not raw), f"{case} bad strict field")
        if strict_reference:
            ensure(historical and category_a in FULL, f"{case} unexpected end-window comparator")
            status = "comparable"
            judgment = STRICT[raw] == strict_reference["strict_coverage_status"]
        else:
            status = "no_prior_strict_assessment" if historical else "outside_historical_reference"
            judgment = None
        rows.append({
            **pick(item, ["case_id","judgment_id","trial","component","modality","reference_id","selection_reason"]),
            "comparator_category": category_a, "returned_category": category_b,
            "category_matched": category_a == category_b, "arms": merged,
            "all_arm_pairs_match": all(a["matched"] for a in merged) if all(a["matched"] is not None for a in merged) else None,
            "strict": {"scope":status, "returned":raw, "returned_interpretation":STRICT.get(raw),
                       "comparator":strict_reference["strict_coverage_status"] if strict_reference else None, "matched":judgment},
            "documentary_note": CERTAIN_NOTES.get(case),
        })
    arm_matches = [a["matched"] for r in rows for a in r["arms"] if a["matched"] is not None]
    comparable = [r["strict"]["matched"] for r in rows if r["strict"]["matched"] is not None]
    counts = lambda col: dict(sorted(Counter(r[col] for r in rows).items()))
    return {
        "schema":"JPH28.paired19.results.v1", "rows":rows, "summary":{
            "positions":len(rows), "selection":counts("selection_reason"), "comparator_categories":counts("comparator_category"),
            "returned_categories":counts("returned_category"), "category_matches":sum(r["category_matched"] for r in rows),
            "category_disagreements":[r["case_id"] for r in rows if not r["category_matched"]],
            "complete_arm_pair_sets_comparable":sum(r["all_arm_pairs_match"] is not None for r in rows),
            "complete_arm_pair_sets_matched":sum(r["all_arm_pairs_match"] is True for r in rows),
            "arm_pairs_compared":len(arm_matches), "arm_pairs_matched":sum(arm_matches),
            "strict_positions_compared":len(comparable), "strict_positions_matched":sum(comparable),
            "strict_scope":dict(sorted(Counter(r["strict"]["scope"] for r in rows).items())),
        },
    }

def display(o):
    if isinstance(o, str):
        return escape(o)
    return escape(json.dumps(o, ensure_ascii=False))

def ratio(v):
    return "—" if v is None else "/".join("?" if n is None else str(n) for n in v)

def html(data, result):
    docs = index(data["rows"], "case_id")
    totals = result["summary"]
    lines = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Paired documentary re-extraction</title>',
             '<style>body{font:16px/1.5 system-ui,sans-serif;color:#182433;max-width:1050px;margin:3em auto;padding:0 1.25em}table{width:100%;border-collapse:collapse;margin:.5em 0 1em}th,td{text-align:left;vertical-align:top;padding:.4em;border-bottom:1px solid #cdd6dd}th{background:#eef3f6}h2{margin-top:1.5em}details{padding:.5em 0}summary{cursor:pointer}article{border-top:1px solid #afbacc}dt{font-weight:bold;margin-top:.5em}dd{margin-left:0}a{color:#075985}</style></head><body>',
             '<h1>Paired documentary re-extraction of 19 positions</h1>',
             f'<p>Categories agreed in {totals["category_matches"]}/{totals["positions"]} positions. The frozen ledger and the return supplied comparable counts for {totals["arm_pairs_compared"]} named arms across {totals["complete_arm_pair_sets_comparable"]} positions. Of those arm pairs, {totals["arm_pairs_matched"]} matched. Strict follow-up assessments agreed in {totals["strict_positions_matched"]}/{totals["strict_positions_compared"]} comparable positions.</p>',
             '<p>The denominator for each comparison includes only positions or named arms with a comparator. Source locators and reasons are reproduced in their original language. This targeted sample describes agreement with archived judgments. A dash marks an absent structured comparator, and a question mark marks an unknown count. Denominators alone do not establish that the numerator was observable.</p>',
             '<nav>'+' · '.join(f'<a href="#{r["case_id"]}">{r["case_id"]}</a>' for r in result["rows"])+'</nav>']
    for r in result["rows"]:
        case = r["case_id"]
        d = docs[case]
        f = d["returned_fields"]
        b = d["comparator"]
        lines += [f'<article id="{case}"><h2>{case} · {escape(r["trial"])}</h2>',
            '<p>'+' · '.join(display(r[k].replace("_"," ").lower()) for k in ("reference_id","component","modality"))+'</p>',
            f'<p>Frozen category <strong>{display(r["comparator_category"])}</strong>. Returned category <strong>{display(r["returned_category"])}</strong>.</p>',
            '<table><thead><tr><th>Named arm</th><th>Frozen n/N</th><th>Returned n/N</th><th>Comparable counts</th></tr></thead><tbody>']
        for a in r["arms"]:
            match = {None:"No paired n/N",True:"Match",False:"Difference"}[a["matched"]]
            lines.append(f'<tr><td>{display(a["arm"])}</td><td>{ratio(a["comparator_n_N"])}</td><td>{ratio(a["returned_n_N"])}</td><td>{match}</td></tr>')
        strict = r["strict"]
        strict_text = {"outside_historical_reference":"Outside the historical-reference analysis.",
                       "no_prior_strict_assessment":"Gap recorded in the return. The strict sensitivity included only positions already complete under the historical reference, so there is no paired comparator here.",
                       "comparable":f'Returned cover through the end of the window: {strict["returned"]}. Frozen strict status: {strict["comparator"]}. Agreement: {strict["matched"]}.'}[strict["scope"]]
        lines += [f'</tbody></table><p>Strict follow-up — {escape(strict_text)}</p>']
        if r["documentary_note"]:
            lines.append(f'<p>{escape(r["documentary_note"])}</p>')
        pairs = [("Frozen assessment", b["rationale"]), ("Frozen source locator", b.get("author_proof") or b.get("technical_source_evidence")),
                 ("Returned source locator",f["sources"]),("Endpoint",f["endpoint"]),("Population and window",f["population_window"]),
                 ("Losses and coverage",f["losses"]),("Returned assessment",f["rationale"]),("Returned strict evidence",f.get("strict_proof"))]
        if d["end_window_comparator"]:
            pairs.append(("Frozen strict follow-up evidence",d["end_window_comparator"]))
        lines += ["<details><summary>Compare evidence and source locators</summary><dl>",
                  *[f"<dt>{label}</dt><dd>{display(value)}</dd>" for label,value in pairs if value],
                  "</dl></details></article>"]
    return "\n".join(lines+["</body></html>"])+"\n"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input",type=Path)
    mode.add_argument("--project",type=Path)
    p.add_argument("--output",required=True,type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.project:
        data = make_input(args.project)
        write_json(args.output/"comparison_inputs.json",data)
    else:
        data = read(args.input)
    ensure(data["schema"] == "JPH28.paired19.v1", "Unexpected input schema")
    result = compare(data)
    write_json(args.output/"comparison_results.json",result)
    (args.output/"comparison_by_case.html").write_bytes(html(data,result).encode("utf-8"))
    print(json.dumps(result["summary"],ensure_ascii=False))

if __name__ == "__main__":
    main()
