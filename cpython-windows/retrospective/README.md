# CPython registration replay

Catalogue 0.4.0 identifies **355 of 707 observed registrations (50.21%)** on the archived Windows Server 2022 image. All 272 prior matches retained their identity. The 83 additional registrations have independently corroborated CPython labels. The deterministic 200-match sample has 200 confirming labels and zero contradictory or unresolved labels. Across all 355 matches, 353 have confirming labels and two remain unresolved. The strict evaluator returns `passed: false`. The 70% target requires 495 matches on this image, leaving 140. [Previous 0.3.1 result](../../registration-fields/retrospective/README.md) · [Original capture and collection job](../../pilot/native/README.md) · [Full replay counts and digests](results.json)

| Archived host | Original registrations | 0.3.1 original matches | 0.4.0 original matches | Missing signature flags independently corroborated | 0.4.0 matches after corroboration | All matches confirmed / unresolved |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows Server 2022 x64 | 707 | 272 | 355 | 0 | 355 | 353 / 2 |
| Windows Server 2025 x64, development | 505 | 1 | 1 | 42 | 43 | 43 / 0 |
| Windows 11 ARM64, development | 630 | 1 | 1 | 33 | 34 | 34 / 0 |

The hosts predate the PSF vendor survey. Development captures helped select CPython for investigation. The survey included every traditional Windows installer architecture for a vendor-defined set of releases. The 154 new component identities, original setup and MSI receipts, and independent ARP labeller were frozen together at `dee554bb552beb190554b961759c58a89a55380a` before scoring. These are retrospective results. [Vendor release selection and signed evidence](../README.md) · [Original development captures and collection jobs](../../pilot/native/development/README.md)

The original Server 2022 inventory contains the dedicated MSI signature flag. The strict evaluator consumed the same observed fields throughout. Its 362 reference labels include registrations outside the match set. The two unresolved Microsoft registrations are the Kits Configuration Installer and Microsoft UniversalWindowsPlatform SDK documented in the earlier replay. [Independent labels](held-out-windows-2022/labels.json.gz) · [Deterministic 200-match report](held-out-windows-2022/report.json.gz) · [Earlier unresolved evidence](../../registration-fields/retrospective/README.md)

The earlier development collector omitted the dedicated MSI signature flag. The derived replays fill a missing flag only when the capture records the exact SHA-256 of a separately inspected signed MSI and agrees on publisher, leaf-certificate TBS fingerprint, ProductCode, UpgradeCode, name and version. The original captures remain available with their original fields. Each replay preserves every registration and its order. The separate controlled installation-validation study still finds 230/491 matches, with 200/200 labels confirmed in its own sample. [Server 2025 sample](development/x64/report.json.gz) · [Windows 11 ARM64 sample](development/arm64/report.json.gz) · [Controlled installation study](../../pilot/winget-installation-validation/extended/two-checks-held-out)

## Reproduction

Use Python 3.11 or newer and the original strict evaluator from Palisade commit `5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3`. The archived macOS evaluator executable has SHA-256 `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`. The compiled 0.4.0 catalogue has SHA-256 `b1d3d464dbfa951243e0a261e6b605237fa8c74c273f612862ce173677aca5ad`. [Evaluator source](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3)

```sh
git worktree add --detach /tmp/catalogue-0.4.0 dee554bb552beb190554b961759c58a89a55380a
git worktree add --detach /tmp/catalogue-0.3.1 328b324681d3cb187f185ba93747afd06562547b
python3 cpython-windows/retrospective/test_registration_evidence.py
python3 cpython-windows/retrospective/verify.py /tmp/catalogue-0.4.0 /tmp/catalogue-0.3.1 /path/to/palisade-server
```

The verifier checks the original compressed acquisition and inventory hashes, regenerates labels and derived fields, reproduces the exact published report bytes, and compares every matched identity with the previous catalogue. All three original registration denominators and row order are checked. The source captures, release measurements and replay outputs retain their documented licences. [Dataset licences](../../README.md#licences)
