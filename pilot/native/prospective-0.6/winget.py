"""Freeze complete, typed ARP registration tuples from the catalogue's original WinGet manifests."""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path

import yaml


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIELDS = ("DisplayName", "DisplayVersion", "Publisher", "ProductCode")


def fetch(entry, cache):
    stored = cache / entry["manifest_sha256"] if cache else None
    if stored and stored.exists():
        data = stored.read_bytes()
    else:
        url = entry["manifest_url"]
        try:
            with urllib.request.urlopen(url, timeout=30) as res:
                data = res.read(256 * 1024 + 1)
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                raise
            parts = url.split("/")
            mirror = "https://cdn.jsdelivr.net/gh/" + parts[3] + "/" + parts[4] + "@" + parts[5] + "/" + "/".join(parts[6:])
            try:
                with urllib.request.urlopen(mirror, timeout=30) as res:
                    data = res.read(256 * 1024 + 1)
            except urllib.error.HTTPError:
                contents = "https://api.github.com/repos/" + "/".join(parts[3:5]) + "/contents/" + "/".join(parts[6:]) + "?ref=" + parts[5]
                request = urllib.request.Request(contents, headers={"User-Agent": "Palisade-catalogue-reference-replay"})
                with urllib.request.urlopen(request, timeout=30) as res:
                    blob = json.load(res)
                data = base64.b64decode(blob["content"])
    if len(data) > 256 * 1024 or hashlib.sha256(data).hexdigest() != entry["manifest_sha256"]:
        raise ValueError("original pinned installer manifest differs")
    if stored and not stored.exists():
        stored.write_bytes(data)
    manifest = yaml.safe_load(data)
    if manifest.get("PackageIdentifier") != entry["id"]:
        raise ValueError("WinGet identity differs")
    rows = []
    for installer in manifest.get("Installers", []):
        kind = installer.get("InstallerType", manifest.get("InstallerType", ""))
        if kind not in ("msi", "wix", "burn", "exe", "inno", "nullsoft"):
            continue
        for fact in installer.get("AppsAndFeaturesEntries", manifest.get("AppsAndFeaturesEntries", [])):
            if not all(str(fact.get(k) or "").strip() for k in FIELDS):
                continue
            rows.append({"entry": entry["catalogue_id"], "package": entry["id"], "type": kind,
                         "manifest": entry["manifest_url"], "sha256": entry["manifest_sha256"],
                         **{k: str(fact[k]) for k in FIELDS}})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, help="write the frozen source tuples to a new file")
    parser.add_argument("--cache", type=Path, help="cache hash-verified original manifest bytes")
    args = parser.parse_args()
    entries = list(map(json.loads, (ROOT / "evidence.jsonl").read_text().splitlines()))
    if args.cache:
        args.cache.mkdir(exist_ok=True, parents=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        rows = {json.dumps(r, sort_keys=True) for result in pool.map(lambda e: fetch(e, args.cache), entries) for r in result}
    content = "".join(r + "\n" for r in sorted(rows))
    if args.record:
        with args.record.open("x") as stream:
            stream.write(content)
    elif (HERE / "winget-arp.jsonl").read_text() != content:
        raise ValueError("frozen WinGet source ledger differs")
    print(f"{len(entries)} pinned manifests verified; {len(rows)} complete typed registration tuples")
