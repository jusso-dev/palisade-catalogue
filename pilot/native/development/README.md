# Development Windows images

Two disposable GitHub-hosted Windows jobs collected 1,135 distinct Windows software registrations. The captures predate the v0.2.0 component freeze. They serve as development evidence. One image is Windows Server 2025 with Visual Studio 2026 x64. The other is Windows 11 with Visual Studio 2026 ARM64.

| Observed registration | Server 2025 x64 | Windows 11 ARM64 |
| --- | ---: | ---: |
| Windows uninstall registrations | 457 | 509 |
| Installed AppX main or framework packages | 48 | 121 |
| Total observed registrations | 505 | 630 |
| Windows system components within uninstall registrations | 382 | 441 |
| Frameworks within AppX registrations | 8 | 29 |
| Unnamed uninstall registrations | 17 | 17 |
| Rows with a registered MSI or manifest-declared executable identity | 444 | 539 |
| Independent labels for the 0.2.0 catalogue | 91 | 89 |
| Confirmed matches using strict 0.2.0 evaluator | 1 | 1 |

The [x64 registration groups](x64/strata.json) and [ARM64 registration groups](arm64/strata.json) break out named top-level uninstall registrations, components, unspecified names, AppX frameworks and other AppX packages. Each registration appears in exactly one group.

These native reads cover machine-wide and current-user uninstall registrations across both registry views and installed AppX main and framework packages. One installation can register several shared components. Runner tools without a registration and other users’ private uninstall registrations fall outside this denominator. Matching allows only a registered cached MSI or a manifest-declared application executable. Uninstall commands and loose display-icon file associations do not establish application identity.

The legacy collector recorded native Windows signature verdicts and Palisade trusted signing records, but omitted the MSI-specific signature-valid flag from its exported fileid records. The [strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3) consequently confirms one match per image. Both have independent labels. A preliminary 0.2.0 evaluation accepted 88 x64 and 77 ARM64 registrations. Of those 165 candidates, 157 have corroborating labels, eight are unresolved, and all 165 have a related native Windows valid signature and Palisade trusted signer. The preliminary scores are diagnostic only. The two reports for 0.1.0 record 11 and eight preliminary candidates, or one each with the strict evaluator.

The x64 job returned an inherited process exit code after writing all 505 registrations and 480 file observations. The published header and row counts agree. The ARM64 job wrote 630 registrations and 578 file observations. Each provenance JSON records the original native capture SHA-256 and verified decompression hashes for every published file. Native file values are unchanged. The canonical job URLs preserve the operating system, architecture and image version. [x64 collection](https://github.com/jusso-dev/palisade/actions/runs/46607389974/job/142505896335) · [ARM64 collection](https://github.com/jusso-dev/palisade/actions/runs/46607389974/job/142505896571)

The two `observations.jsonl.gz` files contain native acquisition records. The evaluator consumes the decompressed `evaluator-inventory.json.gz` and `labels.json.gz`. Reference ledgers record the WinGet index lookup, archived WinGet manifest ARP metadata and immutable GitHub runner software reports used for the label. [Visual Studio’s separately downloaded signed releases](../../../visual-studio/README.md) supply independent ProductCode or title/version corroboration. An absent source label stays unresolved. The two data sets refer to host images, with one observation per distinct software or component registration on each host.

Original acquisition results and code carry the project’s [CC0 dedication](../../../LICENSE). Reused WinGet metadata uses the [Microsoft MIT notice](../../../LICENSES/WinGet-MIT.txt). GitHub runner software metadata uses the [runner-images MIT notice](../../../LICENSES/Runner-Images-MIT.txt). No executable, vendor installer, certificate, username, command line or absolute filesystem path is present in the native captures.
