# Windows SDK replay on the published Windows Server image

The expanded catalogue and independent registration labeller were frozen at `3db0357068ec406537f68b84e2e467d68ff87184` before this replay. The input is the same Windows Server 2022 image used for the published 0.2.0 pilot. This measures the change on that image. There was no new Windows installation or collection. [Original observed inventory and report](../../pilot/native/held-out-windows-2022) · [SDK evidence and exclusions](../README.md)

| Result | Frozen 0.2.0 | Expanded 0.3.0 |
|---|---:|---:|
| Installed application or component registrations | 707 | 707 |
| Distinct registrations matched | 113 (15.98%) | 272 (38.47%) |
| Ambiguous matches | 0 | 0 |
| Correct / unresolved / contradictory in the deterministic sample | 108 / 5 / 0 | 193 / 7 / 0 |
| Sample size | 113 | 200 |

All 113 previously matched registrations retained their identities. The 159 additional matches include 150 corroborated by exact registered ProductCode, version and publisher against separate signed Microsoft setup manifests. Across all 272 matches, 258 have corroboration and 14 remain unresolved. The evaluator returned `passed: false`. Reaching 70% on this denominator requires 495 matches, another 223. The separate controlled two-check installer cohort still matched 230 of 491, with all 200 sampled predictions confirmed across 39 products. [Expanded labels](expanded-labels.json.gz) · [Expanded report](expanded-report.json.gz) · [Controlled installer cohort](../../pilot/winget-installation-validation/extended/two-checks-held-out)

## Reproduce the native score

Build the [original strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3). The Mac executable used for this replay had SHA-256 `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. The canonical compiled 0.3.0 catalogue, including its trailing newline, had SHA-256 `5db57a4f0825d4b4301ac3dbf787338476f8c4851a92a5f206977aded5cf1e17`.

From a checkout containing this report, point the verifier to a separate checkout or worktree of the frozen 0.3.0 data. It regenerates the independent labels, compares the complete evaluator output and checks every matched registration in batches smaller than the 200-match sample cap.

```sh
git worktree add --detach /tmp/catalogue-0.3.0 3db0357068ec406537f68b84e2e467d68ff87184
python3 windows-sdk/retrospective/verify.py /tmp/catalogue-0.3.0 /path/to/palisade-server
```
