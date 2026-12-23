# Linux Defender 0.8.1 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linuxdefender.linuxdefender.png)

<p align="center">
  <strong>Linux Defender 0.8.1 is released for the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

This patch release fixes Flatpak launch-at-login by writing each `flatpak run` argument separately, makes `tauri dev` shut down cleanly without vendored glib warnings, restores and guards the release blog story, and hardens the release signer, website dependency pins and CI gates. Linux Defender 0.8.1 keeps the same host-ClamAV boundary and the full 20-asset release set, including x86_64/aarch64 AppImages, Flatpak bundles and classic amd64/arm64 Snap packages alongside the DEB, RPM helper, SBOM and checksum assets. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar.

This description is prepared for store review. The `v0.8.1` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed submission, and none is currently published.
