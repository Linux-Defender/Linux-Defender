---
title: "Linux Defender 0.8.3 released"
description: "Cumulative, monotonic scan progress across targets and daemon shards, matching native and Flatpak directory counts, and a smooth accessible WebKitGTK progress bar."
# The local release-preparation date for 0.8.3.
date: 2026-12-26T06:35:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.8.3 shield beside cumulative scan progress, matched directory depth and a smooth progress bar cards"
  image: ../../../assets/blog/linux-defender-0-8-3.svg
excerpt: "0.8.3 makes scan progress cumulative and monotonic across targets and shards, aligns native and Flatpak directory counts with ClamAV's 15-level default, and replaces the snapping native progress control with a smooth accessible bar."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.8.3 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.3). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### Scan progress stays cumulative and smooth across targets, shards and formats

The progress panel now combines target position with the current target's percentage and uses cumulative overall counts, so the bar never jumps backwards at a target boundary or resets between daemon shards. Sharded daemon progress events rewrite their shard-local `files_scanned`, `percentage`, `estimate_exceeded`, `infected_count`, `files_scanned_total` and `total_estimate` to target-wide cumulative values before emitting, and target metadata survives the daemon file-list and stream phases. In WebKitGTK, the native `<progress>` element is replaced by a transform-transition `.progress-fill` for determinate progress and a transform-driven `.progress-segment` indeterminate animation with a reduced-motion static fallback, exposed as `role="progressbar"` with `aria-valuenow`.

### Native and Flatpak scans count the same directories

Native directory traversal now caps at `CLAMSCAN_DEFAULT_DIRECTORY_DEPTH = 15`, matching ClamAV's default `--max-dir-recursion` and the Flatpak host collection path: scanned directories include the root plus 14 nested levels, with files through depth 14, matching real `clamscan` output for empty roots and non-recursive scans. Native and Flatpak scans therefore report the same overall directory totals instead of showing different progress on the same files.

### The fix is guarded in tests and docs

Rust depth/parity/shard tests pin the 15-level traversal behavior and cumulative daemon events, Bun monotonic-progress tests cover target boundaries and shards, the updated Playwright flow asserts the custom bar's accessible structure and motion, and `scripts/check-scan-layout.py` adds mutation checks for the transform transition, transform keyframe and reduced-motion fallback. The scanning guide, MDX mirror, parity records and UI inventory are synchronized with the new behavior.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
