#!/usr/bin/env python3
"""Negative tests for scripts/check-release-blog.py.

The guard protects every `Linux Defender X.Y.Z released` post, the local SVG
cover, the release/notes/download links, the fixed section order and featured
pinning, the release-notes page ordering, and the template itself.
"""
from __future__ import annotations

import importlib.util
import io
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check-release-blog.py"

spec = importlib.util.spec_from_file_location("check_release_blog", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

TEMPLATE = '''\
# Release blog post template

title: "Linux Defender X.Y.Z released"
featured: true
cover:
  image: ../../../assets/blog/linux-defender-X-Y-Z.svg
## What changed
## Upgrading
## Verify before you install
https://github.com/Linux-Defender/Linux-Defender/releases/tag/vX.Y.Z
/Linux-Defender/docs/reference/release-notes/
/Linux-Defender/docs/download/
SHA256SUMS
F0325E26C3FD0BD872B623D7507AED3D98148CD6
https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md
Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.
Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.
For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian, Fedora, and Arch Linux hosts once matching release assets exist, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.
Check every download with `sha256sum --ignore-missing -c SHA256SUMS`, verify `SHA256SUMS.asc` against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and verify the detached signatures for the AppImage assets, the RPM helper packages, the Arch Linux helper package and the Flatpak bundles; DEB packages carry their package signatures, while classic Snap packages and the SBOM are checksummed but not GPG-signed.
Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.
If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
'''

POST = '''\
---
title: "Linux Defender 1.2.3 released"
description: "Fixture release."
date: 2026-12-06T17:30:00-05:00
authors:
  - linuxdefender
featured: true

cover:
  alt: "Fixture cover"
  image: ../../../assets/blog/linux-defender-1-2-3.svg
excerpt: "Fixture excerpt."
tags:
  - release
  - security
  - desktop
---

Linux Defender 1.2.3 is available from the [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v1.2.3). Every artifact is built from the signed tag by GitHub Actions.

The full release notes, including every asset and the checksum, are on the [release notes page](/Linux-Defender/docs/reference/release-notes/). Download and verify from the [release page](/Linux-Defender/docs/download/).

## What changed

### A fixture change

The release changed one thing.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release. Existing settings, scan history, quarantine, and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately.

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`, verify `SHA256SUMS.asc` against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and verify the detached signatures for the AppImage assets, the RPM helper packages, the Arch Linux helper package and the Flatpak bundles; DEB packages carry their package signatures, while classic Snap packages and the SBOM are checksummed but not GPG-signed.

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps.

If you find a problem, open an issue with the version, distribution, and the relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
'''

OLD_POST = POST.replace("1.2.3", "1.2.2").replace("1-2-3", "1-2-2")


class ReleaseBlogTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.blog = self.root / "website/src/content/docs/blog"
        self.blog.mkdir(parents=True)
        self.covers = self.root / "website/src/assets/blog"
        self.covers.mkdir(parents=True)
        self.notes = self.root / "website/src/content/docs/docs/reference/release-notes.mdx"
        self.notes.parent.mkdir(parents=True)
        self.template = self.root / "docs/release/BLOG-POST-TEMPLATE.md"
        self.template.parent.mkdir(parents=True)
        self.template.write_text(TEMPLATE, encoding="utf-8")
        self.cargo = self.root / "Cargo.toml"
        self.cargo.write_text('[workspace]\nversion = "1.2.3"\n', encoding="utf-8")
        self.write_post("1.2.3", POST)
        self.write_cover("linux-defender-1-2-3.svg")
        self.notes.write_text(
            "- [Linux Defender 1.2.3 released](/Linux-Defender/blog/2026-12-06-linux-defender-1-2-3)\n",
            encoding="utf-8",
        )

    def write_post(self, version: str, text: str) -> None:
        self.blog.mkdir(parents=True, exist_ok=True)
        (self.blog / f"2026-12-06-linux-defender-{version.replace('.', '-')}.md").write_text(
            text, encoding="utf-8"
        )

    def write_cover(self, name: str) -> None:
        self.covers.mkdir(parents=True, exist_ok=True)
        (self.covers / name).write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"/>\n', encoding="utf-8"
        )

    def post_text(self) -> str:
        return (self.blog / "2026-12-06-linux-defender-1-2-3.md").read_text(encoding="utf-8")

    def write_post_text(self, text: str) -> None:
        (self.blog / "2026-12-06-linux-defender-1-2-3.md").write_text(text, encoding="utf-8")

    def test_clean_fixture_passes(self) -> None:
        self.assertEqual(checker.check(self.root), [])

    def test_real_repository_passes(self) -> None:
        self.assertEqual(checker.check(ROOT), [])

    def test_missing_current_release_post_fails(self) -> None:
        self.cargo.write_text('[workspace]\nversion = "1.2.4"\n', encoding="utf-8")
        failures = checker.check(self.root)
        self.assertTrue(
            any("no release blog post for the current version 1.2.4" in f for f in failures),
            failures,
        )

    def test_duplicate_release_version_fails(self) -> None:
        (self.blog / "2026-12-07-linux-defender-1-2-3.md").write_text(
            POST.replace("2026-12-06", "2026-12-07"), encoding="utf-8"
        )
        failures = checker.check(self.root)
        self.assertTrue(any("more than one release post" in f for f in failures), failures)

    def test_release_post_missing_from_notes_page_fails(self) -> None:
        self.notes.write_text("- [Some other link](/Linux-Defender/blog/)\n", encoding="utf-8")
        failures = checker.check(self.root)
        self.assertTrue(any("is missing from the release-notes page" in f for f in failures), failures)

    def test_current_release_must_be_listed_before_older_posts(self) -> None:
        self.write_post("1.2.2", OLD_POST)
        self.write_cover("linux-defender-1-2-2.svg")
        self.notes.write_text(
            "- [Linux Defender 1.2.2 released](/Linux-Defender/blog/2026-12-06-linux-defender-1-2-2)\n"
            "- [Linux Defender 1.2.3 released](/Linux-Defender/blog/2026-12-06-linux-defender-1-2-3)\n",
            encoding="utf-8",
        )
        failures = checker.check(self.root)
        self.assertTrue(any("must be listed before older release posts" in f for f in failures), failures)

    def test_cover_must_exist(self) -> None:
        (self.covers / "linux-defender-1-2-3.svg").unlink()
        failures = checker.check(self.root)
        self.assertTrue(any("cover image" in f for f in failures), failures)

    def test_cover_must_be_the_local_svg_for_the_version(self) -> None:
        self.write_post_text(
            self.post_text().replace(
                "linux-defender-1-2-3.svg", "linux-defender-1-2-2.svg"
            )
        )
        failures = checker.check(self.root)
        self.assertTrue(any("cover image must be" in f for f in failures), failures)

    def test_featured_pinning_must_remain(self) -> None:
        self.write_post_text(self.post_text().replace("featured: true\n", ""))
        failures = checker.check(self.root)
        self.assertTrue(any("featured: true" in f for f in failures), failures)

    def test_required_section_cannot_disappear(self) -> None:
        self.write_post_text(self.post_text().replace("## Upgrading\n", ""))
        failures = checker.check(self.root)
        self.assertTrue(any('"## Upgrading"' in f for f in failures), failures)

    def test_section_order_must_match_the_template(self) -> None:
        text = self.post_text()
        text = text.replace("## Upgrading", "## Upgrading_TEMP")
        text = text.replace("## Verify before you install", "## Upgrading")
        text = text.replace("## Upgrading_TEMP", "## Verify before you install")
        self.write_post_text(text)
        failures = checker.check(self.root)
        self.assertTrue(any("must order the sections" in f for f in failures), failures)

    def test_release_link_must_match_the_title_version(self) -> None:
        self.write_post_text(self.post_text().replace("releases/tag/v1.2.3", "releases/tag/v1.2.2"))
        failures = checker.check(self.root)
        self.assertTrue(any("intro must link the v1.2.3 GitHub release" in f for f in failures), failures)

    def test_notes_link_is_required_in_the_intro(self) -> None:
        self.write_post_text(
            self.post_text().replace(
                "[release notes page](/Linux-Defender/docs/reference/release-notes/)", "release notes"
            )
        )
        failures = checker.check(self.root)
        self.assertTrue(any("intro must link the release notes page" in f for f in failures), failures)

    def test_download_link_is_required_in_the_intro(self) -> None:
        self.write_post_text(
            self.post_text().replace(
                "[release page](/Linux-Defender/docs/download/)", "the download page"
            )
        )
        failures = checker.check(self.root)
        self.assertTrue(any("intro must link the download page" in f for f in failures), failures)

    def test_verify_block_keeps_checksum(self) -> None:
        self.write_post_text(self.post_text().replace("SHA256SUMS", "checksums"))
        failures = checker.check(self.root)
        self.assertTrue(any("must mention SHA256SUMS" in f for f in failures), failures)

    def test_verify_block_keeps_fingerprint(self) -> None:
        self.write_post_text(
            self.post_text().replace("F0325E26C3FD0BD872B623D7507AED3D98148CD6", "fingerprint")
        )
        failures = checker.check(self.root)
        self.assertTrue(any("must state the release fingerprint" in f for f in failures), failures)

    def test_verify_block_keeps_security_link(self) -> None:
        self.write_post_text(
            self.post_text().replace(
                "https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md", "security"
            )
        )
        failures = checker.check(self.root)
        self.assertTrue(any("must link SECURITY.md" in f for f in failures), failures)

    def test_upgrading_keeps_privileged_helper_guidance(self) -> None:
        text = self.post_text()
        marker = "For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper."
        self.assertIn(marker, text)
        self.write_post_text(text.replace(marker, ""))
        failures = checker.check(self.root)
        self.assertTrue(
            any("Upgrading must include the format and privileged-helper guidance" in f for f in failures),
            failures,
        )

    def test_upgrading_keeps_shared_package_guidance(self) -> None:
        text = self.post_text()
        marker = "Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any attached classic Snap packages are available from the release."
        self.assertIn(marker, text)
        self.write_post_text(text.replace(marker, ""))
        failures = checker.check(self.root)
        self.assertTrue(
            any("Upgrading must include the shared package and upgrade guidance" in f for f in failures),
            failures,
        )

    def test_upgrading_keeps_shared_store_status(self) -> None:
        text = self.post_text()
        marker = "Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted."
        self.assertIn(marker, text)
        self.write_post_text(text.replace(marker, ""))
        failures = checker.check(self.root)
        self.assertTrue(
            any("Upgrading must include the shared store-availability status" in f for f in failures),
            failures,
        )

    def test_verify_block_keeps_signing_guidance(self) -> None:
        text = self.post_text()
        marker = "Check every download with `sha256sum --ignore-missing -c SHA256SUMS`, verify `SHA256SUMS.asc` against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and verify the detached signatures for the AppImage assets, the RPM helper packages, the Arch Linux helper package and the Flatpak bundles; DEB packages carry their package signatures, while classic Snap packages and the SBOM are checksummed but not GPG-signed."
        self.assertIn(marker, text)
        self.write_post_text(text.replace(marker, ""))
        failures = checker.check(self.root)
        self.assertTrue(
            any("Verify before you install must include the shared signing guidance" in f for f in failures),
            failures,
        )

    def test_verify_block_keeps_paragraph_order(self) -> None:
        text = self.post_text()
        head, verify = text.split("## Verify before you install\n\n", 1)
        paragraphs = verify.strip().split("\n\n")
        self.assertEqual(len(paragraphs), 3)
        reordered = head + "## Verify before you install\n\n" + "\n\n".join(
            [paragraphs[0], paragraphs[2], paragraphs[1]]
        ) + "\n"
        self.write_post_text(reordered)
        failures = checker.check(self.root)
        self.assertTrue(any("must order: signing guidance" in f for f in failures), failures)

    def test_verify_block_keeps_live_verification_boundary(self) -> None:
        text = self.post_text()
        marker = "Release automation does not run live privileged/Polkit actions"
        self.assertIn(marker, text)
        self.write_post_text(text.replace(marker, "Verification runs automatically"))
        failures = checker.check(self.root)
        self.assertTrue(
            any("must state the live verification boundary" in f for f in failures),
            failures,
        )

    def test_template_markers_cover_helper_and_boundary_guidance(self) -> None:
        self.template.write_text(
            TEMPLATE.replace("do not include a separately packaged privileged helper", "helper"),
            encoding="utf-8",
        )
        failures = checker.check(self.root)
        self.assertTrue(any("template" in f and "privileged helper" in f for f in failures), failures)

    def test_release_post_requires_a_change_subsection(self) -> None:
        text = self.post_text()
        text = text.replace("### A fixture change\n", "")
        self.write_post_text(text)
        failures = checker.check(self.root)
        self.assertTrue(any("at least one change under ## What changed" in f for f in failures), failures)

    def test_missing_template_fails(self) -> None:
        self.template.unlink()
        failures = checker.check(self.root)
        self.assertTrue(any("missing release blog template" in f for f in failures), failures)

    def test_template_marker_drift_fails(self) -> None:
        self.template.write_text(TEMPLATE.replace("featured: true\n", ""), encoding="utf-8")
        failures = checker.check(self.root)
        self.assertTrue(any("template" in f and "featured: true" in f for f in failures), failures)

    def test_workflow_and_readiness_are_wired_to_the_guard(self) -> None:
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/check-release-blog.py", workflow)
        readiness = (ROOT / "scripts/release-readiness.py").read_text(encoding="utf-8")
        self.assertIn('"scripts/check-release-blog.py"', readiness)
        releasing = (ROOT / "RELEASING.md").read_text(encoding="utf-8")
        self.assertIn("docs/release/BLOG-POST-TEMPLATE.md", releasing)
        self.assertIn("scripts/check-release-blog.py", releasing)

    def test_main_fails_closed_with_a_single_ok_line_on_success(self) -> None:
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(checker.main(), 0)
        self.assertIn("Release blog OK", out.getvalue())
        self.assertEqual(err.getvalue(), "")

        with mock.patch.object(checker, "ROOT", self.root), mock.patch.object(
            checker, "check", return_value=["broken"]
        ), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            self.assertEqual(checker.main(), 1)
        self.assertIn("broken", err.getvalue())


if __name__ == "__main__":
    main()
