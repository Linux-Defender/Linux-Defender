# Linux Defender 0.8.5 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linux_defender.linux-defender.png)

<p align="center">
  <strong>Linux Defender 0.8.5 is available as the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

`v0.8.5` is the latest published release, following `v0.8.4`. This security-hardening and ClamUI-parity maintenance release keeps the Flathub-compliant `io.github.linux_defender.linux-defender` application ID and the host-ClamAV boundary. It tightens config path and native path-grant boundaries, restricts file opening to approved directories, keeps VirusTotal uploads on the exact HTTPS VirusTotal origin, syncs reviewed ClamUI security and translation work through `c725ffed`, improves version and release-truth guards, and documents how to diagnose a coexisting legacy 0.8.3 Flatpak launcher. It keeps the full 20-asset release set, including x86_64/aarch64 AppImages, Flatpak bundles and classic amd64/arm64 Snap packages alongside the DEB, RPM helper, SBOM and checksum assets. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar; both manifests install the license under `/app/share/licenses/io.github.linux_defender.linux-defender/LICENSE`.

Configuration actions now accept only known ClamAV locations, the configured path or a regular `.conf` file chosen for the config purpose, with symlink-target, saved-target and Flatpak host-path checks. File opening accepts only approved directories, rejecting files and symlink escapes. VirusTotal upload URLs and keyed API requests require the exact HTTPS origin and path, and API keys remain fully masked.

ClamUI was reviewed through the reviewed pin with zero freshness drift: config/symlink/saved-target, `open_path`, VirusTotal origin, translation and blog/cover work was checked against local code and either ported or intentionally declined. The MCP assistant version is now read from its package manifest, active desktop mock versions match the workspace version, and release/install/stale-phrase guards fail closed on drift.

**Upgrading from the earlier Flatpak bundle:** releases through 0.8.3 used the sandbox `~/.var/app/io.github.linuxdefender.linuxdefender`. Flatpak sandboxes cannot read each other's data, so after installing this release copy any needed old `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launching, or re-enter settings. Native settings and data under `~/.config/linux-defender` and `~/.local/share/linux-defender` are unaffected. If the old ID is still installed, both launchers are named Linux Defender and About reports the running app's version; remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` after migration and launch `flatpak run io.github.linux_defender.linux-defender`.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

This description is ready for store review. The `v0.8.5` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed human submission, and none is currently published.
