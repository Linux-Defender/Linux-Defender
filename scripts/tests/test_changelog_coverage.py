#!/usr/bin/env python3
"""Negative tests for scripts/check-changelog-coverage.py.

Each case copies the real HISTORY.md and CHANGELOG.md, injects one defect, and
expects the gate to reject it. The last case proves the gate can still pass, so
a case that fails for an unrelated reason cannot read as a caught defect.
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-changelog-coverage.py"
HISTORY = ROOT / "docs/ledger/HISTORY.md"
CHANGELOG = ROOT / "CHANGELOG.md"


def load_gate():
    spec = importlib.util.spec_from_file_location("changelog_coverage", GATE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ChangelogCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self.gate = load_gate()
        self.history = HISTORY.read_text(encoding="utf-8")
        self.changelog = CHANGELOG.read_text(encoding="utf-8")
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def with_unreleased(self, body: str) -> str:
        match = re.search(r"^## \[Unreleased\].*$", self.changelog, re.MULTILINE)
        self.assertIsNotNone(match)
        following = re.search(r"^## \[", self.changelog[match.end():], re.MULTILINE)
        end = match.end() + following.start() if following else len(self.changelog)
        return self.changelog[:match.end()] + "\n" + body.strip() + "\n\n" + self.changelog[end:]

    def run_gate(self, history: str, changelog: str) -> subprocess.CompletedProcess:
        (self.dir / "docs/ledger").mkdir(parents=True, exist_ok=True)
        (self.dir / "docs/ledger/HISTORY.md").write_text(history, encoding="utf-8")
        (self.dir / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
        source = GATE.read_text(encoding="utf-8").replace(
            'ROOT = Path(__file__).resolve().parent.parent',
            f'ROOT = Path({str(self.dir)!r})',
            1,
        )
        staged = self.dir / "gate.py"
        staged.write_text(source, encoding="utf-8")
        return subprocess.run([sys.executable, str(staged)], capture_output=True, text=True)

    def test_a_round_whose_fix_never_reached_the_changelog_fails(self) -> None:
        round_text = "## 2026-12-15 a widget stops spinning\n\nThe `spin_widget` call never returned.\n"
        result = self.run_gate(round_text + self.history, self.changelog)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("a widget stops spinning", result.stderr)

    def test_a_round_that_names_nothing_to_match_on_fails(self) -> None:
        # The gate must not pass a round it simply could not read.
        round_text = "## 2026-12-15 something changed\n\nWithout naming a file or command.\n"
        result = self.run_gate(round_text + self.history, self.changelog)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("names nothing to match on", result.stderr)

    def test_a_structural_heading_is_not_a_round_of_work(self) -> None:
        round_text = "## Next work, in order\n\n1. Do the thing.\n"
        result = self.run_gate(round_text + self.history, self.changelog)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_an_annotated_round_is_exempt_on_its_heading_alone(self) -> None:
        round_text = "## 2026-12-15 a refactor with no user-facing change\n\nMoved things around.\n"
        result = self.run_gate(round_text + self.history, self.changelog)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_the_exemption_lives_in_the_heading_not_the_body(self) -> None:
        # A round cannot silence the gate by mentioning the phrase in prose.
        round_text = (
            "## 2026-12-15 a widget stops spinning\n\n"
            "This has no user-facing change, allegedly, but it names `spin_widget`.\n"
        )
        result = self.run_gate(round_text + self.history, self.changelog)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_a_missing_changelog_fails_instead_of_passing(self) -> None:
        result = self.run_gate(self.history, "")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_a_closed_release_may_leave_unreleased_empty(self) -> None:
        result = self.run_gate(self.history, self.with_unreleased(""))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)

    def test_unstructured_unreleased_prose_still_fails(self) -> None:
        result = self.run_gate(
            self.history, self.with_unreleased("No unreleased changes yet.")
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no ### section headings", result.stderr)
        self.assertIn("no bullets", result.stderr)

    def test_duplicate_unreleased_headings_fail(self) -> None:
        broken = self.with_unreleased(
            "### Added\n\n- A first unique guard bullet.\n\n"
            "### Added\n\n- A second unique guard bullet.\n\n### Fixed\n\n- A third unique guard bullet."
        )
        result = self.run_gate(self.history, broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("repeats the ### Added heading", result.stderr)

    def test_duplicate_bullets_in_unreleased_fail(self) -> None:
        broken = self.with_unreleased(
            "### Changed\n\n- A repeated test bullet for the shape guard.\n"
            "- A repeated test bullet for the shape guard."
        )
        result = self.run_gate(self.history, broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("repeats a bullet", result.stderr)

    def test_duplicate_opening_sentences_fail(self) -> None:
        broken = self.with_unreleased(
            "### Changed\n\n"
            "- A repeated test opening sentence for the shape guard. First detail.\n"
            "- A repeated test opening sentence for the shape guard. Second detail."
        )
        result = self.run_gate(self.history, broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("repeats an opening sentence", result.stderr)

    def test_missing_unreleased_section_fails(self) -> None:
        broken = self.changelog.replace("## [Unreleased]", "## [0.8.0]", 1)
        result = self.run_gate(self.history, broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no [Unreleased] section", result.stderr)

    def test_the_real_tree_passes(self) -> None:
        result = self.run_gate(self.history, self.changelog)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
