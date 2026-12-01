# Which .NET registration did Windows observe?

All three disputed Windows Server 2022 rows identify a **child MSI registration**. Each original observed file is byte-identical to one separately signed MSI embedded in the official Microsoft .NET setup bundle. The registry ProductCode, version, title and Manufacturer also agree. The original WinGet label names the package family that distributes that component. WinGet's own installer manifest gives that bundle a different ProductCode and display version, both independently confirmed in the setup's signed registration. The original collector cannot establish how the component reached this host. [Original disagreement references](../retrospective/held-out-windows-2022/reference-conflicts.json.gz) · [Complete signed measurements](results.json)

| Registered component | Windows and signed MSI ProductCode | Windows and signed MSI version | WinGet and signed bundle ProductCode | Signed bundle version |
| --- | --- | --- | --- | --- |
| .NET Runtime 8.0.34 x86 | `14F529A6-34A5-47AD-BE39-9FF79FB5E94F` | 64.136.61665 | `A592AEA8-949E-49D6-8336-3C21D1E0670E` | 8.0.34.36622 |
| .NET Runtime 9.0.23 x64 | `9FA4387B-5C6D-4E93-9183-8182ED8A7B67` | 72.92.61664 | `E78317C7-7063-4845-9B5F-7220851B2610` | 9.0.23.36622 |
| .NET Runtime 9.0.23 x86 | `26486247-1655-421E-8657-945FEB224108` | 72.92.61664 | `DAB5AFDD-F340-4E5F-B97A-D96E725BC480` | 9.0.23.36622 |

The fixed-denominator evaluation counts Windows software and component registrations. The child MSI identity describes that unit. A product-family view can group the same component under the runtime package. The preserved 0.5.0 result is **433/707 with 198/200 sampled IDs agreeing**. Two other native matches still lack independent reference labels. The same source check identified the one disputed registration on each older development image. [Scored evidence and original labels](../retrospective/README.md)

## Sources and selection

After the score was frozen at `f62f2ee19066eb71654f4e7d3ed819c089ef56d8`, the dispute ledger identified the two WinGet package IDs. The investigation included every public x86, x64 and ARM64 Burn setup in their originally pinned 8.0.34 and 9.0.23 WinGet manifests. The six setups totalled 168,280,064 bytes. Each complete file matched the WinGet SHA-256 and the independently pinned .NET release SHA-512. All six Microsoft .NET setup signatures, six signed bundle registrations and 18 embedded MSI signatures were verified against Microsoft's public root. The embedded manifests bind each file by size and digest and declare each child's ProductCode, version and related UpgradeCode. Factual receipts contain both candidates and the exact observed identifiers. [Pinned release manifests, URLs and digests](sources.json) · [Registration receipts](results.json)

The comparison requires an exact native ProductCode, version, title and publisher plus the original observed MSI file SHA-256. It checks both candidate scopes for every recorded disagreement. A nonunique child or a matching bundle registration would leave the scope unresolved. This adjudication produces a separate evidence record and leaves the historical score and labels intact.

To reproduce all source and signature checks, use Python 3.11 or newer with PyYAML, Palisade's file identity inspector, cabextract and a directory containing the independently obtained Microsoft public signing root. The verifier downloads pinned data and reads the setup archives without executing them. [Microsoft public signing root](https://www.microsoft.com/pki/certs/MicRooCerAut2011_2011_03_22.crt)

```sh
python3 dotnet-visual-studio/adjudication/verify.py /tmp/dotnet-setup-adjudication --download \
  --pal /path/to/pal --anchors public-roots --cabextract /path/to/cabextract
```

Original measurements carry the catalogue's [CC0 dedication](../../LICENSE). Microsoft retains the rights to its software and trademarks. Reused WinGet metadata retains the [WinGet MIT notice](../../LICENSES/WinGet-MIT.txt).
