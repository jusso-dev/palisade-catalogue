# Microsoft Visual Studio installer components

Version 0.2.0 adds **257 distinct component identities** backed by **310 signed Microsoft MSI files**. Every identity uses the exact UpgradeCode and the verified publisher. Every retained file has its own content hash, leaf certificate fingerprint, leaf TBS hash, root fingerprint, signed ProductCode, signed product name and product version. These are installation components. A user-facing Visual Studio application can install many of them.

## Acquisition and exclusions

The survey covered both the public Visual Studio 2022 release channel and the Visual Studio 2026 stable channel. It selected every neutral or English MSI published at a content-addressed Microsoft download URL with a declared size of at most 16 MiB. It used no installed pilot software, match results or device frequency to select files. The [source snapshot](sources.json) records the acquisition rules' counts and the channel and catalogue fingerprints. [Visual Studio 2022 channel](https://aka.ms/vs/17/release/channel) · [Visual Studio 2026 channel](https://aka.ms/vs/18/stable/channel)

The two downloaded discovery catalogues differed in both size and SHA-256 from their channel manifests. They were used only to locate candidate files. For each individual MSI, the complete byte count and SHA-256 had to match the candidate metadata and the digest in the HTTPS Microsoft CDN path. Palisade additionally had to verify its embedded installer signature, Microsoft Corporation publisher and trusted Microsoft signing root. The signed MSI tables had to contain the claimed ProductCode and UpgradeCode. The emitted catalogue name comes from the signed ProductName. Files were inspected without installation.

Of 944 candidate files, 441 had a size or digest mismatch and 168 lacked the required trusted Microsoft signature. The 335 verified files represented 270 distinct UpgradeCodes. Three codes already existed in the catalogue, six had multiple signed product titles and four were used by different package IDs in the discovery catalogues. The release excludes those 13 codes. A single accepted code may have several verified installer releases with the same signed product title.

## Verification and independent evaluation

The [release evidence](installers.jsonl) records the official download URL for each retained MSI. The URL, observed content digest, verified signing organisation and internally signed metadata establish each record. The original MSI binaries, raw certificates and proprietary Microsoft discovery catalogues are outside this repository.

Download a listed file from its recorded vendor URL and replay its identity using the public trust anchors and Palisade CLI. Supply the file's SHA-256 as the identifier.

```sh
python3 verify-release.py --evidence visual-studio/installers.jsonl --anchors public-roots \
  2c58cfeae764b1f19a0c8d1e6f6152d768e844083b99fc6b902cfabeea78e4d0 component.msi
```

The ARM64 and x64 development runs predate the new catalogue. A fresh Windows Server 2022 registration inventory is collected after the catalogue commit is frozen. The manual **Collect held-out Windows inventory** workflow builds the pinned Palisade inspector on a separate runner. A stock Windows Server 2022 runner exports public trust anchors and runs the read-only collector. Its artifact identifies the catalogue revision, inspector and collector hashes, anonymous image/version, total registrations and full observation hash. A repeat on the same image counts as one image. The public ARP registration and independent published version or vendor ProductCode are reference evidence. The matcher uses the observed trusted signature and UpgradeCode. [The frozen reference labeller](label-registrations.py) requires a Windows Installer registration published by Microsoft Corporation. It first checks the registered ProductCode and exact ARP title against the signed vendor release. For a code absent from the ledger, it accepts an exact ARP title and version identifying only one catalogue entry. A known code with a conflicting title stays unresolved. The script reads the registration fields and external vendor evidence independently of the file matcher. Compare the resulting labels with the evaluator’s original 200-sample cap and publish the count missing a reference.

The factual observations and classifications in this dataset carry the catalogue's [CC0 dedication](../LICENSE). Microsoft retains its rights in its software, the discovery manifests and its trademarks.
