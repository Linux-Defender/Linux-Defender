---
title: "Linux Defender 0.8.5 released"
description: "Security-hardening and ClamUI-parity maintenance with stricter config and file-open boundaries, fixed VirusTotal origins, reviewed upstream fixes, synced version truth and the same 20-asset release set."
date: 2026-12-29T01:00:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.8.5 shield beside cards for allowlisted configuration paths, fixed VirusTotal origin and reviewed ClamUI parity"
  image: ../../../assets/blog/linux-defender-0-8-5.svg
excerpt: "0.8.5 hardens config and file-open boundaries, keeps VirusTotal uploads on the exact HTTPS origin, syncs reviewed ClamUI security, translation and blog work, fixes stale version surfaces and keeps the host-ClamAV boundary and 20-asset release set intact."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.8.5 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.5). This is the latest published release, following `v0.8.4`. Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### Config paths and file opening are hardened

Config load, save, apply, read-authorized and elevation checks accept only normalized absolute `.conf` paths that are known ClamAV locations, the configured path, or a regular config file selected for the config purpose in a native dialog. General scan, VirusTotal and profile path grants cannot authorize config operations, and config grants cannot authorize other operations. Symlink targets and real locations are validated, saved target keys are accepted only where the symlink led when saved, non-UTF-8 targets are refused, Flatpak resolves host paths with `readlink -fz --` and NUL-safe parsing, settings updates reject config path/target keys, and `/usr/local/etc/freshclam.conf` is recognized among the known locations.

`open_path` now opens only directories under the app-owned config/data roots, exact native-selected session directories, or the startup on-disk configured YARA rules folder. Files, final symlinks, traversal and outside paths are rejected, and paths are normalized before validation so a trailing slash cannot follow a final symlink. The YARA rules folder action stays reachable through a permitted directory grant.

### VirusTotal uploads stay on the official origin

Large-file uploads require exact HTTPS `www.virustotal.com`, default port, no userinfo/query/fragment and a non-empty `/_ah/upload/` path; keyed API requests require exact `/api/v3/`. `ReqwestTransport` enforces the fixed VirusTotal origin in both request preparation and execution before any proxy lookup or API-key attachment. Configured API keys remain fully masked with zero characters shown, and missing or empty keys report **Not set**.

### ClamUI parity, translations and blog work

ClamUI was reviewed through `c725ffed` (`c725ffedf7cca642865894d0cd4249518c193efd`, `v0.6.2`, 1 open PR #701, 34 open issues) with zero freshness drift. Merged PRs #693, #698, #699, #700, #701, #702 and #703 were read and compared against local code. The rebased #701 config allowlist, symlink/saved-target, NUL-path, Flatpak host-path, settings/picker and target-only-when-UTF-8 protections are mirrored locally. #702's blog posts and flat Guardian SVG covers were rebranded, fact-checked against this fork and ported. Translation improvements from #693 were merged while preserving the complete 2,140/2,140-message catalogs and the Turkish `n > 1` plural header. #703's Nix Yarn hash was reviewed and not changed because the local lockfile differs and the local Nix hash is already CI-verified. The root accessibility statement and website/repo guards remain wired.

### Version truth, docs and Flatpak diagnosis

The MCP assistant server now reads its version from its `package.json` instead of a stale constant, and active desktop mock/harness versions match the workspace release. Release checks now fail closed when MCP or harness versions drift or when old/new Flatpak cleanup guidance disappears from README, Flathub README, installation, FAQ and troubleshooting plus MDX mirrors. Active docs, AppStream, AUR metadata, website release notes, the release body and the changelog were regenerated and synced for 0.8.5 while historical records were preserved.

If an older Flatpak from the retired `io.github.linuxdefender.linuxdefender` ID is still installed beside the current `io.github.linux_defender.linux-defender` app, both launchers are named Linux Defender and About reports the version of the app that is actually running. The guides explain how to copy any needed settings, remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` and launch the current app with `flatpak run io.github.linux_defender.linux-defender`. No installed app is removed automatically.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Releases through 0.8.3 used the `io.github.linuxdefender.linuxdefender` Flatpak sandbox at `~/.var/app/io.github.linuxdefender.linuxdefender`. If you still need data from that old sandbox, copy its `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launching, or re-enter settings.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
