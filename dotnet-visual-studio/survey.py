"""Inspect the bounded x86/x64 .NET MSI cohort in the pinned Visual Studio 2022 release."""
import argparse
import hashlib
import json
import re
import subprocess
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
LIMIT = 32 * 1024**2
BUDGET = 2 * 1024**3
SUBJECT = "CN=.NET, O=Microsoft Corporation, L=Redmond, S=Washington, C=US"
ROOT = "847df6a78497943f27fc72eb93f9a637320a02b561d0a91b09e87a7807ed7c61"
SOURCE = json.loads((HERE.parent / "visual-studio/sources.json").read_bytes())["sources"]["Visual Studio 2022"]


def candidates(discovery):
    raw = discovery.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE["observed_digest"]:
        raise ValueError("discovery bytes differ from the published Visual Studio snapshot")
    doc = json.loads(raw)
    signers = {item["$id"] for item in doc["signers"] if item["subjectName"] == SUBJECT}
    sources = {}
    for package in doc["packages"]:
        arch = package.get("machineArch") or package.get("chip")
        if (package.get("type") != "Msi" or arch not in ("x64", "x86")
                or (package.get("language") or "en-US").lower() not in ("en", "en-us")):
            continue
        for payload in package.get("payloads", []):
            if (payload.get("signer", {}).get("$ref") not in signers
                    or not 0 < payload["size"] <= LIMIT):
                continue
            url, digest = payload["url"], payload["sha256"]
            loc = urlsplit(url)
            if (loc.scheme != "https" or loc.netloc != "download.visualstudio.microsoft.com"
                    or not re.fullmatch(r"/download/pr/[a-f0-9-]{36}/[a-f0-9]{64}/[^/]+[.]msi", loc.path, re.I)
                    or loc.path.split("/")[-2] != digest):
                raise ValueError("unbound discovery URL or payload digest")
            entry = {"url": url, "sha256": digest, "discovery_size": payload["size"],
                     "discovery_package": package["id"], "arch": arch,
                     "product_code": package["productCode"], "upgrade_code": package["upgradeCode"],
                     "version": package["productVersion"]}
            if sources.setdefault(digest, entry) != entry:
                raise ValueError("ambiguous discovery record")
    return sources


def length(row):
    with urllib.request.urlopen(urllib.request.Request(row["url"], method="HEAD",
                                headers={"Accept-Encoding": "identity"}), timeout=25) as response:
        if response.url != row["url"] or response.status != 200:
            raise ValueError("expected original pinned release URL")
        return int(response.headers["Content-Length"])


def inspect(row, size, output, pal, anchors):
    if not 0 < size <= LIMIT:
        return {"excluded": "actual size beyond file limit", "sha256": row["sha256"], "size": size}
    file = output / (row["sha256"] + ".msi")
    with urllib.request.urlopen(urllib.request.Request(row["url"], headers={"Accept-Encoding": "identity"}),
                                timeout=45) as response:
        if response.url != row["url"] or response.status != 200:
            raise ValueError("unexpected vendor payload URL")
        data = response.read(size + 1)
    if len(data) != size or hashlib.sha256(data).hexdigest() != row["sha256"]:
        return {"excluded": "complete vendor bytes failed length or advertised SHA-256", "sha256": row["sha256"]}
    file.write_bytes(data)
    result = json.loads(subprocess.check_output([pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5",
                                                  "--anchor-dir", anchors, file]))
    state = result["signing_state"]["value"]
    signer = state.get("signer") or {}
    msi = result.get("installer", {}).get("value") or {}
    if (result["content_sha256"] != row["sha256"] or state.get("state") != "trusted"
            or msi.get("signature_valid") is not True or signer.get("publisher_name") != ".NET"
            or signer.get("publisher_dn") != SUBJECT or signer["root"]["sha256_thumbprint"] != ROOT):
        return {"excluded": "MSI signature or Microsoft signing chain differs", "sha256": row["sha256"]}
    if (msi.get("product_code", "").upper() != row["product_code"].upper()
            or msi.get("upgrade_code", "").upper() != row["upgrade_code"].upper()
            or msi.get("product_version") != row["version"] or msi.get("manufacturer") != "Microsoft Corporation"
            or not msi.get("product_name", "").strip() or "\ufffd" in msi["product_name"]):
        return {"excluded": "signed registration fields differ from release discovery", "sha256": row["sha256"]}
    return {**row, "id": row["sha256"], "kind": "signed_installer", "size": size,
            "installer_product": msi["product_name"], "manufacturer": msi["manufacturer"],
            "signer_cn": signer["publisher_name"], "root_sha256": ROOT,
            "leaf_sha256": signer["leaf"]["sha256_thumbprint"], "leaf_tbs_sha256": signer["leaf"]["tbs_hash_sha256"],
            "signer_dn_sha256": hashlib.sha256(signer["publisher_dn"].encode()).hexdigest(),
            "catalogue_id": "com.microsoft.dotnet.msi-" + msi["upgrade_code"].strip("{}").lower()}


def survey(discovery, output, pal, anchors):
    rows = sorted(candidates(discovery).values(), key=lambda r: r["sha256"])
    output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        sizes = list(pool.map(length, rows))
        total = sum(size for size in sizes if 0 < size <= LIMIT)
        if total > BUDGET:
            raise ValueError("proposed downloads exceed two GiB")
        print(f"{len(rows)} releases selected, {total} bounded download bytes", flush=True)
        futures = [pool.submit(inspect, row, size, output, pal, anchors) for row, size in zip(rows, sizes, strict=True)]
        for row, future in zip(rows, futures, strict=True):
            (output / (row["sha256"] + ".json")).write_text(json.dumps(future.result(), sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("discovery", type=Path, help="pinned vendor discovery JSON")
    parser.add_argument("output", type=Path, help="temporary directory for original payloads and measurements")
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    args = parser.parse_args()
    survey(args.discovery, args.output, args.pal, args.anchors)
