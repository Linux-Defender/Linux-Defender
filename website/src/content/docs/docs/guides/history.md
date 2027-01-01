---
title: Review logs and history
description: Inspect scan and update records, daemon output, and exports.
---
Open **Logs** and select **Historical Logs**. Entries are newest first and the initial view loads up to 100 entries with pagination. The **Log type** filter switches between **All**, **Scan**, **Update**, **VirusTotal**, and **urlscan.io** records; the **Saved logs** total still counts every saved entry while the filter narrows the list, so export/clear stay available even when a filter has no rows. Each row labels its type, status, date, and (when present) **Scheduled**, file name, or URL hash prefix. The list refreshes after a scan, database update, VirusTotal check, or urlscan submission finishes. Stored records deliberately do not carry the target path; scan records keep a non-identifying target count so the latest-scan summary can still report how many targets were scanned. Timestamps in visible details use the application's localized display format; this does not change the canonical raw timestamp data used by **Copy** or text, CSV, and JSON exports.

The footer beneath the list shows how many loaded records have been revealed. **Load More** reveals the next 20 records; **Show All** reveals the whole currently loaded set, up to 100 records. These controls sit outside the list's own scroll area. Hover an action icon to read its label.

The status icon at the right of each record retains its existing status color. Hover it for the localized status name; assistive technology receives the same label.

## Work with records

Select an entry to copy it or export it as text, CSV, or JSON. **Copy** and all export formats retain the canonical raw timestamp data rather than the localized display date. **Export all** uses the complete historical-log set, not only the visible page. CSV keeps the legacy timestamp, type, status, summary, and duration columns plus an empty `path` column because stored records do not carry a target path; JSON also contains IDs, details, the scheduled marker, and VirusTotal file name/SHA-256 or urlscan URL SHA-256 when recorded. The detail pane and text export show the type-specific heading (**SCAN LOG**, **UPDATE LOG**, **VIRUSTOTAL LOG**, **URLSCAN LOG**, or **LOG**) and include scheduled, file, and SHA-256 metadata where available. `clean`, `infected`, `detected`, `error`, `pending`, `not_found`, and update outcomes describe the recorded operation; scheduled scans and updates are marked in the stored record. The CLI's own CSV export additionally includes `scheduled`, `file_name`, and `sha256` columns.

Use the CLI for scripts:

```bash
linux-defender history --help
linux-defender history --json
```

Native logs are JSON files under `~/.local/share/linux-defender/logs/`; Flatpak logs are under `~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/logs/`. Native app packages (DEB, AUR, Nix), the AppImage, and the classic Snap share the normal per-user store, so they see the same history when run as the same user; the helper-only RPM and Arch helper package write no app history. Flatpak keeps a separate sandboxed store. **Clear All** affects only the store used by the running build.

## Daemon output

The **ClamAV Daemon** tab displays live `clamd` log output when it is accessible. Missing or permission-denied logs can mean that the daemon is not running, logs only to journald, or your user cannot read its log group. Linux Defender checks common `/var/log/clamav/` locations. On journald-only hosts, run `journalctl -u clamav-daemon -n 50` (Fedora/RHEL often uses `clamd@scan`). **Start Live Updates** polls the log every three seconds and shows a one-second **Refresh in N s** countdown next to the daemon status while a refresh is scheduled; stop it before leaving the page.

## On-access output

The **On-Access** tab shows `clamonacc` detection and log output from host log files or journal units. It reports whether `clamonacc` is running, stopped, or not installed, names the detected source, and counts detections in the loaded lines. **Start Live Updates** polls every three seconds while the service is running or stopped; **Refresh**, **Copy**, **Export Text**, and **Fullscreen** work on the loaded output. On-access output is read-only and is not written into the per-user historical log store, so **Clear All** affects only historical entries.

## Query history from the CLI

The headless CLI supports filtered history, for example:

```bash
linux-defender-cli history --limit 50 --json
linux-defender-cli history --type scan --json
```

`--type` accepts `scan`, `update`, `virustotal`, and `urlscan`; `--limit`/`-n` bounds the number of records. These are read-only queries against the same XDG history store the app uses.

## Retention

**Clear All** permanently removes log history. Export incident evidence or records needed for compliance first. Manually deleting JSON files bypasses the UI confirmation and should be reserved for recovery.