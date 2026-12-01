# Native Windows registration precision replay

On the previously published Windows Server 2022 image, all 200 deterministic sampled matches now agree with independent reference labels. The catalogue still matches 272 of 707 observed registrations (38.47%). The 70% target on this denominator requires 495 matches, a shortfall of 223. The strict evaluator returns `passed: false`. This is a retrospective evaluation on one existing image. [Original frozen pilot](../../pilot/native/held-out-windows-2022) · [Prior SDK replay](../../windows-sdk/retrospective/README.md)

| Result | 0.3.0 | 0.3.1 |
|---|---:|---:|
| Matched registrations | 272 | 272 |
| Ambiguous matches | 0 | 0 |
| Confirmed / unresolved / contradictory in the deterministic sample | 193 / 7 / 0 | 200 / 0 / 0 |
| Confirmed / unresolved / contradictory across all matches | 258 / 14 / 0 | 270 / 2 / 0 |

The new labels required the observed ProductCode, display version, title and publisher to agree with a separately obtained, signed vendor MSI. The 279 available independent labels include registrations outside the match set. Every previously matched registration retained the same identity. The nine new .NET runtime identities contributed zero additional matches on this image. The separate controlled installation study still matched 230/491, with all 200 sampled labels correct. [Signed registration evidence](../README.md) · [Expanded native labels](labels.json.gz) · [Deterministic native report](report.json.gz) · [Controlled installer cohort](../../pilot/winget-installation-validation/extended/two-checks-held-out)

The two unresolved registrations fall outside this reference cohort. The Kits Configuration Installer registration uses a ProductCode absent from the surveyed ledgers. The Visual Studio ledger contains an exact ProductCode for the Microsoft UniversalWindowsPlatform SDK registration, but its 4,608,000-byte MSI exceeded the survey's 1 MiB Visual Studio reference limit.

## Reproduce the result

Definitions and the source-field labeller were frozen in `186bfa827769f6c277c24c2c848af1e518c0f8b6` before scoring. Build the [original strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3). Its original Mac executable has SHA-256 `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. Run the replay from a checkout containing the archived result.

```sh
git worktree add --detach /tmp/catalogue-0.3.1 186bfa827769f6c277c24c2c848af1e518c0f8b6
git worktree add --detach /tmp/catalogue-0.3.0 3db0357068ec406537f68b84e2e467d68ff87184
python3 registration-fields/retrospective/verify.py /tmp/catalogue-0.3.1 /tmp/catalogue-0.3.0 /path/to/palisade-server
```

The canonical compiled 0.3.1 catalogue SHA-256 is `f2e5fc5e9e7dd921c631037b4c68db53539c3eba397bcf6dc93944fc69b0fcee`. The decompressed independent labels hash to `32c30e3698176513cda9b656b95e217e7542f6c82608e7bdb725281453e350a3` and the full scored report to `65c75a3a4616abd0f4b4d7bb17b3d9ac392a8c0c3d988d8f85bb5ded8f5e46ac`.
