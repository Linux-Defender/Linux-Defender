#!/usr/bin/env python3
"""Negative tests for scripts/check-revival-scope.py.

Each case restores one way the folder actually drifted, and first asserts its own
edit landed. A mutation that silently does nothing reads as a pass, which has
already produced a false green twice in this repository.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-revival-scope.py"
REVIVAL = ROOT / "docs/revival"


class RevivalScope(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        shutil.copytree(REVIVAL, self.tree / "docs/revival")
        (self.tree / "scripts").mkdir(parents=True)
        staged = self.tree / "scripts/check-revival-scope.py"
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
        self.revival = self.tree / "docs/revival"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.tree / "scripts/check-revival-scope.py")],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, needle: str) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(needle, result.stderr)

    def test_the_real_tree_passes(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_stray_record_is_rejected(self) -> None:
        stray = self.revival / "PARITY-MATRIX.md"
        stray.write_text("# Parity matrix\n", encoding="utf-8")
        self.assertTrue(stray.is_file(), "the test's own file was not created")
        self.assert_rejected("is not the ClamTk line")

    def test_a_stray_folder_is_rejected(self) -> None:
        stray = self.revival / "ledger"
        stray.mkdir()
        (stray / "REQUESTS.md").write_text("# Requests\n", encoding="utf-8")
        self.assertTrue((stray / "REQUESTS.md").is_file(), "the test's own folder was not created")
        self.assert_rejected("is a folder this guard does not expect")

    def test_the_old_ledger_coming_back_is_rejected(self) -> None:
        ledger = self.revival / "ledger"
        shutil.copytree(ROOT / "docs/ledger", ledger)
        expected = len(list((ROOT / "docs/ledger").glob("*.md")))
        self.assertEqual(len(list(ledger.glob("*.md"))), expected, "the test's own copy is incomplete")
        self.assert_rejected("is not the ClamTk line")

    def test_a_missing_record_is_rejected(self) -> None:
        target = self.revival / "clamtk/RESEARCH.md"
        target.unlink()
        self.assertFalse(target.exists(), "the test's own delete did not apply")
        self.assert_rejected("is missing but this guard expects it")

    def test_a_release_record_is_rejected(self) -> None:
        record = self.revival / "NOTES.md"
        record.write_text("# 0.8.0 notes\n", encoding="utf-8")
        self.assertTrue(record.is_file(), "the test's own file was not created")
        self.assert_rejected("is not the ClamTk line")

    def test_an_index_that_forgets_the_line_is_rejected(self) -> None:
        index = self.revival / "README.md"
        text = index.read_text(encoding="utf-8")
        self.assertIn("abandoned", text, "the test's own anchor is gone")
        index.write_text(text.replace("abandoned", "legacy", 1), encoding="utf-8")
        self.assertNotIn("abandoned", index.read_text(encoding="utf-8").split("\n\n")[2])
        self.assert_rejected("no longer says the line is abandoned")

    def test_an_index_with_no_exits_is_rejected(self) -> None:
        index = self.revival / "README.md"
        text = index.read_text(encoding="utf-8")
        self.assertIn("../ledger/README.md", text, "the test's own anchor is gone")
        # The index names the ledger twice on purpose (prose + "Not here" table),
        # so the mutation must remove every one of them to really break the exit.
        self.assertEqual(text.count("../ledger/README.md"), 2, "the test's own anchor count changed")
        index.write_text(text.replace("../ledger/README.md", "../ledger/"), encoding="utf-8")
        self.assertNotIn("../ledger/README.md", index.read_text(encoding="utf-8"))
        self.assert_rejected("no longer links ../ledger/README.md")


if __name__ == "__main__":
    unittest.main()
