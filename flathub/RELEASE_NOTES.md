# Linux Defender 0.8.2 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linuxdefender.linuxdefender.png)

<p align="center">
  <strong>Linux Defender 0.8.2 is released for the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

This quality and parity release makes scan progress cumulative across targets, speeds automatic VirusTotal hash checks with live progress, and makes the opt-in automatic hash check wait consistently before scans finish. VirusTotal and urlscan.io inspection now runs automatically with every configured key combination, shows combined and per-service result cards with hash evidence and slow-check warnings, and shares one API-key setup; YARA Rules and YARA-X share one Preferences page, routine rkhunter warnings are classified correctly, both rootkit tools survive saved deep-scan results, the limited audit scan stays synchronized across Audit, Overview and Preferences, and stale private daemon-scan list files are cleaned up automatically. Linux Defender 0.8.2 keeps the same host-ClamAV boundary and the full 20-asset release set, including x86_64/aarch64 AppImages, Flatpak bundles and classic amd64/arm64 Snap packages alongside the DEB, RPM helper, SBOM and checksum assets. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

This description is prepared for store review. The `v0.8.2` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed submission, and none is currently published.
