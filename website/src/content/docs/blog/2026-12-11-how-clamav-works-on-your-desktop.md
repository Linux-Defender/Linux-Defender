---
title: "How ClamAV actually works on your desktop"
description: "The parts of ClamAV, where its virus database lives, how updates and on-access scanning work, and where this application fits in."
date: 2026-12-11T16:10:00-05:00
authors:
  - linuxdefender

cover:
  alt: "ClamAV pipeline: freshclam updates the database, clamscan and clamdscan scan, then return a verdict"
  image: ../../../assets/blog/clamav-components.svg
excerpt: "ClamAV is not one program but a small toolkit. This walks through its parts, its database, updates, and access-based scanning, and shows where Linux Defender sits on top of them."
tags:
  - clamav
  - linux
---

"Install ClamAV" sounds like one step. It is really four programs, one database, and a permission question, and knowing which part does what is the difference between a scan that works and a button that appears to do nothing.

## The four parts

| Program | Its job |
| --- | --- |
| `freshclam` | Downloads signature updates into the database. It is the only part that needs the network. |
| `clamscan` | Scans a file or directory once, in the foreground, and exits with a status. No daemon needed. |
| `clamd` | A long-running daemon that loads the database once and answers scan requests, including access-based scanning. |
| `clamdscan` | The client that talks to `clamd` and reports what it found. |

The same engine backs all four, so a signature that `freshclam` deleted cannot be matched by `clamscan`, and a file `clamd` has already scanned in memory is not re-read from disk just because you scanned the folder.

## Where the database lives

There are two locations and they are not the same:

- **The installed database** is where the distribution puts it, usually `/var/lib/clamav`. It belongs to the package and to `freshclam`, which writes it as root.
- **A source checkout** can keep its own database next to it, so testing a build never touches the system's copy.

The directory matters because `clamscan` silently does nothing useful with an empty one: it will start, find zero signatures, and report a clean machine. Linux Defender reports which location it is reading and refuses to present a scan as protection when no database is present, rather than letting an empty database look like success.

## Updates, and who owns them

Signature updates are a distribution service, not an application feature. Debian, Ubuntu, Fedora, and openSUSE ship FreshClam behind a service or a timer; it starts at boot, runs on its own schedule, and restarts the daemon when it has new signatures.

That has one consequence worth remembering: a second updater started by hand competes for the same lock. When `freshclam` already runs, this application says so and names the command that stops it instead of starting a copy that would immediately fail. It never replaces the engine and never schedules its own updater.

## On-access scanning needs a daemon

Access-based scanning ("scan each file as it is read or written") is a `clamd` feature. It requires:

- a running `clamd`, configured with include paths to watch;
- a scanner account that can read those paths, but cannot read things it should not;
- exclusions for the scanner's own paths and for anything that would otherwise loop.

By default `clamonacc` only reports; it does not stop the program from opening an infected file. ClamAV's documentation also notes that it "will operate silently" unless you start it with `--log`, so without a log nobody sees those reports. `OnAccessPrevention yes` blocks the open, but then file accesses wait for the scan: ClamAV's own example watches a single Downloads folder and recommends raising `MaxQueue`, `MaxThreads` and `OnAccessMaxThreads` if clamonacc is too slow. Watch the folders where new files arrive, not your whole home folder. [Real-time protection on Linux](/Linux-Defender/blog/2026-12-28-real-time-protection-on-linux-clamonacc) goes deeper.

Start small — `~/Downloads` is a reasonable first include path — because a watcher over the whole filesystem will find its own log files, retrigger itself, and burn CPU. On this system the paths live under the `OnAccess*` directives of the daemon's configuration, so this application edits them alongside the rest of `clamd`'s settings rather than keeping a separate list that could disagree.

## Permissions, which is where it usually goes wrong

`clamscan` runs as your user and can only read what you can read. System directories, other users' homes, and root-owned caches are simply skipped. Running `clamd` as a dedicated account has the same limit, which is why a scan that "missed something" is usually a permission problem rather than a detection problem.

Linux Defender shows what a scan could not read instead of reporting a clean result, and the privileged helper exists so a setting can be written without the whole application running as root.

## What a clean result means

An up-to-date database and nothing detected. That is a real, but narrow, statement: the file matched nothing known to the database at that moment. Keep updating, keep backups, and read [Do you actually need antivirus on Linux?](/Linux-Defender/blog/2026-12-11-do-you-need-antivirus-on-linux) for where a scanner earns its place and where it does not.
