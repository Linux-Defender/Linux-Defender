---
title: Linux Defender documentation
description: Task-focused help for Linux Defender and its host ClamAV installation.
---

Linux Defender is a Linux desktop interface for [ClamAV](https://www.clamav.net/). It does not ship ClamAV or its virus database: install host `clamscan` and `freshclam`. Daemon scans additionally need host `clamd` and `clamdscan`. Version 0.7.6 is the latest published release, with signed native and AppImage assets plus x86_64/aarch64 Flatpak bundles. Read the [0.7.6 release post](/Linux-Defender/blog/2026-12-06-linux-defender-0-7-6/).

## Start here

1. [Install Linux Defender](/Linux-Defender/docs/installation/), then update the ClamAV database.
2. Follow [your first scan](/Linux-Defender/docs/getting-started/).
3. For recurring work, create [profiles](/Linux-Defender/docs/guides/profiles/) or [scheduled scans](/Linux-Defender/docs/guides/scheduling/).

## Common tasks

- [Scan a file, folder, or removable drive](/Linux-Defender/docs/guides/scanning/)
- [Review or remove quarantined files](/Linux-Defender/docs/guides/quarantine/)
- [Choose a scan backend](/Linux-Defender/docs/reference/scan-backends/)
- [Fix an installation, daemon, tray, or scan problem](/Linux-Defender/docs/troubleshooting/)
- [Configure settings and ClamAV integration](/Linux-Defender/docs/reference/configuration/)

## Release notes

Every release publishes a short post with what changed and how to upgrade.

- [Read the blog](/Linux-Defender/blog/) for the full history.
- [Read the posts as a page](/Linux-Defender/blog/feed/) if you do not use a feed reader.
- [Subscribe to the feed](/Linux-Defender/blog/rss.xml) by pasting that address into any reader.

## Contributors

- [Set up development and packaging](/Linux-Defender/docs/contributing/development/)
- [Translate Linux Defender](/Linux-Defender/docs/contributing/translating/)
- [Verify or sign release packages](/Linux-Defender/docs/contributing/signing/)
- [Understand the tray architecture](/Linux-Defender/docs/contributing/architecture/)

## Ask, report, and discuss

Three places, three kinds of message, so a bug report is not buried under a question:

- **[Discussions](https://github.com/Linux-Defender/Linux-Defender/discussions)**: questions, ideas, polls, and "it works on my distro" reports, where an answer stays searchable for the next person. Every blog post also has a thread there, and the comment box under the post writes into it.
- **[Issues](https://github.com/Linux-Defender/Linux-Defender/issues)**: a reproducible bug or a concrete feature request, with the version, installation method, and distribution that the [troubleshooting guide](/Linux-Defender/docs/troubleshooting/) asks for.
- **[Security policy](/Linux-Defender/docs/contributing/security/)**: a vulnerability, reported privately and never in a public thread.

There is no Discord or chat room: a maintainer cannot promise to read one, and an answer there would be unsearchable for the next person with the same problem. Upstream ClamUI's community Discord belongs to Linx Systems, not to this project, so nothing is mirrored from it.
