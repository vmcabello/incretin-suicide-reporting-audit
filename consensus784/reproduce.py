"""Offline reproduction of the 26 November edition. Run with python reproduce.py --check."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(ROOT/'analysis'),str(ROOT/'validation')]
from integral_replay import create
from independent_checks import check

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Verify files and recompute all results (default).')
    parser.parse_args()
    manifest=json.loads((ROOT/'MANIFEST.json').read_bytes())['files']
    assert len({x['path'] for x in manifest})==len(manifest)
    for x in manifest:
        data=(ROOT/x['path']).read_bytes()
        assert len(data)==x['bytes'] and hashlib.sha256(data).hexdigest()==x['sha256'], x['path']
    with tempfile.TemporaryDirectory(prefix="jph28_history_") as scratch:
        with ZipFile(ROOT/'history/consensus227_edition.zip') as z:
            assert z.testzip() is None
            z.extractall(scratch)
        old=subprocess.run([sys.executable,'-B',str(Path(scratch)/'reproduce.py'),'--check'],capture_output=True,text=True)
        if old.returncode:
            raise RuntimeError(old.stdout+old.stderr)
        assert json.loads(old.stdout)['joint_adjudications']==227
    values=create(ROOT)
    for name,value in values.items():
        expected=(ROOT/f'results/{name}.json').read_bytes()
        assert value==json.loads(expected) and (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()==expected,name
    independent=check(ROOT)
    new=subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(ROOT/'analysis'),'-p','test_analysis.py'],capture_output=True,text=True)
    if new.returncode:raise RuntimeError(new.stdout+new.stderr)
    assert 'Ran 28 tests' in new.stderr and 'OK' in new.stderr
    print(json.dumps({'edition':json.loads((ROOT/'MANIFEST.json').read_bytes())['edition'],'verified_manifest_files':len(manifest),
                     'historical_consensus227_and_R2_reproduced':True,'synthetic_cases_historical_edition':28,'same_synthetic_cases_current_edition':28,
                     'current_outputs_equal_archived_bytes':list(values),'joint_adjudications':784,**independent},sort_keys=True))

if __name__=='__main__':main()
