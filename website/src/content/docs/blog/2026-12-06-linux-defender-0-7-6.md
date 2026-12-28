---
title: "Linux Defender 0.7.6 released"
description: "Socket reachability, a findable blog and feed, and a tag signer that proves the key before it tags."
date: 2026-12-06T17:30:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Network sockets with reachability labels beside an RSS feed mark for Linux Defender 0.7.6"
  image: ../../../assets/blog/linux-defender-0-7-6.svg
excerpt: "0.7.6 answers the question a socket list should answer first: is this thing reachable from the network or only from this computer? It also puts the blog where people look for it, names well-known services, and hardens the release signing path."
tags:
  - release
  - security
  - desktop
---

Linux Defender 0.7.6 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.7.6). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### A socket says whether it is exposed

A port number alone does not tell you whether a service is reachable from the network, bound to this computer only, or an outgoing connection that is already established. Every row on the Network page now carries that reachability as a pill that pairs colour with words, so it still reads in greyscale, on a projector, or through a screen reader.

`0.0.0.0` and `*` mean "every interface", `127.0.0.1` and `::1` mean "this computer", and `*%eth0` means "every interface on eth0". Those exact strings are classified as the kernel prints them, including IPv4-mapped loopback addresses. Well-known ports are named beside the endpoint (`HTTPS · 443`), a connection reports the port that names its service rather than a meaningless ephemeral local port, and uncommon ports stay bare instead of being mislabelled.

### The blog is where people look for it

The blog now sits in the primary navigation with an RSS shortcut beside it, the home page lists the latest posts, and the documentation landing page links both the archive and the feed. Every documentation page also advertises the feed, so a browser or feed reader offers the subscription from any page you land on. This post is the proof: [subscribe to the feed](/Linux-Defender/blog/rss.xml).

### The signer proves itself before it tags

The workflow that creates a signed tag now imports the release key explicitly, presets the passphrase, detach-signs the release notes with a loopback pinentry, and verifies that signature before a tag exists. A wrong passphrase or a missing secret fails there instead of at `git tag -s`. The signed tag is pushed through the checkout's remote and through an explicit token URL, and the run compares the remote tag object with the local one.

### Guards

Documentation links to the generated blog feeds resolve through the site configuration instead of a checked-in build artifact, and the upstream URL gate probes two independent hosts before it is allowed to defer a link check.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The Flatpak bundles and any attached classic Snap packages are checksummed but not GPG-signed by the release key; the detached signatures cover the AppImage assets and the RPM helper packages, and DEB packages carry their package signatures.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
