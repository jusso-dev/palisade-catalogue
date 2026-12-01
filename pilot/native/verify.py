"""Verify archived native inventories and independently labelled evaluator reports."""

import gzip
import hashlib
import json
from pathlib import Path


def verify(folder):
    meta = json.loads((folder / "provenance.json").read_bytes())
    archive = {}
    for name, digests in meta["outputs"].items():
        path = folder / name
        if path.parent != folder or not name.endswith(".gz"):
            raise ValueError("invalid archive filename")
        compressed = path.read_bytes()
        raw = gzip.decompress(compressed)
        for data, field in [
            (raw, "uncompressed_sha256"),
            (compressed, "compressed_sha256"),
        ]:
            if hashlib.sha256(data).hexdigest() != digests[field]:
                raise ValueError(f"{path}: {field} differs")
        archive[name[:-3]] = raw
    rows = [json.loads(line) for line in archive["observations.jsonl"].splitlines()]
    header = meta["original_header"]
    if rows[0] != header or any(r["device"] != header["device"] for r in rows):
        raise ValueError(f"{folder}: image metadata differs")
    registrations = [r for r in rows if r["type"] == "observation"]
    keys = {r["installation"] for r in registrations}
    if len(keys) != len(registrations) or len(keys) != header["observation_count"]:
        raise ValueError(f"{folder}: missing or duplicate registration")
    inventory = json.loads(archive["evaluator-inventory.json"])
    if len(inventory) != len(keys) or {r["application"] for r in inventory} != keys:
        raise ValueError(f"{folder}: evaluator denominator differs")
    for name, contents in archive.items():
        if not name.endswith("report.json"):
            continue
        report = json.loads(contents)
        labels_file = "baseline-labels.json" if "baseline" in name else "labels.json"
        labels = json.loads(archive[labels_file])
        by_key = {(r["device"], r["application"]): r for r in labels}
        if len(by_key) != len(labels) or any(
            device != header["device"] or key not in keys for device, key in by_key
        ):
            raise ValueError(f"{folder}: duplicate or unknown label")
        sample = report["sample"]
        sample_keys = {(r["device"], r["application"]) for r in sample}
        if len(sample_keys) != len(sample) or len(sample) != min(
            report["matched"], 200
        ):
            raise ValueError(f"{folder}: invalid deterministic sample size")
        if report["observations"] != len(keys) or report["matched"] > len(keys):
            raise ValueError(f"{folder}: report denominator differs")
        for result in sample:
            key = result["device"], result["application"]
            if (
                key[0] != header["device"]
                or key[1] not in keys
                or result["label"] != by_key.get(key)
            ):
                raise ValueError(f"{folder}: sample label differs")
        unresolved = sum(r["label"] is None for r in sample)
        errors = sum(
            r["label"] is not None and r["label"]["entry"] != r["matched_entry"]
            for r in sample
        )
        if (unresolved, errors) != (
            report["unlabelled_in_sample"],
            report["false_in_sample"],
        ):
            raise ValueError(f"{folder}: reference assessment differs")
    return len(keys)


if __name__ == "__main__":
    base = Path(__file__).parent
    folders = [path.parent for path in sorted(base.rglob("provenance.json"))]
    if not folders:
        raise ValueError("no native cohorts found")
    for folder in folders:
        count = verify(folder)
        print(f"{folder.relative_to(base)}: {count} native registrations verified")
