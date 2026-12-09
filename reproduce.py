"""Verify the TIRS Online Resource 2 and the earlier public analyses."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
CURRENT = ROOT / "tirs28"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify all editions (default).")
    parser.add_argument("--out", type=Path, help="Copy the verified TIRS aggregate results to this path.")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("The current package requires Python 3.11 or newer.")
    if not __debug__:
        parser.error("Disable Python optimization so that all integrity checks run.")

    for script in ("reproduce_v1_6_1.py", "core28/reproduce.py", "consensus784/reproduce.py"):
        subprocess.run([sys.executable, "-B", str(ROOT / script), "--check"], check=True)

    subprocess.run([sys.executable, "-B", "reproduce.py", "--check"], cwd=CURRENT, check=True)
    subprocess.run([
        sys.executable, "-B", "analysis/reproduce_editorial_counts.py",
        "--root", ".", "--check", "results/reporting_scope.json",
    ], cwd=CURRENT, check=True)

    metadata = json.loads((ROOT / "RELEASE_METADATA.json").read_bytes())
    index = json.loads((ROOT / "CURRENT_STATUS_INDEX.json").read_bytes())
    manifest = json.loads((CURRENT / "MANIFEST.json").read_bytes())
    scope = json.loads((CURRENT / "results/reporting_scope.json").read_bytes())
    expected = CURRENT / "results/current_documentary_results.json"
    assert metadata["version"] == index["working_version"]
    assert metadata["source_edition"] == manifest["edition"] == index["current_analysis_edition"]
    assert metadata["current_analysis_path"] == index["current_analysis_path"] == "tirs28/"
    assert index["applicable_positions"] == scope["applicable_classifications"]
    assert index["position_counts"] == dict(scope["classifications"], not_applicable=224)
    actual = json.loads(expected.read_bytes())["secondary_union_tables"]
    for row, summary in zip(actual, index["current_secondary_unions"], strict=True):
        assert summary == {key: row[key] for key in summary}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(expected.read_bytes())

    print(json.dumps({
        "release": metadata["version"],
        "historical_replay": "PASS",
        "initial_CORE28_replay": "PASS",
        "november_consensus784_replay": "PASS",
        "current_tirs28_replay": "PASS",
        "clinical_effect_analysis": False,
    }))


if __name__ == "__main__":
    main()
