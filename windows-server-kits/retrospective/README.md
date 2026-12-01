# Windows kit replay on the archived Server 2022 image

**506 of 707 registrations matched (71.57%).** The 0.6.0 catalogue retains all 433 previously matched identities and adds 73. Of all 506, **500 have agreeing independent reference labels**, three disagree with the recorded package-family ID and three are unresolved. The threshold of 70% corresponds to 495 registrations. The deterministic 200-match sample has 198 agreeing and two disagreeing IDs, with zero missing references. The strict evaluator reports `passed: false`. The image predates the vendor survey, so these measurements are retrospective. [Original capture and provenance](../../pilot/native/README.md) · [Full report](held-out-windows-2022/report.json.gz) · [Independent references](held-out-windows-2022/labels.json.gz)

| New matched registrations | Agreeing | Disagreeing | Unresolved |
| --- | ---: | ---: | ---: |
| Windows SDK 10.1.17763.132 | 45 | 0 | 0 |
| Windows Driver Kit 10.1.26100.4202 | 26 | 0 | 0 |
| Windows Performance Toolkit 10.1.26100.9457 | 0 | 0 | 2 |

The two Performance Toolkit registrations have matching verified signer and UpgradeCode, but their exact ProductCode and version lie outside the separately obtained release references. They remain unresolved. Signed kit measurements also confirm the previously matched Kits Configuration Installer, increasing the number of agreeing labels by 72. The previously unmatched reference for the Microsoft UniversalWindowsPlatform SDK stays unresolved. The original three .NET family/component label disagreements persist. The corresponding original bootstrapper and signed child MSI records identify the two scopes separately. Every historical label was preserved when the new release labels were combined. [Per-registration breakdown](by-source.json) · [Original .NET disagreements](../../dotnet-visual-studio/retrospective/held-out-windows-2022/reference-conflicts.json.gz) · [Independent signed-source adjudication](../../dotnet-visual-studio/adjudication/README.md)

| Archived source | Registrations | Matches on original fields | Matches with previously corroborated file signatures | New kit matches |
| --- | ---: | ---: | ---: | ---: |
| Windows Server 2022 x64 | 707 | 506 | 506 | 73 |
| Windows Server 2025 x64, development | 505 | 1 | 55 | 0 |
| Windows 11 ARM64, development | 630 | 1 | 41 | 0 |

The new study added zero file-identity fields on all three hosts. The development results retain one historical reference disagreement per host. The separate controlled installation-validation cohort still matches 230/491 and all 200 sampled labels agree. [Full results and file digests](results.json) · [Previous 0.5.0 results](../../dotnet-visual-studio/retrospective/README.md)

## Reproduction

Definitions, release evidence and the registration labeller were frozen at `9d821ff71c7634c3582b3b4acfeb5e5887ea1200` before scoring. The preceding data revision is `4aec6a42c1c55907f2c8b6c583c199c806aaa4c3`. The compiled 0.6.0 catalogue's SHA-256 is `58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84`. The original macOS strict evaluator has SHA-256 `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. [Pinned strict evaluator source](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3)

```sh
git worktree add --detach /tmp/catalogue-0.6.0 9d821ff71c7634c3582b3b4acfeb5e5887ea1200
git worktree add --detach /tmp/catalogue-0.5.0 4aec6a42c1c55907f2c8b6c583c199c806aaa4c3
python3 windows-server-kits/retrospective/verify.py /tmp/catalogue-0.6.0 /tmp/catalogue-0.5.0 /path/to/palisade-server
```

The verifier checks the original observation hashes, raw and corroborated inventories, every historical label, every matched identity, the complete sample bytes and per-release results. [Kit survey and licensing](../README.md)
