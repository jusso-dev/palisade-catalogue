"""Score the prepared, published-label checkpoint against the preregistered canonical catalogue."""
import argparse
import hashlib
import json
import runpy
import subprocess
import tempfile
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FROZEN = "58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84"
PILOT = runpy.run_path(str(ROOT / "cpython-windows/retrospective/verify.py"))


def score(prepared, label_digest, evaluator, output):
    checkpoint = json.loads((prepared / "prepared.json").read_bytes())
    revision = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "-C", ROOT, "diff", "--quiet", "HEAD"], check=True)
    if checkpoint["dispatch_revision"] != revision or checkpoint["sha256"]["labels"] != label_digest:
        raise ValueError("dispatch or independently checkpointed label digest differs")
    for name, digest in checkpoint["sha256"].items():
        if hashlib.sha256((prepared / (name + ".json")).read_bytes()).hexdigest() != digest:
            raise ValueError("prepared input differs from the checkpoint")
    inventory, labels = prepared / "inventory.json", prepared / "labels.json"
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        catalogue = PILOT["compiled"](evaluator, ROOT, folder / "catalogue.json", FROZEN)
        result = PILOT["score"](evaluator, catalogue, inventory, labels)
        report = json.loads(result)
        matches = PILOT["matched_rows"](evaluator, catalogue, json.loads(inventory.read_bytes()), json.loads(labels.read_bytes()), folder)
    if len(matches) != report["matched"] or report["observations"] != checkpoint["observations"]:
        raise ValueError("per-registration and whole-image scores disagree")
    counts = Counter()
    for row in matches.values():
        if row["label"] is None:
            counts["unresolved"] += 1
        elif row["label"]["entry"] == row["matched_entry"]:
            counts["confirmed"] += 1
        else:
            counts["contradictory"] += 1
    output.mkdir(exist_ok=False, parents=True)
    (output / "report.json").write_bytes(result)
    (output / "all-matches.json").write_text(json.dumps(list(matches.values()), ensure_ascii=False, indent=2) + "\n")
    summary = {k: v for k, v in report.items() if k != "sample"}
    summary.update(sample=len(report["sample"]), all_matches=dict(counts), report_sha256=hashlib.sha256(result).hexdigest(),
                   catalogue_sha256=FROZEN, labels_sha256=label_digest)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("labels_sha256", help="label digest independently retained before scoring")
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    score(args.prepared, args.labels_sha256, args.evaluator.resolve(), args.output)
