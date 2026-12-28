---
title: Rust/Tauri desktop and tray architecture
description: How Linux Defender separates its headless Rust core, Tauri UI, and native SNI tray.
---

Linux Defender is a Rust core plus a Tauri 2 desktop application with a React/TypeScript frontend. The core owns scanning, persistence, scheduling, host integration, and privilege-sensitive behavior; it has no Tauri or GTK widget dependency. The desktop owns WebKitGTK presentation, native dialogs, single-instance forwarding, and the pure-Rust StatusNotifierItem (SNI) tray.

Linux Defender now uses the `io.github.linux_defender.linux-defender` application ID in desktop metadata and Tauri. The core migrates the old per-user ClamUI settings and data directories on first launch. A collision between old and new non-empty data directories is merged into the current tree and the legacy directory is renamed `<name>.migrated`, preserving both copies.

```mermaid
flowchart TB
  accTitle: Linux Defender Rust/Tauri architecture
  accDescr: A React frontend makes allowlisted requests to the Tauri native runtime, which calls the headless Rust core. Core events return over one event stream. The native runtime also owns in-process SNI and DBusMenu tray integration.
  UI[React / TypeScript frontend] -->|request operation + JSON args| Runtime[Tauri native runtime]
  Runtime -->|allowlisted core dispatch| Core[linux-defender-core]
  Core -->|Event event + data| Runtime
  Runtime -->|linux-defender-event| UI
  Runtime --> Tray[Pure-Rust SNI + DBusMenu]
  Tray -->|quick scan / update / profile / quit| Runtime
```

## Responsibilities

| Component | Responsibility |
| --- | --- |
| `crates/linux-defender-core` | Headless domain dispatch, XDG persistence, ClamAV host commands, scheduler, quarantine, i18n, and helper protocol |
| `desktop/src-tauri` | Tauri commands, event bridge, native dialogs, safe external/path opening, single instance, lifecycle, and SNI tray |
| `desktop/src` | React pages, navigation, i18n rendering, notifications, and typed frontend API |
| `/usr/bin/linux-defender-apply-preferences` | Native privileged helper implementing the authenticated protocol-v4 host-configuration boundary |

## Localization and credits

`po/LINGUAS` lists every tracked gettext catalog excluding the source language `en`; `po/DRAFT_LINGUAS` names the tracked catalogs that are not shipped yet (currently `ja`). Shipped catalogs are `LINGUAS` minus `DRAFT_LINGUAS`: `de`, `es`, `et`, `fr`, `hu`, `it`, `nb`, `pt_BR`, `sv`, `tr`, `vi`, and `zh_CN`, plus the source `en`. The Rust core supplies the selected catalog and its plural rule to the CLI, tray, and frontend; catalog extraction, loading, and packaging have no Python runtime dependency.

The root [`AUTHORS`](https://github.com/Linux-Defender/Linux-Defender/blob/main/AUTHORS) file is the canonical contributor list. The Rust build embeds it so every package can render About contributor credits offline, in the file's exact order. About shows translator credits only when the active catalog contains genuine contributor names; the literal `translator-credits` message is not a credit.

## Request and event boundary

The frontend has one asynchronous request path:

```ts
request<T>(operation: string, args?: Record<string, unknown>): Promise<T>
```

The native `request` command routes only allowlisted core operations. There is no frontend filesystem, shell, process, arbitrary command, remote-navigation, or generic IPC permission. Operations use names such as `scanner.scan`, `updater.update`, `quarantine.restore`, and `settings.update`.

Path-taking operations validate at the Rust boundary: configuration load/save/apply, elevated config reads and elevation checks require both an exact runtime config grant (a regular `.conf` selected through the native `config` dialog purpose or a detected/loaded trusted config path, never a general scan/drop/VirusTotal/profile selection) and a core allowlist match (absolute normalized `.conf` that is a known ClamAV location, the configured path or a session-chosen config file, whose real location after symlinks is also allowed, with saved-target tracking so a stored symlink only remains usable where it led when saved); detection stays path-free. `open_path` only hands directories to the desktop opener when they are normalized, regular directories inside the app-owned config/data roots, selected exactly in a native dialog during the session, or the startup on-disk configured YARA rules folder; files, final symlinks (including trailing-slash variants) and unapproved paths are rejected. VirusTotal keyed requests target the exact HTTPS `www.virustotal.com/api/v3/` origin, and large-file upload URLs must use HTTPS on `www.virustotal.com`, the default port, no userinfo, query or fragment, and the expected non-empty `/_ah/upload/` path.

All runtime notifications share one event shape and one channel:

```ts
type LinuxDefenderEvent = { event: string; data: unknown }
// Tauri event channel: "linux-defender-event"
```

Important scan and update events include `scan-progress`, `scan-complete`, `update-progress`, and `update-complete`. The frontend must unsubscribe listeners when unmounted. Long-running requests execute off the Tauri UI thread; cancellation is scoped to the operation ID and never cancels an unrelated scan.

## Native tray

The tray is an **in-process pure-Rust** SNI/DBusMenu implementation. It does not start a Python service, does not use a newline-delimited stdin/stdout protocol, and does not depend on `libdbusmenu` or a GTK tray binding.

It publishes the standard StatusNotifierItem and DBusMenu endpoints when a watcher is available. Its menu preserves the live actions: show or hide the window, Quick Scan, Full Scan, saved-profile selection, database update, and Quit. Tray status follows normal/protected, warning, scanning, and threat states. In the normal protected state, the SNI payload carries the bundled official logo rather than asking the host icon theme to find it; that tray payload is separate from the main window's desktop association. If the desktop has no SNI watcher, Linux Defender remains fully usable and does not hide a requested file/folder scan window.

GNOME normally needs [AppIndicator Support](https://extensions.gnome.org/extension/615/appindicator-support/) or another SNI watcher; KDE Plasma, Cinnamon, MATE, and Budgie commonly provide one.

## Desktop lifecycle

The native runtime processes CLI arguments before GUI initialization. The seven `linux-defender` subcommands and `linux-defender --help` remain headless. For GUI launches, the single-instance handler forwards the working directory, decoded `file://` paths, and multiple selected files. Normal file launches scan every path; `--virustotal` uses only the first file and makes ignored extras visible to the user.

The desktop exposes only native helper commands for choosing paths, saving exports, copying text, opening an explicitly requested existing path, opening approved external URLs, closing or restarting the app (restart is refused while a scan is active), and reading startup state. It enforces a strict content-security policy and rejects webview/new-window navigation.

## Host and security boundaries

ClamAV remains a host-owned engine and database. Flatpak invokes host tools through `flatpak-spawn --host`; no package format bundles or pretends to replace ClamAV. The core's private, bounded host-probe runner is reused for read-only host inspections such as Audit checks and the Network socket snapshot, rather than exposing shell or process execution to the frontend. Protected host configuration uses the validated Rust helper, polkit, explicit destination allowlists, and `PKEXEC_UID` ownership checks. The protocol stays compatible with a trusted already-installed v4 helper during upgrades.

Core persistence stays compatible with the current XDG JSON and SQLite layouts. See [configuration](/Linux-Defender/docs/reference/configuration/) for locations and [development](/Linux-Defender/docs/contributing/development/) for the full validation and packaging workflow.
