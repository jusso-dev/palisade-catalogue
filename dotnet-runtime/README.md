# Microsoft .NET 10 runtime installer identities

The cohort consists of all standalone Windows runtime setup executables in the latest serviced .NET 10 LTS release recorded in the pinned official release index, 10.0.15. It includes x86, x64 and ARM64. The selection used Microsoft's published release channels and architectures. The three setup files total 87,514,872 bytes, each below 32 MiB. [Pinned Microsoft release metadata](https://raw.githubusercontent.com/dotnet/core/ff6107d71eb826353b4e577cfd0c88fe703aa5b5/release-notes/10.0/releases.json) · [Bundle digests and URLs](sources.json)

Each setup file matched the official SHA-512 and had a valid embedded signature from the .NET signer operated by Microsoft Corporation. Each separately signed setup manifest supplies a SHA-512 for its attached cabinet and for each of its three MSI payloads. The manifest ProductCode, UpgradeCode, version and display name all had to agree with the signed MSI property table. Nine distinct signer-and-UpgradeCode identities survived, covering the runtime, host and host resolver on each architecture. The observed patch number is part of the surveyed release title. Each catalogue identity matches on a verified installer signer and UpgradeCode. All nine are unassessed. [Installer evidence](installers.jsonl)

Download a setup from its recorded Microsoft URL. Obtain the Microsoft Root Certificate Authority 2011 DER certificate from Microsoft and place it in a directory of public anchors. The verifier requires Python 3.11 or later, the Palisade CLI and cabextract. It examines cabinet members without running the installer. [Microsoft public root](https://www.microsoft.com/pki/certs/MicRooCerAut2011_2011_03_22.crt) · [cabextract](https://www.cabextract.org.uk/)

```sh
python3 dotnet-runtime/verify_bundle.py dotnet-runtime-10.0.15-win-x64.exe \
  --pal /path/to/pal --anchors public-roots --cabextract /path/to/cabextract
```

The original factual observations and verification code have the catalogue's [CC0 dedication](../LICENSE). Microsoft retains its rights in its software, manifests and trademarks.
