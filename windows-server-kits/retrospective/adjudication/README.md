# Windows registration reference corrections for catalogue 0.6.0

The archived Server 2022 image still matches **506/707 registrations (71.57%)**. The published independent references agreed on 500. A component-level reference candidate confirms the remaining six, including both disagreements in the deterministic 200-match sample. The original strict evaluation returned `passed: false`. Replaying the same evaluator, catalogue and inventory with the candidate labels returns `passed: true` on this image. This result uses post-score investigation of known exceptions on the already published image. [Published 0.6.0 score](../README.md) · [Candidate changes, results and label digests](candidate.json)

| Archived image | Registrations | Matches before and after | Agreeing references before and after | Disagreements resolved | Missing references resolved | Candidate strict result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Server 2022 x64 | 707 | 506 | 500 to 506 | 3 | 3 | Pass |
| Server 2025 x64 development | 505 | 55 | 54 to 55 | 1 | 0 | Fail |
| Windows 11 ARM64 development | 630 | 41 | 40 to 41 | 1 | 0 | Fail |

Selection covers every matched registration with a missing or conflicting reference in the three published 0.6.0 native reports, including rows outside the sample. Coverage change is zero on every host. The 201 unmatched Server 2022 registrations and the 450 and 589 unmatched development registrations remain in their original denominators. Both development replays use their published corroborated inventories. [Frozen counts and inventory digests](../results.json)

## Five .NET scope disagreements

Server 2022 registered the .NET Runtime 8.0.34 x86, 9.0.23 x64 and 9.0.23 x86 child MSIs. Both development images also registered that 8.0.34 x86 MSI. The historical references use the WinGet Runtime 8 or 9 product-family namespace. Microsoft's signed setup records a different ProductCode and display version for the parent bundle. Each archived MSI file hash, registered ProductCode, version, title and Manufacturer agree with exactly one signed child in the original bundle survey. The matched `com.microsoft.dotnet.msi-*` definition identifies that child. The candidate retains the historical family ID beside the component ID for all five rows. [Original source receipts and scope comparison](../../../dotnet-visual-studio/adjudication/README.md) · [Row-level changes](candidate.json)

## Three missing Server 2022 references

| Registered MSI | Signed ProductCode | Signed version | Microsoft discovery package |
| --- | --- | --- | --- |
| WPTx64 (OnecoreUAP) | `{C075DEA9-7BB6-E24B-A6A2-5097B8C35464}` | 10.1.26100.9457 | `Win11SDK_WindowsPerformanceToolkit` |
| WPT Redistributables | `{D108F8C6-2E33-53DE-E6B5-7ECAD00CB834}` | 10.1.26100.9457 | `Win11SDK_WindowsPerformanceToolkit` |
| Microsoft UniversalWindowsPlatform SDK | `{C756420B-C91C-4410-8092-F49C24CEF594}` | 15.9.16 | `Microsoft.Net.CoreUWP` |

The two WPT versions fell outside the original kit release survey. The 4,608,000-byte UWP MSI exceeded the earlier 1 MiB Manufacturer survey limit. The archived Visual Studio 2022 discovery index located independent Microsoft CDN copies of all three. Each file matched the discovery length and SHA-256, the archived observed file SHA-256, and a trusted Microsoft Corporation signature with a valid MSI signature. The signed ProductCode, version, title and Manufacturer matched the Windows registration fields. The signed publisher, title and UpgradeCode map to one existing definition for each component. All eight exceptions now have independent component references. The evidence supports zero matcher corrections. [Signed MSI measurements and original URLs](installers.jsonl) · [Discovery index URL and observed digest](../../../visual-studio/sources.json)

## Reproduction

Start at the catalogue repository root with Python 3.11+, PyYAML, and the original strict evaluator from Palisade commit `5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3`. The archived macOS evaluator hashes to `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. Candidate base is `4470ba7d31dbbb2a183e9538539ff8bfa56cc5c4`. [Verifier](verify.py) · [Original strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3)

```sh
python3 windows-server-kits/retrospective/adjudication/verify.py /path/to/palisade-server \
  --export /tmp/registration-candidate
```

The offline verifier checks the frozen compiled catalogue and captured input hashes, reproduces the published reports byte for byte, checks all matched identities before and after, and compares the candidate changes and full label hashes. Omit `--export` for verification alone. The optional fresh export directory contains one evaluator-ready label file per host.

To recheck the three new signature receipts, obtain the original MSIs from the exact Microsoft URLs in the ledger, store each as `<sha256>.msi`, and supply the public Microsoft signing roots and a local Palisade inspector with MSI Manufacturer support. From the repository root run the following for every ledger row, using its full SHA-256.

```sh
python3 verify-release.py "$digest" "/path/to/vendor-files/$digest.msi" \
  --evidence windows-server-kits/retrospective/adjudication/installers.jsonl \
  --pal /path/to/pal --anchors /path/to/public-roots
```

The six original .NET bundle and 18 signed child measurements have a separate source verifier. The candidate uses their archived receipts. Original factual measurements carry the repository's CC0 dedication. [Bundle verification](../../../dotnet-visual-studio/adjudication/README.md) · [Licence](../../../LICENSE)
