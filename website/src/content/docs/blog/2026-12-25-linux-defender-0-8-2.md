---
title: "Linux Defender 0.8.2 released"
description: "Cumulative scan progress, faster automatic VirusTotal checks, unified VirusTotal and urlscan.io inspection, merged YARA Rules and YARA-X, and more accurate audit results."
# The local release-preparation date for 0.8.2.
date: 2026-12-25T22:35:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.8.2 shield beside cumulative scan progress, automatic URL inspection and merged YARA Rules cards"
  image: ../../../assets/blog/linux-defender-0-8-2.svg
excerpt: "0.8.2 makes scan progress cumulative and truthful, speeds automatic VirusTotal hash checks, unifies VirusTotal and urlscan.io inspection, merges YARA Rules and YARA-X, and improves audit and deep-scan results."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.8.2 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.2). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### Scan progress is cumulative, and automatic VirusTotal checks are faster and visible

The progress panel now carries `files_scanned_total` and `total_estimate` across every selected target and daemon shard instead of dropping to zero on target two. A valid approximate estimate stays a moving determinate bar with **File estimate is approximate; progress may adjust as scanning continues.**; only missing, exceeded or null estimates use the animated indeterminate bar and its reduced-motion fallback. Automatic VirusTotal hash checks now hash candidates on a producer thread with a 64 KiB buffer while ordered lookups stream through the shared limiter, reuse one lookup for repeated identical content within a pass without losing per-file results, and show live checked-of-total progress plus the shared 4/minute and 500/day limits in the slow-check warning.

### One automatic hash check waits consistently everywhere

Scan and Preferences share one saved `virustotal_auto_hash_check` setting, the same wait explanation and the same slow-check warning; a shortcut on Scan opens the VirusTotal preferences, and changes sync between mounted views without loops. Every non-test scan path can select eligible files with the active profile's targets, exclusions, recursion, hidden/symlink rules and size/file-count caps, records skip reasons, and waits for the opted-in pass before finishing while keeping Cancel working. An online detection prevents **Shut Down When Done** without changing the local verdict. Overview and Statistics now show the same automatic result as Scan and Results, and a result from an older scan is hidden.

### Website URL inspection runs automatically and shows both services clearly

One URL and one confirmation run VirusTotal and urlscan.io in parallel when both keys are configured, or the available service when one key is missing. The combined assessment stays conservative and is marked **Partial** when a service cannot run, with inline **Add … API key** guidance instead of a switch or rescan. Every result now carries the normalized SHA-256 hash, duration, **Copy Hash**, truthful open-result links and a slow-check warning, and the result area pairs the combined assessment with one detailed card per service. Both Preferences provider panels use one shared validation, format, storage and status source with trimmed saves and delete confirmation, and structured URL logs never record raw URLs.

### YARA Rules and YARA-X are one Preferences page

The optional **YARA-X** engine and the local ClamAV YARA rules folder now share one **Preferences → YARA Rules** page. YARA-X leads the top card with its Rules group, the local ClamAV rules group sits inside the same card, and **Information** follows; legacy deep links resolve to the merged page and every existing setting, control and default EICAR rule stays.

### Audit and deep-scan results are accurate and synchronized

Routine rkhunter prerequisite lines, its `--propupd` reminder and distro wrapper warnings no longer fail the rootkit check. An exit status of 1 with warnings completes, ordinary warnings become acknowledgeable **Warning** rows with review guidance, and only warnings naming a rootkit or infection remain **Fail**. Saved deep-scan results keep both `chkrootkit` and `rkhunter` checks, and the limited local malware audit scan setting is shared and persisted across Audit, Overview and Preferences.

### Stale scan scratch files are cleaned up, and upstream follow-ups are covered

At scan start, regular `.linux-defender-clamdscan-*` files older than seven days are removed and logged without touching symlinks, directories, fresh or unrelated files. This release also includes the reviewed ClamUI Dependabot and #674 follow-ups, the `clamd --config` foreground diagnostic in troubleshooting, and the duplicate-key CodeQL fixture fix guarded by an AST test.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
