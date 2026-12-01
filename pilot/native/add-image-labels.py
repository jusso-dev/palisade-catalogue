"""Use the hosted image's independently published installed-version report to label ARP rows."""

import argparse
import hashlib
import json
import re
from pathlib import Path


# Exact mappings between the public runner report and the native Windows registration.
# These rules inspect only ARP data and the separate release report.
TOOLS = (
    ("Google Chrome", "Google Chrome", "Google LLC", "Google.Chrome"),
    ("Microsoft Edge", "Microsoft Edge", "Microsoft Corporation", "Microsoft.Edge"),
    ("CMake", "CMake", "Kitware", "Kitware.CMake"),
    ("GitHub CLI", "GitHub CLI", "GitHub, Inc.", "GitHub.cli"),
    (
        "SQL OLEDB Driver 18",
        "Microsoft OLE DB Driver for SQL Server",
        "Microsoft Corporation",
        "Microsoft.SQLServer.OLEDBDriver.18",
    ),
    (
        "SQL OLEDB Driver 19",
        "Microsoft OLE DB Driver 19 for SQL Server",
        "Microsoft Corporation",
        "Microsoft.SQLServer.OLEDBDriver.19",
    ),
    (
        "AWS Session Manager CLI",
        "Session Manager Plugin",
        "Amazon Web Services",
        "Amazon.SessionManagerPlugin",
    ),
    (
        "Service Fabric SDK",
        "Microsoft Azure Service Fabric SDK",
        "Microsoft Corporation",
        "Microsoft.ServiceFabricSDK",
    ),
    (
        "DacFx",
        "Microsoft SQL Server Data-Tier Application Framework",
        "Microsoft Corporation",
        "Microsoft.SqlPackage.NETFramework",
    ),
)


def inspect(report, source, label_rows, capture, catalogue):
    by_arp = {}
    runtimes = {}
    for n, text in enumerate(report.read_text(encoding="utf-8-sig").splitlines(), 1):
        for report_name, arp_name, publisher, entry in TOOLS:
            m = re.fullmatch("- " + re.escape(report_name) + r" ([0-9][0-9.]+)", text)
            if m:
                by_arp[(arp_name, publisher, m[1])] = (entry, source + "#L" + str(n))
        m = re.fullmatch(
            r"- (Microsoft.NETCore.App|Microsoft.WindowsDesktop.App): ([\d., ]+)", text
        )
        if m:
            for version in m[2].split(", "):
                base = (
                    "Microsoft.DotNet.Runtime."
                    if m[1] == "Microsoft.NETCore.App"
                    else "Microsoft.DotNet.DesktopRuntime."
                )
                prefix = (
                    "Microsoft .NET Runtime - "
                    if m[1] == "Microsoft.NETCore.App"
                    else "Microsoft Windows Desktop Runtime "
                )
                runtimes[prefix + version] = (
                    base + version.split(".")[0],
                    source + "#L" + str(n),
                )
    labels = {(r["device"], r["application"]): r for r in label_rows}
    ledger = []
    rows = [
        json.loads(line)
        for line in capture.read_text(encoding="utf-8-sig").splitlines()
    ]
    for r in rows:
        if r["type"] != "observation" or r["source"] != "uninstall_registry":
            continue
        name, publisher, version = (
            r.get("display_name"),
            r.get("declared_publisher"),
            r.get("display_version"),
        )
        found = by_arp.get((name, publisher, version))
        if found and found[0] == "Google.Chrome" and not r.get("windows_installer"):
            found = None
        if name and publisher == "Microsoft Corporation":
            runtime = re.fullmatch(r"(.+?) \((?:x64|x86|Arm64|arm64)\)", name)
            if runtime and runtime[1] in runtimes:
                found = runtimes[runtime[1]]
        if not found or found[0] not in catalogue:
            continue
        package, url = found
        k = (r["device"], r["installation"])
        entry = catalogue[package]
        if k in labels and labels[k]["entry"] != entry:
            raise ValueError("independent sources disagree")
        ref = {
            "device": k[0],
            "application": k[1],
            "entry": entry,
            "source": "Native ARP name and declared publisher, installed version independently recorded in "
            + url,
        }
        labels.setdefault(k, ref)
        ledger.append(
            {
                **ref,
                "winget_id": package,
                "reported_arp_name": name,
                "reported_arp_publisher": publisher,
                "reported_arp_version": version,
            }
        )
    return [labels[k] for k in sorted(labels)], ledger


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("capture", "evidence", "report", "labels", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--report-url", required=True)
    p.add_argument("--report-blob", required=True)
    args = p.parse_args()
    data = args.report.read_bytes()
    if (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        != args.report_blob
    ):
        raise ValueError("software report differs from its immutable Git blob")
    catalogue = {
        r["id"]: r["catalogue_id"]
        for line in args.evidence.read_text(encoding="utf-8").splitlines()
        if (r := json.loads(line))
    }
    labels, ledger = inspect(
        args.report,
        args.report_url,
        json.loads(args.labels.read_text(encoding="utf-8")),
        args.capture,
        catalogue,
    )
    args.out.mkdir(exist_ok=True, parents=True)
    for filename, values in [
        ("labels-image.json", labels),
        ("image-reference-ledger.json", ledger),
    ]:
        (args.out / filename).write_text(
            json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
