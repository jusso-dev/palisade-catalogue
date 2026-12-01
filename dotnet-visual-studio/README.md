# .NET installer components in Visual Studio 2022

Catalogue 0.5.0 adds 217 unassessed .NET installer identities from 218 separately signed Microsoft Windows Installer files. Each rule requires an explicitly verified installer signature with publisher `.NET` and the exact signed UpgradeCode. [Installer ledger](installers.jsonl) · [Survey totals](sources.json)

## Release selection

Previously published Windows inventories showed a concentration of unmatched Microsoft components whose certificate subject is `.NET`. The earlier Visual Studio survey required a Microsoft Corporation certificate subject. The new survey selected the .NET signer from Microsoft's pinned Visual Studio 2022 release 17.14.45, build 17.14.37906.3. It included every neutral-language or English MSI for x86 or x64 with that declared signer, a content-addressed Microsoft CDN URL and both advertised and actual sizes up to 32 MiB. The measured total for the 218 eligible files was 1,839,976,448 bytes, within the 2 GiB download budget. The prospective release rule uses the vendor snapshot alone. Comparisons to the existing Windows images are retrospective. [Original source fingerprints and URL](../visual-studio/sources.json) · [Microsoft Visual Studio release history](https://learn.microsoft.com/en-us/visualstudio/releases/2022/release-history)

The discovery snapshot locates candidate files. Its whole-file digest differs from the original channel advertisement. An individual payload qualified only when its complete measured SHA-256 agreed with both the discovery field and the official CDN path. For 130 of the 218 files, the observed length differed from the length in the discovery JSON. The HTTP content length and complete downloaded size agreed. Both lengths are recorded, including cases with equal lengths. All 218 original MSI files passed the hash and signature checks. The preceding catalogue evaluated every original vendor file separately. Its existing signed-product rule already identified the x64 .NET 8 runtime MSI, so that release retains its existing identity. The remaining 217 releases have distinct new identities. [Existing identity proof](existing-identities.jsonl)

The trusted signing identity was `CN=.NET, O=Microsoft Corporation, L=Redmond, S=Washington, C=US`. The SHA-256 of the independently obtained Microsoft Root Certificate Authority 2011 was `847df6a78497943f27fc72eb93f9a637320a02b561d0a91b09e87a7807ed7c61`. Each MSI's signed ProductCode, UpgradeCode and version matched the vendor discovery fields. Its signed product name and Microsoft Corporation Manufacturer supply the independent registration label. The labeller compares the observed uninstall registration's ProductCode, display version, name and publisher to these four signed MSI properties. When an existing independent label differs from the signed registration, the scorer retains the original label and writes both sources to the disagreement ledger. It counts any resulting prediction mismatch. [Microsoft public signing root](https://www.microsoft.com/pki/certs/MicRooCerAut2011_2011_03_22.crt) · [Registration labeller](registrations.py)

## Reproduction

Download the Visual Studio 2022 discovery JSON at the URL in the source fingerprints above. Use Python 3.11 or later, Palisade's file identity inspector and an independently obtained directory of public signing roots. The survey checks and records every eligible file without running vendor code.

```sh
python3 dotnet-visual-studio/survey.py VisualStudio.vsman /tmp/dotnet-msi-survey \
  --pal /path/to/pal --anchors public-roots
python3 dotnet-visual-studio/existing.py /tmp/catalogue-0.4.0 /tmp/dotnet-msi-survey \
  --evaluator /path/to/palisade-server --pal /path/to/pal --anchors public-roots
python3 verify-release.py MSI_SHA256 /tmp/dotnet-msi-survey/MSI_SHA256.msi \
  --evidence dotnet-visual-studio/installers.jsonl --pal /path/to/pal --anchors public-roots
```

The release ledger contains original factual measurements under the catalogue's [CC0 dedication](../LICENSE). Microsoft retains the rights to its software, manifests and trademarks.
