# CPython Windows installer component evidence

Catalogue 0.4.0 adds 154 unassessed component identities from 158 distinct Python Software Foundation MSI files. Each identity requires the verified installer signer and exact UpgradeCode. The existing six reviewed setup-executable entries retain their own scopes and ratings.

## Survey

The development inventories exposed a concentration of PSF-signed installer components. The vendor survey then selected the most recent final release with a traditional Windows installer on each supported stable CPython branch, 3.11 through 3.15. It took every official 32-bit, 64-bit and ARM64 setup for those releases. The PSF index yielded 3.11.9, 3.12.10, 3.13.17, 3.14.10 and 3.15.2. Fifteen setup files totalled 451,997,432 bytes, all below the 42 MiB per-file limit. The Windows Server 2025 inventory and its independently published image software report provided a feasibility check on the 3.14.10 x64 release. The development and previously published Server 2022 captures are retrospective evaluation sources. [Supported Python branches](https://devguide.python.org/versions/) · [PSF Windows release index](https://www.python.org/downloads/windows/) · [Release URLs and digests](sources.json)

The survey checked the checksum displayed on each version's official release page and independently verified the embedded PSF Authenticode signature. Older pages display MD5; each downloaded setup also has its own recorded SHA-256, leaf certificate fingerprint and trusted root fingerprint. The source record includes the fingerprint of the published Sigstore file. Registration evidence comes from the verified setup signature and a second signature on the embedded MSI.

Each signed WiX Burn manifest binds its attached cabinet and each embedded payload by size and hash. Every retained package had to agree with the separately signed MSI database on the ProductCode, registered name, version and related UpgradeCode. The MSI also had to identify PSF as Manufacturer. Repeated per-user and per-machine package references are retained under their original MSI digest. The 168 per-bundle distinct file measurements reduce to 158 distinct file hashes across the 15 setups. External optional debug and symbol files were outside the selected embedded cohort. [Installer ledger](installers.jsonl)

## Reproduction

Download a setup from its recorded PSF URL. The check requires Python 3.11 or later, the Palisade CLI, a directory of independently obtained public signing roots and cabextract. It reads cabinets and MSI tables without running vendor code.

```sh
python3 cpython-windows/verify_bundle.py python-3.14.10-amd64.exe \
  --pal /path/to/pal --anchors public-roots --cabextract /path/to/cabextract
```

The registration labeller compares the observed ARP ProductCode, version, name and publisher with the signed release. Matching uses the verified installer signer and UpgradeCode. For an older capture that omitted the dedicated MSI signature flag, the separate derived inventory can add that flag only when the observed whole-file SHA-256 exactly equals an inspected PSF MSI and its captured publisher, leaf TBS fingerprint, ProductCode, UpgradeCode, name and version all agree. Explicit negative signature observations remain authoritative. The original captures and denominators stay in their published archives.

Factual measurements and verification code carry the catalogue's [CC0 dedication](../LICENSE). PSF retains its rights in its software, signed manifests and trademarks. [Python software licensing](https://docs.python.org/3/license.html)
