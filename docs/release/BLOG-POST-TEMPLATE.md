# Release blog post template

**Where this sits:** [docs](../README.md) › [release](README.md) › template · [release procedure](../../RELEASING.md)

Every `Linux Defender X.Y.Z released` post uses this shape. The published
examples are the [0.7.5 post](../../website/src/content/docs/blog/2026-12-06-linux-defender-0-7-5.md),
the [0.7.6 post](../../website/src/content/docs/blog/2026-12-06-linux-defender-0-7-6.md),
the [0.8.0 post](../../website/src/content/docs/blog/2026-12-22-linux-defender-0-8-0.md),
the [0.8.1 post](../../website/src/content/docs/blog/2026-12-22-linux-defender-0-8-1.md),
the [0.8.2 post](../../website/src/content/docs/blog/2026-12-25-linux-defender-0-8-2.md),
the [0.8.3 post](../../website/src/content/docs/blog/2026-12-26-linux-defender-0-8-3.md)
the [0.8.4 post](../../website/src/content/docs/blog/2026-12-26-linux-defender-0-8-4.md),
and the [0.8.5 post](../../website/src/content/docs/blog/2026-12-29-linux-defender-0-8-5.md).
Keep the same frontmatter, intro links, section order, shared Upgrading and
Verification blocks, and verification-block paragraph order across every
release; change the version, date, release-specific prose and cover, not the
shared structure. A release that needs extra migration steps (like 0.8.4's
Flatpak sandbox move) adds them as an extra Upgrading paragraph without
rewriting the shared blocks.

## Checklist

1. Create `website/src/content/docs/blog/YYYY-MM-DD-linux-defender-X-Y-Z.md`
   with the release's local date in the filename and `date`.
2. Add a local SVG cover at
   `website/src/assets/blog/linux-defender-X-Y-Z.svg` and reference it as
   `../../../assets/blog/linux-defender-X-Y-Z.svg`.
3. Use the exact title `Linux Defender X.Y.Z released` and the tags `release`,
   `security` and `desktop`.
4. Set `featured: true`: release posts stay pinned in the blog's **Featured
   posts** group above the recent list and carry the Featured badge.
5. Link the GitHub release, the release notes page and the download page in the
   intro, before `## What changed`.
6. Keep the three required sections in order: `## What changed` (with at least
   one `###` change), `## Upgrading` (including the format and privileged-helper
   guidance), and `## Verify before you install` (checksums, the release
   fingerprint, the security link and the live verification boundary).
7. Add the post to the top of the release-post list on
   [release-notes.mdx](../../website/src/content/docs/docs/reference/release-notes.mdx).

The [release blog guard](../../scripts/check-release-blog.py) fails closed when
the current Cargo version has no matching post, when any release post drifts
from this template, or when the notes page is missing or misorders the post.
It runs in `scripts/check-all.sh`, `scripts/release-readiness.py`, and the
Release workflow's preflight before any package builds or draft release.

## Template

```markdown
---
title: "Linux Defender X.Y.Z released"
description: "One sentence that names the release's main changes."
date: YYYY-MM-DDTHH:MM:SS-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Short description of the local release cover"
  image: ../../../assets/blog/linux-defender-X-Y-Z.svg
excerpt: "One-paragraph summary for cards and feeds."
tags:
  - release
  - security
  - desktop
---

Linux Defender X.Y.Z is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/vX.Y.Z). Every artifact is built from the signed tag by GitHub Actions and carries the release signing key's detached signatures where the format supports them.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### Name the first user-visible change

Explain what changed, why it matters, and where to find it in the app or docs.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian, Fedora, and Arch Linux hosts once matching release assets exist, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`, verify `SHA256SUMS.asc` against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and verify the detached signatures for the AppImage assets, the RPM helper packages, the Arch Linux helper package and the Flatpak bundles; DEB packages carry their package signatures, while classic Snap packages and the SBOM are checksummed but not GPG-signed.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
```
