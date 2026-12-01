"""Prepare registration-level pilot observations and a separate WinGet reference ledger."""

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def lookup(db, source, identifier):
    if source == "uninstall_registry":
        table, column = "productcodes2", "productcode"
    else:
        table, column = "pfns2", "pfn"
    query = f"SELECT p.id FROM {table} f JOIN packages p ON p.rowid=f.package WHERE f.{column}=? ORDER BY p.id"
    return [r[0] for r in db.execute(query, (identifier.lower(),))]


def prepare(index, evidence_path, paths, out):
    index_hash = hashlib.sha256(index.read_bytes()).hexdigest()
    db = sqlite3.connect(f"{index.resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    entries = {r["id"]: r["catalogue_id"] for r in read_jsonl(evidence_path)}
    meta, observations, labels, references = {}, [], [], []
    for path in sorted(paths):
        rows = read_jsonl(path)
        header = [r for r in rows if r["type"] == "metadata"]
        if (
            len(header) != 1
            or header[0].get("schema") != "palisade.public-windows-inventory.v1"
        ):
            raise ValueError(f"missing or unsupported device header in {path}")
        device = header[0]["device"]
        if device in meta or any(r.get("device") != device for r in rows):
            raise ValueError(f"duplicate or mixed device in {path}")
        files = {r["facts"]["sha256"]: r["facts"] for r in rows if r["type"] == "file"}
        installs = [r for r in rows if r["type"] == "observation"]
        if len(installs) != header[0]["observation_count"] or len(
            {r["installation"] for r in installs}
        ) != len(installs):
            raise ValueError(f"incomplete or duplicate installation records in {path}")
        counts = Counter()
        for r in sorted(installs, key=lambda row: row["installation"]):
            application = r["installation"]
            hashes = {
                f["sha256"]
                for f in r["files"]
                if f["relation"] in {"registered_msi", "registered_app_executable"}
            }
            if hashes - files.keys():
                raise ValueError(f"missing referenced file in {path}")
            identities = [
                files[h]["fileid"] for h in sorted(hashes) if files[h].get("fileid")
            ]
            key = {"device": device, "application": application}
            observations.append({**key, "files": identities})
            source = r["source"]
            if source == "uninstall_registry":
                field = "product_code"
                counts["uninstall_registry"] += 1
                counts["system_components"] += bool(r.get("system_component"))
                counts["child_registrations"] += bool(r.get("has_parent"))
                counts["update_or_hotfix"] += (
                    r.get("release_type") or ""
                ).casefold() in {"update", "hotfix", "security update", "update rollup"}
                counts["unnamed_registrations"] += not bool(r.get("display_name"))
            elif source == "appx_registration":
                field = "pfn"
                counts["appx_registration"] += 1
                counts["frameworks"] += bool(r.get("is_framework"))
            else:
                raise ValueError(f"unexpected registration source {source}")
            ident = r.get(field)
            candidates = lookup(db, source, ident) if ident else []
            reference = {
                **key,
                "field": field,
                "observed": ident,
                "winget_candidates": candidates,
            }
            if len(candidates) == 1 and candidates[0] in entries:
                entry = entries[candidates[0]]
                source_text = f"WinGet Public/index.db sha256={index_hash}, {field} {ident} -> {candidates[0]}"
                labels.append({**key, "entry": entry, "source": source_text})
                reference["catalogue_entry"] = entry
                counts["labelled"] += 1
            references.append(reference)
            counts["observations"] += 1
            counts["with_registered_file_identity"] += bool(identities)
        meta[device] = {
            "capture": path.name,
            "capture_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "counts": dict(counts),
        }
    db.close()
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "inventory.json", observations)
    write_json(out / "labels.json", labels)
    write_json(out / "reference-ledger.json", references)
    write_json(out / "summary.json", {"index_sha256": index_hash, "devices": meta})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("captures", type=Path, nargs="+")
    args = parser.parse_args()
    prepare(args.index, args.evidence, args.captures, args.out)
