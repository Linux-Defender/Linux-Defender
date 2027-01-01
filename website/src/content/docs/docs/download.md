---
title: Get Linux Defender
description: One starting point for every Linux desktop — one product, six app packages and two helper packages, no feature fragmentation.
badge:
  text: Latest release
  variant: success
---

Linux Defender is **one product**. Eight formats ship — DEB, AppImage, Flatpak, Snap, AUR and Nix for the desktop app, plus a helper-only RPM for Fedora and RHEL and an x86_64 Arch Linux helper package — and they share one version, application id and host-ClamAV boundary. All six app formats ship the same file-manager actions; AUR and Nix build from source. Fedora/RHEL get a matching privileged-helper RPM because no app RPM exists, and Arch Linux gets the x86_64 `linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` built by CI (the published `v0.8.5` set predates it; the next cut attaches 25 assets including signed Flatpak bundles and `SHA256SUMS.asc`). There is no reduced "universal" build and no format with extra app features.

## One path that works everywhere

Linux Defender 0.8.5 is the latest published release, following
`v0.8.4`. Signed DEB app/helper, RPM helper, and x86_64/aarch64 AppImage artifacts, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` are attached to the [`v0.8.5` GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.5) (20 assets); the prior [`v0.8.4` release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.4) keeps its own 20-asset set. The repository defines an eighth format, the x86_64 Arch Linux helper package `arch/linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` with detached `.asc`; it joins the next release cut (25 assets). The reproducible route for every distro remains a source build from the repository:

```bash
git clone https://github.com/Linux-Defender/Linux-Defender.git
cd Linux-Defender
./scripts/local-run.sh --run
```

The development guide has the [full source-build and validation workflow](/Linux-Defender/docs/contributing/development/).

**Upgrading a Flatpak bundle from 0.8.3 or earlier?** Releases through 0.8.3 used the old `io.github.linuxdefender.linuxdefender` sandbox; copy its `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before first launch, or re-enter settings. Native settings and data under `~/.config/linux-defender` and `~/.local/share/linux-defender` are unchanged; upgrading the host helper replaces the old Polkit policy. See [installation](/Linux-Defender/docs/installation/) for the full upgrade notes.

## Which packaged format

You do not have to compare feature lists. Run `./scripts/recommend-format.sh` from a source checkout for a read-only recommendation for this host — it makes no changes, downloads nothing, and requires no root. It detects the distribution and prints one answer plus a universal alternative.

- **DEB** (Debian/Ubuntu) and **AUR** (Arch/CachyOS): deepest native integration, including systemd timers and package-installed file-manager actions.
- **RPM helper + AppImage** (Fedora/RHEL): signed privileged helper, portable app.
- **Arch helper** (Arch/CachyOS x86_64): helper-only `linux-defender-privileged-helper` package built from `arch/` (next release cut), paired with the AUR app, AppImage, or Flatpak.
- **AppImage**: universal single file on any distro; bundles GTK 3 and WebKitGTK 4.1, uses host ClamAV.
- **Flatpak**: sandboxed release bundles for x86_64 and aarch64; no Flathub listing is published yet. Host tools via `flatpak-spawn --host`.
- **Snap**: classic confinement for hosts managed by snapd; the `v0.8.5` release attaches both amd64 and arm64 snaps, with no Snap Store publication yet. Build one locally with `snapcraft pack`.
- **Nix**: `nix run github:Linux-Defender/Linux-Defender` for the app alone, or the flake's NixOS module to install it, its privileged helper and policy, and `services.clamav` declaratively.

Every format keeps host ClamAV outside the package — the engine and signature database are never bundled.

Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian, Fedora, and Arch Linux hosts once matching release assets exist, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

## After installation

Install ClamAV with your distribution's package manager, then start with [the first scan](/Linux-Defender/docs/getting-started/) and [the overview](/Linux-Defender/docs/guides/overview/). See [installation](/Linux-Defender/docs/installation/) for per-distro host commands and [troubleshooting](/Linux-Defender/docs/troubleshooting/) if an action or tray icon is missing.
