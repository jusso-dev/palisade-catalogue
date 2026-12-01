"""Identify vendor MSIs already recognised independently by the frozen preceding catalogue."""
import argparse
import json
import runpy
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


HERE = Path(__file__).resolve().parent
pilot = runpy.run_path(str(HERE.parent / "cpython-windows/retrospective/verify.py"))


def known(baseline, measured, evaluator, pal, anchors):
    rows = [json.loads(f.read_bytes()) for f in sorted(measured.glob("*.json"))]
    rows = [r for r in rows if "excluded" not in r]
    if len(rows) != json.loads((HERE / "sources.json").read_bytes())["signed_files"]:
        raise ValueError("incomplete independently verified vendor cohort")

    def inspected(row):
        file = measured / (row["sha256"] + ".msi")
        record = json.loads(subprocess.check_output([pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5",
                                                     "--anchor-dir", anchors, file]))
        if (record["content_sha256"] != row["sha256"] or record["signing_state"]["value"]["state"] != "trusted"
                or record["installer"]["value"]["signature_valid"] is not True):
            raise ValueError("vendor file does not supply the expected verified MSI identity")
        return {"device": "vendor-release", "application": row["sha256"], "files": [record]}

    with ThreadPoolExecutor(max_workers=4) as pool:
        inventory = list(pool.map(inspected, rows))
    matches = {}
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        catalogue = pilot["compiled"](evaluator, baseline, folder / "previous.json",
                                     "b1d3d464dbfa951243e0a261e6b605237fa8c74c273f612862ce173677aca5ad")
        labels = folder / "empty.json"
        labels.write_text("[]")
        for start in range(0, len(inventory), 100):
            subset = folder / "vendor.json"
            subset.write_text(json.dumps(inventory[start:start + 100]))
            result = json.loads(pilot["score"](evaluator, catalogue, subset, labels))
            if result["ambiguous"] or result["matched"] != len(result["sample"]):
                raise ValueError("prior catalogue contains an unresolvable vendor release")
            matches.update({r["application"]: r["matched_entry"] for r in result["sample"]})
    return matches


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("measurements", type=Path)
    parser.add_argument("--evaluator", required=True)
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    args = parser.parse_args()
    print(json.dumps(known(args.baseline, args.measurements, args.evaluator, args.pal, args.anchors),
                     sort_keys=True, indent=2))
