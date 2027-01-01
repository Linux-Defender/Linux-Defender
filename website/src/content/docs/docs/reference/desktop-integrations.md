---
title: Desktop integrations
description: File-manager actions, tray behavior and the host-ClamAV boundary in every package format.
---

Linux Defender ships **eight** file-manager actions in two format-correct variants. All actions pass every selected path to the scanner; the VirusTotal Nautilus action submits only the first selected file because public services accept one URL at a time.

### Selecting more than one file

Hold `Ctrl` (or `Shift` for a range) in the file manager and the **Scan** action receives every selected path, files and folders alike, in one scan. A folder is scanned recursively, so one selection can cover a whole tree. VirusTotal checks stay one file at a time, because public services accept one URL per request: the VirusTotal action keeps the first selected file and the selection count is shown before anything is submitted.

| Action | Selection | What happens |
| --- | --- | --- |
| Scan (Nautilus, Nemo, Dolphin, Thunar) | any, including folders | every selected path is scanned in one run |
| VirusTotal (Nautilus, Nemo, Dolphin, Thunar) | one file | only the first selected file is submitted |

The behaviour is the launcher's, not the file manager's: `Exec=linux-defender %F` expands to every selected path, each one is passed through unchanged, and a name that starts with `-` stays a path rather than becoming a flag. Paths are taken relative to the folder you launched from when the file manager sends one, and the same rule applies to an AppImage that was started from a different directory. `parse_startup_targets` carries these rules and `startup_arguments_keep_every_clamav_target` proves a multi-file selection reaches the scanner intact.

| Desktop | Actions | Native formats | Flatpak |
| --- | --- | --- | --- |
| Nautilus / Files | Scan files, VirusTotal check | `linux-defender` scripts with a `clamui` compatibility fallback | `flatpak run io.github.linux_defender.linux-defender` scripts |
| Nemo | Scan, VirusTotal `.nemo_action` entries | staged from `data/` and `assets/integrations-native/` | format-correct Flatpak launchers |
| Dolphin / Konqueror | `.desktop` service menus for all file types and directories | `Exec=linux-defender ... %F` | `Exec=flatpak run io.github.linux_defender.linux-defender ... %F` |
| Thunar | Scan and VirusTotal "Send To" actions | staged by the native builder | Flatpak launchers |

The in-app **Preferences → Behavior → Configure Integration** manager is available in every packaged app build (DEB, AppImage, Flatpak, Snap, AUR and Nix), so formats that do not stage actions automatically can still add them with one click. It lists the four supported file managers in every packaged format: Flatpak actions call `flatpak run io.github.linux_defender.linux-defender`, while native and AppImage builds use the `linux-defender` launchers. An AppImage installs launchers that point at the exact running image, because a file manager does not inherit the AppImage's `PATH`. Source checkouts use the dedicated developer installer instead, so a running dev session never conflicts with packaged actions. Native packages and the AUR recipes stage their actions through package scripts and builders; the Nix package embeds the same launcher assets for the manager instead of running a post-install hook. The Fedora/RHEL RPM and the x86_64 Arch Linux helper package are helper-only; their desktop actions come from the AppImage, AUR app, or another app format.

### Running from a source checkout

`cd ~/Linux-Defender && git pull --ff-only`, then `cd desktop && bun run tauri dev` starts the app, but a source run installs **no** file-manager launchers — the context menu will not show Linux Defender until you install the package or stage the actions yourself. From the repository root run `./scripts/install-dev-integrations.sh` once; it installs all eight actions for Nautilus, Nemo, Dolphin/Konqueror and Thunar into your user XDG directories. A debug build loads its frontend from Vite on `127.0.0.1:1420`, so the generated launcher starts Vite if it is not already running, waits until it responds, and only then starts the app — no separate terminal and no stale release artifact. Dev actions use `ld-dev-` filenames and "(source checkout)" labels, so they coexist with the launchers installed by a native package, AppImage, or Flatpak — a packaged app will not silently replace them, nor will they replace packaged actions. Use `--manager dolphin` to install only one file manager, and `--remove` to undo only the dev actions. It never uses root or `pkexec`. Restart the file manager if the entries do not appear immediately.

## Compatibility

Pre-rename identifiers remain accepted as upgrade contracts: `clamui-apply-preferences`, `clamui-scheduled-scan`, `~/.config/clamui`, `~/.local/share/clamui`, `clamui.log*`, cron markers, and the native Nautilus `clamui` fallback. The old `clamui-event` IPC channel is retired. Flatpak scripts deliberately do **not** fall back to an unrelated host `clamui` application.

## Tray

The Rust native SNI/DBusMenu tray offers Show, Quick Scan, Full Scan, Update Database, scan profiles, and Quit. **Start in System Tray** hides ordinary launches only after the SNI item is accepted; launches with scan targets stay visible. Without a usable tray, closing the window quits instead of minimizing. On Sway/Hyprland install `waybar`, `grim`, and `dbus-send` with your package manager and run `bash scripts/validate-sway.sh`.

## Adaptive checks

Two bounded, opt-in checks complement ordinary scanning:

- **Automatic VirusTotal hash check** (post-scan card on the Scan page or Preferences → VirusTotal → Behavior): after a local scan, every eligible scanned file hash is looked up at VirusTotal across Quick Scan, custom targets, custom profiles, scheduled and CLI scans. The selection follows the active profile's recursion, hidden-file, symlink, size, exclusion and file-count rules; empty, duplicate, oversized, too-deep, skipped-symlink, hidden-by-profile and inaccessible files are counted as skipped with reasons, and one pass is capped at 100 files, 100 MiB per file and 512 MiB total. File contents are never uploaded; a configured key is required. Every scan path (GUI, CLI, scheduled and device) waits for an enabled pass before announcing completion, cancelling stops the pass, and online detections block Shut Down When Done like a local finding. Hiding the hash card with the other post-scan cards keeps Latest scan directly under the scan actions. The **Automatic hash check** switch, wait explanation and slow-check warning are identical in the Scan card and **Preferences → VirusTotal → Behavior**, stay synchronized through `settingsSync.ts`, and the Scan card links straight to **VirusTotal preferences**. The wait warning also names VirusTotal's default 4-per-minute and 500-per-day hash-lookup limits and points to **Request Limits** for keys with higher quotas. During the pass, candidate hashing overlaps earlier API lookups and the Scan panel reports live checked-of-total progress; identical file contents within one pass reuse the first lookup, while every checked file still receives a result row and log entry. Scan and Results show the local verdict separately from the automatic badge and summary (`No detections` only for clean results; `Detections found`, `Not found on VirusTotal`, `Pending`, `Completed with errors` and skipped labels otherwise), per-file verdicts and the skipped-reason breakdown; a missing key or unavailable keyring is reported as skipped with setup guidance instead of looking clean. Each manual file/folder result and automatic hash row shows its SHA-256 (with **Copy Hash**), duration and **View on VirusTotal** report link, and the file, folder and automatic-hash cards warn that checks can take a while. Overview and Statistics show the same matching badge and summary on their **Latest scan** cards. URL checks (both VirusTotal and urlscan.io) show each service's URL SHA-256, **Copy Hash**, duration and open-report button, warn that URL checks can take a while, and are logged with their URL SHA-256 under the VirusTotal or urlscan.io filter (**URLSCAN LOG** for urlscan entries) without raw URLs.
- **Limited local malware scan** (System security audit): adds a non-recursive local ClamAV pass over top-level files in `/etc`, `/home` and `/tmp` to the audit. It is off by default and available in Preferences → Behavior → Scan Behavior, the Audit controls, and the Overview Quick actions header; changes stay in sync. The result enters the shared Latest scan/Results view, applies the automatic VirusTotal hash check when enabled, and the audit scan never triggers Shut Down When Done.

Both default to off and never submit data without your explicit opt-in.

## Host boundary

Every integration runs host-installed `clamscan`, `clamdscan`, and `freshclam`. Flatpak reaches those tools through `flatpak-spawn --host`. No format bundles a scanner engine or signature database. Protected host configuration goes only through the version-matched privileged helper and polkit; no automated check invokes `pkexec`.
