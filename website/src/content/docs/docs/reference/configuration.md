---
title: Configuration reference
description: XDG data, settings, profiles, and the protected host ClamAV boundary.
badge:
  text: Latest release
  variant: success
---

Linux Defender uses its own XDG data directory and Flatpak app ID. On first launch, it moves previous ClamUI settings and data into the Linux Defender locations without changing file contents. If both old and new directories contain files, startup merges the legacy files into the current tree and renames the old directory `<name>.migrated`; it does not delete either copy. Back up these paths before changing installs. Most application preferences save immediately. **Scheduled Scans** and host ClamAV configuration use **Save & Apply** because they can change both local settings and host state. Direct JSON edits take effect after restart; ensure the file remains a JSON object before restarting.

## Locations

| Data | Native default | Flatpak default |
| --- | --- | --- |
| Settings | `~/.config/linux-defender/settings.json` | `~/.var/app/io.github.linux_defender.linux-defender/config/linux-defender/settings.json` |
| Profiles | `~/.config/linux-defender/profiles.json` | `~/.var/app/io.github.linux_defender.linux-defender/config/linux-defender/profiles.json` |
| Logs | `~/.local/share/linux-defender/logs/` | `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/logs/` |
| Quarantine database and payloads | `~/.local/share/linux-defender/quarantine.db`, `quarantine/` | `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/` |
| Debug logs | `~/.local/share/linux-defender/debug/` | `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/debug/` |
| VirusTotal daily count | `~/.local/share/linux-defender/virustotal-quota.json` | `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/virustotal-quota.json` |
| Theme stylesheets | `~/.config/linux-defender/themes/` | `~/.var/app/io.github.linux_defender.linux-defender/config/linux-defender/themes/` |
| YARA-X rules, compiled rules, and state | `~/.local/share/linux-defender/yara/` | `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/yara/` |

`XDG_CONFIG_HOME` and `XDG_DATA_HOME` change native base paths. In Flatpak they apply inside the sandbox. Back up both locations, not only `settings.json`:

```bash
tar -C "${XDG_CONFIG_HOME:-$HOME/.config}" -czf linux-defender-config-backup.tar.gz linux-defender
tar -C "${XDG_DATA_HOME:-$HOME/.local/share}" -czf linux-defender-data-backup.tar.gz linux-defender
```

## Application settings

The settings file is an object. Linux Defender merges missing defaults, preserves unknown keys, normalizes old exclusion forms, and writes updates atomically. Important keys include:

| Key | Default | Meaning |
| --- | --- | --- |
| `appearance_theme` | `"system"` | `system`, `light`, `dark`, `contrast`, `sepia`, or `file:<name>.css` for a stylesheet in the themes folder. Unknown values follow the desktop preference; see [Themes and custom stylesheets](#themes-and-custom-stylesheets) |
| `appearance_system_accent` | `false` | Follow the desktop accent in the built-in System, Light and Dark themes. Off keeps Guardian green; High Contrast, Sepia and custom stylesheets always keep their own accent |
| `language` | `"auto"` | Automatic system locale, or one of `de`, `en`, `es`, `et`, `fr`, `hu`, `it`, `nb`, `pt_BR`, `sv`, `tr`, `vi`, or `zh_CN`; every shipped catalog is complete, and unsupported saved or system locales use English |
| `notifications_enabled` | `true` | Global application notifications |
| `minimize_to_tray` / `start_minimized` | `false` | `start_minimized` is authoritative; `minimize_to_tray` is a retained compatibility key |
| `close_behavior` | `null` | `minimize`, `quit`, or `ask` (`null` uses the default) |
| `launch_at_login` | `false` | Write a user autostart entry that starts Linux Defender when you sign in. Turning it off removes the entry; Flatpak installs start through `flatpak run` |
| `scan_backend` | `"auto"` | `auto`, `daemon`, or `clamscan` |
| `daemon_socket_path` | `""` | Optional daemon socket override |
| `yara_rules_directory` | `""` | Folder of local YARA rules passed to standalone `clamscan` scans; empty keeps the bundled EICAR-test-only rule under `<data-dir>/yara/` |
| `yara_enabled` | `false` | Opt in to the optional YARA-X engine after ClamAV on scans you start and device scans. The separate local YARA rules folder above stays unchanged; scheduled scans always use ClamAV only |
| `yara_tier` | `"core"` | YARA Forge rule package: `core` (high-confidence), `extended`, or `full` (noisy). Unknown values fall back to `core`; changing tiers updates the installed package |
| `virustotal_auto_hash_check` | `false` | Opt-in: after any completed scan, look up eligible scanned file SHA-256 hashes at VirusTotal using the active profile's limits and exclusions, capped at 100 files, 100 MiB each, 512 MiB total. It never uploads contents and needs a configured API key; hashing overlaps earlier lookups, live progress shows checked-of-total files, and identical contents share one lookup per pass. The Scan progress panel keeps a determinate approximate bar and cumulative multi-target count; see [Desktop integrations](/Linux-Defender/docs/reference/desktop-integrations/) for the adaptive rules and privacy bounds |
| `audit_limited_scan` | `false` | Off by default. The Security audit also runs a bounded, non-recursive local ClamAV scan of top-level files in `/etc`, `/home`, and `/tmp`, sharing the Latest scan/Results pipeline and automatic VirusTotal hash handling, and never triggers Shut Down When Done. Editable in Preferences → Behavior → Scan Behavior, the Audit controls, and the Overview Quick actions header; changes stay in sync |
| `show_live_progress` | `true` | Detailed scan progress |
| `update_inactivity_timeout_minutes` | `10` | Whole minutes from 1–1440 without stdout or stderr output before a manual or forced database update is stopped; malformed or out-of-range values, including zero, use 10 |
| `quarantine_directory` | `""` | Optional payload directory override |
| `debug_log_level` | `"WARNING"` | `DEBUG`, `INFO`, `WARNING`, or `ERROR`; `INFO` adds core operation/action lifecycle and automatic VirusTotal pass events |
| `debug_log_max_size_mb` | `5` | Positive whole MiB per active debug log; zero, missing, invalid, or overflowing values use 5 MiB |
| `debug_log_max_files` | `3` | Positive whole numbered-backup count; zero, missing, or invalid values use 3 |
| `virustotal_api_key` / `urlscan_api_key` | `null` | Compatibility fields; the system keyring is preferred. VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces |
| `allow_plaintext_api_key_fallback` | `false` | Explicitly permits the fallback used when no keyring is available. Sealed with AES-256-GCM under a key derived from `/etc/machine-id` plus the user name, and authenticated against the account name, so a copied or synced `settings.json` does not reveal the credential on another machine or account |
| `virustotal_remember_no_key_action` / `urlscan_remember_no_key_action` | `"none"` | Missing-key behavior for an online inspection: `none` asks, `open_website` opens the provider website, and `prompt` shows a notification only |
| `virustotal_requests_per_minute` | `4` | Requests sent per minute, 0–10000. `0` turns the local limit off and leaves throttling to VirusTotal; invalid values use 4 |
| `virustotal_requests_per_day` | `500` | Requests per rolling 24 hours, 0–10000000. The count is stored on disk (see the paths above), so it survives restarts and is shared by every Linux Defender process. `0` turns the local limit off; invalid values use 500 |

API keys and tokens are never returned to the frontend in settings data. While the keyring is available they are stored only there, using libsecret's encrypted session. When it is unavailable and the fallback has been enabled, values are sealed in `settings.json` as above; this protects a copied file, a backup, or another account, and is not protection against someone who can read both that file and `/etc/machine-id` on the same account. A value that cannot be opened (different machine, missing machine id) is dropped and asked for again rather than silently failing. Do not submit private files, hashes, or URLs that you are not authorized to share.

The update timeout applies to subsequently started manual and forced `freshclam` updates, not updates requested by signaling an existing service. Output on either stream resets the inactivity period; there is no total elapsed-time cap while output continues. Change it in **Preferences → Behavior → Database Updates**, independently of protected host configuration.

When a valid size is reached, the active debug log rotates and retains the configured number of numbered backups. Existing persisted retention settings are applied on every debug-log write. Diagnostic lines redact paths, URLs, hashes, and secrets; API keys and file contents are never written.

## Themes and custom stylesheets

### Which theme wins

The saved `appearance_theme` is authoritative. `system` (and any value the app
no longer recognises) follows the desktop colour preference and re-applies it
when the desktop flips between light and dark. `light`, `dark`, `contrast`, and
`sepia` stay fixed whatever the desktop does. A `file:<name>.css` choice is
inserted after the application stylesheet and is based on the desktop scheme,
so a custom theme can be light while the desktop is dark.

### Writing a custom theme

The template lists every variable the application reads. The ones worth
starting with:

| Variable | Used for |
| --- | --- |
| `--accent`, `--accent-hover`, `--accent-soft`, `--accent-line`, `--accent-fg` | Focus rings, switches, progress bars, selected navigation, and text on the accent |
| `--bg`, `--surface`, `--group-bg`, `--sidebar-bg` | Window, card, grouped-row, and sidebar surfaces |
| `--fg`, `--muted`, `--border` | Body text, secondary text, and dividers |
| `--control-bg`, `--control-border`, `--hover-bg`, `--selected-bg` | Inputs, buttons, switch tracks, and their hover and selected states |
| `--danger`, `--warning`, `--success`, `--pill-color` | Threat, caution, and healthy states plus status pills |
| `--ok-bg`, `--ok-line`, `--warn-bg`, `--warn-line`, `--error-bg`, `--error-line`, `--notice-bg` | Tinted banner backgrounds and their edges |
| `--radius-control`, `--radius-group`, `--shadow-pop` | Corner radii and dialog elevation |

Keep an explicit theme's accent contrast above 3:1 against its background:
the app derives hover, focus-ring, and button-text colours from the accent, and
High Contrast and Sepia exist because the desktop accent cannot be trusted to
clear that bar.

### Themes folder and limits

The folder is `themes/` inside the application configuration directory shown in
**Preferences → Debug → System Information**. **Reload** re-reads the selected
file without a restart; a missing file falls back to the desktop scheme instead
of leaving the window unstyled. A theme is a single plain `.css` file: no
subfolders, symlinks, FIFOs, or devices, at most 256 KiB, UTF-8 only.


**Preferences → Behavior → Appearance** offers Automatic (system theme), Light, Dark, High Contrast, Sepia, and the **Match desktop accent color** checkbox. Automatic follows the desktop colour preference; the explicit choices do not. High Contrast and Sepia define their own accent so the desktop accent cannot lower their contrast.

The built-in themes keep the Guardian green by default, so the app and site share one accent. Tick **Match desktop accent color** to follow the desktop accent instead; the change applies immediately, and the saved `"appearance_system_accent": true` key makes it survive a restart. The same key can be edited in `settings.json`. High Contrast, Sepia and custom stylesheets still keep their own accent, so this opt-in cannot lower their contrast; the checkbox is disabled while one of those themes is selected, and the saved choice applies again when you return to Automatic (system theme), Light or Dark. It is off by default because a desktop accent such as a custom KDE colour can otherwise replace the product palette with an unrelated hue.

To use your own theme, choose **Custom stylesheet…** once. Linux Defender creates `themes/custom.css` with a commented template, selects it, and reloads it on the next start. Edit the CSS variables declared in `desktop/src/styles.css`; the file is inserted after the application stylesheet, so it can override colours without rebuilding the app. **Open Themes Folder** opens the directory and **Reload** re-reads the selected file.

Custom stylesheets are read by the core, not the webview. The `appearance.read` operation accepts only a plain `.css` file directly inside the themes folder, rejects symlinks that resolve outside it, refuses FIFOs and devices, limits the file to 256 KiB, and requires UTF-8. Remote `@import`, remote `url()` images, and scripts are blocked by the desktop content-security policy. Set `LINUX_DEFENDER_NO_CUSTOM_CSS=1` to start with the built-in theme and ignore a stylesheet that prevents the window from loading.

## Scheduled scans and exclusions

| Key | Default | Behavior |
| --- | --- | --- |
| `scheduled_scans_enabled` | `false` | Enable the user schedule |
| `schedule_frequency` | `"weekly"` | `hourly`, `daily`, `weekly`, or `monthly` |
| `schedule_time` | `"02:00"` | 24-hour time; hourly uses minute zero |
| `schedule_targets` | `[]` | Saved scan targets |
| `schedule_skip_on_battery` | `true` | Skip on battery power |
| `schedule_auto_quarantine` | `false` | Quarantine detections automatically |
| `schedule_day_of_week` | `0` | Monday is 0 |
| `schedule_day_of_month` | `1` | Valid range 1–28 |
| `shutdown_after_scan` | `false` | Opt-in: after a settled scan that found nothing, ask to power off after a 60-second cancellable countdown. Cancelled, errored or incomplete scans, scans that found threats, and results without an explicit zero threat count never shut down. Shipped packages enable the power-off feature; a plain development build only logs the request |
| `shutdown_after_manual_scan` | `false` | Opt-in: also count scans you start yourself, not only scheduled ones |
| `shutdown_dry_run` | `false` | Rehearse the countdown and the power-off request without shutting the machine down |

`exclusion_patterns` starts with enabled directory records for `node_modules`, `.git`, `.venv`, `build`, `dist`, and `__pycache__`. Exclusions apply to manual and scheduled scans. Use narrow exclusions; do not exclude all targets or documents merely to speed a scan.

## Signature files and YARA rules

Linux Defender scans with the configured host ClamAV database, which FreshClam maintains. The Database view can inventory recognized files in the configured database directory; that inventory alone does not prove that a running `clamd` loaded each file. Local YARA files are additive for standalone `clamscan` scans; daemon scans cannot load those per-scan rule files. Linux Defender does not install or update arbitrary third-party feeds.

The optional YARA-X engine is separate from the local ClamAV YARA folder, though the **YARA-X** card leads that page and contains the **Local ClamAV YARA rules** group. It is off by default. When enabled, it checks for a new [YARA Forge](https://yarahq.github.io/) release weekly and downloads the selected `core`, `extended`, or `full` package from GitHub only after a published SHA-256 digest verifies it; no rule package is bundled. Rules and compiled files live in the `yara/` data directory shown above with owner-only permissions, and `linux-defender yara` manages them from the CLI. YARA-X runs after ClamAV on scans you start and device scans, skips files larger than 64 MiB and kernel pseudo filesystems, and leaves matches in place for manual review because rule matches can be false positives. Scheduled scans use ClamAV only. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/) for tiers, limits, licenses, and exit codes.

## Scan backend and mounted devices

`auto` selects a reachable daemon and otherwise `clamscan`; `daemon` uses the reachable host clamd; `clamscan` never attempts the daemon. Linux Defender checks a configured `LocalSocket` and common host socket locations. See [scan backends](/Linux-Defender/docs/reference/scan-backends/) for setup and troubleshooting.

Mounted-device settings are `device_auto_scan_enabled`, `device_auto_scan_types`, `device_auto_scan_notify`, `device_auto_scan_max_size_gb`, `device_auto_scan_delay_seconds`, `device_auto_scan_auto_quarantine`, and `device_auto_scan_skip_on_battery`. The defaults scan removable and external mounts only when the feature is enabled; the default size limit is 32 GiB and the default delay is three seconds.

## Profiles file format

`profiles.json` is normally an object with a version and a `profiles` array. The loader also accepts the previous bare array format. A profile records an `id` UUID, unique `name`, `created_at`, `updated_at`, `targets`, `exclusions`, `is_default`, optional `description`, and optional engine `options`.

```json
{
  "version": 1,
  "profiles": [
    {
      "id": "6e8bb20e-4a0a-4be9-94a0-0d24c4f960f2",
      "name": "Downloads",
      "targets": ["~/Downloads"],
      "exclusions": {"paths": [], "patterns": ["*.tmp"]},
      "is_default": false,
      "description": "New downloads",
      "options": {},
      "created_at": "2026-01-01T12:00:00+00:00",
      "updated_at": "2026-01-01T12:00:00+00:00"
    }
  ]
}
```

Built-in defaults are Quick Scan, Full Scan, and Home Folder. Their IDs are generated and persisted, not fixed constants. Imported profiles get a new ID and cannot become defaults.

## Host ClamAV settings

**Database**, **Scanner**, and **On-Access** Preferences target host `freshclam.conf` and `clamd.conf`, including from Flatpak. They never write sandbox copies. The native `/usr/bin/linux-defender-apply-preferences` helper and its `io.github.linux_defender.linux-defender.apply-preferences` policy action authorize only allowlisted host configurations through the compatible protocol-v4 boundary. The matching signed helper package is attached to the `v0.8.5` release for Debian/Ubuntu and Fedora/RHEL; the previous published `v0.8.4` release also provides its matching helper packages. Install the package for your architecture. The app does not fetch or replace a missing helper automatically. Do not install an unrelated release's helper. Missing trust, invalid input, or denied authorization fails closed without changing host configuration. See [troubleshooting](/Linux-Defender/docs/troubleshooting/) for current recovery guidance.

**Save & Apply** validates the snapshot captured when you click it. Configuration files, schedule settings, and timer/cron changes are not one atomic operation: later failures can leave earlier groups durable. Review each reported durable group and failure before retrying.

### Recovering a failed configuration attempt

When a failed configuration **Save & Apply** has valid native file proposals, its report offers **See Configuration**. This read-only view shows each full `clamd.conf` or `freshclam.conf` destination and the exact content prepared for that failed attempt. Copy the path and configuration separately, then use an administrative editor with the permissions appropriate to that destination, such as `sudoedit /full/path/to/clamd.conf`.

The displayed content is a frozen failed-attempt snapshot, not a rendering of later preference edits. A helper failure may occur after writing one or more target files, so inspect each target before manually replacing it. Opening or copying from this view never applies a configuration, bypasses helper trust, or exposes application-settings JSON or VirusTotal data.

When Linux Defender reads legacy Clamd size-unit values, it normalizes them in memory and marks the raw configuration for pending repair. Reading or startup never writes the host configuration or requests elevation. **Save & Apply** carries that repair even if the displayed values match the baseline; only a successful repair clears it, while a failed apply or a new-path draft remains safe to review and retry.

Database and Scanner Preferences expose the curated common controls plus an **Advanced** section with every safe `freshclam.conf` and `clamd.conf` directive; On-Access exposes every safe `clamd.conf` on-access directive. Database options include `DatabaseDirectory`, `UpdateLogFile`, `NotifyClamd`, `LogVerbose`, `LogSyslog`, `Checks`, `DatabaseMirror`, repeatable `DatabaseCustomURL`, HTTP proxy fields, and all other safe updater directives. Custom signature URLs come from the provider lists in Preferences. The URLhaus feed is `https://urlhaus-api.abuse.ch/v2/files/exports/<auth-key>/urlhaus_clamav.ndb`; abuse.ch retired the anonymous endpoint (HTTP 410), so it now requires a free abuse.ch Auth-Key. Linux Defender ships a product-default key, adds the feed to the freshclam draft automatically, and stores the key in freshclam.conf as part of the feed URL. Scanner options include `ScanPE`, `ScanELF`, `ScanOLE2`, `ScanPDF`, `ScanHTML`, `ScanArchive`, `MaxFileSize`, `MaxScanSize`, `MaxRecursion`, `MaxFiles`, `LogFile`, `LogVerbose`, `LogSyslog`, and the rest of the safe scanner/daemon directives. On-access options include include, exclude and mount paths, prevention, extra scanning, deny on error, DDD, threads, size, timeout, retry, UID, username, root exclusion, and the rest of the safe on-access directives. Advanced directive cards show a readable label such as **Compress Local Database** beside the exact `CompressLocalDatabase` key, boolean rows fill their card, and list or read-only rows span the card width. Command hooks (`VirusEvent`, `OnUpdateExecute`, `OnOutdatedExecute`, `OnErrorExecute`) and privilege-identity directives (`User`, `DatabaseOwner`) are shown read-only and cannot be edited; unknown directives are preserved when unchanged and rejected when changed.

**ClamAV tools and diagnostics.** **Components** lists every host ClamAV tool (`clamscan`, `freshclam`, `clamdscan`, `clamd`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`, and `clamdtop`), installs missing ClamAV packages on supported distributions, controls `clamd` and `clamonacc` with explicit Start/Stop actions, and shows read-only `clamconf` reports plus bounded `clamdtop`-equivalent daemon statistics over the local socket. **Database** provides read-only `sigtool` database inspection, signature search, and file hashing, and an explicit review-and-confirm `clamsubmit` sample reporting flow; nothing is uploaded until you confirm. **Logs → On-Access** reads `clamonacc` logs or journal output and reports detections in the loaded lines. Every service start, package install, privilege action, and external submission is explicit and never runs automatically.

New custom configuration files are owner-only. Avoid unbounded archive/file limits on untrusted data, and set on-access exclusions for the scanner account before enabling monitoring. For task guidance, see [scan backends](/Linux-Defender/docs/reference/scan-backends/) and [settings](/Linux-Defender/docs/guides/settings/).
