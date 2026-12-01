"""Verify local targeted installation receipts, source labels and report counts."""

import gzip
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote


def key(row):
    return row["device"], row["application"]


def verify(folder):
    summary = json.loads((folder / "summary.json").read_bytes())
    raw = {}
    for name, hashes in summary["artifacts"].items():
        path = folder / name
        if path.parent != folder or not name.endswith(".gz"):
            raise ValueError("invalid archive filename")
        compressed = path.read_bytes()
        contents = gzip.decompress(compressed)
        if hashlib.sha256(compressed).hexdigest() != hashes["compressed_sha256"]:
            raise ValueError(f"{path}: archived digest differs")
        if hashlib.sha256(contents).hexdigest() != hashes["uncompressed_sha256"]:
            raise ValueError(f"{path}: uncompressed digest differs")
        raw[name] = contents
    receipts = [json.loads(line) for line in raw["receipts.jsonl.gz"].splitlines()]
    labels = json.loads(raw["labels.json.gz"])
    inventory = json.loads(raw["inventory.json.gz"])
    report = json.loads(raw["report.json.gz"])
    n = report["observations"]
    keys = set(map(key, receipts))
    if (
        not all(
            len(rows) == n and set(map(key, rows)) == keys
            for rows in [receipts, labels, inventory]
        )
        or len(keys) != n
    ):
        raise ValueError(f"{folder}: duplicate or inconsistent case denominator")
    if len({r["sha256"] for r in receipts}) != n:
        raise ValueError(f"{folder}: repeated release bytes")
    for row in receipts:
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise ValueError("invalid release digest")
        if folder.name != "all-targeted" and row["catalogue_seed_bytes"]:
            raise ValueError(
                "initial seed bytes entered the independent release cohort"
            )
        manifest_url = (
            "https://raw.githubusercontent.com/microsoft/winget-pkgs/"
            + row["pull_head"]
            + "/"
            + quote(row["manifest_path"])
        )
        if row["manifest_url"] != manifest_url:
            raise ValueError("installer manifest URL differs from pinned receipt")

        runs = "https://github.com/microsoft/winget-pkgs/runs/"
        post_id = row["check_id"]
        if (
            type(post_id) is not int
            or post_id <= 0
            or row["check_url"] != f"{runs}{post_id}"
        ):
            raise ValueError("post-install reference differs from its check run")
        install_id = row.get("install_check_id")
        if install_id is None and folder.name == "two-checks-held-out":
            raise ValueError("missing completed installation receipt")
        if install_id is not None and (type(install_id) is not int or install_id <= 0):
            raise ValueError("invalid completed installation check ID")
        expected_install_url = f"{runs}{install_id}" if install_id is not None else None
        if row.get("install_check_url") != expected_install_url or install_id == post_id:
            raise ValueError(
                "completed-install reference must identify its own check run"
            )
    by_key = {key(r): r for r in labels}
    matched = report["matched"]
    if type(matched) is not int or not 0 <= matched <= n:
        raise ValueError("matched count must be an integer within the observed cohort")
    sample = report["sample"]
    if len(sample) != min(200, matched) or len(set(map(key, sample))) != len(
        sample
    ):
        raise ValueError("invalid sampled-match count")
    if any(r["label"] != by_key[key(r)] for r in sample):
        raise ValueError("sample reference differs from independent labels")
    errors = sum(r["label"]["entry"] != r["matched_entry"] for r in sample)
    if errors != report["false_in_sample"] or report["unlabelled_in_sample"]:
        raise ValueError("sample assessment differs")
    if summary["report"] != {k: v for k, v in report.items() if k != "sample"}:
        raise ValueError("summary differs from scoring output")
    if folder.name != "all-targeted" and len(sample) == 200:
        exported = [
            json.loads(line)
            for line in raw["labelled-sample-200.jsonl.gz"].splitlines()
        ]
        source_by_key = {key(row): row for row in receipts}
        if len(exported) != len(sample):
            raise ValueError("downloadable labelled sample size differs")
        for row, judgement in zip(exported, sample):
            source = source_by_key[key(judgement)]
            if (
                any(row[k] != v for k, v in judgement.items())
                or row["sha256"] != source["sha256"]
                or row["post_install_reference"] != source["check_url"]
                or row["completed_install_reference"] != source.get("install_check_url")
                or row["installer_manifest"] != source["manifest_url"]
                or row["package"] != source["package"]
            ):
                raise ValueError(
                    "downloadable labelled sample differs from the evaluator"
                )
    return n, len(sample)


if __name__ == "__main__":
    base = Path(__file__).parent
    files = sorted(base.glob("*/*/summary.json"))
    if not files:
        raise ValueError("no installation-validation cohorts")
    for summary in files:
        count, sample = verify(summary.parent)
        print(
            f"{summary.parent.relative_to(base)}: {count} observations, {sample} sampled matches"
        )
