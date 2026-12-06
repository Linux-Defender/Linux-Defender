# Linux Defender 0.7.5 release description

![Linux Defender icon](https://raw.githubusercontent.com/Linux-Defender/Linux-Defender/main/icons/io.github.linuxdefender.linuxdefender.png)

<p align="center">
  <strong>Linux Defender 0.7.5 is released for the Linux desktop security scanner.</strong><br>
  Host ClamAV, quarantine, and a native GTK experience in one sandboxed app.
</p>

This release adds the ClamUI tray busy animation with scan and update menu targets, a Network page grouped by program, and an optional in-window title bar with minimize, maximize/restore and close controls. Daemon scans retry clamd descriptor rejections through stdin using the effective stream limit, report oversized streams as skipped instead of clean, and turn an all-skipped scan into an error. The Flatpak keyring uses `secret-service` 5 with Rust crypto and retries one transient D-Bus arguments error. Swedish joins the translated catalogs at 1,675 messages. Flatpak continues to install `flatpak run` launchers for Nemo, Nautilus, Dolphin and Thunar.

This description is prepared for store review. The `v0.7.5` GitHub release is published; a Flathub listing would be created only by a maintainer's reviewed submission, and none is currently published.
