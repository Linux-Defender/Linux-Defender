---
title: Command-line reference
description: Run Linux Defender from a terminal or pass files and folders to the graphical scanner.
---

## Open files in the graphical interface

Put `--open` or `--` first to treat all following arguments as paths, including names that start with a dash or match a subcommand.

```bash
linux-defender --open ./scan "$HOME/Downloads"
linux-defender -- --example.txt
```

A bare subcommand name also opens the graphical interface when a file or directory with that name exists in the current directory. For example, `linux-defender scan` opens a local folder named `scan`. As soon as another argument follows, the documented CLI subcommand wins. Run the CLI from a directory without that name to use the subcommand. The global options `--help`, `-h`, `--version`, and `-V` always run headlessly.

## Run headless commands

```bash
linux-defender --help
linux-defender scan --help
linux-defender scan /path/to/target
linux-defender status --json
```

| Command | What it does |
| --- | --- |
| `scan` | Scan one or more [files or directories](/Linux-Defender/docs/guides/scanning/) |
| `quarantine` | List, restore, or delete [quarantined files](/Linux-Defender/docs/guides/quarantine/) |
| `profile` | List, show, export, or import [scan profiles](/Linux-Defender/docs/guides/profiles/) |
| `status` | Check ClamAV and its signature database |
| `yara` | Manage optional [YARA-X rules](/Linux-Defender/docs/guides/yara/), update them, or scan paths with them |
| `history` | Read recent [activity](/Linux-Defender/docs/guides/history/) |
| `help` | Show usage for a specific command, for example `linux-defender help scan` |
| `install-privileged-helper` | [Install the helper](/Linux-Defender/docs/contributing/development/) on a supported native or source installation |

`linux-defender yara status` prints the engine and rule-package JSON, `yara update [--tier core|extended|full] [--force]` downloads and verifies a package, and `yara scan [--rules FILE] [--json] PATH...` scans directly. The scan command exits `0` clean, `1` when a rule matched, `2` when it could not check everything, and `130` when cancelled. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/).

`linux-defender scan --json` reports `backend`, `engines`, `targets`, coverage counts (`skipped_count`, `excluded_count`, `skipped_symlink_count`), and optional coverage details (`excluded_rules`, `skipped_files`, `warning_message`, `nonfatal_warnings`) alongside status, counts, threats, and per-target results; text output prints `Engines:`, `Target:`, coverage lines, an excluded-rule breakdown, and non-fatal warnings before the verdict. Per-target results also include additive `engines` fields, and older stored results without them fall back to ClamAV only. `linux-defender yara scan` JSON reports `summary.skipped_large` and `summary.skipped_virtual`; text mode prints the non-zero skip counts.

To scan a filename that starts with a dash **headlessly**, put the delimiter after the subcommand, as in `linux-defender scan -- --example.txt`. The pre-rename `clamui` executable names remain accepted as compatibility aliases.
