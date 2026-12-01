# Native Windows pilot

Palisade evaluated **707 native software and component registrations** on the fresh GitHub-hosted Windows Server 2022 image `20261123.376.1`. The frozen v0.2.0 catalogue matched **113/707 (15.98%)**. Of 113 sampled matches, 108 had confirming independent references, 5 had unresolved references and 0 had a contradictory reference. The acceptance criterion requires at least 70% coverage and a zero-error, fully labelled sample of 200 matches on the pilot. The strict evaluator reported `passed=false`. [Full observed inventory](held-out-windows-2022/observations.jsonl.gz) · [Independent labels](held-out-windows-2022/labels.json.gz) · [Scored sample](held-out-windows-2022/report.json.gz) · [Provenance and hashes](held-out-windows-2022/provenance.json)

| Observed group | Registrations | Catalogue matches | Independent labels |
| --- | ---: | ---: | ---: |
| Named top-level uninstall registrations | 71 | 16 | 20 |
| Unnamed top-level uninstall registrations | 13 | 0 | 0 |
| Component, child or update uninstall registrations | 591 | 97 | 97 |
| Non-framework AppX packages | 30 | 0 | 0 |
| AppX frameworks | 2 | 0 | 0 |

The source contains 675 uninstall registrations and 32 installed AppX main or framework registrations. It counts 14 unnamed uninstall entries and 591 rows explicitly marked as system components. The table partitions all registrations. A row can represent a shared component, and some software has no registration in the collected sources. One installation can own several components. The collector linked only cached MSI files from native installation records and executables declared by installed AppX manifests. The complete catalogue-independent reference set labels 117 registrations. [Field-level group results](held-out-windows-2022/strata.json)

The [catalogue](https://github.com/jusso-dev/palisade-catalogue/tree/bd0dee7b664e6b52849c020b2141a4c97959ac96) was frozen before dispatch. A separate build runner produced the immutable [Palisade inspector and collector](https://github.com/jusso-dev/palisade/tree/bff4340dd18228556f3eca5b5694ad00e107a8ea). A second stock runner exported its public trust anchors and captured registrations and file identities. The [strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3) requires the dedicated MSI signature-valid field. The reference labels use independent WinGet registration mappings, signed vendor release properties or the runner software-release report. The image version and architectural profile identify the image. Another job on the same image would duplicate it. [Hosted observation job](https://github.com/jusso-dev/palisade-catalogue/actions/runs/46620375691/job/142557386131) · [Official installed-software release report](https://github.com/actions/runner-images/blob/2de05d9dcc9c5a9f28c8810d78f80e8f3d717e57/images/windows/Windows2022-Readme.md)

To reproduce the score offline, decompress `evaluator-inventory.json.gz` and `labels.json.gz` from the held-out directory. Run `palisade-server catalogue pilot <frozen-catalogue-directory> evaluator-inventory.json labels.json`. From this directory, `python3 verify.py` checks the archived file digests, whole-image registration totals and sampled labels. To verify each registration group in the table, run `python3 strata.py held-out-windows-2022 <frozen-catalogue-directory> --evaluator <palisade-server> --check`. This recomputes every count and compares it with `strata.json`.

The earlier development captures contain 505 Windows Server x64 and 630 Windows 11 ARM64 registrations. Their legacy collector omitted the dedicated MSI signature flag, so the strict evaluator matched one application per image. Their preliminary reports serve as diagnostics. [Development captures and their limitations](development/README.md)

The separate [controlled installation-validation study](../winget-installation-validation/README.md) measures targeted releases identified independently by Microsoft’s Windows install checks. Neither its precision sample nor repeat test configurations change the fresh image’s coverage denominator.

Original measurements are available under [CC0](../../LICENSE). Reused WinGet metadata and GitHub runner-image metadata retain their [WinGet MIT notice](../../LICENSES/WinGet-MIT.txt) and [runner-images MIT notice](../../LICENSES/Runner-Images-MIT.txt).
