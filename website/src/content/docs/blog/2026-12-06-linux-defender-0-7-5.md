---
title: "Linux Defender 0.7.5 released"
description: "Tray activity, grouped network sockets, optional in-window title bars, daemon stdin retries, and Swedish translations."
# The release was created at 2026-12-06T19:23:48Z and published from draft
# fifteen minutes later; the creation time is the release itself.
date: 2026-12-06T14:23:48-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.7.5 shield beside a tray status chip and terminal"
  image: ../../../assets/blog/linux-defender-0-7-5.svg
excerpt: "0.7.5 brings the ClamUI parity work into the signed release: a busy tray, per-program network sockets, optional window controls, a clamd descriptor retry, and a complete Swedish catalog."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.7.5 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.7.5). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### The tray shows real work

The tray icon now animates while a scan or update is running. Its tooltip and menu expose the same busy state instead of leaving a spinner only inside the window. The animation is rendered locally as RGBA frames, so it adds no web assets or runtime dependency.

### Network sockets by program

The [security audit](/Linux-Defender/docs/guides/security-audit/) Network view can group listening sockets by owning program. Each group shows its PID and socket count; sockets whose owner cannot be resolved stay visible rather than disappearing. The original socket table remains one click away.

### Optional in-window title bar

Settings → Window Appearance can replace the system title bar with in-window minimize, maximize/restore, and close controls. The system title bar remains the default, and changing the choice asks for a restart so the window is recreated cleanly. Keyboard and screen-reader labels are translated with the rest of the interface.

### Daemon scans survive descriptor rejection

Some clamd deployments reject the inherited scan descriptor with a file-size or stream error. The daemon backend now retries the file through clamd's stdin stream using the effective stream limit, and a scan where every item was skipped becomes an error instead of a silent empty result. This matches the upstream ClamUI fix and keeps the same quarantine and progress semantics.

### Flatpak keyring update

The Flatpak build uses secret-service 5 with Rust crypto and retries once when the session D-Bus returns a transient invalid-arguments error. Settings still fall back to the private file store when no keyring is available.

### Swedish translations

Swedish joins the other nine catalogs at 1,675 translated messages, including the tray, network, title-bar, and VirusTotal strings. All catalogs are checked for placeholder and format-string parity before release.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
