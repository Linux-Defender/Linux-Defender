---
title: "Linux Defender 0.8.4 released"
description: "The Flathub-compliant application ID, persistent AppImage scheduled scans, failed-source recovery, a patched zbus dependency, Turkish translation, accessibility statement and the same 20-asset release set."
# The local release-preparation date for 0.8.4.
date: 2026-12-26T23:30:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Linux Defender 0.8.4 shield beside the Flathub-mapped app ID, persistent AppImage scheduler and live boundary verification cards"
  image: ../../../assets/blog/linux-defender-0-8-4.svg
excerpt: "0.8.4 moves Linux Defender to the Flathub-compliant io.github.linux_defender.linux-defender application ID, fixes AppImage scheduled scans to keep the persistent image path, adds failed-source recovery, ports the Turkish catalog and accessibility statement, patches the zbus advisory and keeps the host-ClamAV boundary and 20-asset release set intact."
tags:
  - release
  - security
  - desktop
---

**Release status: prepared for signing and publication.** `v0.8.4` is not yet tagged or published, and `v0.8.3` remains the latest published release. When published, Linux Defender 0.8.4 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.4). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### The app ID is now Flathub-compliant

Every live identity surface moved from `io.github.linuxdefender.linuxdefender` to `io.github.linux_defender.linux-defender`. The new ID follows Flathub's GitHub code-hosting rule for `https://github.com/linux-defender/linux-defender`; the retired ID did not map to this repository. The desktop entries, AppStream metadata, icons, Polkit policy and action (`io.github.linux_defender.linux-defender.apply-preferences`), file-manager integrations, Tauri/window identity, AppImage/DEB/RPM/Snap/Flatpak/AUR/Nix recipes, MCP paths, scripts, active docs and website all use the new identity. Both Flatpak manifests now also install `LICENSE` under `/app/share/licenses/io.github.linux_defender.linux-defender/LICENSE`.

Native settings and data under `~/.config/linux-defender` and `~/.local/share/linux-defender` are unchanged, as are the `clamui` compatibility aliases, the protocol-v4 staging path and the helper binary path. The old Flatpak sandbox lived at `~/.var/app/io.github.linuxdefender.linuxdefender`; because Flatpak sandboxes cannot see each other's data, copy the old `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launching the renamed bundle, or re-enter settings. Upgrading the host helper replaces the old policy file with the new action.

### AppImage scheduled scans keep the persistent image path

A live test of the v0.8.3 AppImage found that `AppRun` overwrote `APPIMAGE` with the transient `/tmp/.mount_*/AppRun`, so a saved schedule's generated systemd user unit pointed at a mount that vanished. The AppImage builder now preserves the runtime `APPIMAGE` and falls back to absolute `ARGV0` or `$HERE/AppRun` only when absent. The Rust scheduler selects a persistent launcher and rejects `/tmp` or runtime-directory mounts when creating or rebinding a schedule. Scheduler tests, fleet regression tests, a support-parity contract and a generated-AppRun shell probe guard the fix.

### Failed custom-source recovery and ClamUI parity

A failed custom signature source now shows a Database warning with **Open database settings**. It opens **Preferences → Database → Custom Signature Databases**, focuses and highlights the matching row, and scrolls it into view — including a URLhaus/provider row hidden by **Suggested** — while the live error names only the safe URL origin after redaction and never exposes API keys, credentials or private paths. Quoted FreshClam values and inline comments follow ClamAV optparser rules so quoted URLhaus rows stay masked; moving visible rows keeps hidden providers in place.

The reviewed ClamUI pin is `72dd8ab4` (`v0.6.2`, 33 open issues, 0 open PRs) with zero drift. Merged PR #682 moved the Dependabot source refresh to guarded branch pushes and was ported and hardened for `main` with one serialized concurrency group, Dependabot sender/file checks, safe skip for unrelated updates and a publish gate. Merged PR #689's dependency update (libc 0.2.192 and zip 9.10.1) and refreshed Flatpak cargo sources were already ported ahead of merge; PR #692 closed unmerged as an empty skeleton. Merged Turkish PR #686 was ported as a complete 2,140/2,140-message catalog (2,136 at the port plus the four failed-source strings) and wired through the `tr` language picker, date format, config and MCP assistant plus docs/MDX mirrors, guards and tests. Merged PR #687 was adapted as the root `ACCESSIBILITY.md` with its real desktop/website axe commands, CI triggers, exemptions, WebKitGTK/Chromium boundary, local limitations and GitHub reporting, plus website README, CONTRIBUTING and development-guide links and a fail-closed `check-website-a11y.py` guard. Merged PR #688 was reviewed and not imported because this fork keeps its own primary/More layout, and dependency/action updates #676/#677/#680/#681/#691 were applied. The failed-source tests also keep CodeQL assertion-sink output static.

### Patched zbus dependency and explainable rootkit findings

`RUSTSEC-2026-0724` allowed a D-Bus peer to stop zbus reading by sending an unknown header field code, and on zbus 5 also unknown flag bits. `zbus` 5.19.0 is still required by `ksni`, `secret-service` 5 and two Tauri plugins, so `vendor/zbus-5.19.0` applies the upstream fix (PR #2251) while the direct zbus 6 chain moves to 6.9.0. Both lockfiles use the patched crate, `flathub/cargo-sources.json` is regenerated, and the vendor hash, wiring, advisory policy and regression tests are guarded.

`chkrootkit` Findings now append the triggering file paths (up to eight) after the `INFECTED:` line, so its `/tmp` heuristic — including AppImage `/tmp/.mount_*` runtime files and temporary build leftovers — can be verified instead of appearing as an unexplained failure. The security-audit guide explains the check and safe verification steps.

### Live boundary verification

An owner-requested one-off live session exercised real AppImage pointer navigation, Audit -> Run rkhunter through a real root `pkexec` session, Scheduled enable/disable systemd user units, one confirmed Website URL submission to both keyring-configured services, an isolated user Flatpak install/run/uninstall, a live SNI/DBusMenu tray click, the EICAR scan/quarantine/restore/delete cycle and aarch64 AppImage/DEB/Snap binaries under `qemu-aarch64-static`. Remaining human/account-only checks stay documented in the release procedure.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Upgrading the host privileged helper replaces the old Polkit policy file with the new `io.github.linux_defender.linux-defender.policy` action. For a Flatpak installation from 0.8.3 or earlier, copy the old sandbox's `config/` and `data/` into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launch.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
