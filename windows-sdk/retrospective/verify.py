"""Replay the frozen Windows SDK catalogue on the archived native Windows image."""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def key(row):
    return row["device"], row["application"]


def check(catalogue, evaluator):
    native = catalogue / "pilot/native/held-out-windows-2022"
    compiled = subprocess.check_output([evaluator, "catalogue", "build", catalogue])
    if hashlib.sha256(compiled).hexdigest() != "5db57a4f0825d4b4301ac3dbf787338476f8c4851a92a5f206977aded5cf1e17":
        raise ValueError("expected frozen 0.3.0 catalogue bytes")
    with tempfile.TemporaryDirectory() as tmp:
        inventory = Path(tmp) / "inventory.json"
        labels = Path(tmp) / "labels.json"
        subprocess.run([sys.executable, catalogue / "windows-sdk/label_registrations.py",
                        native / "observations.jsonl.gz", labels, "--labels", native / "labels.json.gz"],
                       check=True)
        if labels.read_bytes() != gzip.decompress((HERE / "expanded-labels.json.gz").read_bytes()):
            raise ValueError("regenerated registration labels differ")
        inventory.write_bytes(gzip.decompress((native / "evaluator-inventory.json.gz").read_bytes()))
        args = [evaluator, "catalogue", "pilot", catalogue, inventory, labels]
        replay = subprocess.run(args, stdout=subprocess.PIPE)
        if replay.returncode != 1 or replay.stdout != gzip.decompress((HERE / "expanded-report.json.gz").read_bytes()):
            raise ValueError("regenerated pilot report differs")

        observations = json.loads(inventory.read_bytes())
        references = json.loads(labels.read_bytes())
        matches = {}
        for start in range(0, len(observations), 100):
            batch = observations[start:start + 100]
            keys = set(map(key, batch))
            inventory.write_text(json.dumps(batch))
            labels.write_text(json.dumps([row for row in references if key(row) in keys]))
            result = subprocess.run(args, stdout=subprocess.PIPE)
            report = json.loads(result.stdout)
            if result.returncode != 1 or len(report["sample"]) != report["matched"]:
                raise ValueError("incomplete batch of matches")
            matches.update((key(row), row) for row in report["sample"])
    prior = json.loads(gzip.decompress((native / "report.json.gz").read_bytes()))
    if len(matches) != 272 or any(matches[key(row)]["matched_entry"] != row["matched_entry"]
                                  for row in prior["sample"]):
        raise ValueError("previous matches or expanded total differ")
    correct = sum(bool(row["label"]) and row["label"]["entry"] == row["matched_entry"]
                  for row in matches.values())
    unresolved = sum(row["label"] is None for row in matches.values())
    if (correct, unresolved) != (258, 14):
        raise ValueError("complete reference counts differ")
    print("272/707 matched, 258 corroborated, 14 unresolved; deterministic sample 193/200 corroborated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("evaluator", type=Path)
    args = parser.parse_args()
    check(args.catalogue.resolve(), args.evaluator.resolve())
