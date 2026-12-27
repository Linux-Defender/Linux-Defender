# Linux Defender 0.8.3 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linux_defender.linux-defender.png)

<p align="center">
  <strong>Linux Defender 0.8.3 is released for the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

This scan-progress hotfix makes progress cumulative and monotonic across multiple targets and daemon shards, aligns native and Flatpak directory counts with ClamAV's default 15-level recursion, and replaces the snapping native progress control with a smooth, accessible custom bar in native, AppImage and Flatpak builds. Linux Defender 0.8.3 keeps the same host-ClamAV boundary and the full 20-asset release set, including x86_64/aarch64 AppImages, Flatpak bundles and classic amd64/arm64 Snap packages alongside the DEB, RPM helper, SBOM and checksum assets. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

This description is prepared for store review. The `v0.8.3` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed submission, and none is currently published.
