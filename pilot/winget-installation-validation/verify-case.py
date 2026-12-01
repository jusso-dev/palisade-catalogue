"""Recheck one targeted Windows installation receipt against public primary sources."""

import argparse
import base64
import gzip
import hashlib
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml


def download(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "PalisadeCatalogueReceiptVerifier"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read(2_000_001)
    except urllib.error.HTTPError as error:
        if (
            error.code not in (403, 429, 502, 503)
            or not url.startswith("https://api.github.com/")
            or not shutil.which("gh")
        ):
            raise
        data = subprocess.check_output(["gh", "api", url], timeout=30)
    if len(data) > 2_000_000:
        raise ValueError("source too large")
    return data


def verify_install_run(receipt):
    check_id = int(receipt["install_check_id"])
    check = json.loads(
        download(
            f"https://api.github.com/repos/microsoft/winget-pkgs/check-runs/{check_id}"
        )
    )
    if (
        check["app"]["slug"],
        check["name"],
        check["head_sha"],
        check["conclusion"],
    ) != (
        "wingetvalidator-prod",
        "08. Installation Validation",
        receipt["pull_head"],
        "success",
    ):
        raise ValueError("official installation check differs")
    report = check["output"]["text"]
    if hashlib.sha256(report.encode()).hexdigest() != receipt["install_text_sha256"]:
        raise ValueError("installation output has changed")
    text = re.sub(
        r"(?m)^\d{4}-\d\d-\d\d \d\d:\d\d:\d\dZ ", "", report.replace("\r", "")
    )
    decoder = json.JSONDecoder()
    for marker in re.finditer(r"(?m)^\s*\{", text):
        try:
            row, _ = decoder.raw_decode(text[marker.start() :].lstrip())
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("Status") != "Completed":
            continue
        setup = [
            str(row.get(k) or "").lower()
            for k in ("Arch", "Scope", "Locale", "InstallerType")
        ]
        if (
            setup == receipt["setup"]
            and str(row.get("InstallerHash") or "").lower() == receipt["sha256"]
            and hashlib.sha256(str(row.get("InstallerUrl") or "").encode()).hexdigest()
            == receipt["installer_url_sha256"]
            and hashlib.sha256(str(row.get("OperationId") or "").encode()).hexdigest()
            == receipt["operation_sha256"]
        ):
            return
    raise ValueError("no matching completed installer operation")


def verify(receipt):
    if "install_check_id" in receipt:
        verify_install_run(receipt)
    check_id = int(receipt["check_id"])
    head = receipt["pull_head"]
    path = receipt["manifest_path"]
    if (
        not re.fullmatch("[0-9a-f]{40}", head)
        or not path.startswith("manifests/")
        or any(part in ("", ".", "..") for part in path.split("/"))
    ):
        raise ValueError("invalid pinned manifest")
    check = json.loads(
        download(
            f"https://api.github.com/repos/microsoft/winget-pkgs/check-runs/{check_id}"
        )
    )
    if (
        check["app"]["slug"],
        check["name"],
        check["head_sha"],
        check["conclusion"],
    ) != ("wingetvalidator-prod", "09. Installer Metadata Validation", head, "success"):
        raise ValueError("official metadata check differs")
    report = check["output"]["text"]
    if hashlib.sha256(report.encode()).hexdigest() != receipt["check_text_sha256"]:
        raise ValueError("check output has changed")
    current = None
    setups = {}
    for line in report.replace("\r", "").splitlines():
        marker = re.search(
            r"Installer Setup: Arch:([^|*]*)\|Scope:([^|*]*)\|Locale:([^|*]*)\|Type:([^*\s]+)",
            line,
        )
        if marker:
            current = tuple(part.lower() for part in marker.groups())
            setups.setdefault(current, []).append(set())
        fields = re.search(r"✅\s*\*\*Matching Fields:\*\*\s*([A-Za-z, ]+)", line)
        if fields and current:
            setups[current][-1].update(field.strip() for field in fields[1].split(","))
    hits = setups.get(tuple(receipt["setup"]), [])
    if len(hits) != 1 or sorted(hits[0]) != receipt["matching_fields"]:
        raise ValueError("recorded ARP fields or setup differ")

    url = (
        "https://raw.githubusercontent.com/microsoft/winget-pkgs/"
        + head
        + "/"
        + urllib.parse.quote(path)
    )
    try:
        raw = download(url)
    except urllib.error.HTTPError as error:
        if error.code not in (403, 404, 429, 502, 503):
            raise
        contents_url = (
            "https://api.github.com/repos/microsoft/winget-pkgs/contents/"
            + urllib.parse.quote(path)
            + "?ref="
            + head
        )
        source = json.loads(download(contents_url))
        if (
            source.get("type") != "file"
            or source.get("path") != path
            or source.get("sha") != receipt["manifest_blob"]
            or source.get("encoding") != "base64"
        ):
            raise ValueError("manifest at the checked commit and path differs")
        raw = base64.b64decode(source["content"])
    git_blob = b"blob " + str(len(raw)).encode() + b"\0" + raw
    if hashlib.sha1(git_blob).hexdigest() != receipt["manifest_blob"]:
        raise ValueError("installer manifest blob differs")
    manifest = yaml.safe_load(raw)
    if manifest["PackageIdentifier"] != receipt["package"] or str(
        manifest["PackageVersion"]
    ) != str(receipt["version"]):
        raise ValueError("manifest package identity differs")
    keys = ("Architecture", "Scope", "InstallerLocale", "InstallerType")
    choices = [
        row
        for row in manifest["Installers"]
        if [str(row.get(k, manifest.get(k, "")) or "").lower() for k in keys]
        == receipt["setup"]
    ]
    if len(choices) != 1 or choices[0]["InstallerSha256"].lower() != receipt["sha256"]:
        raise ValueError("installer digest or setup differs")
    row = choices[0]
    vendor_url = row["InstallerUrl"].encode()
    if hashlib.sha256(vendor_url).hexdigest() != receipt["installer_url_sha256"]:
        raise ValueError("installer URL differs")
    arps = (
        row.get("AppsAndFeaturesEntries", manifest.get("AppsAndFeaturesEntries", []))
        or []
    )
    codes = {a["ProductCode"] for a in arps if a.get("ProductCode")}
    code = row.get("ProductCode", manifest.get("ProductCode"))
    if code:
        codes.add(code)
    names = {a["DisplayName"] for a in arps if a.get("DisplayName")}
    if (
        sorted(codes) != receipt["product_codes"]
        or sorted(names) != receipt["display_names"]
    ):
        raise ValueError("reference registration fields differ")
    if not (
        ("ProductCode" in hits[0] and codes)
        or ({"DisplayName", "Publisher", "DisplayVersion"} <= hits[0] and names)
    ):
        raise ValueError("insufficient positive post-installation evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha256")
    parser.add_argument(
        "--receipts",
        type=Path,
        default=Path(__file__).parent
        / "initial"
        / "two-checks-held-out"
        / "receipts.jsonl.gz",
    )
    args = parser.parse_args()
    with gzip.open(args.receipts, "rt", encoding="utf-8") as stream:
        rows = [
            r for line in stream if (r := json.loads(line))["sha256"] == args.sha256
        ]
    if len(rows) != 1:
        parser.error("expected one receipt for this installer digest")
    verify(rows[0])
    print(f"Verified {rows[0]['package']} at {rows[0]['check_url']}")
