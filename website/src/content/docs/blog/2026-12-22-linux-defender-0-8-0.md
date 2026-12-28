---
title: "Linux Defender 0.8.0 released"
description: "Ten host families, attention-first Audit, a searchable Guide index, optional YARA-X, and the full 20-asset signed release."
# The release was published at 2026-12-22T11:21:44Z; the local date is the same moment.
date: 2026-12-22T06:21:44-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.8.0 shield beside Audit, Guide index, YARA-X and release-asset cards"
  image: ../../../assets/blog/linux-defender-0-8-0.svg
excerpt: "0.8.0 is the broadest desktop release so far: ten ClamAV host families, a clearer Audit and Components flow, a book-style Guide index, optional YARA-X scanning, and a verified 20-asset release."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.8.0 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.0). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### Ten host families, NixOS and real setup actions

Linux Defender now understands ten ClamAV host families in the app and on the website: Ubuntu and Debian, Fedora, Fedora Atomic, Arch, openSUSE, NixOS, Snap, Alpine, Gentoo and Void. Alpine, Gentoo and Void are detected from `/etc/os-release` and name their own package manager instead of showing nothing; NixOS resolves host tools through its current generation and wrappers.

Components shows a **Host environment** card with the detected host family, installation format and whether automatic installation is available. Installed ClamAV, fail2ban and CrowdSec rows offer explicit **Start**/**Stop** controls, missing allowlisted tools offer **Install {name}** through an authorized graphical prompt, and hosts without a supported installer or service manager get honest manual guidance. Nothing starts or installs itself when the app opens or exits.

### Audit shows what needs attention first

Audit opens with one status card carrying labeled **Issues / Warnings / Passed / Unknown** counts. **Deep scans** sits directly below it with per-tool **Run {tool}** buttons, followed by **Essentials** — the four checks that decide Protected status — compact **Hardening checks** categories, and the folded **Acknowledged** archive. A fresh deep scan opens its bounded results panel, one failed tool no longer hides the others, and every collapsed category keeps its description, status, check count and compact **Learn more** link visible. Hardening checks are recommended checks beyond Essentials, never optional-to-ignore requirements, and never change Protected status.

### A book-style Guide index and a truthful On this page

A searchable **Guide index** sits in the sidebar footer directly above Preferences without moving any existing item. It covers views, sections, all 13 Preferences categories and the website guides in sidebar order, with Start here cards and a three-fact summary. Every data page adds a compact **On this page** bar that shows only sections that exist on that page, collapses to a compact selector when chips do not fit, and scrolls to and focuses the chosen section. The app opens at the restored **900×700** first-run window and adapts down to 360 px without clipping controls or turning Preferences categories into a select.

### Scan, quarantine and diagnostics

The built-in **EICAR self-test** is isolated from real results: it is labeled **EICAR self-test**, never enters history, statistics, persisted results or YARA counts, and offers no quarantine or exclude actions. Logs live daemon refresh shows a localized one-second **Refresh in N s** countdown. Scan results report skipped excluded paths, matched exclusion rules and skipped symlinks. Quarantine's **Clear Old Items** previews every removable entry before confirmation, earlier quarantine roots keep working through v2 directory identity, and records survive an unmounted volume. The Database page explains an already-current freshclam update, future timestamps report unknown age, and Auto's clamscan fallback no longer shows the daemon connection error as a failure. Scan checks for a missing ClamAV scanner before starting, and VirusTotal's file action enables only for one checked regular file.

### Optional YARA-X

**Preferences → YARA-X** enables a second engine using a YARA Forge rule package (`core`, `extended`, or `full`) after a published SHA-256 checksum verifies the download. Rules update weekly, stay owner-only, and run after ClamAV on scans you start and device scans; scheduled scans remain ClamAV-only. Matches appear as **Rule match (YARA)** indicators named `YARA.<rule>`, are never quarantined automatically, and are available from the CLI through `linux-defender yara status|update|scan`. YARA-X is optional; ClamAV remains the primary engine.

*Update:* subsequent releases merge local YARA rules and YARA-X into one **Preferences → YARA Rules** page, led by the **YARA-X** card with a **Local ClamAV YARA rules** group inside the same card; the backends and scanned behavior above are unchanged. See the [YARA guide](/Linux-Defender/docs/guides/yara/).

### Release engineering, security and documentation

The release validates and produces the full 20-asset set: signed DEB app/helper packages for amd64 and arm64, RPM helper packages with detached `.asc` signatures, x86_64 and aarch64 AppImages with `.sig` and `.zsync`, Flatpak bundles for both architectures, classic Snap packages for both architectures, a CycloneDX SBOM, and `SHA256SUMS`. The test workflow now builds and tests the core on Debian 12 and Fedora 41 as well as Ubuntu, CodeQL resolves to zero open alerts, and release assets carry GitHub build-provenance attestations. The website shares Report issue links across desktop and mobile, keeps its Guides and blog in sync with the app, and now includes this release post with a local SVG cover.

ClamUI parity advanced through reviewed upstream work to pin `30dadbfd`: YARA-X, missing-scanner guidance, VirusTotal single-file gating, daemon fallback summary, daemon stdin retry, and live Logs refresh were ported or verified, with every applicable upstream issue and PR dispositioned in the parity matrix.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
