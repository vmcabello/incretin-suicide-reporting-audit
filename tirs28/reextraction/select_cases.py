from pathlib import Path
from zipfile import ZipFile
import json
import hashlib

ROOT = next(p for p in Path(__file__).resolve().parents if (p/"outputs/esclarecimento_independencia_jph28_2026-12-02/para_conferencia/ESM_2.zip").is_file())
OUT = ROOT / "outputs/revisao_maior_jph28_seguimento_checagem_2026-12-02"
PIN = OUT / "coordenacao/selecao"
ARCHIVE = ROOT / "outputs/esclarecimento_independencia_jph28_2026-12-02/para_conferencia/ESM_2.zip"
SEED = "JPH28-blind-primary-sources-20261202-round1"
HIST = "REF_HISTORICAL_TREATED"
SAF = "REF_SAFETY_SOURCE"
AE,MO,SC = "adverse_event_reports","all_cause_mortality_derivation","suicidality_specific_structured_assessment"
I,A,D = "suicidal_ideation","suicide_attempt","suicide_death"
ANCHORS = [(trial,HIST,D,mod) for trial in ("SURMOUNT-1","SURMOUNT-2") for mod in (AE,MO)]
ANCHORS += [("SCALE Diabetes",HIST,I,mod) for mod in (AE,SC)]
ANCHORS += [("SURMOUNT-1",HIST,A,mod) for mod in (AE,SC)]
ANCHORS += [("SCALE Maintenance",SAF,A,SC)]
STRATA = ["observed_event_direct","retained_derivation","indeterminate_examined","indeterminate_with_unavailable","bounded_incomplete"]

def digest(b):
    return hashlib.sha256(b).hexdigest()

def dump(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode()

def preserve(path,data):
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)

def build():
    PIN.mkdir(parents=True,exist_ok=True)
    archive_hash = digest(ARCHIVE.read_bytes())
    assert archive_hash == "40639aba0427e478d027e09890b1b6039162765b2f7c9e185759cd9efdf3e805"
    with ZipFile(ARCHIVE) as z:
        rows = json.loads(z.read("results/current_position_ledger.json"))["records"]
        reasons = {r["judgment_id"]:r["reasons"] for r in json.loads(z.read("results/current_unknown_reasons.json"))["records"]}
        changed = {r["judgment_id"] for r in json.loads(z.read("data/rule_amendments.json"))["positions"] if r["before"]!=r["after"]}
    by_key = {(r["trial"],r["reference_id"],r["component"],r["modality"]):r for r in rows if "SURMOUNT-OSA" != r["trial"]}
    selected = [(by_key[key], "prespecified_case") for key in ANCHORS]
    seen = {r["judgment_id"] for r,_ in selected}
    used_units = {r["unit_id"] for r,_ in selected}
    def stratum(r):
        s = r["source_scoped_status"]
        jid = r["judgment_id"]
        if s == "complete_direct" and any(a["n"]>0 for a in r["arm_facts"]):
            return STRATA[0]
        if s == "complete_derived" and jid not in changed:
            return STRATA[1]
        if s == "unknown":
            return STRATA[3] if "pertinent_source_unavailable_in_audit" in reasons[jid] else STRATA[2]
        if s == "bounded_not_complete":
            return STRATA[4]
    for label in STRATA:
        pool = [r for r in rows if r["judgment_id"] not in seen and stratum(r)==label]
        components = set()
        for k in range(2):
            pool.sort(key=lambda r:(r["unit_id"] in used_units, r["component"] in components,
                                    digest((SEED+"|"+label+"|"+r["judgment_id"]).encode())))
            pick = pool.pop(0)
            selected.append((pick,label))
            used_units.add(pick["unit_id"])
            components.add(pick["component"])
            seen.add(pick["judgment_id"])
    selected.sort(key=lambda item:digest((SEED+"|display|"+item[0]["judgment_id"]).encode()))
    assert len(selected)==len(seen)==19
    key = {"rule_version":"2026-12-02.1","frozen_input_sha256":archive_hash,"seed":SEED,
           "prespecified_before_blind_rating": True,"no_reviewer_results_seen":True,
           "design":"Nine purposive positions and two positions in each of five defined strata. "
                    "Within each stratum select successively, preferring a previously unrepresented population across the full set, "
                    "then an outcome not yet represented in that stratum, then the smallest SHA-256(seed|stratum|position ID). "
                    "Order of strata as listed; display order independently hashed. Direct-event strata require at least one participant, "
                    "and the retained-derivation stratum excludes classifications changed in December. "
                    "The design tests application of the rules and does not estimate classification accuracy across all 784.",
           "strata_in_order": STRATA, "records":[]}
    for i,(r,label) in enumerate(selected,1):
        key["records"].append({"case_id":f"V{i:02d}","selection_reason":label,**{a:r[a] for a in ("judgment_id","unit_id","trial","component","modality","reference_id","source_scoped_status","arm_facts")}})
    preserve(PIN/"CHAVE_COORDENACAO_NAO_ENVIAR.json", dump(key))
    preserve(PIN/"sortear_amostra.py",Path(__file__).read_bytes())
    preserve(PIN/"SELECTION_FREEZE.txt",("Frozen 2 December 2026 before the reviewer received any material.\n"
             +"sha256(selection key): "+digest(dump(key))+"\nsha256(script): "+digest(Path(__file__).read_bytes())+"\n"
             +"sha256(input ESM 2): "+archive_hash+"\n").encode())
    return key

if __name__ == "__main__":
    data=build()
    print([(r["case_id"],r["trial"],r["component"],r["modality"],r["reference_id"]) for r in data["records"]])
