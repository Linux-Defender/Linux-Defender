---
title: Frequently asked questions
description: Practical answers for scanning, detections, performance, and external drives.
---

## Is Linux Defender the antivirus engine?

No. Linux Defender is the desktop interface; [ClamAV](https://www.clamav.net/) performs detection. All package formats require host `clamscan` and `freshclam`; daemon mode adds `clamd` and `clamdscan`.

## Does Linux Defender protect in real time?

Real-time protection is available through ClamAV on-access scanning (`clamonacc`). Configure it in **Preferences → On-Access**, then use the explicit **Start** control there to start it; Linux Defender shows its running state and offers **Stop** without starting it automatically on app launch, save, or exit. **Logs → On-Access** shows `clamonacc` log output and detections in the loaded lines. Otherwise Linux Defender is on-demand and scheduled: it scans when you start a scan or a timer fires. On-access configuration and service control require the trusted host helper and a supported host `clamd` setup.

**What about the other ClamAV tools?** Linux Defender surfaces them in the GUI: **Components** lists every host ClamAV tool (`clamscan`, `clamdscan`, `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`, `clamdtop`), installs missing ClamAV packages, controls `clamd` and `clamonacc` explicitly, and provides read-only `clamconf` reports and bounded `clamdtop`-equivalent daemon statistics; **Database** provides read-only `sigtool` information/search/hashing and an explicit review-and-confirm `clamsubmit` reporting flow. **Preferences → Database**, **Scanner**, and **On-Access** expose all safe `freshclam.conf` and `clamd.conf` directives, keeping command hooks and privilege identities read-only.

See [configuration](/Linux-Defender/docs/reference/configuration/) for the on-access directives.

## Why do Flatpak and AppImage need a helper for protected settings?

Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization: Flatpak stays sandboxed and can install the signed host helper package only through an explicit authorized host action on supported Debian, Fedora, and Arch Linux hosts once matching release assets exist, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Scanning, quarantine, history and the rest of the app work without it, and nothing installs or starts when the app opens or exits.

## The database update asks for a password and then fails

A manual update needs an administrator prompt. On Flatpak and some minimal desktops no graphical polkit authentication agent is running, so `pkexec` cannot show the prompt and reports a missing controlling terminal. Install and start one (for example `polkit-gnome`, `polkit-kde-agent-1`, `mate-polkit`, `xfce-polkit`, or `lxpolkit`), then retry. The DEB suggests the desktop-appropriate agent, and the app names this case instead of showing the raw terminal error. Scheduled updates and the distribution's `freshclam` service do not need this prompt.

## Which signatures does it use?

ClamAV loads compatible signature files from its configured database directory. Linux Defender shows a recognized-file inventory and can pass selected local YARA files alongside that database for standalone scans. It does not yet install or automatically update every third-party feed. FreshClam and the system package/service own the shared ClamAV database.

Optional [YARA-X](/Linux-Defender/docs/guides/yara/) is a separate engine configured in the top **YARA-X** card on the same **Preferences → YARA Rules** page as the local ClamAV rules group: off by default, it downloads a checksum-verified YARA Forge package (`core`, `extended`, or `full`) only when you enable it or run `linux-defender yara update`. It runs after ClamAV on scans you start and device scans, never on scheduled scans, and no rules are bundled in any package.

## Can I check a website URL or a folder with VirusTotal?

Yes. Choose **Website URL** in Scan: Linux Defender automatically checks the URL with both VirusTotal and urlscan when both keys are configured, or with the available configured service. One confirmation sends the URL to the services that will run, and the combined result shows a quick assessment plus one detailed card per service with its own open-report button, URL SHA-256, **Copy Hash**, **Duration**, and a slow-check warning; URL checks can take a while — especially VirusTotal analysis and urlscan processing; a missing key is flagged inline and the result is marked **Partial**. If a locked or unavailable keyring is reported, or one service fails, its card says why and the assessment stays **Partial** while the other configured service still runs. An optional **Advanced: choose one service** control exists for deliberate single-provider checks. VirusTotal also accepts one regular file through the Scan action (folders, symlinks and multiple targets keep it inactive with the reason shown beside it) and confirmed folder uploads through the separate folder action. These are online reputation checks: Linux Defender asks before sending data and keeps their results separate from the local ClamAV verdict. **Automatic hash check** is one opt-in setting shared by the full-width **Automatic VirusTotal hash check** card below **Latest scan** and **Details** on the Scan page and the same toggle in **Preferences → VirusTotal → Behavior**; both explain that every scan waits for the hash check before finishing and warn that checks can take a while, and the Scan card links to **VirusTotal preferences**. When enabled, the scan completes only after the eligible file-hash pass (using the active profile's rules and limits) finishes or is cancelled, never uploads file contents, and shows the local verdict separately from the VirusTotal badge (**No detections** only for clean results), per-file results and skipped reasons in Results. URL results are recorded in Logs (`urlscan.io`/`URLSCAN LOG` with URL SHA-256 for urlscan, VirusTotal with URL SHA-256 for VirusTotal). Each result card names the **Checked URL** and **Source** (VirusTotal multi-engine analysis or a urlscan.io submission receipt, not an antivirus verdict) and lists VirusTotal engines that reported findings; local scan results similarly show **Engines** and **Scanned locations**, while headless scans report `backend`, `engines`, and `targets`. Review the provider's privacy and visibility terms before submitting.

## Is Linux Defender 0.8.5 ready to install?

Yes; Linux Defender 0.8.5 is the latest published release, following
`v0.8.4`. Its 20-asset set is attached to the [`v0.8.5` GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.5): signed DEB app/helper, RPM helper, and x86_64/aarch64 AppImage artifacts, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, an SBOM, and `SHA256SUMS`. The repository defines eight build formats; the x86_64 Arch Linux helper package joins the next release cut (25 assets).
Use the packaged artifacts or the source-build steps in [Installation and testing](/Linux-Defender/docs/installation/) to test local changes. ClamUI settings and data migrate on first launch; ClamTk preferences, history, schedules, and quarantine are not imported automatically, so keep a ClamTk backup and reconfigure them manually. An initial Sway/CachyOS tray and window pass is recorded in the [tray guide](/Linux-Defender/docs/guides/tray/); pointer-driven tray clicks, minimize/restore during a scan, and portal dialogs are the documented human desktop check in the [release verification boundaries](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md#live-verification-boundaries).

**Upgrading an old Flatpak bundle?** Releases through 0.8.3 used the `io.github.linuxdefender.linuxdefender` sandbox; 0.8.4 and later use `io.github.linux_defender.linux-defender`. Copy the old sandbox's `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before first launch, or re-enter settings. Native data under `~/.config/linux-defender` and `~/.local/share/linux-defender` is unchanged, and upgrading the host helper replaces the old Polkit policy.

**Old and new Flatpak both installed?** The retired ID `io.github.linuxdefender.linuxdefender` (used before 0.8.4) can stay installed beside the current ID.
Both launchers are named Linux Defender; About shows the version of the app that is actually running. After copying any settings you need, remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` (decline the sandbox-deletion prompt if you still need its files) and launch the current app with `flatpak run io.github.linux_defender.linux-defender`.

## What distributions are supported?

Linux Defender ships packages for DEB, RPM, Arch helper, AppImage, Flatpak, Snap, AUR, and Nix desktop families. The `v0.8.5` release provides x86_64/arm64 DEB app/helper, RPM helper, x86_64/aarch64 AppImage, x86_64/aarch64 Flatpak bundles, and classic amd64/arm64 Snap packages; the next cut adds the signed x86_64 Arch Linux helper package. Snap has no Snap Store publication yet, AUR recipes remain unsubmitted source recipes, and Nix builds from the flake. An initial Sway/CachyOS window and tray pass is recorded; pointer-driven checks remain the documented human desktop boundary in the [release verification boundaries](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md#live-verification-boundaries). The app needs GTK 3 and WebKitGTK 4.1. See the [installation guide](/Linux-Defender/docs/installation/) for the per-target status.

## Does it run on Ubuntu 22.04 or Pop!_OS 22.04?

Native packages are built on an Ubuntu 22.04-compatible baseline and need GTK 3 plus WebKitGTK 4.1; older glibc or missing libraries are not supported. Flatpak packages use their own GNOME 51 runtime and can run on any distribution that supports Flatpak.

## How often should I scan?

A practical default is daily Downloads scans and a weekly Home Folder scan. Use a Full Scan after a high-risk event or periodically when the computer is idle. Keep definitions updated more often than you scan.

## What should I do when a scan detects something?

Do not execute it. Quarantine unknown, critical, or high-severity files first; inspect source, hash, and intended use; then delete confirmed malware or restore only a confirmed false positive. Severity is a name-based clue, not a verdict. Do not upload confidential files to VirusTotal or another third party.

## Are false positives possible?

Yes, especially for heuristic, packed, administrative, and potentially unwanted tools. YARA-X rule matches are indicators too; Core has fewer false positives while Extended and Full include noisier rules, and **Quarantine All** leaves rule matches in place for manual review. Update definitions, research the exact detection, check provenance and hashes, and compare independent engines only when disclosure is acceptable. Keep a suspicious file quarantined while deciding. Report confirmed ClamAV false-positive detections to the [ClamAV project](https://github.com/Cisco-Talos/clamav/issues/new/choose), including the exact signature name, file hash, and why the file is legitimate. Linux Defender does not maintain the ClamAV signature database; it uses the host ClamAV definitions.

## Will scans slow down my system?

They can be CPU- and disk-intensive. A running daemon avoids reloading definitions and is best for recurring scans. Prefer targeted schedules and narrow, justified exclusions; do not reduce protection or set unlimited archive limits merely for speed.

`clamd` is optional. **Auto** falls back to `clamscan` when the daemon is unavailable, and scheduled scans run with the configured backend. On Fedora, the daemon unit is usually `clamd@scan` and its configuration is `/etc/clamd.d/scan.conf`; a `start-limit-hit` failure or SELinux denial is a host service issue, covered in [troubleshooting](/Linux-Defender/docs/troubleshooting/).

## Is quarantine safe?

See [quarantine](/Linux-Defender/docs/guides/quarantine/) for how payloads are stored and restored.

It is reversible isolation with owner-only storage and SHA-256 verification on restore. It is not a backup: deletion and clearing old items are permanent, and manual file changes bypass metadata and integrity protections.

## Can I scan USB, external, or network drives?

See [scanning](/Linux-Defender/docs/guides/scanning/) and [scan backends](/Linux-Defender/docs/reference/scan-backends/) for the supported paths.

Yes. Scan a mounted path manually or enable Device Scan for removable, external, and optionally network mounts. Review results before opening files, scan unfamiliar media before use, and do not disconnect it while scanning.
