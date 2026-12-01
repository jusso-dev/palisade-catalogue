# Prospective Windows Server 2022 registration pilot

This protocol selects one new stock GitHub-hosted image and evaluates the frozen 0.6.0 catalogue against independently labelled Windows registrations. It was prepared after the retrospective 506/707 result. The reference code, source facts, cohort gate, sampling rule and acceptance criteria are committed before dispatch. The canonical catalogue SHA-256 is `58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84` from definitions `9d821ff71c7634c3582b3b4acfeb5e5887ea1200`. [Historical result](../../../windows-server-kits/retrospective/README.md)

## One preselected capture

Dispatch the existing **Collect held-out Windows inventory** workflow once against the published protocol ref; its required `catalogue_commit` input must equal that ref's exact Git SHA. Use the first attempt of that dispatch. The workflow builds the pinned inspector separately and reads registrations on a stock `windows-2022` job. The observation job supplies its GitHub image identifier. All original artefacts, including an ineligible result or below-threshold score, belong to this dispatch. [Existing workflow](../../../.github/workflows/held-out-windows.yml)

Before opening inventory rows or a matching image software report, use the provenance gate. The device must be `gha/win22/<image-version>/x64`. Its date and release number must be newer than `20261123.376`; a different patch of the same release is ineligible. The previously studied Server 2025 and Windows 11 ARM64 images are outside the selected platform. A duplicate image or an acquisition failure ends this attempt, with its reason recorded. Verification binds the source commit, first attempt, collector and downloaded inspector fingerprints, original inventory hash, public-anchor count, device identity and registration count. The operator must retain the GitHub run/job URLs and check that they identify the first dispatch of this protocol. [Prior image provenance](../held-out-windows-2022/provenance.json)

The population consists of **all distinct registrations emitted on that one device**. Keep every uninstall and AppX registration, including unnamed rows, system components, frameworks, and registrations without file evidence. The collector's linked MSI or declared AppX executable supplies the prediction's original file identity. No signature-field enrichment, new machine, subgroup filtering or replacement collection enters the primary score.

## Independent references

The preparation step labels **every registration before matching**. It reads registration fields and frozen external release facts. Its label function receives no predicted ID, UpgradeCode, content hash from the observed file, or sample rank. Each independent candidate carries its named release source, SHA-256 and catalogue identity. The following rules are fixed.

1. For a Windows Installer registration, require exact registered ProductCode, display version and product title against the corresponding signed MSI properties in the frozen Microsoft or PSF releases. If any matching release supplies its signed Manufacturer, the observed publisher must agree. A unique signed three-field match may serve when no release with that tuple records Manufacturer. The reference ledger exposes whether Manufacturer was available. ProductCode, publisher and title ignore only surrounding whitespace and differences of case; version equality is exact.
2. For WinGet ARP references, require exact ProductCode, title, version and publisher in an original pinned installer manifest's explicit AppsAndFeaturesEntries. Its packaging must match the native registration. MSI/WiX records apply to Windows Installer rows; Burn/EXE/Inno/Nullsoft records apply to non-MSI rows. The 191 original WinGet manifests were hash-verified before dispatch and yielded 18 complete typed tuples. Each fixed tuple retains its source URL and manifest digest. [Preregistered WinGet references](winget-arp.jsonl)
3. For AppX, require exact package family name and matching registered publisher DN fingerprint against an independently signed package release.
4. Agreeing candidates supply one reference. Different canonical IDs for the same registration produce an unresolved conflict; absence of a qualifying reference produces an unknown. Both retain the original registration and all source candidates for audit. Reporter names, package-family membership and executable display strings alone supply no ground truth. For the earlier .NET dispute, a child MSI and its outer setup have distinct independently signed ProductCodes and registered versions. [Signed scope evidence](../../../dotnet-visual-studio/adjudication/README.md)

Checkpoint the generated labels, per-registration source records and their SHA-256 values before running the matcher. Keep this committed protocol, artefacts and first score intact if later evidence permits a separate adjudication.

## Sampling and decision

The original strict evaluator is pinned to Palisade `5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3`. For each registration it unions all matching identities across its original related files. Exactly one identity counts as matched. Multiple identities count as ambiguous. Among uniquely matched registrations it takes up to 200 lowest SHA-256 ranks of UTF-8 `palisade-pilot-v1`, a NUL byte, device ID, a NUL byte, and registration ID. Reference availability cannot affect rank. The primary test passes only if coverage is at least 70% on the entire device and all 200 selected cases have confirming independent labels. Report unknowns, conflicting references, ambiguities, full matched-population counts and the strict pass value. One GitHub image represents one environment. [Pinned evaluator and sampling implementation](https://github.com/jusso-dev/palisade/blob/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3/crates/palisade-server/src/catalogue/pilot.rs)

## Run the two phases

Use a clean checkout at the published dispatch SHA, the downloaded `pinned-inspector` and `held-out-windows-inventory` artefacts from the selected run, and Python 3.11 or newer. The two evaluation commands operate locally. The original macOS strict evaluator has SHA-256 `505ef8a7e69ab55c0434ec403dcc9e41f6e88793cec7e0dd5d2173c2621d40c6`.

```sh
python3 pilot/native/prospective-0.6/prepare.py capture/inventory.jsonl capture/provenance.json pinned-inspector /tmp/prospective-prepared --run-id RUN_ID
# Retain prepared.json and its label digest independently before scoring.
python3 pilot/native/prospective-0.6/score.py /tmp/prospective-prepared LABELS_SHA256 /path/to/palisade-server /tmp/prospective-score
```

For offline protocol controls run `python3 pilot/native/prospective-0.6/test_protocol.py`. The optional `winget.py` verifier rechecks the precomputed typed reference ledger against the 191 source digests; it uses PyYAML. The primary preparation and score use only the Python standard library. Original measurements and code carry the [CC0 dedication](../../../LICENSE); the frozen WinGet registration facts retain the [WinGet MIT notice](../../../LICENSES/WinGet-MIT.txt).
