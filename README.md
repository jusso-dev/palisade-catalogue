# Palisade Windows application catalogue

This is a separately licensed, offline catalogue of Windows application and component identities and optional exact-file deny suggestions. An identity match supplies a suggestion for an administrator. All entries in 0.2.0 are marked `unassessed: true`. Risk and business ratings require independent research.

Version 0.6.0 adds 155 verified Windows SDK and Driver Kit component identities from six signed Microsoft setup manifests. The archived Server 2022 replay matches 506/707 registrations with 198/200 sample IDs agreeing. [Kit survey](windows-server-kits/README.md) · [Coverage and precision](windows-server-kits/retrospective/README.md)

Version 0.5.0 adds 217 .NET components from separately signed Microsoft MSI releases for Visual Studio 2022. The Server 2022 replay matches 433/707 registrations with 198/200 sampled labels confirmed. [Release survey](dotnet-visual-studio/README.md) · [Retrospective results and disagreements](dotnet-visual-studio/retrospective/README.md)

Version 0.4.0 adds 154 verified CPython component identities from 158 separately signed MSI files distributed in 15 official Windows setup bundles. On the previously published Server 2022 image, the catalogue matches 355/707 registrations and all 200 sampled identities have confirming independent labels. [Vendor evidence](cpython-windows/README.md) · [Retrospective results](cpython-windows/retrospective/README.md)

Version 0.3.1 adds nine verified Microsoft .NET runtime component identities and records the signed Manufacturer fields of 522 prior MSI releases for independent registration labelling. [.NET runtime evidence](dotnet-runtime/README.md) · [Registration fields](registration-fields/README.md) · [Native replay, 200/200 sample labels confirmed](registration-fields/retrospective/README.md)

Version 0.3.0 adds 228 independently corroborated Windows SDK component identities from 282 signed MSI files and four signed Microsoft setup manifests. The catalogue now contains 676 product or component identities and one optional advisory deny. [SDK evidence and reproduction](windows-sdk/README.md) · [Native replay, 272/707 matched](windows-sdk/retrospective/README.md)

Version 0.2.1 adds sourced risk and business ratings for six CPython releases and exact Windows version mappings for two reviewed CVEs. The remaining 442 product and component identities and the advisory deny entry await independent assessment. [CPython review and reproduction](ratings/cpython.md)

Version 0.2.0 contains **448 verified product or component identities** and one separately sourced advisory deny. It adds 257 Microsoft Visual Studio component identities from 310 signed installer files. The compiled catalogue has SHA-256 `d2d24863b9a60497e0cb5f735352fd8d4b0d454ac19d2b6756cd84f4f3364c69`. The Microsoft component ledger has SHA-256 `346f354f6c01c28590026bf9624fdb698b8c947cce6346c47ee9df4427359020`. [Microsoft component evidence and survey scope](visual-studio/README.md)

Version 0.1.0 contains **191 entries across 22 categories**. It includes 136 signed MSI identities, 22 signed package families and 33 signed executable products. Examples include Chrome, Edge, SoftMaker FreeOffice, PDF-XChange Editor, WinRAR, Git, .NET, PuTTY and TeamViewer. The SHA-256 of `evidence.jsonl` is `04cf34d6c862ed94bd7ed64f133bd1d960a5be0d6d7111a6673375893e11cdb8`. The deterministic output of `palisade-server catalogue build .`, including its trailing newline, has SHA-256 `0ef4375c4978f3287b3b73027952d7b0e7a2e84ffa03919dcca6e618b6090212`.

Version 0.1.1 adds one optional exact-hash deny template for a Royal ransomware specimen identified by the FBI and CISA. The 191 signed vendor identities retain their original measurements. The advisory entry contributes zero pilot application labels. The separate [advisory evidence ledger](advisories/deny-hashes.jsonl) records the published digest, source and page. Read the source report to verify the indicator. [FBI/CISA advisory AA23-061A, page 16](https://www.cisa.gov/sites/default/files/2023-11/aa23-061a-stopransomware-royal-ransomware-update.pdf#page=16)

The compiled 0.1.1 catalogue has SHA-256 `78674e930a35ee9b7d5f21ca606165d1918b00688eac3c81dad8199291c87d0b`. The published Windows runner pilot records 296 observed tool versions across two images. Six yielded independently labelled matches. [Pilot inventory, labels, results and source licences](pilot/runner-images/README.md)

## Use the data

The source version and date are in [catalogue.yaml](catalogue.yaml). Each [entry](entries/) contains the product, signing organisation, category and an exact identification rule. Its WinGet release reference points at an immutable source commit. Architectures describe the acquired specimen. A missing architecture denotes a neutral package or installer. Some vendors register separately installable runtimes, plugins, drivers or package editions. The entry count includes these components.

The [vendor provenance ledger](evidence.jsonl) has one row per signed vendor identity. Each row records its WinGet ID, release version, manifest hash, vendor download URL, installer SHA-256 and size, signer common name, SHA-256 of the UTF-8 certificate subject, leaf fingerprint and TBS hash, trust-root fingerprint, and the observed strong identifier. Signed MSI rows preserve both the UpgradeCode and ProductCode. PE entries pin the certificate TBS digest and exact product name. Reviews can use the full file SHA-256 to distinguish the measured release from other versions.

```sh
palisade-server catalogue validate .
python3 verify-release.py Mozilla.VPN /path/to/MozillaVPN.msi --anchors /path/to/public-root-certificates
```

The verifier needs Python 3.11 or later, a local copy of the vendor file and the Palisade `pal` CLI. Use `--pal` to select a specific build. Fetch the installer independently using the ledger, verify its SHA-256 and run the inspection offline. The verifier reads the file as data. Replay requires an exact copy of the recorded vendor release.

## Sources and measurement

1. Select x64, arm64 or architecture-neutral releases from the Microsoft WinGet community manifests. Read the manifest at the recorded source commit. Require the complete vendor file to equal the manifest SHA-256. [Pinned WinGet manifests](https://github.com/microsoft/winget-pkgs/tree/e2c4ea0f830dac62d001a4872e7e011c2539967f)
2. Run `pal fileid inspect --json --tiers t0,t1,t2,t3,t5 --anchor-dir <roots> <file>` offline. Require a trusted signature and record its publisher, leaf certificate SHA-256, leaf TBS SHA-256 and root SHA-256. The root check used the Microsoft Trusted Root Program's included code-signing roots on 1 December 2026, plus Microsoft's production Root Certificate Authority 2011 for its own released software. The result describes verification at capture. [Microsoft root program participants](https://learn.microsoft.com/en-us/security/trusted-root/participants-list) · [Microsoft PKI repository](https://www.microsoft.com/pkiops/docs/repository.htm) · [Microsoft Root Certificate Authority 2011](https://www.microsoft.com/pki/certs/MicRooCerAut2011_2011_03_22.crt)
3. Retain a verified MSI UpgradeCode with signer, a verified package family with signer, or a product-specific PE version-resource ProductName with the trusted signer and leaf TBS digest. Exclude observed shared installer codes or package families assigned to another WinGet package ID in the public WinGet index. The index database used here has SHA-256 `b1ed2da5b7b675112de7325a6bacaa2ce1cce4fe7c62e383d6cb1fe3cbcc4f9c`. Exclude generic updater, setup and OS product identities and products whose ownership is ambiguous. Signed file metadata can describe an installer or a specific version. [Official WinGet index](https://cdn.winget.microsoft.com/cache/source2.msix)
4. Normalise the WinGet package ID into a catalogue slug. Write one entry per distinct strong identifier. For updates, retain the previous release, acquire a replacement from its pinned manifest, replay signature and field verification, recheck possible collisions, review the diff and validate the complete catalogue.

To contribute, include the immutable WinGet manifest URL and hash, vendor file SHA-256 and capture metadata. Update both the YAML entry and its evidence row. A maintainer should replay the evidence before accepting a change. Add ratings separately with their sources and rationale when available. Pull requests run a schema, identity-collision and evidence consistency check on a GitHub-hosted Ubuntu runner. To reproduce that check on Ubuntu 24.04, create a Python 3.12 virtual environment, install `requirements-ci.txt` with `pip install --only-binary=:all: --require-hashes -r requirements-ci.txt`, and run `python validate.py`. Other systems can run the same check with PyYAML and jsonschema installed.

## Licences

Original catalogue measurements, classifications and verification code are dedicated under [CC0 1.0 Universal](LICENSE). Reused WinGet package metadata retains the [Microsoft MIT notice](LICENSES/WinGet-MIT.txt). The JSON Schema comes from the Palisade server's `catalogue schema` command and is redistributed under the [Palisade MIT notice](LICENSES/Palisade-MIT.txt). Product names and trademarks belong to their respective owners. Vendor software and certificates must be obtained under their respective terms.

Host coverage requires independently collected device registrations and reference labels. Retain unmatched installations in the pilot denominator.

The [native Windows pilot](pilot/native/README.md) contains complete captured registration inventories, independent labels and results against the frozen catalogue. The [WinGet installation-validation study](pilot/winget-installation-validation/README.md) publishes a separately sourced 200-case precision sample with immutable Microsoft test receipts.
