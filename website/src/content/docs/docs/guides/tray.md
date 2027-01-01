---
title: Use the system tray
description: Run Linux Defender in the background when the desktop supports SNI.
---

Linux Defender's tray is optional. It uses an in-process, pure-Rust StatusNotifierItem and DBusMenu implementation. It does not run the retired Python tray subprocess and does not require a GTK or `libdbusmenu` tray binding. KDE Plasma, Cinnamon, MATE, and Budgie generally provide an SNI watcher; GNOME requires [AppIndicator Support](https://extensions.gnome.org/extension/615/appindicator-support/) or another compatible watcher. On Sway and other wlroots compositors, add a tray watcher to your bar (for example `waybar` with a `tray` module); the tray does not need a Python process or a `libdbusmenu` binding. Native dialogs there normally need `xdg-desktop-portal-wlr`. Sway wiring is checked every commit and an initial nested session pass is recorded below; pointer-driven interaction remains a documented human desktop boundary ([release verification boundaries](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md#live-verification-boundaries)).

## Configure behavior

In **Preferences → Behavior**:

- **When closing window:** choose minimize to tray, quit, or ask. Without a tray, closing quits.
- **Start in System Tray:** hides ordinary launches after the native SNI item is accepted. Launches with a scan target stay visible.
- `start_minimized` controls launching with the window hidden and `close_behavior: "minimize"` controls the close button; both live in `settings.json`.

Verify that your desktop actually shows the icon before relying on background startup. A tray failure does not prevent normal GUI use.

If the tray disappears while Linux Defender is hidden, for example because AppIndicator Support was turned off, start Linux Defender again to show the window. A tray watcher that only leaves the bus no longer brings a hidden window back when GNOME locks the screen or enters standby; a failed tray registration still reveals it so the window is not lost ([#711](https://github.com/linx-systems/clamui/issues/711)).

## Tray actions

Right-click the icon to show/hide the window, run Quick Scan or Full Scan, select a saved profile, update definitions, or quit. The normal protected state uses Linux Defender's bundled official logo, so source, AppImage, Flatpak, and Debian installs do not depend on a host icon-theme asset. Temporary warning, scanning, and threat states retain their desktop status indicators. While a scan or definition update is running, the tray icon animates and its tooltip and menu identify the busy state; the scan and update actions stay unavailable until that operation finishes. Scans continue when the window is hidden. **Quit** while a scan runs asks first:
**Cancel Scan and Close** stops the scan and then closes the window, **Keep
Scanning** returns to it, and if the scan does not stop within five seconds the
app stays open so the operation is never abandoned in an unknown state.

## Autostart

**Preferences → Startup → Launch at login** writes a user autostart entry so Linux Defender starts when you sign in; turning it off removes the entry. The entry is owned by the current user and starts the installed app directly (Flatpak installs use `flatpak run`). Keep path scans separate: passing a file or folder deliberately opens the window. The setting is stored as `launch_at_login` in `settings.json`, so no manual `.desktop` file is needed.

### Validate on Sway

Sway wiring is checked in every commit (Rust SNI tray, AUR `waybar`/`sway`/
`xdg-desktop-portal-wlr` optdepends, and these guides). Interactive validation
is a human desktop boundary; from a running Sway session with `waybar`'s `tray`
module configured:

```bash
# Arch/CachyOS example; use your distro package manager:
sudo pacman -S --needed sway waybar grim dbus-send
sudo apt install sway waybar grim dbus-send      # Debian/Ubuntu
sudo dnf install sway waybar grim dbus-send      # Fedora
bash scripts/validate-sway.sh
```

The helper requires `sway`, `waybar`, `grim`, and `dbus-send`; it launches the
app, captures the screen, and prints a checklist: tray icon visible, right-click
menu actions, minimize/restore with scans continuing, native dialogs through the
portal, and an EICAR scan with a clean debug log. A green repository check does
not replace that pass.

**Recorded validation (2026-11-24):** Linux Defender was launched inside a
nested Sway 1.12 session with Waybar 0.16.0 and the `tray` module. Waybar logged
`Tray::onAdd ... title='Linux Defender'`, the icon appeared in the bar, and a
`grim` capture showed the full desktop window rendering correctly with no
application error output. Right-click menu interaction, minimize/restore with an
active scan, and native portal dialogs were **not** exercised in that pass and
remain open for interactive desktop validation.

For design, native event handling, lifecycle, and security limits, see [Rust/Tauri desktop and tray architecture](/Linux-Defender/docs/contributing/architecture/).