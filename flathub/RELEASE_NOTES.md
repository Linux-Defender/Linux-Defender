# Linux Defender 0.7.4 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linuxdefender.linuxdefender.png)

<p align="center">
  <strong>Linux Defender 0.7.4 is released for the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

This patch adopts the applicable ClamUI changes since 0.6.1: VirusTotal uploads now require explicit consent and a re-checked SHA-256, VirusTotal work is cancellable, history and notifications show the file and verdict, request limits are configurable and persist across restarts, and both VirusTotal and urlscan honor environment or desktop proxy settings without bypassing SOCKS-only configurations. Freshclam service updates are confirmed or reported as a warning, proxy credentials are masked, unreadable ClamAV databases explain the permission fix, and dialogs restore keyboard focus. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar.

This description is prepared for store review. The `v0.7.4` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed submission, and none is currently published.
