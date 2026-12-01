"""Inspect signed SDK/WDK component releases for three Windows Server LTSC platform builds."""
import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit


HERE = Path(__file__).resolve().parent
SDK = runpy.run_path(str(HERE.parent / "windows-sdk/verify_bundle.py"))
LIMIT = 4 * 1024**2
SOURCE = json.loads((HERE / "sources.json").read_bytes())


def fetch(url, size):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "identity"}), timeout=35) as res:
        if res.url != url or res.status != 200:
            raise ValueError("unexpected release URL or status")
        return res.read(size + 1)


def inspect(path, pal, anchors):
    record = json.loads(subprocess.check_output([pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5",
                                                 "--anchor-dir", anchors, path]))
    state = record["signing_state"]["value"]
    signer = state.get("signer") or {}
    if (state.get("state") != "trusted" or signer.get("publisher_name") not in ("Microsoft Corporation", "Microsoft Windows Kits Publisher")
            or signer.get("leaf", {}).get("subject_o") != "Microsoft Corporation"
            or signer.get("root", {}).get("sha256_thumbprint") != SDK["ROOT_SHA256"]):
        raise ValueError("expected a trusted Microsoft kit signing certificate")
    return record, signer


def sources(archive):
    if hashlib.sha256(archive).hexdigest() != SOURCE["archive_sha256"]:
        raise ValueError("source release table no longer matches its pinned revision")
    rows = {}
    for line in archive.decode("utf-8-sig").splitlines():
        columns = line.split("|")
        if len(columns) < 7 or not re.fullmatch(r"[0-9]+[.][0-9]+", columns[2].strip()):
            continue
        build, revision = map(int, columns[2].strip().split("."))
        if build not in SOURCE["release_platform_builds"]:
            continue
        if build in rows and rows[build][0] >= revision:
            continue
        links = [re.search(r"\]\((https://[^)]+)\)", c).group(1) for c in columns[4:6]]
        rows[build] = revision, links
    selected = {(f"{build}.{revision}", kind): links[i] for build, (revision, links) in rows.items()
                for i, kind in enumerate(("sdk", "wdk"))}
    if selected != {(b["version"], b["kind"]): b["link"] for b in SOURCE["bundles"]}:
        raise ValueError("published archive cohort differs")
    return SOURCE["bundles"]


def measure(row, directory, pal, anchors):
    if not 0 < row["size"] <= LIMIT:
        return {**row, "excluded": "over per-MSI size limit"}
    raw = fetch(row["url"], row["size"])
    if len(raw) != row["size"] or hashlib.sha1(raw).hexdigest() != row["payload_sha1"]:
        return {**row, "excluded": "bytes differ from the signed setup manifest"}
    digest = hashlib.sha256(raw).hexdigest()
    with tempfile.NamedTemporaryFile(dir=directory, suffix=".msi") as temporary:
        temporary.write(raw)
        temporary.flush()
        try:
            record, signer = inspect(temporary.name, pal, anchors)
        except ValueError:
            return {**row, "sha256": digest, "excluded": "MSI lacks the required Microsoft signing chain"}
    installer = (record.get("installer") or {}).get("value") or {}
    if (record["content_sha256"] != digest or installer.get("signature_valid") is not True
            or installer.get("product_code", "").upper() != row["product_code"]
            or installer.get("upgrade_code", "").upper() != row["upgrade_code"]
            or installer.get("product_version") != row["version"] or not (installer.get("product_name") or "").strip()
            or not (installer.get("manufacturer") or "").strip()):
        return {**row, "sha256": digest, "excluded": "MSI and signed setup registration disagree"}
    with tempfile.NamedTemporaryFile(dir=directory / "identities", mode="w", delete=False) as receipt:
        json.dump(record, receipt)
    os.replace(receipt.name, directory / "identities" / (digest + ".json"))
    return {**row, "sha256": digest, "id": digest, "kind": "signed_installer",
            "installer_product": installer["product_name"], "manufacturer": installer["manufacturer"],
            "signer_cn": signer["publisher_name"], "signer_dn_sha256": hashlib.sha256(signer["publisher_dn"].encode()).hexdigest(),
            "root_sha256": signer["root"]["sha256_thumbprint"], "leaf_tbs_sha256": signer["leaf"]["tbs_hash_sha256"],
            "leaf_sha256": signer["leaf"]["sha256_thumbprint"]}


def survey(output, pal, anchors):
    archive = fetch(SOURCE["archive_url"], 256 * 1024)
    output.mkdir(parents=True, exist_ok=True)
    (output / "identities").mkdir(exist_ok=True)
    packages = []
    for bundle in sources(archive):
        if not 0 < bundle["size"] <= LIMIT or urlsplit(bundle["url"]).netloc != "download.microsoft.com":
            raise ValueError("invalid Microsoft bootstrapper URL or length")
        setup = output / (bundle["sha256"] + ".exe")
        raw = fetch(bundle["url"], bundle["size"])
        if len(raw) != bundle["size"] or hashlib.sha256(raw).hexdigest() != bundle["sha256"]:
            raise ValueError("bootstrapper bytes differ")
        setup.write_bytes(raw)
        _, signer = inspect(setup, pal, anchors)
        if signer["publisher_name"] != "Microsoft Corporation":
            raise ValueError("unexpected setup signer")
        for name, entry in SDK["registrations"](raw).items():
            if not re.fullmatch(r"(?:Installers|Redistributable/[0-9]+(?:[.][0-9]+)+)/[^/]+[.]msi", entry["filename"], re.I):
                raise ValueError("unexpected relative MSI path")
            packages.append({**entry, "bundle_sha256": bundle["sha256"], "bundle_package": name,
                             "release": bundle["version"], "kit": bundle["kind"],
                             "url": urljoin(bundle["url"], quote(entry["filename"]))})
    total = sum(row["size"] for row in packages if row["size"] <= LIMIT)
    if total > 256 * 1024**2:
        raise ValueError("MSI survey exceeds 256 MiB")
    print(f"{len(packages)} signed package references, {total} bounded MSI bytes", flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(measure, row, output, pal, anchors) for row in packages]
        for number, future in enumerate(futures):
            (output / f"{number:04}.json").write_text(json.dumps(future.result(), sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    args = parser.parse_args()
    survey(args.output, args.pal, args.anchors)
