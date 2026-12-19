#!/usr/bin/env python3
"""Guard the single-branch, one-commit-per-push contract."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts/check-push-ref.py"
MAIN_OLD = "1111111111111111111111111111111111111111"
MAIN_NEW = "2222222222222222222222222222222222222222"
FEATURE = "3333333333333333333333333333333333333333"
ZERO = "0" * 40


def run(
    stdin: str,
    allow_tag: str | None = None,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("ALLOW_RELEASE_TAG", None)
    if allow_tag is not None:
        env["ALLOW_RELEASE_TAG"] = allow_tag
    return subprocess.run(
        [sys.executable, str(CHECKER)],
        cwd=cwd or ROOT, input=stdin, capture_output=True, text=True, env=env,
    )


class PushRefGuardTests(unittest.TestCase):
    def repo_with_commits(self, count: int) -> tuple[Path, list[str]]:
        tmp = tempfile.TemporaryDirectory(prefix="ld-push-guard-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=env)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=root, check=True, env=env)
        subprocess.run(["git", "config", "user.name", "test"], cwd=root, check=True, env=env)
        shas: list[str] = []
        for index in range(count):
            (root / "state.txt").write_text(f"v{index}\n", encoding="utf-8")
            subprocess.run(["git", "add", "state.txt"], cwd=root, check=True, env=env)
            subprocess.run(
                ["git", "commit", "-q", "-m", f"commit {index}"],
                cwd=root, check=True, env=env,
            )
            sha = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root, check=True, capture_output=True, text=True, env=env,
            ).stdout.strip()
            shas.append(sha)
        return root, shas

    def test_main_push_is_allowed(self) -> None:
        root, shas = self.repo_with_commits(2)
        result = run(
            f"refs/heads/main {shas[1]} refs/heads/main {shas[0]}\n",
            cwd=root,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_main_push_with_multiple_commits_is_refused(self) -> None:
        """A batch push hides all but the tip from Actions; the guard stops it."""
        root, shas = self.repo_with_commits(3)
        result = run(
            f"refs/heads/main {shas[2]} refs/heads/main {shas[0]}\n",
            cwd=root,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("carries 2 commits", result.stderr)
        self.assertIn("push one commit at a time", result.stderr)

    def test_main_push_with_unverifiable_commits_is_refused(self) -> None:
        root, _ = self.repo_with_commits(1)
        result = run(
            f"refs/heads/main {MAIN_NEW} refs/heads/main {MAIN_OLD}\n",
            cwd=root,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot verify how many commits", result.stderr)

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

    def test_explicit_release_tag_push_is_allowed(self) -> None:
        result = run(
            f"refs/tags/v1.2.3 {FEATURE} refs/tags/v1.2.3 {ZERO}\n",
            allow_tag="v1.2.3",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_explicit_release_tag_does_not_allow_other_tags(self) -> None:
        result = run(
            f"refs/tags/v1.2.4 {FEATURE} refs/tags/v1.2.4 {ZERO}\n",
            allow_tag="v1.2.3",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("refs/tags/v1.2.4", result.stderr)

    def test_explicit_release_tag_does_not_allow_tag_updates(self) -> None:
        result = run(
            f"refs/tags/v1.2.3 {FEATURE} refs/tags/v1.2.3 {MAIN_OLD}\n",
            allow_tag="v1.2.3",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("tag update refused", result.stderr)

    def test_malformed_allow_tag_is_refused(self) -> None:
        result = run(
            f"refs/tags/v1.2.3 {FEATURE} refs/tags/v1.2.3 {ZERO}\n",
            allow_tag="v1.2.3-rc1",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("vMAJOR.MINOR.PATCH", result.stderr)

    def test_malformed_line_fails_closed(self) -> None:
        result = run("not-a-ref\n")
        self.assertEqual(result.returncode, 1)

    def test_empty_stdin_is_allowed(self) -> None:
        self.assertEqual(run("").returncode, 0)


if __name__ == "__main__":
    unittest.main()
