# Microsoft Windows SDK component identities

Catalogue 0.3.0 adds 228 signer-and-UpgradeCode identities from 282 Microsoft-signed MSI files. Those identities represent 79 distinct signed product titles. Several SDK releases can publish the same title with different UpgradeCodes. All new entries are unassessed.

## Cohort and evidence

The survey selected every numbered Windows 10 or Windows 11 SDK bundle of type `Exe` in the archived Visual Studio 2022 release and Visual Studio 2026 stable catalogues. The package ID must match `Win(10|11)SDK_10.0.<build>`. The four builds were 19041, 22621, 26100 and 28000. Every advertised MSI and the four setup files fit the 4 MiB individual limit. The 313 complete downloads totalled 185,400,256 bytes, within a 180 MiB ceiling. The rule was fixed from Microsoft's releases before evaluating the installed inventory. [Discovery channel snapshots](../visual-studio/sources.json) · [Survey counts and setup hashes](sources.json)

The discovery catalogues locate files. Their upstream advertised hashes differed from their observed bytes. Each individual download had to match its advertised length and SHA-256. Palisade separately checked the embedded signature on the setup and installer. Each retained MSI had an explicit valid MSI signature, an exact publisher of Microsoft Corporation or Microsoft Windows Kits Publisher, and a leaf issued to Microsoft Corporation. All four setup files and every retained MSI chained to the independently downloaded Microsoft Root Certificate Authority 2010, SHA-256 `df545bf919a2439c36983b54cdfc903dfa4f37d3996d8d84b4c31eec6f3c163e`. The files were read without installation. [Microsoft PKI repository](https://www.microsoft.com/pkiops/docs/repository.htm) · [Microsoft root certificate](https://www.microsoft.com/pki/certs/MicRooCerAut_2010-06-23.crt)

Each signed setup carries a WiX Burn manifest. For each retained file the manifest names an MSI package, its payload path, length and SHA-1, and its ProductCode, version and related UpgradeCode. The vendor file's complete SHA-256 and valid MSI signature independently identify its bytes. The signed MSI tables supplied the displayed product name and confirmed both codes and the version. Seventeen signed files lacked a corresponding MSI registration in the setup chain. Two files failed signature verification. Eight more files belonged to two ambiguous UpgradeCode families. All 27 were excluded. [Installer and registration ledger](installers.jsonl)

A separate retrospective evaluates the frozen definitions on the previously published image. [Native replay and limits](retrospective/README.md)

## Reproduce a component

Download the setup and the MSI from their recorded Microsoft URLs. Obtain the published public root above independently and place its DER certificate in a directory of public anchors. From the data repository root, run the commands below, substituting the paths, file digest and local Palisade CLI. Python 3.11 or later and `bsdtar` are required.

```sh
python3 windows-sdk/verify_bundle.py winsdksetup.exe --pal /path/to/pal --anchors public-roots
python3 verify-release.py MSI_SHA256 component.msi --evidence windows-sdk/installers.jsonl \
  --pal /path/to/pal --anchors public-roots
```

The first command verifies the setup signature and checks its recorded package references against the embedded manifest. The second checks the individual MSI bytes, signature, publisher and signed identity fields. The matcher requires the verified installer publisher and UpgradeCode. The independent registration labeller uses only a Microsoft Windows Installer registration's exact ProductCode and display version corroborated by the signed setup. An ambiguous registration remains unresolved. A disagreement with an existing reference stops the labeller.

Original factual measurements and verification code carry the [CC0 dedication](../LICENSE). The data repository distributes the observed facts and vendor URLs. Microsoft retains its rights to its binaries, manifests and trademarks.
