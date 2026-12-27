#!/usr/bin/env python3
"""Negative tests for scripts/check-multiselect-docs.py.

Each case copies the documents and actions into a throwaway tree, breaks one
link between the promise and the behaviour, and expects the gate to reject it.
The final case proves the real tree still passes, so a case that failed for an
unrelated reason cannot read as a caught defect.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-multiselect-docs.py"
DOC = ROOT / "website/src/content/docs/docs/reference/desktop-integrations.md"
ACTIONS = ROOT / "assets/integrations-native"


class MultiSelectDocs(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / "website/src/content/docs/docs/reference").mkdir(parents=True)
        shutil.copy(DOC, self.tree / DOC.relative_to(ROOT))
        shutil.copytree(ACTIONS, self.tree / "assets/integrations-native")
        staged = self.tree / "scripts/check-multiselect-docs.py"
        staged.parent.mkdir(parents=True)
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def edit(self, relative: str, old: str, new: str) -> None:
        path = self.tree / relative
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text, f"{old!r} not found in {relative}")
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.tree / "scripts/check-multiselect-docs.py")],
            capture_output=True,
            text=True,
        )

    def test_the_real_tree_passes(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_missing_heading_fails(self) -> None:
        self.edit(
            "website/src/content/docs/docs/reference/desktop-integrations.md",
            "### Selecting more than one file",
            "## Something else",
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("undocumented", result.stderr)

    def test_a_scan_action_that_stops_accepting_folders_fails(self) -> None:
        self.edit(
            "assets/integrations-native/io.github.linux_defender.linux-defender.nemo_action",
            "Selection=any",
            "Selection=s",
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no longer selects folders", result.stderr)

    def test_a_scan_action_that_takes_only_one_path_fails(self) -> None:
        self.edit(
            "assets/integrations-native/io.github.linux_defender.linux-defender.nemo_action",
            "Exec=linux-defender %F",
            "Exec=linux-defender %f",
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no longer passes every selected path", result.stderr)

    def test_a_virustotal_action_that_takes_many_files_fails(self) -> None:
        self.edit(
            "assets/integrations-native/io.github.linux_defender.linux-defender-virustotal.nemo_action",
            "Selection=s",
            "Selection=any",
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("one-file claim", result.stderr)

    def test_docs_that_stop_naming_the_launcher_rule_fail(self) -> None:
        self.edit(
            "website/src/content/docs/docs/reference/desktop-integrations.md",
            "`parse_startup_targets`",
            "the launcher",
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("parse_startup_targets", result.stderr)

    def test_a_nautilus_script_that_takes_one_path_fails(self) -> None:
        self.edit(
            "assets/integrations-native/linux-defender-scan-nautilus.sh",
            'for file in "$@"',
            'for file in "$1"',
        )
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no longer loops", result.stderr)


if __name__ == "__main__":
    unittest.main()
