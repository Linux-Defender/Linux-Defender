---
title: Getting started
description: Update ClamAV, run a first scan, and handle its result.
badge:
  text: Latest release
  variant: success
---

## 1. Install or launch Linux Defender

Linux Defender 0.8.4 is prepared for release and is not yet tagged or published; the latest published release is
`v0.8.3`. Signed DEB app/helper, RPM helper, and x86_64/aarch64 AppImage artifacts, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` will be attached to the [`v0.8.4` GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.4) when published; the same 20-asset set is attached to [`v0.8.3`](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.3) now; the AUR recipes remain unsubmitted, and there is no Snap Store publication yet. Every package (DEB, RPM, AppImage, Flatpak, Snap, AUR, Nix) shares the same source and host-ClamAV boundary; six of them install the app, while the RPM carries only the privileged helper for Fedora/RHEL, and the Nix package and its module install the helper and policy alongside the app. Follow the [installation guide](/Linux-Defender/docs/installation/) for packaged installs or the [universal source-build steps](/Linux-Defender/docs/installation/#build-and-run-from-source-all-distributions) to test unreleased changes; legacy commands and identifiers are compatibility details, not a signed installer.

## 2. Update definitions

Open the **Database** view and check the configured host ClamAV database. FreshClam is the ClamAV updater; use the FreshClam service or timer provided by your distribution (see [Installation](/Linux-Defender/docs/installation/)). A manual update is:

```bash
sudo freshclam
```

## 3. Run the first scan

1. In **Scan**, choose **Quick Scan** (your `~/Downloads`) or add a file/folder. Dropping local files and folders into the window works too.
2. Click **Start Scan**.
3. Review the result. Exit code/result `0` is clean, `1` means a detection, and `2` is an error.

Use the built-in **Run EICAR Test** button once after installation to confirm detection. The temporary self-test file is removed afterward, its result is marked **EICAR self-test**, and it is not saved to scan history or statistics. EICAR is a harmless industry-standard test pattern, not malware.

## 4. If a threat is found

Quarantine an unfamiliar or high-severity file first. Linux Defender verifies its SHA-256 hash before restoration. Do **not** restore a file unless you have established that it is safe. See [quarantine](/Linux-Defender/docs/guides/quarantine/) and the [FAQ](/Linux-Defender/docs/guides/faq/) for false-positive handling.

## Main views and shortcuts

The sidebar Views list contains Overview, Scan, Database, Logs, Components, Quarantine, Statistics, Audit, and Network; its footer adds Results, Profiles, **Guide index**, and Preferences (`Ctrl+,` also opens Preferences). On narrow windows the sidebar stays one horizontally scrollable rail in that same order, keeping the active item in view. Every data view also starts with a compact **On this page** bar for jumping to its sections, and **Guide index** opens the complete index; the bar stays one thin row at every width, showing section chips when they all fit or a compact **On this page** selector when they do not, so nothing is clipped or hidden behind the fixed ends. Narrow windows also wrap wide preference, Scan Profile, result, and config controls below their descriptions, keep all Preferences category tabs wrapped and visible at every width (no compact category dropdown), and keep the header compact at 600px or narrower with an icon-only folder button and short **Quick Scan** label. The header has a direct About button; the application menu holds Preferences and Quit. The window opens at 900×700 and remembers later size changes; an older saved window no larger than the previous 1120×760 default opens at the restored size once before later resizes are remembered again, while larger custom windows stay as saved. `Ctrl+0` opens Overview, `Ctrl+1` Scan, `Ctrl+2` Database, `Ctrl+3` Logs, `Ctrl+4` Components, `Ctrl+5` Quarantine, `Ctrl+6` Statistics, `Ctrl+7` Audit, and `Ctrl+8` Network. Preferences opens from the application menu with `Ctrl+,`. Choose scan profiles in the Scan view.

Next: [the overview](/Linux-Defender/docs/guides/overview/), [scan targets and results](/Linux-Defender/docs/guides/scanning/), [scan profiles](/Linux-Defender/docs/guides/profiles/), or [scheduled scans](/Linux-Defender/docs/guides/scheduling/).
