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
| `history` | Read recent [activity](/Linux-Defender/docs/guides/history/) |
| `help` | Show usage for a specific command, for example `linux-defender help scan` |
| `install-privileged-helper` | [Install the helper](/Linux-Defender/docs/contributing/development/) on a supported native or source installation |

To scan a filename that starts with a dash **headlessly**, put the delimiter after the subcommand, as in `linux-defender scan -- --example.txt`. The pre-rename `clamui` executable names remain accepted as compatibility aliases.
