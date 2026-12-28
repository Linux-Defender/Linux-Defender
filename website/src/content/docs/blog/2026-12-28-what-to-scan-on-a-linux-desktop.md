---
title: "Scanning a Linux desktop with ClamAV: what is worth scanning and what is not"
description: "Which folders and files are worth a ClamAV scan on a Linux desktop, which ones only cost time, and how to set that up in Linux Defender."
date: 2026-12-28T12:00:00-05:00
authors:
  - linuxdefender

cover:
  alt: "Linux Defender blog cover listing scan targets: Downloads, USB sticks and mail attachments checked; /proc, /sys, /dev and /usr skipped"
  image: ../../../assets/blog/what-to-scan.svg
excerpt: "A full scan of a Linux desktop can take hours and mostly reads files your package manager already checked. Here is where a scan pays off, where it does not, and how to point Linux Defender at the right places."
tags:
  - clamav
  - linux
  - security
---

A ClamAV scan of `/` reads every file on the system. On a desktop most of those files came from your distribution's signed packages, and ClamAV will not find anything in them that the package manager missed. The scan still takes as long as reading all of them. Picking the right targets gets you almost the same protection in a fraction of the time.

This post is about choosing targets. For the step-by-step of scanning one download or a USB stick, see [Scanning with Linux Defender](/Linux-Defender/docs/guides/scanning/) and the [scan profiles guide](/Linux-Defender/docs/guides/profiles/).

## The rule of thumb

Scan the places where files arrive from outside your package manager. Skip the places that only hold what the package manager installed, or that are not real files at all.

## Worth scanning

### Downloads

Installers, AppImages, archives, documents and scripts from the web all land here first. This is the folder with the best ratio of risk to scan time.

Linux Defender's **Quick Scan** scans exactly this folder. It uses your desktop's download folder (the XDG download directory), which is `~/Downloads` on most systems. A daily [scheduled scan](/Linux-Defender/docs/guides/scheduling/) of it costs little.

### USB sticks and external disks

Especially drives that also go into Windows machines. **Preferences → Device Scan** scans new mounts automatically when enabled. You can limit it to removable and external mounts, or also include network mounts; the [scanning guide](/Linux-Defender/docs/guides/scanning/) covers the mount types, size limit and post-mount delay.

### Mail attachments

ClamAV was built for mail, and it can read mailbox files directly. Two ways to use that on a desktop:

- **Save the attachment, then scan the file.** This is the simplest and the safest way.
- **Scan the mail client's profile folder.** Thunderbird keeps local copies of mail in its profile, for example under `~/.thunderbird/`. The Flatpak and Snap builds use different paths.

Be careful with quarantine here. Thunderbird usually stores a whole mail folder in one file. If ClamAV flags one attachment in it, quarantining that file removes the entire folder from Thunderbird, not just the one message. For mail stores, keep auto-quarantine off and delete the message in the mail client instead.

### Shared and synced folders

A Samba share you serve, a Nextcloud or Syncthing folder, a folder you share with a Windows machine. Your Linux system is unlikely to be the victim of what lands there, but it can pass it on to everyone else who syncs it. If the share is mounted from another machine, select **network** under **Device Scan** or add the mount to a profile.

### Your home folder, now and then

Everything you put in your home folder yourself: old downloads moved elsewhere, project folders, archives, game mods. Linux Defender's **Home Folder** profile scans `~` and skips `~/.cache` and `~/.local/share/Trash`. A weekly or monthly run is a reasonable schedule for most people.

## Usually not worth it

### `/proc`, `/sys`, `/dev` and `/run`

These are not files on a disk. They are views into the kernel, devices and running processes. Scanning them wastes time at best and can hang the scan at worst. Linux Defender's **Full Scan** profile excludes them, together with `/tmp`, `/var/cache` and `/var/tmp`.

### Files installed by the package manager

`/usr`, `/lib` and most of `/etc` come from signed packages. If you want to know whether one of them was changed, the package manager is the better tool, because it compares against the original checksums:

```bash
# Debian / Ubuntu (needs the debsums package)
sudo debsums --changed

# Fedora, openSUSE
sudo rpm -Va

# Arch Linux
sudo pacman -Qkk
```

A ClamAV scan of these folders can only tell you whether a file matches a known malware signature. It cannot tell you that a system binary was replaced.

### Large media and disk images

Videos, music libraries, VM disk images and game libraries are big and rarely carry the kind of malware ClamAV has signatures for. They also run into ClamAV's size limits. Files above `MaxFileSize` are skipped, and archives stop being unpacked at `MaxScanSize`, `MaxRecursion` or `MaxFiles`. Linux Defender applies the limits from your `clamd.conf` to both scan backends, so a skipped file is skipped either way. If you scan these folders, treat a clean result as "partly checked".

### Build output and dependency folders

Linux Defender's global exclusions start with enabled directory entries for `node_modules`, `.git`, `.venv`, `build`, `dist` and `__pycache__`. These folders hold tens of thousands of small files that your tools generate or download again. If you want them scanned, for example because you install packages from npm or PyPI and want a second look, turn those entries off in **Preferences → Exclusions**. Each entry has its own checkbox.

## Never skip these

Exclusions make scans faster, but some make them pointless. Do not exclude:

- your download folder,
- your documents,
- a whole scan target (Linux Defender warns you if a profile's exclusions cover every target, because it then scans nothing),
- a folder only because a scan once found something there.

Keep exclusions narrow: one path or one pattern for one known reason.

## A setup that fits most desktops

1. **Downloads:** scheduled daily with Quick Scan, or scanned by hand after each download.
2. **Removable drives:** **Device Scan** on, auto-quarantine off until you know what it finds.
3. **Home folder:** the Home Folder profile, weekly or monthly, at a time the laptop is plugged in. Scheduled scans skip runs on battery by default.
4. **Full Scan:** only when you have a reason, such as a suspicion or a policy that asks for it, and while the machine is idle.

If you scan often, run the scanner daemon `clamd`. It keeps the signatures in memory, so a scan does not have to load the database first. See [scan backends](/Linux-Defender/docs/reference/scan-backends/).

## Faster ways to scan one file

Linux Defender can add **Scan with Linux Defender** context-menu actions for Nautilus, Nemo, Dolphin/Konqueror and Thunar. Native packages stage them automatically. In the Flatpak, install, repair or remove them under **Preferences → Behavior → File Manager Integration**. On the command line, `linux-defender scan <path>` returns `0` for clean, `1` for infected, `2` for an error and `130` when cancelled, so you can use it in scripts.

## What a scan of the right folders still misses

Choosing targets well does not change what ClamAV is: a signature scanner. New or targeted malware without a signature passes, and a scan does not show whether a download came from the real vendor. For the full picture, read [Do you actually need antivirus on Linux?](/Linux-Defender/blog/2026-12-11-do-you-need-antivirus-on-linux/).

To get started, see [Install](/Linux-Defender/docs/installation/) and the [scan profiles guide](/Linux-Defender/docs/guides/profiles/).
