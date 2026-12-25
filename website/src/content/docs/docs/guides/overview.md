---
title: Start on the overview
description: Read protection posture, totals, and readiness checks without over-trusting them.
---

**Overview** is the view Linux Defender opens on, and `Ctrl+0` returns to it. It answers three questions: is protection current, what has been scanned so far, and is the scanner ready. Nothing on it starts work on its own; its one preference is the opt-in **Include limited local malware scan** checkbox in the **Quick actions** header, which controls the audit scan and stays in sync with Audit and Preferences. At the default 900×700 window, protection status and **Scan Statistics** are immediately visible and the rest of the page scrolls normally; on a wider 1084×700 window **Protection checks** and **Quick actions** fit on the page together too. A **Latest scan** card joins them when history exists, and the **On this page** bar jumps straight to each block.

## What the page contains

- **Protection status:** the same status that [Statistics](/Linux-Defender/docs/guides/statistics/) shows, with the last scan time and how long ago it ran.
- **Totals:** all-time scans, files checked, threats detected, and clean scans. These are lifetime counters, not a session summary, and they do not reset when you change the Statistics timeframe.
- **Latest scan:** when scan history exists, the most recent result with its target, file count, threats, and **View Results** action. When the opt-in automatic VirusTotal hash check has a result for the same scan, the card also shows the same truthful VirusTotal badge and summary as Scan and Results; **View Results** stays its only action, and its summary or Results page carries any missing-key setup guidance. The card stays visible only for the current history and refreshes when a scan or VirusTotal check finishes. Results shows each automatic file hash with its SHA-256, **Copy Hash**, duration and **View on VirusTotal** link, and the automatic hash card warns that checks can take a while.
- **Protection checks:** the scanner engine and database availability reported by the native runtime, the last scan, and how many files are held in quarantine.
- **Quick actions:** shortcuts into Quick Scan, the [System Security Check](/Linux-Defender/docs/guides/security-audit/), Database, Logs, and Quarantine, plus the compact **Include limited local malware scan** checkbox. Ticking it enables the same bounded, non-recursive `/etc`, `/home`, and `/tmp` scan as the Audit controls and **Preferences → Behavior → Scan Behavior**, and persists `audit_limited_scan`; it does not start the audit or any scan. The security check opens the Audit view; it does not start a scan by itself.

Each card and row is read-only except the actions. **Refresh** re-reads the current state, and the page also refreshes when you switch back to it or when a scan finishes.

## How to read it

A green **Protected** status means a scan ran within the last seven days and the definitions Linux Defender knows about were updated within the last day. It does not mean ClamAV is watching new files: Linux Defender runs scans on demand or on your schedule, so a clean result only describes what was scanned at that time. [Read statistics](/Linux-Defender/docs/guides/statistics/) explains the exact thresholds and how to interpret counts.

An **At risk** or **Unprotected** badge usually means the last scan is old or the definitions are stale, not that something was detected. If **Threats Detected** is above zero, open [Logs](/Linux-Defender/docs/guides/history/) to see the retained detection names and counts. Target paths are not stored; if you need the exact path, rerun the relevant scan target before you decide anything.

If **Virus definitions** shows **Unavailable**, the host database is missing or unreadable. Fix that in **Database** first; an out-of-date engine is the most common reason a clean scan is not meaningful. [Scan backends and definitions](/Linux-Defender/docs/reference/scan-backends/) covers how the host database is located.

## About and credits

The header's **About** button opens the About dialog directly; `Ctrl+,` opens Preferences and the application menu keeps Preferences and Quit. The dialog shows the running version, contributor credits from `AUTHORS`, translator credits from the active catalog, and allowlisted project website, documentation and issue links. Only those reviewed HTTPS links can be opened from the dialog.

## Limits worth knowing

- Online reputation checks are optional and separate; Overview never contacts a network service.
- The quarantine count is a storage total, not a judgement about risk. Review entries in [Quarantine](/Linux-Defender/docs/guides/quarantine/).
- Status uses the definition timestamp when Linux Defender has one; if it cannot determine definition age, the badge falls back to scan recency alone.

Next: [scan targets and results](/Linux-Defender/docs/guides/scanning/), [quarantine](/Linux-Defender/docs/guides/quarantine/), or [read statistics](/Linux-Defender/docs/guides/statistics/).
