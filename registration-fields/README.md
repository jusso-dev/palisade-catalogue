# Independent Windows Installer registration fields

Windows Installer registrations expose ProductCode, DisplayVersion, DisplayName and publisher. The released MSI supplies corresponding ProductCode, ProductVersion, ProductName and Manufacturer properties. Manufacturer can differ from the certificate's signing name. The labeller requires an exact agreement on all four properties with a vendor release identifying a single entry. It normalises surrounding whitespace and case for text and GUIDs. Version equality is exact. A conflict with an existing label stops the check.

The survey took every published Windows SDK component MSI in the 0.3.0 ledger (282) and every existing Visual Studio component MSI up to 1 MiB (240). Each download had to match its original SHA-256 and byte count, the recorded signing certificate and the dedicated MSI signature check. The 522 files total 216,715,264 bytes. Their signed Manufacturer fields contained `Microsoft Corporation` (484), `Microsoft` (34) and `Microsoft Corporations` (4). Each spelling applies only to the particular MSI whose signed table contains it. The matcher uses the observed valid installer signature and UpgradeCode. Independent labelling uses the four registration fields above and a release file obtained from Microsoft. It also accepts verified records from the separately surveyed .NET runtime setup manifests and MSIs. [Measured MSI manufacturer by release SHA-256](manufacturers.json) · [Windows SDK ledger](../windows-sdk/installers.jsonl) · [Visual Studio ledger](../visual-studio/installers.jsonl) · [.NET runtime evidence](../dotnet-runtime/README.md)

To replay one measurement, download the MSI at its URL in the relevant ledger and supply a directory of public Windows signing roots.

```sh
python3 verify-release.py MSI_SHA256 component.msi --evidence windows-sdk/installers.jsonl \
  --manufacturers registration-fields/manufacturers.json --pal /path/to/pal --anchors public-roots
```

To derive labels, supply the collector's registration JSON Lines and any previous source labels. The labeller accepts gzip-compressed inputs.

```sh
python3 registration-fields/label_registrations.py observations.jsonl.gz labels.json \
  --labels existing-labels.json.gz
```

The original measurements and verification code carry the [CC0 dedication](../LICENSE). Vendor software remains at its source.
