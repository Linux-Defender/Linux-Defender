---
title: Manage quarantine
description: Review, restore, or permanently delete detected files.
---

Quarantine moves a detected file to owner-only storage and records its original path, detection, size, date, and SHA-256. Quarantined files are stored with restrictive permissions and cannot run from their original location.

## Rescan quarantined items

Use **Rescan** on a quarantined item to check it in place. Linux Defender first verifies the stored payload hash, then scans the payload again and reports whether the threat is still detected, is no longer detected, failed integrity verification, or could not be scanned. Only consider restoring an item reported as no longer detected, and re-scan the original location before trusting it.

## Decide what to do

- **Uncertain, critical, or high-severity detection:** quarantine it first.
- **Known false positive:** restore only after checking its source and identity. Restoration verifies the stored SHA-256 and refuses to overwrite an existing destination file.
- **Confirmed malware:** delete it permanently.

**Delete** and **Clear Old Items** cannot be undone. **Clear Old Items** first loads a backend preview of every removable entry older than 30 days (count, total size, and cutoff date); the confirmation stays disabled when nothing is old enough or the preview fails. The app asks for confirmation before deleting the previewed entries, while `linux-defender quarantine delete` does not. Quarantine is isolation, not a backup.

YARA-X **Rule match (YARA)** entries are indicators that may be false positives, not confirmed malware. **Quarantine All**, device auto-quarantine, and `linux-defender scan --quarantine` leave them in place; use the entry's own **Quarantine** button after checking the file. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/).

## Work in the GUI

Open **Quarantine**, search by threat or original path, then choose **Restore** or **Delete** for an item. Browse bounded pages with **Previous** and **Next**. **Refresh** starts a fresh view that includes newly added items; storage totals cover the whole quarantine. If restoration fails an integrity check, do not manually restore the file.

## Locations and recovery

Default native paths are:

```text
~/.local/share/linux-defender/quarantine/
~/.local/share/linux-defender/quarantine.db
```

For Flatpak they are under:

```text
~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/quarantine/
~/.var/app/io.github.linux_defender.linux-defender/data/linux-defender/quarantine.db
```

`quarantine_directory` can move newly quarantined files, but the SQLite metadata database remains in the standard data directory. Changing it does not relocate existing items. Linux Defender records the trusted directory identity and keeps earlier configured roots manageable, so entries in the previous directory can still be listed, restored, or deleted; verify a moved directory's marker before copying or moving payloads manually. Manual changes bypass integrity and database checks; use them only for recovery after backing up the database.

## CLI

```bash
linux-defender quarantine --help
linux-defender quarantine list --json
```

The numeric item ID from `list` identifies restores and deletions. See the [FAQ](/Linux-Defender/docs/guides/faq/) for a false-positive workflow.