# .NET component replay on archived Windows images

Catalogue 0.5.0 matches **433/707 registrations (61.24%)** on the original Windows Server 2022 image. It retains all 355 previous matches and adds 78. All 200 deterministic sample matches have an independent label. **198 agree and two disagree.** Across all 433 matches, 428 agree, three disagree and two remain unresolved. There are zero ambiguous predictions. The strict evaluator reports `passed: false`. Reaching 70% requires 62 more matches on this fixed denominator. [Original inventory and collection](../../pilot/native/README.md) · [Previous 0.4.0 result](../../cpython-windows/retrospective/README.md) · [Exact scored report](held-out-windows-2022/report.json.gz)

| Archived host | Registrations | Previous matches retained | 0.5.0 original matches | Additional .NET signature flags corroborated from exact bytes | 0.5.0 matches with corroboration | Confirmed / disagree / unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows Server 2022 x64 | 707 | 355 | 433 | 0 | 433 | 428 / 3 / 2 |
| Windows Server 2025 x64, development | 505 | 43 | 1 | 13 | 55 | 54 / 1 / 0 |
| Windows 11 ARM64, development | 630 | 34 | 1 | 8 | 41 | 40 / 1 / 0 |

The older development inputs omitted a dedicated signature flag. Each derived replay starts with the previous independently corroborated CPython flags, 42 on x64 and 33 on ARM64. The new .NET flags require precisely the same recorded whole-file hash, trusted signer, leaf fingerprint and signed installer identity as a separately acquired vendor file. The 707-row Server 2022 replay changes zero captured fields. The separate controlled installation-validation cohort matches 230/491 with all 200 sampled labels confirmed. [Full results and digests](results.json) · [Source-data provenance](../../pilot/native/development/README.md) · [Controlled study](../../pilot/winget-installation-validation/extended/two-checks-held-out)

## Registration disagreements

Three previously published runner-report labels identify .NET Runtime 8 or 9 at the WinGet product-family level. The independent MSI registrations identify a particular architecture and UpgradeCode. The strict replay retains every prior label verbatim and reports the disagreements. Both sources remain available for each case. The existing Kits Configuration Installer and UniversalWindowsPlatform SDK references remain unresolved. [Full label set](held-out-windows-2022/labels.json.gz) · [Server 2022 disagreements](held-out-windows-2022/reference-conflicts.json.gz) · [Server 2025 disagreements](development/x64/reference-conflicts.json.gz) · [Windows 11 disagreements](development/arm64/reference-conflicts.json.gz)

| Registration | Observed ProductCode | In 200-case Server 2022 sample |
| --- | --- | --- |
| .NET Runtime 8.0.34 x86 | `{14F529A6-34A5-47AD-BE39-9FF79FB5E94F}` | Yes |
| .NET Runtime 9.0.23 x64 | `{9FA4387B-5C6D-4E93-9183-8182ED8A7B67}` | Yes |
| .NET Runtime 9.0.23 x86 | `{26486247-1655-421E-8657-945FEB224108}` | No |

## Selection order and reproduction

The Windows images predate this study. The observed prevalence of .NET components motivated the vendor survey. The acquisition used every eligible x86 and x64 payload in a pinned Microsoft release. The first definitions were frozen in `2147723e425298f1fce5f66e57bcbda692a97a12`. A reference conflict stopped the first replay. Commit `4bf70f5d98dd3065cdf92c2f67cbff9fa6809fc9` retained historical labels and recorded every disagreement. That intermediate catalogue scored 432/707 with one ambiguity. Evaluating all 218 original vendor files against the preceding catalogue identified one duplicate rule, for the already recognised x64 .NET 8 runtime MSI. Definitions `84f2e98d3c3a0df7490bd76508a0ebb948c5d2a5` retain that existing identity and add 217 new ones. This sequence makes all results retrospective. [Original vendor evidence](../README.md) · [Existing vendor identity](../existing-identities.jsonl)

Use the original strict evaluator from Palisade commit `5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3`. The original macOS binary's SHA-256 is `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. The final compiled catalogue SHA-256 is `5bcd63b65b87b5a9d88231363a5199f0e8eb0ccbdacd708b04c3d55478e4c4b6`. The verifier checks unchanged acquisition digests, all historical labels, every prior matching identity, the exact report bytes and each observed or source-corroborated field. [Evaluator source](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3)

```sh
git worktree add --detach /tmp/catalogue-0.4.0 16945b082ebc0381a0c31a99f23186fd21712970
git worktree add --detach /tmp/catalogue-0.5.0 84f2e98d3c3a0df7490bd76508a0ebb948c5d2a5
python3 dotnet-visual-studio/retrospective/verify.py /tmp/catalogue-0.5.0 /tmp/catalogue-0.4.0 /path/to/palisade-server
```

Original factual observations and code carry the [CC0 dedication](../../LICENSE). Historical references retain their [documented licences](../../README.md#licences).
