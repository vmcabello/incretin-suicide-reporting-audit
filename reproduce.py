"""Check the earlier public analyses and reproduce the consensus for 784 positions."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify all editions (default).")
    parser.add_argument("--out", type=Path, help="Write the verified current results to this path.")
    args = parser.parse_args()

    for script in ("reproduce_v1_6_1.py", "core28/reproduce.py", "consensus784/reproduce.py"):
        subprocess.run([sys.executable, "-B", str(ROOT / script), "--check"], check=True)

    if args.out:
        expected = ROOT / "consensus784/results/current_documentary_results.json"
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(expected.read_bytes())

    metadata = json.loads((ROOT / "RELEASE_METADATA.json").read_text(encoding="utf-8"))
    print(json.dumps({
        "release": metadata["version"],
        "historical_replay": "PASS",
        "initial_CORE28_replay": "PASS",
        "current_consensus784_replay": "PASS",
        "clinical_effect_analysis": False,
    }))


if __name__ == "__main__":
    main()
