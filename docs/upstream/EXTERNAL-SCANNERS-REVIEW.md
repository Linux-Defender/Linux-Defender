# External scanner and utility review (2026-12-29)

**Where this sits:** [docs](../README.md) › [upstream](README.md) · [project README](../../README.md)

This record covers the LinuxSecurity article and three SourceForge projects
reported by the owner. Nothing here is code we own or bundled into Linux
Defender; it records what each project is, what was reviewed, and the honest
local disposition.

## LinuxSecurity: “The three best tools you need to scan your Linux system for malware”

Source: [LinuxSecurity article](https://linuxsecurity.com/features/the-three-best-tools-you-need-to-scan-your-linux-system-for-malware) (read 2026-12-29).

The article recommends ClamAV for files and downloads, Linux Malware Detect (LMD)
for website files on shared hosting or Linux web servers, and additional checks
such as Lynis and Chkrootkit for separate system-hardening and rootkit concerns.
Its central reporting advice is explicit: **identify which scanning engine was
used and where searches were conducted**. LMD 2.0.1 can use ClamAV through
`scan_clamscan=auto`, so an LMD run and a ClamAV run are not automatically two
independent scans; reports should be reviewed for skipped or unavailable checks.

**Local disposition:** LMD is not integrated or bundled — Linux Defender keeps
its host ClamAV/`clamscan`/`clamdscan`/`freshclam` engine boundary and never
bundles an engine or signature database. The actionable reporting gap was closed
additively in Linux Defender:

- Local scan results now identify executed engines (ClamAV backend plus optional
  YARA-X) and the exact searched locations in Results, copy/export and CLI
  text/JSON (`backend`, `engines`, `targets`), while saved history remains
  privacy-safe (target count and backend suffix only).
- Website URL inspection now names the **Checked URL** and **Source**
  (VirusTotal multi-engine URL reputation analysis versus a urlscan.io remote
  browser visit and submission receipt that is not an antivirus verdict), and
  VirusTotal findings expand to show the engines, results and categories that
  reported detections.

See [`docs/clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md),
[`docs/UI-INVENTORY.md`](../UI-INVENTORY.md), and the live Scanning, FAQ,
Settings, Troubleshooting, Scan backends and CLI guides.

## SourceForge projects

The project and file pages were unreachable to this environment's unauthenticated
HTTP client during the 2026-12-29 check (HTTP 403 challenge), so no source archive
was downloaded or code-reviewed. Project metadata and file names below are
therefore recorded as reported by the project pages, not as verified review of
source behavior. URLs are kept in code spans so the dead-link gate does not treat
a Cloudflare challenge as a usable documentation link.

| Project | Reported metadata | Review disposition |
| --- | --- | --- |
| c-icap — `https://sourceforge.net/projects/c-icap/files/` | ICAP proxy-content adaptation server written in C, GPLv2/LGPLv2; SourceForge beta file `c_icap-0.6.6.tar.gz` (813.5 kB, 2026-11-23); upstream also has `c-icap/c-icap-server` and `c-icap/c-icap-modules` on GitHub. | **Not adopted.** It is proxy/ICAP infrastructure rather than a Linux desktop scanner or scan-report frontend; integrating it would add a network service and a different licensing boundary without improving local scan provenance. No code was copied; no archive was reviewed. |
| shortcutvirusremover — `https://sourceforge.net/projects/shortcutvirusremover/files/` | SourceForge beta Java Swing utility `V1.1.zip` (91.2 kB, 2015-02-13), GPLv3; described as a Windows shortcut-virus/USB damaged-shortcut repair tool. | **Not applicable.** It repairs Windows shortcut artifacts on removable drives and is unrelated to a Linux desktop ClamAV frontend. No code was copied; no archive was reviewed. |
| Linux SecureGuard (LSG) — `https://sourceforge.net/projects/linux-secureguard/` | SourceForge beta GPLv3 Python/Qt desktop app, v1.0.0 (2025-10-21), files reported as `lsg_1.0.0_all.deb` and `LSG - Setup source code.zip` (772.4 kB); metadata claims network port monitoring, trusted IP/port lists, automatic IP blocking, heuristic analysis, quarantine, tray integration and notifications; no GitHub repository was found. | **Not adopted.** The claims are recorded descriptively only; no source was obtained. Automatic IP blocking and trusted-firewall mutation are privileged security boundaries Linux Defender deliberately does not automate from heuristic metadata. Linux Defender's existing Network view remains read-only oversight with explicit VirusTotal IP report links, and privileged host actions stay narrow, allowlisted and user-confirmed. |

## Verification and boundaries

Added local regression coverage for scan engine/location provenance and URL
source/engine details, kept the combined URL verdict conservative, and updated
the live docs, MDX mirrors, UI inventory and parity matrix. No live privileged or
Polkit action, real package install, service change, desktop pointer/tray click,
external submission, store upload or real malware sample was run. No third-party
source code was copied; third-party licenses and upstream repositories remain
their own.
