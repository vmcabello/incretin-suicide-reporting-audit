"""Verify the ratified STEP 11 week-49 sensitivity and rebuild the final source records."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
EDITION = 'JPH28-20261208-STEP11-WEEK49-CONSENSUS'
PARENT = 'history/step11_technical_20261208.zip'
PARENT_SHA = '9f146a1295c6e051f8c52af5a5503ac6df43d9ce3303a17bf6babc312b318c1b'
DOSSIER = 'source_review/followup_and_scales/step11.json'
EVIDENCE_SHA = '7b05513831190d4aa5797495fa86a2eeed1d0d7903d5b97385fa641924473eb3'
FOLDER = 'source_review/step11_ratification'
CONSENSUS = FOLDER + '/consensus.json'
ORIGINALS = {
    'R1':'aaae7d1a21f4377c6032cad9a143ef84b49c5f0d02d6e1db71532b978c6114ec',
    'R2':'c4052d39c92805d87e738739ad0bd030dcd09bdee791e6b3a5410aa394c8550a',
    'consensus':'fd5e19a4d91a539f1465ce86bee2900919c024555fe72f0d57a58b76d072dd4b'
}
POSITION = 'CJ28-8aa5c2846c18f8344f0a'
FOLLOW = 'followup/END_WINDOW_ASSESSMENT.json'
VIEW = 'followup/END_WINDOW_BEFORE_AFTER.html'
IMPACT = 'results/targeted_revision_impact.json'
LEDGER = 'results/current_position_ledger.json'
AGG = 'results/current_documentary_results.json'

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+'\n').encode('utf-8')

def read(name):
    return json.loads((ROOT/name).read_bytes())

def one(rows):
    assert len(rows)==1
    return rows[0]

def verify_decision(dossier):
    consensus=read(CONSENSUS)
    assert consensus['schema']=='JPH28_STEP11_STRICT_FOLLOWUP_CONSENSUS_V1'
    assert consensus['status']=='final' and consensus['author_ratification']=='confirmed'
    assert consensus['evidence_sha256']==EVIDENCE_SHA and consensus['evidence_member']==DOSSIER
    assert consensus['original_file_sha256']==ORIGINALS
    entry=one(consensus['decisions'])
    common=dict(trial='STEP 11',registry_id='NCT04998136',position_id=POSITION,
                analysis='sensitivity_through_planned_end',target_week=49)
    assert {k:entry[k] for k in common}==common
    assert entry['agreement'] is True and entry['unresolved_reviewer_disagreements']==[]
    assert entry['consensus_decision']=='accept_indeterminate' and entry['previous_strict_coverage_status']=='confirmed'
    assert entry['consensus_strict_coverage_status']==dossier['strict_coverage']['proposed_strict_coverage_status']=='indeterminate'
    assert entry['observed_mortality_classification']=='complete_derived'
    assert entry['recorded_all_cause_deaths_during_observation']==dossier['recorded_all_cause_deaths']
    assert [(r['people_with_recorded_death'],r['denominator'],r['early_treatment_discontinuations']) for r in dossier['recorded_all_cause_deaths']]==[(0,101,6),(0,49,2)]
    assert entry['sources']==[{k:s[k] for k in ('title','url','locator')} for s in dossier['sources']]
    assert set(entry['individual_responses'])==set(consensus['originals'])=={'R1','R2'}
    for role, response in entry['individual_responses'].items():
        original=read(FOLDER+'/'+role+'.json')
        assert original['schema']=='JPH28_STEP11_STRICT_FOLLOWUP_V1'
        assert original['reviewer']==role and original['evidence_sha256']==EVIDENCE_SHA
        assert ORIGINALS[role]==original['original_file_sha256']==consensus['originals'][role]['sha256']
        assert original['timestamp_utc']==consensus['originals'][role]['timestamp_utc']
        returned=one(original['decisions'])
        assert {k:returned[k] for k in common}==common and returned['proposed_status']==entry['consensus_strict_coverage_status']
        assert response=={k:returned[k] for k in ('decision','rationale','locator')}
        assert response['rationale'].strip() and response['decision']==entry['consensus_decision']
    return entry

def rebuild():
    assert sha256((ROOT/PARENT).read_bytes()).hexdigest()==PARENT_SHA
    with ZipFile(ROOT/PARENT) as z:
        assert sha256(z.read(DOSSIER)).hexdigest()==EVIDENCE_SHA
        dossier=json.loads(z.read(DOSSIER))
        follow=json.loads(z.read(FOLLOW))
        impact=json.loads(z.read(IMPACT))
        html=z.read(VIEW).decode('utf-8')
    decision=verify_decision(dossier)
    scientific_status=decision['consensus_strict_coverage_status']
    binding=dict(consensus_file=CONSENSUS,blinded_consensus_sha256=sha256((ROOT/CONSENSUS).read_bytes()).hexdigest(),
                 issued_evidence_sha256=EVIDENCE_SHA,ratification_scope='One judgment: STEP 11 ascertainment of vital status through week 49 in the strict sensitivity analysis.')
    dossier.update(edition=EDITION,scope='Public documentation of complete week-49 vital-status ascertainment in STEP 11. Both authors accepted the reassessment under the existing strict rule.',**binding)
    strict=dossier['strict_coverage']
    strict.pop('proposed_strict_coverage_status')
    strict.update(ratified_strict_coverage_status=scientific_status,consensus_decision=decision['consensus_decision'])
    row=one([r for r in follow['rows'] if r['position_id']==POSITION])
    assert row['strict_coverage_status']==scientific_status
    assert row['original_classification']==decision['observed_mortality_classification']
    assert [a['n'] for a in row['original_arm_counts']]==[0,0] and [a['N'] for a in row['original_arm_counts']]==[101,49]
    row.update(source_check_status='Both authors accepted the disclosed reassessment of ascertainment through week 49.',**binding)
    follow.update(edition=EDITION,strict_review_status='Final author consensus for STEP 11: indeterminate ascertainment through week 49.',**binding)
    assert follow['by_outcome']['suicide_death']['retained']==decision['population_counts']['strict_suicide_death_coverage']['confirmed']==0
    assert follow['by_outcome']['suicide_death']['baseline']==decision['population_counts']['historical_suicide_death_reconstruction']['complete']==22
    assert all(r['N']==28 for r in follow['by_outcome'].values())
    assert Counter(r['strict_coverage_status'] for r in follow['rows'])=={'indeterminate':65}
    assert len({(r['population'],r['outcome']) for r in follow['rows']})==49
    assert sum(r['retained'] for r in follow['by_outcome'].values())==0
    assert impact['changed_strict_position']==POSITION and impact['strict_after']==scientific_status
    impact.update(edition=EDITION,human_review_required_for=[],ratified_strict_position=POSITION,
                  primary_classification_changes_from_ratification=0,**binding)
    old='in this technical reassessment.'
    assert html.count(old)==1
    html=html.replace(old,'under the ratified week-49 assessment.')
    old='The change concerns the end-of-window sensitivity only and awaits author review.'
    assert html.count(old)==1
    html=html.replace(old,'Both authors accepted the indeterminate classification for this end-of-window sensitivity. <a href="../'+CONSENSUS+'">Final source-rule decision</a>.')
    return {DOSSIER:encoded(dossier),FOLLOW:encoded(follow),IMPACT:encoded(impact),VIEW:html.encode('utf-8')}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--write',action='store_true')
    mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    files=rebuild()
    for name,value in files.items():
        target=ROOT/name
        if args.write:target.write_bytes(value)
        else:assert target.read_bytes()==value,name
    if args.write:return
    manifest=read('MANIFEST.json')['files']
    actual={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and p.name!='MANIFEST.json' and '__pycache__' not in p.parts}
    assert actual=={i['path'] for i in manifest} and len(manifest)==len(actual)
    for item in manifest:
        b=(ROOT/item['path']).read_bytes()
        assert len(b)==item['bytes'] and sha256(b).hexdigest()==item['sha256'],item['path']
    with ZipFile(ROOT/PARENT) as parent, TemporaryDirectory() as folder:
        parent.extractall(folder)
        technical=json.loads(subprocess.check_output([sys.executable,'-B','reproduce.py','--check'],cwd=folder))
        assert technical['independent']['verified_aggregates']==516
        assert all((ROOT/name).read_bytes()==parent.read(name) for name in [LEDGER,AGG,'results/current_unknown_reasons.json','results/pre_consensus_agreement.json'])
    independent=json.loads(subprocess.check_output([sys.executable,'-B',str(ROOT/'analysis/verify_current.py'),str(ROOT)]))
    counts=Counter(r['source_scoped_status'] for r in read(LEDGER)['records'])
    hist={r['component']:r['complete'] for r in read(AGG)['secondary_union_tables'] if r['reference_id']=='REF_HISTORICAL_TREATED'}
    recheck = json.loads(subprocess.check_output(
        [sys.executable, '-B', str(ROOT / 'reextraction_15/verify.py'), '--check']))
    print(json.dumps(dict(edition=EDITION, resource_edition=read('MANIFEST.json')['edition'],
          reextraction_15=recheck, independent=independent,strict_counts={k:v['retained'] for k,v in read(FOLLOW)['by_outcome'].items()},
          historical_unions=hist,position_counts=counts,ratified_decisions=1,disagreements=0,original_sha256=ORIGINALS,
          primary_ledger_byte_identical=True,primary_aggregates_byte_identical=True,parent_validated=True,manifest_files=len(manifest)),indent=2))

if __name__=='__main__':main()
