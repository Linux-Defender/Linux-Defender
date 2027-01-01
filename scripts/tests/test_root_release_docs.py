#!/usr/bin/env python3
"""Negative tests for scripts/check-root-release-docs.py."""
from __future__ import annotations

import importlib.util
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts/check-root-release-docs.py"

spec = importlib.util.spec_from_file_location("check_root_release_docs", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

CURRENT_VERSION = re.search(
    r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(encoding="utf-8"), re.M
).group(1)  # type: ignore[union-attr]
CURRENT_NOTES = f"docs/release/NOTES-{CURRENT_VERSION}.md"

COPY = (
    "README.md",
    "RELEASING.md",
    "DESIGN.md",
    "AGENTS.md",
    "docs/README.md",
    "docs/release/READINESS.md",
    "Cargo.toml",
    "RELEASE_NOTES.md",
    CURRENT_NOTES,
    "docs/release/NOTES-0.8.1.md",
    "docs/release/NOTES-0.8.0.md",
    "ai/skills/linux-defender-release/SKILL.md",
    "website/README.md",
)


class RootReleaseDocsTests(unittest.TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-root-docs-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel in COPY:
            src = ROOT / rel
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        return root

    def test_clean_fixture_passes(self) -> None:
        self.assertEqual(checker.check(self.fixture()), [])

    def test_missing_readme_links_fail(self) -> None:
        root = self.fixture()
        path = root / "README.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("[Release procedure](RELEASING.md)", "Release procedure"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("README.md does not use a markdown link to RELEASING.md" in f for f in failures), failures)

    def test_missing_boundary_row_fails(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "| Real malware samples |"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "| Removed boundary |", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("missing human-only boundary row: Real malware samples" in f for f in failures), failures)

    def test_signer_dispatch_truth_fails_closed(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("GITHUB_TOKEN", "token"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("`GITHUB_TOKEN`" in f for f in failures), failures)

    def test_post_publish_website_redispatch_fails_closed(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "gh workflow run deploy-website.yml"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "rebuild the site somehow", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("gh workflow run deploy-website.yml" in f for f in failures), failures)

    def test_old_design_path_fails(self) -> None:
        root = self.fixture()
        path = root / "website/README.md"
        path.write_text(path.read_text(encoding="utf-8") + "\nSee `docs/DESIGN.md`.\n", encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("docs/DESIGN.md" in f for f in failures), failures)

    def test_release_badge_must_use_workflow_dispatch_event(self) -> None:
        root = self.fixture()
        path = root / "README.md"
        text = path.read_text(encoding="utf-8")
        marker = "actions/workflows/release.yml/badge.svg?event=workflow_dispatch"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "actions/workflows/release.yml/badge.svg", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("Release badge must filter event=workflow_dispatch" in f for f in failures), failures)

    def test_wrong_packaging_check_interpreter_fails(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "python3 scripts/check-packaging-consistency.py"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "bash scripts/check-packaging-consistency.py", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("runs the Python packaging check with bash" in f for f in failures), failures)

    def test_invalid_gh_release_latest_field_fails(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "--json tagName,isDraft,isPrerelease,assets,publishedAt"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "--json tagName,isDraft,isLatest,assets,publishedAt", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("invalid gh release view field isLatest" in f for f in failures), failures)

    def test_stale_seventeen_asset_count_fails(self) -> None:
        root = self.fixture()
        path = root / "docs/release/NOTES-0.8.0.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n17 assets\n", encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("17-asset" in f for f in failures), failures)

    def test_readiness_boundary_link_fails_closed(self) -> None:
        root = self.fixture()
        path = root / "docs/release/READINESS.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("RELEASING.md#live-verification-boundaries", "removed"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("canonical live-verification boundaries" in f for f in failures), failures)

    def test_release_blog_procedure_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "docs/release/BLOG-POST-TEMPLATE.md"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "some blog template"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("RELEASING.md lost required release procedure text" in f for f in failures)
            and any(marker in f for f in failures),
            failures,
        )

    def test_release_blog_guard_step_cannot_be_removed(self) -> None:
        root = self.fixture()
        path = root / "RELEASING.md"
        text = path.read_text(encoding="utf-8")
        marker = "scripts/check-release-blog.py"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "a manual blog check"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("RELEASING.md lost required release procedure text" in f for f in failures)
            and any(marker in f for f in failures),
            failures,
        )

    def test_missing_current_release_notes_draft_fails(self) -> None:
        root = self.fixture()
        (root / CURRENT_NOTES).unlink()
        failures = checker.check(root)
        self.assertTrue(
            any(f"current release notes draft is missing: {CURRENT_NOTES}" in f for f in failures),
            failures,
        )

    def test_current_release_notes_draft_must_keep_asset_record(self) -> None:
        root = self.fixture()
        path = root / CURRENT_NOTES
        text = path.read_text(encoding="utf-8").replace("20-asset", "release")
        text = text.replace("25-asset", "release")
        path.write_text(text, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("does not record the current release-asset set" in f for f in failures),
            failures,
        )

    def test_current_release_notes_draft_must_keep_helper_guidance(self) -> None:
        root = self.fixture()
        path = root / CURRENT_NOTES
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("privileged helper", "helper", 1), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("misses privileged-helper or live-verification boundary guidance" in f for f in failures),
            failures,
        )

    def test_release_notes_must_keep_live_verification_boundary(self) -> None:
        root = self.fixture()
        path = root / "RELEASE_NOTES.md"
        text = path.read_text(encoding="utf-8")
        marker = "Release automation does not run live privileged/Polkit actions"
        self.assertIn(marker, text)
        path.write_text(text.replace(marker, "Automation runs checks"), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("RELEASE_NOTES.md misses privileged-helper or live-verification boundary guidance" in f for f in failures),
            failures,
        )


if __name__ == "__main__":
    unittest.main()
