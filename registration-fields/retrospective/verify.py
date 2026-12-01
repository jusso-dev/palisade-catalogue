"""Reproduce the native registration precision replay and retained matches."""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path


HERE = Path(__file__).resolve().parent


def score(evaluator, source, inventory, labels):
    proc = subprocess.run([evaluator, "catalogue", "pilot", source, inventory, labels], stdout=subprocess.PIPE)
    if proc.returncode != 1:
        raise ValueError("expected a scored cohort below the acceptance threshold")
    return proc.stdout


def key(row):
    return row["device"], row["application"]


def check(source, previous, evaluator):
    digests = [(source, "f2e5fc5e9e7dd921c631037b4c68db53539c3eba397bcf6dc93944fc69b0fcee"),
               (previous, "5db57a4f0825d4b4301ac3dbf787338476f8c4851a92a5f206977aded5cf1e17")]
    for data, digest in digests:
        compiled = subprocess.check_output([evaluator, "catalogue", "build", data])
        if hashlib.sha256(compiled).hexdigest() != digest:
            raise ValueError("catalogue bytes differ from their frozen revision")

    native = source / "pilot/native/held-out-windows-2022"
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        inventory, labels = folder / "inventory.json", folder / "labels.json"
        subprocess.run([sys.executable, source / "registration-fields/label_registrations.py",
                        native / "observations.jsonl.gz", labels, "--labels",
                        source / "windows-sdk/retrospective/expanded-labels.json.gz"], check=True)
        if labels.read_bytes() != gzip.decompress((HERE / "labels.json.gz").read_bytes()):
            raise ValueError("independently regenerated source labels differ")
        inventory.write_bytes(gzip.decompress((native / "evaluator-inventory.json.gz").read_bytes()))
        report = score(evaluator, source, inventory, labels)
        if report != gzip.decompress((HERE / "report.json.gz").read_bytes()):
            raise ValueError("deterministic sample differs from the frozen report")
        registrations = json.loads(inventory.read_bytes())
        references = json.loads(labels.read_bytes())
        correct, unresolved = 0, 0
        for start in range(0, len(registrations), 100):
            batch = registrations[start:start + 100]
            keys = set(map(key, batch))
            inventory.write_text(json.dumps(batch))
            labels.write_text(json.dumps([row for row in references if key(row) in keys]))
            comparisons = []
            for data in (previous, source):
                outcome = json.loads(score(evaluator, data, inventory, labels))
                if len(outcome["sample"]) != outcome["matched"]:
                    raise ValueError("incomplete batch of matched registrations")
                comparisons.append({key(item): item["matched_entry"] for item in outcome["sample"]})
            if comparisons[0] != comparisons[1]:
                raise ValueError("the expanded catalogue changed a registration's match")
            for row in outcome["sample"]:
                if row["label"] is None:
                    unresolved += 1
                elif row["label"]["entry"] == row["matched_entry"]:
                    correct += 1
                else:
                    raise ValueError("signed registration evidence contradicts the prediction")
        if (correct, unresolved) != (270, 2):
            raise ValueError("complete registration evidence counts differ")
    print("272/707 matches retained; 200/200 deterministic sample labels agree; 270/272 total corroborated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="frozen 0.3.1 catalogue and registration references")
    parser.add_argument("previous", type=Path, help="frozen 0.3.0 catalogue")
    parser.add_argument("evaluator", type=Path)
    args = parser.parse_args()
    check(args.source.resolve(), args.previous.resolve(), args.evaluator.resolve())
