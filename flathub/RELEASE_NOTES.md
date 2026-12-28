# Linux Defender 0.8.4 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linux_defender.linux-defender.png)

<p align="center">
  <strong>Linux Defender 0.8.4 is prepared for release as the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

`v0.8.4` is prepared for signing and publication; it is not yet tagged or published, and `v0.8.3` remains the latest published release. This release moves Linux Defender to the Flathub-compliant `io.github.linux_defender.linux-defender` application ID, matching the GitHub repository under Flathub's code-hosting rule. It also fixes AppImage scheduled scans so generated systemd user units keep the persistent image path instead of a transient mount, adds the failed custom-source warning/settings jump, ports the reviewed Turkish catalog and accessibility statement, and records a live boundary verification session across the real app, Flatpak and qemu-user aarch64 binaries. Linux Defender 0.8.4 keeps the same host-ClamAV boundary and the full 20-asset release set, including x86_64/aarch64 AppImages, Flatpak bundles and classic amd64/arm64 Snap packages alongside the DEB, RPM helper, SBOM and checksum assets. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar; both manifests install the license under `/app/share/licenses/io.github.linux_defender.linux-defender/LICENSE`.

Audit rootkit findings now append the chkrootkit paths that triggered them, making its `/tmp` heuristic easy to verify.

A failed custom signature source now shows a Database warning with **Open database settings**, focusing and highlighting the matching row in **Preferences → Database → Custom Signature Databases** (including a URLhaus/provider row hidden by **Suggested**, with quoted config values parsed safely) without exposing API keys or private paths. The live error preserves the safe origin after redaction, and moving rows never swaps hidden providers.

The `RUSTSEC-2026-0724` D-Bus advisory is fixed: zbus 5.19.0 is vendored with upstream PR #2251's unknown-field/flag tolerance (no fixed 5.x release exists), the direct zbus 6 chain moves to 6.9.0, and the regenerated Flatpak cargo sources match the lockfile.

**Upgrading from the earlier Flatpak bundle:** releases through 0.8.3 used the sandbox `~/.var/app/io.github.linuxdefender.linuxdefender`. Flatpak sandboxes cannot read each other's data, so after installing this release copy the old `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launching, or re-enter settings. Native settings and data under `~/.config/linux-defender` and `~/.local/share/linux-defender` are unaffected. Upgrading the host helper replaces the old Polkit policy with `io.github.linux_defender.linux-defender.policy`.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

This description is prepared for store review. The `v0.8.4` GitHub release is not published yet; `v0.8.3` remains the latest published release. A Flathub listing would be created only by a maintainer's reviewed human submission, and none is currently published.
