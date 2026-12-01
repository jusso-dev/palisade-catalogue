# Windows Server SDK and Driver Kit registration evidence

Catalogue 0.6.0 adds 155 unassessed installer identities using the exact Microsoft signing publisher and UpgradeCode. The vendor release survey yielded 175 distinct signed MSI files for those identities. A further 111 vendor files were already recognised by 74 existing catalogue identities and remain supplemental registration evidence. [New release measurements](installers.jsonl) · [Previously recognised files](existing-identities.jsonl)

The archived native Windows inventory showed concentrations of unrecognised SDK and WDK registrations. The subsequent vendor survey selected Windows Server 2019, 2022 and 2025 LTSC platform builds 17763, 20348 and 26100. For each build it took the highest revision listed in the pinned Microsoft legacy WDK release table and **both** the SDK and WDK links from that row. This yielded rows 17763.1, 20348.1 and 26100.4202. The vendor's row names and individual signed kit versions can differ. For example, Microsoft’s 17763.1 row supplies SDK installer registration version 10.1.17763.132. The rule applies to the entire public table before matching any package to a device. [Pinned Microsoft release table](https://github.com/MicrosoftDocs/windows-driver-docs/blob/a807b6d765f11d620bbc4aa9599e4410bbcdef45/windows-driver-docs-pr/legacy-wdk-downloads.md) · [Original bootstrapper URLs and digests](sources.json)

All six bootstrappers had a trusted Microsoft Corporation signature. Their signed WiX manifests specified 323 MSI package references. The 315 references with signed sizes at most 4 MiB totalled 173,821,952 bytes. Every retained file matched its signed package's size and SHA-1, had its own SHA-256 and trusted MSI signature, and agreed with the signed registration ProductCode, UpgradeCode and version. The accepted publishers were Microsoft Corporation and Microsoft Windows Kits Publisher with a Microsoft Corporation certificate organisation and Microsoft Root Certificate Authority 2010. Across the six setups, 309 verified observations reduced to 305 distinct file hashes. Eight references exceeded the size ceiling, six lacked the required signing evidence, and 21 had competing product titles or prior identity scopes. [Signed cohort counts](survey-totals.json) · [Per-package exclusions](exclusions.jsonl) · [Microsoft public root](https://www.microsoft.com/pki/certs/MicRooCerAut_2010-06-23.crt)

The strict preceding catalogue evaluated the actual inspected vendor files. Only families without an earlier match or competing signed names could create a new rule. The reference labeller compares the observed ProductCode, version, registered title and publisher with the separately signed MSI database. It preserves previous reference labels and records disagreements. Older development captures can corroborate an absent signature flag only by exact file SHA-256 and matching observed signer, leaf fingerprint and installer fields.

## Reproduction

Use Python 3.11 or later, bsdtar, the Palisade file identity inspector, the original strict evaluator, and a directory of independently obtained public Microsoft signing roots. The acquisition downloads the original vendor data and reads each MSI without installation. Reconciliation checks every measured file against the previous catalogue and compares the regenerated release ledgers with the archive.

```sh
git worktree add --detach /tmp/catalogue-0.5.0 4aec6a42c1c55907f2c8b6c583c199c806aaa4c3
python3 windows-server-kits/survey.py /tmp/windows-server-kits --pal /path/to/pal --anchors public-roots
python3 windows-server-kits/reconcile.py /tmp/windows-server-kits /tmp/catalogue-0.5.0 /path/to/palisade-server
```

Original factual measurements and code carry the catalogue's [CC0 dedication](../LICENSE). Microsoft retains the rights to its software and trademarks. The release table is linked at its exact source revision.
