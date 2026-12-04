#!/usr/bin/env python3
"""Guard the single-branch push contract."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts/check-push-ref.py"
MAIN_OLD = "1111111111111111111111111111111111111111"
MAIN_NEW = "2222222222222222222222222222222222222222"
FEATURE = "3333333333333333333333333333333333333333"
ZERO = "0" * 40


def run(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER)],
        cwd=ROOT, input=stdin, capture_output=True, text=True,
    )


class PushRefGuardTests(unittest.TestCase):
    def test_main_push_is_allowed(self) -> None:
        result = run(f"refs/heads/main {MAIN_OLD} refs/heads/main {MAIN_NEW}\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_feature_push_is_refused(self) -> None:
        result = run(f"refs/heads/feature {FEATURE} refs/heads/feature {ZERO}\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("refs/heads/feature", result.stderr)

    def test_deleting_a_stray_branch_is_allowed(self) -> None:
        result = run(f"(delete) {ZERO} refs/heads/feature {FEATURE}\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_deleting_main_is_refused(self) -> None:
        result = run(f"(delete) {ZERO} refs/heads/main {MAIN_OLD}\n")
        self.assertEqual(result.returncode, 1)

    def test_tag_push_is_refused(self) -> None:
        result = run(f"refs/tags/v1 {FEATURE} refs/tags/v1 {ZERO}\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("tag", result.stderr)

    def test_malformed_line_fails_closed(self) -> None:
        result = run("not-a-ref\n")
        self.assertEqual(result.returncode, 1)

    def test_empty_stdin_is_allowed(self) -> None:
        self.assertEqual(run("").returncode, 0)


if __name__ == "__main__":
    unittest.main()
