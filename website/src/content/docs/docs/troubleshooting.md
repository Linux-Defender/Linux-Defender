---
title: Troubleshooting
description: Resolve host ClamAV, Wayland, daemon, helper, online-check, and scan issues.
---

## ClamAV is missing or definitions are old

Linux Defender uses the host ClamAV tools and the database directory selected by host configuration. Check the engine and database versions in **Database**, or run:

```bash
clamscan --version
freshclam --version
```

Use the distro's FreshClam service or timer to update signatures. On systemd hosts, check `systemctl status clamav-freshclam-once.timer` (or the distribution's equivalent one-shot timer) and its service journal. Do not run a second `freshclam` process while the service is updating the same database. A warning that FreshClam could not notify `clamd` means there is no reachable daemon socket; it does not undo a database update that passed its database test.

If a manual or forced update stops for inactivity, check host `freshclam` output and connectivity. **Preferences → Behavior → Database Updates** controls the allowed time without stdout or stderr output (10 minutes by default). Active updates have no total time limit; signaling an existing update service is not subject to this setting. When the `clamav-freshclam` service is running, both normal and forced updates ask that service to update via `SIGUSR1` — a forced update never tries to start a second `freshclam` beside it.

## A custom signature source fails and later sources are skipped

FreshClam processes `DatabaseCustomURL` entries in the order written. Some freshclam versions stop the custom-URL phase after one source fails, for example when a provider returns HTTP 410 Gone, so later custom sources are not attempted. Remove or replace the failing URL under **Preferences → Database → Custom Signature Databases**, then run the update again. When FreshClam reports which custom source failed, the Database update log shows a warning with an **Open database settings** button. The button opens **Preferences → Database** and highlights the matching custom URL, including a provider row hidden by the **Suggested** filter, without exposing API keys or full private paths. The failure of a third-party source does not invalidate the official ClamAV database update, but do not assume later custom sources were refreshed until a successful update run lists them.

## Legacy data directories were merged

On first launch, Linux Defender moves a legacy `clamui` directory to its current name. If both old and new directories contain files, the legacy files are merged into the current tree and the old directory is renamed `<name>.migrated`; nothing is deleted. If you want to choose which copy wins, back up both directories before starting the upgraded app:

```bash
cp -a ~/.config/clamui ~/.config/linux-defender ~/ld-config-backup/
cp -a ~/.local/share/clamui ~/.local/share/linux-defender ~/ld-config-backup/
```

After startup, compare `settings.json` and `profiles.json` with the backups if the result is not what you expected. Profiles differ only in IDs and timestamps, so either copy is equivalent. Log JSON files present in only one `logs/` directory can be copied into the other; the log index detects external files and rebuilds itself. Keep the backups until the app opens and your history and settings look right.

## The data directory is unexpectedly large

A killed or crashed daemon scan can leave a private `.linux-defender-clamdscan-<pid>-<sequence>.list` file in the data directory (`~/.local/share/linux-defender`). Normal scans remove their own file immediately, and the next scan removes any leftover older than seven days. You can also delete an older leftover once no scan is running. It only contains target paths that scan was about to read.

## The desktop does not start on Wayland

The native app uses Tauri with WebKitGTK 4.1 and GTK 3. On some Wayland and NVIDIA combinations, WebKitGTK's DMA-BUF renderer can fail during startup with `Error 71` or leave a blank window. When the NVIDIA proprietary driver is present, the native runtime now sets `WEBKIT_DISABLE_DMABUF_RENDERER=1` before creating the webview. To force the workaround on another driver, or to opt out, set the variable yourself:

```bash
WEBKIT_DISABLE_DMABUF_RENDERER=1 bun run --cwd desktop tauri dev
```

On Debian-family hosts, confirm the native runtime libraries with `dpkg -l libwebkit2gtk-4.1-0 libgtk-3-0`. A build on a newer distribution does not establish the Ubuntu 22.04 compatibility baseline.

An explicit `WEBKIT_DISABLE_DMABUF_RENDERER` value in the environment is never overridden. The workaround may reduce hardware acceleration. If it fixes startup, report the desktop session, GPU driver, and exact error.

If the window still opens blank, the native runtime writes one warning to the debug log after ten seconds if React has not reported that it mounted (a warning beginning `startup watchdog:` and typically containing `page never mounted`). The frontend sends the existing `app.startup_ready` operation once it mounts, so the warning narrows the failure to the WebView bundle, the React error boundary, catalog loading, or an IPC reply. A caught render error is shown in the window with a **Retry** button instead of leaving it blank. Include that log line and the desktop session in a report. The startup-stage warning is written to the debug log under the app's data directory (native installs: `~/.local/share/linux-defender/debug/linux-defender.log`; Flatpak installs: the sandbox-owned data directory). The boot diagnostic shown in a stalled window reports the exact path from the running app.

The debug line distinguishes three cases: `setup unfinished` means Tauri native setup did not complete; `UI thread blocked` means the GTK loop stopped responding; `page never mounted` means the window exists but React did not report readiness. For a persistent blank window, start the app with `WEBKIT_INSPECTOR_HTTP_SERVER=127.0.0.1:9222` and run `python3 scripts/inspect-blank-window.py` to read the WebKit console and DOM. The inspector can itself freeze startup on some systems; remove the variable before a normal launch and include the inspector output in the report.

## Stopping a development session prints code 143 or a beforeDevCommand error

`./scripts/local-run.sh` and `bun run --cwd desktop tauri dev` both invoke `scripts/tauri-graceful.sh` through the `tauri` package script. For `dev`, the wrapper starts the Tauri CLI in its own session and turns the terminal interrupt (SIGINT), `SIGTERM`, or `SIGHUP` into one `SIGINT` for that session, waits for Vite, cargo/rustc and the app to drain, then exits `0`. Stopping a build or the running window no longer prints Bun's `script "dev" exited with code 143` or Tauri's `The "beforeDevCommand" terminated with a non-zero status code`.

A second interrupt escalates to `SIGTERM`, and a third to `SIGKILL`, for a wedged build. A real dev failure still exits non-zero, so scripts and CI do not hide errors. If a stop ever leaves port 1420 busy, run `./scripts/local-run.sh`, which frees only this repository's stale Vite process before starting. Bypassing the package script with a direct Tauri CLI invocation can still print the old shutdown messages.

## ClamAV daemon uses high CPU or memory

`clamd` is the host engine and keeps its signature database in memory; a few hundred MiB of RSS is normal. High CPU usually means an active scan — check the **Scan** view and cancel it there if you no longer need it. Linux Defender scopes cancellation to its own operation IDs and terminates the host command process group, so stopping a scan here does not kill unrelated host ClamAV work.

Processes whose arguments contain another product's data path (for example `~/.var/app/io.github.linx_systems.ClamUI/...`) belong to that application, not Linux Defender. If they stay idle for a long time with large `--file-list` batches, they are stale scans from the other product; close or uninstall that app rather than killing the host `clamd` daemon. `clamdscan --ping 1` returning `PONG` means the host daemon itself is healthy.

## Daemon backend is unavailable

The daemon backend needs host `clamd` and `clamdscan`, a running daemon, and a socket accessible to the current user. Select **Auto** or **Clamscan** if you do not need the daemon. Check the service name and socket from your distribution; Fedora commonly uses `clamd@scan` and `/etc/clamd.d/scan.conf`. See the [backend guide](/Linux-Defender/docs/reference/scan-backends/).

Check the daemon on Debian-family hosts with `sudo systemctl status clamav-daemon`, start it with `sudo systemctl enable --now clamav-daemon`, and confirm the client with `clamdscan --version`.

On Fedora/RHEL hosts the service is usually `clamd@scan` and the configuration is `/etc/clamd.d/scan.conf`. If `systemctl status clamd@scan` reports `start-limit-hit`, inspect `journalctl -u clamd@scan -n 50`, reset the failed state with `sudo systemctl reset-failed clamd@scan`, and check the configured socket mode/group plus SELinux denials (`sudo ausearch -m avc -ts recent` or the audit log) before starting it again. To see the real startup error that `start-limit-hit` hid, run `sudo clamd -c /etc/clamd.d/scan.conf --foreground` (interrupt it in the terminal to stop it). An SELinux denial or a bad host configuration can stop every restart attempt; Linux Defender reports the host service state and does not change SELinux policy or unit files on its own. The daemon is optional: **Auto** falls back to `clamscan` when it is unavailable, and scheduled scans run with the configured backend. Flatpak builds call the host service through `flatpak-spawn --host`.

Daemon scans use a protected transport for long paths. A name containing a newline or carriage return is sent through `clamdscan` stdin instead of the newline-delimited file list, so one unusual name does not abort the rest of the scan. Unix file names cannot contain NUL bytes.

## A scan says no virus database was found

The Database page reports a missing or unreadable database first with a short **No readable virus database was found** state; expand **Technical details** beside **Database freshness** to see the full host probe diagnostics, including fallback paths and permission errors. Check the host `DatabaseDirectory` in `clamd.conf` or `freshclam.conf`, file permissions, and the path shown on the page. Flatpak builds call host ClamAV; they do not need duplicate database files copied into the sandbox. The recognized-file inventory is not proof that a running daemon has loaded every detected file.

## Local YARA rules do not load

Open **Preferences → YARA Rules** and use the **Local ClamAV YARA rules** group in the top **YARA-X** card to choose a readable directory containing regular `.yar` or `.yara` files. ClamAV supports a subset of YARA syntax. Linux Defender combines those files with the configured system ClamAV database for standalone scans and refuses a YARA-only scan. See [ClamAV's YARA notes](https://docs.clamav.net/manual/Signatures/YaraRules.html).

## YARA-X rules do not update or load

Check **Preferences → YARA Rules → YARA-X** for the engine version, installed release, compile skips, and last check time, or run `linux-defender yara status`. **Enable YARA-X Rules** must be on for scans to use the engine; turning it on downloads the selected package, and **Update Rules Now** retries immediately. A download fails closed when GitHub publishes no SHA-256 checksum or the digest does not match, leaving the previous package active. Check network access to the YARA Forge releases on GitHub and that the `yara/` data directory is owner-writable. Rule matches are intentionally left for manual review and are never quarantined automatically. A build without the YARA-X feature says the engine is not included; ClamAV scans continue to work. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/).

## VirusTotal or urlscan does not return a result

Check network connectivity, the VirusTotal key in **Preferences → VirusTotal**, the urlscan key in **Preferences → urlscan.io**, rate limits, provider status, and the per-service result cards shown in the combined assessment, each with its status, details, URL SHA-256, **Copy Hash**, duration, slow-check warning, and open-report button. URL checks can take a while — especially VirusTotal analysis and urlscan processing. URL submissions are logged with their URL SHA-256 under the VirusTotal or urlscan.io filter (the urlscan detail pane uses **URLSCAN LOG**); raw URLs are not stored in logs. **Automatic hash check** in Preferences → VirusTotal → Behavior (the same saved switch as the Scan page's automatic VirusTotal hash card; both show the wait explanation and slow-check warning, stay synchronized, and the Scan card links to **VirusTotal preferences**) is off by default; when enabled with a configured key, every completed scan — Quick Scan, custom targets, custom profiles, scheduled and CLI — checks eligible scanned file hashes with VirusTotal using the active profile's recursion, hidden-file, symlink, size, exclusion and file-count rules, capped at 100 files, 100 MiB per file and 512 MiB total. Only hashes are sent — file contents are never uploaded — and empty, duplicate, oversized, too-deep, skipped-symlink, hidden-by-profile and inaccessible files are skipped with reasons shown in Results. When enabled, every scan path waits for the pass to finish or be cancelled before announcing completion, the progress panel names the hash phase and shows live checked-of-total progress, and the automatic badge reports **No detections** only after a completed pass with no detections; a missing record shows **Not found on VirusTotal**, pending shows **Pending**, and unknown/error results show **Completed with errors**, never green. A missing key or keyring problem shows as skipped instead of clean. If a key was copied with a trailing newline or spaces, re-enter it: keys are trimmed before storage and before the request, and `Invalid API key` can also mean the provider rejected the credential. The app never reveals stored key characters in the UI, logs or IPC replies. If a locked or unavailable keyring is reported, the ready area, confirmation and service card name that state instead of calling the key unconfigured, and the other configured service still runs. A failed service shows its error on its card and leaves the combined assessment **Partial** while the other service's details and open-report button stay available. Each card names the **Checked URL** and **Source** (VirusTotal multi-engine analysis versus a urlscan.io submission receipt, not an antivirus verdict), and VirusTotal findings expand to show the engines, results and categories that reported something. A file or URL result may take time after upload or analysis; automatic VirusTotal hash checks can also take a while with many eligible files. Hashing runs locally while earlier lookups are in flight, and identical file contents within one pass share a single lookup to save quota; every checked file still appears in Results and Logs. VirusTotal's default shared rate limits are 4 hash lookups per minute and 500 per day, adjustable under **Request Limits** in **Preferences → VirusTotal** when your key allows more. The app never uploads file contents or submits URLs automatically; when you explicitly enable Automatic hash check it sends only file hashes, and URL submissions still require confirmation. Review each confirmation carefully: VirusTotal and urlscan have different retention and sharing options. Never upload private files or URLs without authorization.

Online lookups follow `HTTPS_PROXY`, `ALL_PROXY`, and `NO_PROXY` when set. Otherwise Linux Defender asks the desktop proxy resolver (GNOME settings, or the proxy portal inside Flatpak), so a PAC script or system proxy applies without extra configuration. SOCKS-only answers are refused rather than bypassed; configure an HTTP proxy or set `HTTPS_PROXY`. TLS still ends at the provider with bundled web roots, and redirected API requests are not followed.

## A privileged settings change is blocked

Protected host settings require a trusted helper and graphical Polkit authorization. Linux Defender 0.8.5 is the latest published release; the matching signed DEB and RPM helper packages are attached to `v0.8.5`, and the signed x86_64 Arch Linux helper package joins the next release cut.
The previous `v0.8.3` release keeps its own matching helper package. Legacy helper protocol and package identifiers remain for upgrade compatibility. Use only a helper whose owner, permissions, protocol, version, and architecture have been independently verified, and never install a helper from a different product release or bypass trust checks.

If authorization is cancelled or a helper check fails, the protected write remains blocked. Review the exact failure and retry only after a verified helper is available. If an apply fails after some host files were written, use **See Configuration** to inspect each target before manually changing it; the view is read-only. Settings saved before the failure stay saved; the failure only affects the remaining protected writes.

On NixOS there is nothing to install from the app: the helper and its Polkit policy come from the Configuration module, `install-privileged-helper` reports that instead of writing into the store, and the ClamAV configuration pages show the files the store provides read-only, pointing at the matching option (`services.clamav`, `services.clamav.daemon`). Change the value in `configuration.nix` and rebuild; an edit made from the app would be undone by the next build.

When running a source build, the helper binary is built next to the desktop executable. In that case Linux Defender detects it and offers **Install Helper** in the blocked-settings dialog even on distributions without a packaged helper (for example Arch/CachyOS). That action uses pkexec to install the same trusted binary that was built with the application; it does not download or substitute an engine or a helper from another release. On a packaged install, install only the version- and architecture-matched helper package. The signed x86_64 Arch Linux helper package (`linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` with `.asc`) is built by CI for the next release cut; it installs the same helper and Polkit policy on Arch/CachyOS.

Flatpak and AppImage release assets do not include a separately packaged privileged helper. Flatpak stays sandboxed and can install the matching signed host helper package only through an explicit graphical Polkit-authorized host action on supported Debian, Fedora, and Arch Linux hosts once matching release assets exist; AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Scanning, quarantine, history and every other feature work without it, and nothing installs or starts when the app opens or exits.

## About shows an older version after a Flatpak upgrade

**Old and new Flatpak both installed?** The retired ID `io.github.linuxdefender.linuxdefender` (used before 0.8.4) can stay installed beside the current ID.
Both launchers are named Linux Defender; About shows the version of the app that is actually running. After copying any settings you need, remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` (decline the sandbox-deletion prompt if you still need its files) and launch the current app with `flatpak run io.github.linux_defender.linux-defender`.

## File-manager action or tray icon is absent

Linux Defender's integration actions depend on the desktop and file-manager version. The in-app **Preferences → Behavior → Configure Integration** manager is available in every packaged build, including Flatpak and Nix; DEB, Snap, AppImage, and AUR install the same actions through their package or builder scripts, while the Nix package embeds the launcher assets for the manager. The Fedora/RHEL RPM and the x86_64 Arch Linux helper package install only the privileged helper and policy, with actions supplied by the accompanying app format (AppImage stages the native launcher assets in `usr/share/linux-defender/integrations`). Recheck the manager after installing or repairing integrations, then restart the affected file manager or desktop session. The tray requires an SNI watcher; GNOME users may need [AppIndicator Support](https://extensions.gnome.org/extension/615/appindicator-support/). Nautilus helper logs under `~/.cache/linux-defender/` record counts and exit status only, never the selected paths. Report the desktop environment and exact file-manager version if an action is missing.

## Scans are slow or report a false positive

- Use **Auto** or a running daemon for repeated scans; standalone `clamscan` reloads definitions each run.
- Check that the account can read the targets and do not unplug removable media during a scan.
- Keep archive and file-size limits finite; untrusted archives can consume CPU, memory, and disk.
- Quarantine first, then research the exact ClamAV signature and file provenance. Heuristic detections can be false positives.
- Compare online reputation only when sharing the file or URL is acceptable; an online reputation result is not a local antivirus verdict.

## Quarantine, schedules, and logs

A restore refusal can mean the destination exists or the saved file's integrity check failed; do not bypass that check. Export important logs before **Clear All** because clearing is permanent. Scheduled scans need an enabled user systemd timer or cron job and a powered-on machine at run time. Check a schedule without changing data:

```bash
linux-defender-scheduled-scan --dry-run
systemctl --user list-timers
crontab -l
```

The canonical CLI command is `linux-defender-scheduled-scan`; the pre-rename `clamui-scheduled-scan` name remains accepted for existing schedules.

## Upgrading the host ClamAV engine

Linux Defender and ClamTk are frontends; neither ships or installs a scanner engine. The engine version comes from your distribution's `clamav` package. On CachyOS/Arch, sync the repositories and upgrade the package, then verify all three host tools report the same version:

```bash
sudo pacman -Syu
clamscan --version
clamd --version
freshclam --version
pacman -Q clamav
```

Run `./scripts/check-clamav-host.sh` from the checkout for a read-only report of installed and repository versions, daemon state, and signature health. ClamAV 1.5.5 (released 2026-11-18) is a **patch** release. Upstream fixes address crafted-input crashes, memory-safety bugs and denial-of-service cases (including CVE-2026-76422, -76411, -76415, -76414, -76416, -76417, -76421, -76430, -76515 and -76516), improve OpenSSL 4 compatibility, HTML/XML classification, hashing overhead, `sigtool` MD5 edge cases and `clamsubmit` submissions. It does **not** claim a higher malware detection rate: signature quality comes from the independently updated database. See the [official 1.5.5 release notes](https://github.com/Cisco-Talos/clamav/releases/tag/clamav-1.5.5) and [official downloads](https://www.clamav.net/downloads). Prefer your distribution package; upstream `.deb`/`.rpm` files are not drop-in upgrades for Arch/CachyOS.

After an engine upgrade, restart the running daemon so it loads the new library and its database; on systemd hosts that is usually `sudo systemctl restart clamav-daemon` (CachyOS service names can differ — check `systemctl status clamav-daemon`). Signatures are separate: FreshClam or the distribution timer updates them, and a daemon that was started before the update may need a reload/restart to see new definitions. Linux Defender's **Update Database** asks the host updater; it never installs packages, replaces the engine, or silently enables third-party feeds. The privileged helper is only for protected application configuration and always needs interactive authorization.

## Restart Now does nothing

The in-app restart is refused while any scan or operation is active. Wait for it to finish or cancel it, then press **Restart Now** again. If the window still does not return, restart Linux Defender manually from your desktop session or terminal. No settings are lost by a refused restart.

## Still stuck?

Collect the Linux Defender commit, ClamAV version, distribution, desktop environment, scan backend, and exact error. Open a [GitHub issue](https://github.com/Linux-Defender/Linux-Defender/issues). Report security vulnerabilities through the [private security policy](/Linux-Defender/docs/contributing/security/), not a public issue.
