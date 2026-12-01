# CPython for Windows

Reviewed 1 December 2026. Each entry identifies an x64 setup executable by its signed product name and certificate. The capability and business ratings describe the CPython distribution it installs. Evidence of execution or installation comes from the device inventory.

| Python release | Windows PE ProductVersion | Upstream branch | Risk / 10 | Business / 10 |
|---|---|---|---:|---:|
| 3.8.10 | 3.8.10150.0 | End of life | 5 | 3 |
| 3.9.13 | 3.9.13150.0 | End of life | 5 | 3 |
| 3.10.11 | 3.10.11150.0 | End of life | 5 | 3 |
| 3.12.10 | 3.12.10150.0 | Security fixes in source releases | 4 | 7 |
| 3.14.10 | 3.14.10150.0 | Regular maintenance | 3 | 7 |
| 3.15.2 | 3.15.2150.0 | Regular maintenance | 3 | 7 |

## Factor decisions

These are catalogue editorial judgments for a development or operations workstation. A tenant can supply its own business assessment.

- **Code execution 3, remote control 0.** Running user-supplied programs is the interpreter's purpose. Installing the standard distribution does not start a remote administration service. [Python command-line interface](https://docs.python.org/3/using/cmdline.html)
- **Credential access 1, data transfer 2.** Scripts can prompt for a password and exchange application data over network sockets with the caller's privileges. The distribution supplies both APIs. [Password input](https://docs.python.org/3/library/getpass.html) · [Sockets](https://docs.python.org/3/library/socket.html)
- **Administrator required false, signing hygiene 0.** Windows supports per-user installation. Each reviewed setup file had a verified Python Software Foundation signature. Its file and certificate digests are in the [vendor evidence ledger](../evidence.jsonl). [Windows installation](https://docs.python.org/3/using/windows.html)
- **Update cadence and end of life.** Regular maintenance scores 1, source-only security maintenance scores 2, and a retired branch scores 3 with the end-of-life flag set. This rates the branch's upstream update channel. [Release status and cadence](https://devguide.python.org/versions/)
- **Known exploited vulnerabilities 0.** The 27 November 2026 CISA snapshot contained 1,808 records. Filtering vendor and product fields case-insensitively for Python yielded zero records. This count covers direct CPython entries in that snapshot. Dependencies and exploitation outside KEV need separate evidence. [Frozen CISA catalogue](https://github.com/cisagov/kev-data/blob/2e72167134c741e68926dacbbb632ab543b28f13/known_exploited_vulnerabilities.json)
- **Business.** A supported interpreter scores 7 for routine development, testing and automation. A retired branch scores 3 for maintaining version-pinned jobs while migrating. [Python applications](https://www.python.org/about/apps/)

## Version-specific advisories

For each of the three retired releases above, two upstream fixes and the NVD affected-version ranges establish applicability. NVD rates CVE-2023-40217 at 5.3 and CVE-2024-6232 at 7.5 (CVSS v3.1). The highest of these reviewed mappings is 7.5. The offline advisory set is selective. The mappings use the exact measured Windows PE version in both bounds, since the inventory reports that value and NVD uses the upstream release number. [NVD CVE-2023-40217](https://nvd.nist.gov/vuln/detail/CVE-2023-40217) · [NVD CVE-2024-6232](https://nvd.nist.gov/vuln/detail/CVE-2024-6232) · [Python SSL fix](https://www.python.org/downloads/release/python-31013/) · [Python archive fix](https://blog.python.org/2024/09/python-3130rc2-3126-31110-31015-3920.html)

To reproduce a PE version, obtain the official file at the URL in its ledger row and run the repository's `verify-release.py` with the WinGet ID, file and trusted code-signing roots. It checks the file digest, signature, product name and PE version.
