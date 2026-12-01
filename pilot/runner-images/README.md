# Published Windows runner inventory pilot

Two GitHub-hosted Windows images contribute **296 observed image/tool/version pairs**. Palisade catalogue 0.1.0 matched six. Independent software reports confirm all six matches. This gives **2.03% observed coverage**, **6/6 correct among the matched pairs**, and a failed acceptance test. The target is at least 70% coverage and 200 labelled matches with no false matches.

| Scope | Windows Server 2022 | Windows Server 2025 | Matches | Coverage |
| --- | ---: | ---: | ---: | ---: |
| Published tool cohort | 153 | 143 | 6/296 | 2.03% |
| Cached-tool subset | 19 | 16 | 6/35 | 17.14% |

All six matches are Python 3.12.10, 3.14.10 and 3.15.2, once on each image. Every corresponding installer SHA-256 appears in the public image SPDX file list under that exact interpreter version's x64 installation directory. Re-inspecting the byte-identical vendor release recorded in the catalogue produced each supplied file identity. The independent installation labels came from the version lists in the runner release reports. These six matches cover three products on two related development images.

## Files

- [Reported tool/version inventory](reported-tools.csv) retains every row in scope, its image, source section and an immutable source line. Forty-four observations have a sourced mapping to a catalogue ID. The remaining observations retain their place in the denominator.
- [Observed hash receipts](hash-receipts.json) contain all six matching paths, hashes, report lines and product IDs. The [full inventory](all/inventory.json), [reference labels](all/labels.json) and [result](all/report.json) are direct inputs and output of the Palisade pilot command.
- [Cached-tool inventory](cache/inventory.json), [labels](cache/labels.json) and [result](cache/report.json) capture the cached-tool subset. Its six matches are already counted in the full cohort.
- [Visual Studio component IDs](visual-studio-components.csv) record a separate complete report table containing 229 and 222 observed workload, component or extension IDs with versions. Those records describe parts of one Visual Studio installation and do not enter the application denominator.

## Cohort and reproduction

1. Use the two immutable software reports. Retain every direct bullet under Language and Runtime, Package Management, Project Management, Tools, CLI Tools, Rust Tools, Browsers and Drivers, Database tools, .NET Core Tools and PowerShell Tools. Retain every version in the Cached Tools subsections. Expand each comma-separated list of installed versions, including the .NET runtimes and SDK. Count one tool/version on each image, merging exact repeats between the default and cached installations. Treat “Node.js” and “Node” as the same tool. Include reported components and unresolved items. This measures the documented tooling cohort. It does not measure the full registry inventory of either machine. [Windows 2022 software report](https://github.com/actions/runner-images/blob/2de05d9dcc9c5a9f28c8810d78f80e8f3d717e57/images/windows/Windows2022-Readme.md) · [Windows 2025 software report](https://github.com/actions/runner-images/blob/7be42daa38b7dc5342b0f323877078bb205d3803/images/windows/Windows2025-Readme.md)
2. Download each release's SPDX archive. The Windows 2022 ZIP has SHA-256 `394eef5810a9ef0e06284fea4fb6289b4b53731b9067b6b87c2626f54e79bce9`. The Windows 2025 ZIP has SHA-256 `3ab1178c4d094ff3b6cf42290701e368f4bfd874edcacd05d32374f38779fe86`. Search all 256,259 and 185,052 SPDX file records, respectively, for the 191 vendor artefact hashes in the frozen ledger. The matching files were under `hostedtoolcache/windows/Python/<version>/x64/`. Require the directory version and the report's installed interpreter version to agree. [Windows 2022 release assets](https://github.com/actions/runner-images/releases/tag/win22%2F20261123.376) · [Windows 2025 release assets](https://github.com/actions/runner-images/releases/tag/win25%2F20261124.341) · [Frozen vendor ledger](https://github.com/jusso-dev/palisade-catalogue/blob/471ea4b990b821ea345828f5161eaacf07c475f1/evidence.jsonl)
3. Obtain each matching installer from the ledger and verify its byte-for-byte SHA-256 before inspection. Run the offline Palisade file verifier on those bytes. The pilot input retains the computed content type, SHA-256, verified signer and leaf TBS digest, signed product name and recorded version. Unmatched observations have empty file lists.
4. With the 0.1.0 source checked out separately, run the commands below. An exit status of 1 and a JSON result containing `"passed": false` reproduce the measured failure.

```sh
palisade-server catalogue pilot /path/to/catalogue-0.1.0 all/inventory.json all/labels.json
palisade-server catalogue pilot /path/to/catalogue-0.1.0 cache/inventory.json cache/labels.json
```

The SPDX archives declare CC0-1.0 as their data licence. Source-report facts retain the [GitHub runner-images MIT notice](../../LICENSES/Runner-Images-MIT.txt). Original measurements and labels use the [catalogue CC0 dedication](../../LICENSE). The source images and reports are dated November 2026. Their results do not establish production-fleet precision.
