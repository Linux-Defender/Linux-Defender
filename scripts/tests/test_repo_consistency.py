#!/usr/bin/env python3
"""Fail-closed guard for live workflow counts in the universal guide."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


class RepoConsistencyWorkflowCountTests(unittest.TestCase):
    def run_checker(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/check-repo-consistency.py")],
            cwd=ROOT, capture_output=True, text=True,
        )

    def test_workflow_counts_match_the_tree(self) -> None:
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_wrong_workflow_count_fails_closed(self) -> None:
        target = ROOT / "AGENTS.md"
        original = target.read_text(encoding="utf-8")
        live = len(list((ROOT / ".github/workflows").glob("*.yml")))
        wrong = live - 1
        try:
            target.write_text(
                original.replace(f"All {live} workflows", f"All {wrong} workflows"),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"AGENTS.md claims {wrong} workflows", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_wrong_scheduled_count_fails_closed(self) -> None:
        target = ROOT / "AGENTS.md"
        original = target.read_text(encoding="utf-8")
        live = sum(
            1 for p in (ROOT / ".github/workflows").glob("*.yml")
            if "schedule:" in p.read_text(encoding="utf-8", errors="replace")
        )
        wrong = live - 1
        try:
            target.write_text(
                original.replace(f"{live} scheduled workflows", f"{wrong} scheduled workflows"),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"AGENTS.md claims {wrong} scheduled workflows", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

if __name__ == "__main__":
    unittest.main()
