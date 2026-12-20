#!/usr/bin/env python3
"""Negative tests for scripts/check-audit-hierarchy.py.

Each case copies the Audit page into a throwaway tree, restores one regression
the gate exists to prevent, and expects a failure. Every case first asserts its
own edit landed, because a silent mutation would look like a pass.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-audit-hierarchy.py"
PAGE = ROOT / "desktop/src/pages/Audit.tsx"


class AuditHierarchy(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / "desktop/src/pages").mkdir(parents=True)
        shutil.copy(PAGE, self.tree / PAGE.relative_to(ROOT))
        staged = self.tree / "scripts/check-audit-hierarchy.py"
        staged.parent.mkdir(parents=True)
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
        self.page_path = self.tree / PAGE.relative_to(ROOT)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rewrite(self, change) -> None:
        before = self.page_path.read_text(encoding="utf-8")
        after = change(before)
        self.assertNotEqual(before, after, "the test's own edit did not apply")
        self.page_path.write_text(after, encoding="utf-8")

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.tree / "scripts/check-audit-hierarchy.py")],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, needle: str) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(needle, result.stderr)

    def test_the_real_page_passes(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_deep_scans_at_the_bottom_is_rejected(self) -> None:
        def change(text: str) -> str:
            start = text.index('      <section className="audit-category audit-deep-launcher"')
            end = text.index("      {running && CATEGORY_ORDER", start)
            block = text[start:end]
            text = text[:start] + text[end:]
            anchor = '      {acknowledged.length > 0 && <details className="audit-optional audit-acknowledged" id="audit-acknowledged">'
            return text.replace(anchor, block + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("Audit must read status card -> Deep scans")

    def test_deep_scans_below_essentials_is_rejected(self) -> None:
        def change(text: str) -> str:
            start = text.index('      <section className="audit-category audit-deep-launcher"')
            end = text.index("      {running && CATEGORY_ORDER", start)
            block = text[start:end]
            text = text[:start] + text[end:]
            anchor = '      {visibleTierSections.length > 0 && <section className="audit-category audit-hardening"'
            return text.replace(anchor, block + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("Audit must read status card -> Deep scans")

    def test_missing_deep_scans_is_rejected(self) -> None:
        self.rewrite(
            lambda text: text.replace(
                'className="audit-category audit-deep-launcher"',
                'className="audit-category audit-deep-moved"',
                1,
            )
        )
        self.assert_rejected("Deep scans anchor occurs 0 time(s)")

    def test_renamed_hardening_heading_is_rejected(self) -> None:
        self.rewrite(lambda text: text.replace('_("Hardening checks")', '_("Optional hardening")', 1))
        self.assert_rejected("required hierarchy copy")

    def test_renamed_category_label_is_rejected(self) -> None:
        self.rewrite(lambda text: text.replace('_("SSH Security")', '_("SSH")', 1))
        self.assert_rejected("stable hardening category label 'SSH Security'")

    def test_hidden_category_description_is_rejected(self) -> None:
        def change(text: str) -> str:
            needle = '        <p className="audit-group-description">{guide.description}</p>\n'
            replacement = '        {open && <p className="audit-group-description">{guide.description}</p>}\n'
            return text.replace(needle, replacement, 1)

        self.rewrite(change)
        self.assert_rejected("conditionally hidden behind the expanded state")

    def test_moved_category_count_is_rejected(self) -> None:
        def change(text: str) -> str:
            line = '        <span className="audit-group-count">{ngettext("{count} check", "{count} checks", section.checks.length, { count: section.checks.length })}</span>\n'
            assert line in text
            text = text.replace(line, "", 1)
            marker = '    <div className="grouped-list audit-list" hidden={collapsible && !open} id={bodyId} role="list">\n'
            assert marker in text
            return text.replace(marker, marker + line, 1)

        self.rewrite(change)
        self.assert_rejected("category check count is missing from the always-visible header")

    def test_missing_guide_link_is_rejected(self) -> None:
        self.rewrite(
            lambda text: text.replace(
                'className={collapsible ? "button audit-guide-link" : "button"}',
                'className="button audit-guide-removed"',
                1,
            )
        )
        self.assert_rejected("category guide link is missing from the always-visible header")


if __name__ == "__main__":
    unittest.main()
