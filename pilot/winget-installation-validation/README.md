# WinGet installation-validation cases

Microsoft’s Windows Package Manager validation service tests submitted installers in temporary Windows environments. It publishes the installer architecture, scope and type plus the post-installation registration fields that matched the submitted package. The test reports identify each targeted setup. Software unrelated to that test is outside its published inventory. These cases measure classifier precision on real, independently identified installations. Whole-image coverage is measured by the [native Windows pilot](../native/development/README.md). [Microsoft validation procedure](https://github.com/microsoft/winget-pkgs/blob/master/doc/Validation.md)

## Extended survey snapshot

A broader survey registered all 191 original WinGet catalogue families and up to 15 merged submissions per family over one year. This intermediate snapshot contains **200 independently labelled matches** from release files excluded from the catalogue seed bytes. The strict evaluator reported zero false matches in its deterministic sample. The source survey and remaining file replays are in progress. The [downloadable 200-case sample](extended/held-out-bytes/labelled-sample-200.jsonl.gz) contains each predicted catalogue ID, independent reference label, installer SHA-256 and immutable source links. The [snapshot counts and integrity digests](extended/held-out-bytes/summary.json) retain all pending and unavailable observations. These are targeted validation cases. Independently collected complete Windows images have their own denominators.

## Initial survey

The first [sampling protocol](initial/winget-validations-protocol.json) named 24 software families and a five-month interval before matching. It selected 115 merged submissions. Across these submissions, 143 positive per-setup receipts represented 127 distinct installer digests. Palisade inspected 118 original release files after their SHA-256 matched the immutable WinGet installer manifests. Nine files were unavailable or had different bytes. Those nine observations remain in the denominator.

| Precision cohort | Observed distinct test installers | Catalogue matches | Labelled matches | False matches |
| --- | ---: | ---: | ---: | ---: |
| All positive, uniquely linked post-installation receipts | 127 | 84 | 84 | 0 |
| After excluding bytes used in the catalogue seeds | 112 | 69 | 69 | 0 |
| New bytes with a second exact-hash, completed installation receipt | 87 | 47 | 47 | 0 |

The 112 independent release cases cover 11 product families and 39 validation check runs. The 69 matches cover seven product families. A validation check can cover multiple installer configurations. The service does not publish a count of distinct physical devices. The three rows overlap. A digest enters once per cohort despite repeat submissions. The matched sample consists of all matches when fewer than 200 exist. Release-specific failures remain visible in the receipts.

## Evidence

Each compressed receipts file connects the pull request head, original Git blob, official checker ID and report digest, setup, matching ARP fields, published installer digest, catalogue training-byte status and file replay outcome. URLs for the installer files can be recovered from the pinned manifests. In the strongest subset, step 08 independently reports a completed operation with the same SHA-256, URL, architecture, scope, locale and installer type. Step 09 then reports matching ARP fields on the installed system. A generic green check or an empty metadata report supplies no label. [Installation verification example](https://github.com/microsoft/winget-pkgs/runs/139564021766) · [Associated post-installation verification](https://github.com/microsoft/winget-pkgs/runs/139564025157)

To check a receipt, install PyYAML and run the command below. The verifier fetches the official check run and immutable manifest, recalculates their recorded hashes and rechecks the reported registration fields. The two-check cohort also requires the separate installation receipt.

```sh
python3 verify-case.py 024a2afbc59a145081e3c68fa8c916fc130de30e8782f5b897e05946182c1199 \
  --receipts initial/two-checks-held-out/receipts.jsonl.gz
```

For offline scoring, decompress any cohort’s inventory and labels. Run the [strict evaluator](https://github.com/jusso-dev/palisade/commit/5b1e6f2a2644ffe4cfc9c49ca3c9379f00489aa3) against the [frozen catalogue](https://github.com/jusso-dev/palisade-catalogue/tree/bd0dee7b664e6b52849c020b2141a4c97959ac96). Each summary contains compressed and decompressed artifact SHA-256 values. All installer binaries remain with their vendors.

Original derived observations carry the [CC0 dedication](../../LICENSE). Reused WinGet manifest metadata retains the [Microsoft MIT notice](../../LICENSES/WinGet-MIT.txt). The receipts link to primary-source Microsoft validation reports and retain independently extracted facts.
