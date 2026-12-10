#!/usr/bin/env python3
"""Pin how an open CodeQL alert is judged against the current tip.

The checker talks to the GitHub API, so the decision itself is a pure function
and is tested here without the network: an alert analysed at HEAD is a defect in
the code in front of us, while one analysed before HEAD may already be fixed and
is reported without failing.
"""
from __future__ import annotations

import importlib.util
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_code_scanning", ROOT / "scripts/check-code-scanning.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def alert(number: int, commit: str, rule: str = "py/mixed-returns",
          path: str = "scripts/tests/example.py", line: int = 7) -> dict:
    return {
        "number": number,
        "rule": {"id": rule, "description": "Explicit returns mixed with implicit returns"},
        "most_recent_instance": {
            "commit_sha": commit,
            "location": {"path": path, "start_line": line},
        },
    }


class CodeScanningJudgementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.checker = load_checker()
        self.head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()

    def test_alert_analysed_at_the_tip_still_counts(self) -> None:
        on_tip, stale = self.checker.summarize([alert(67, self.head)], self.head)
        self.assertEqual(len(on_tip), 1)
        self.assertIn("#67 py/mixed-returns", on_tip[0])
        self.assertEqual(stale, [])

    def test_alert_analysed_on_a_known_ancestor_is_pending_not_a_failure(self) -> None:
        """A fix that landed but was not re-analysed yet must not read as a defect.

        The commit has to be a real ancestor of HEAD to be judged "older"; CI
        checks out a shallow clone, so the test skips there instead of shelling
        out to a parent commit that does not exist.
        """
        commits = subprocess.run(
            ["git", "rev-list", "--max-count", "2", "HEAD"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.split()
        if len(commits) < 2:
            self.skipTest("shallow clone: no ancestor commit to analyse")
        on_tip, stale = self.checker.summarize([alert(7, commits[1])], self.head)
        self.assertEqual(on_tip, [])
        self.assertEqual(len(stale), 1)
        self.assertIn("before the tip", stale[0])

    def test_unknown_commit_is_treated_as_present(self) -> None:
        """Never assume an alert is gone just because its commit is unknown."""
        on_tip, stale = self.checker.summarize([alert(9, "")], self.head)
        self.assertEqual(len(on_tip), 1)
        self.assertEqual(stale, [])

    def test_no_alerts_is_clean(self) -> None:
        self.assertEqual(self.checker.summarize([], self.head), ([], []))

    def test_every_open_alert_is_reported_with_its_location(self) -> None:
        on_tip, _ = self.checker.summarize(
            [alert(1, self.head, rule="rust/cleartext-logging",
                   path="crates/linux-defender-core/src/host.rs", line=42)],
            self.head,
        )
        self.assertIn("crates/linux-defender-core/src/host.rs:42", on_tip[0])
        self.assertIn("rust/cleartext-logging", on_tip[0])


if __name__ == "__main__":
    unittest.main()
