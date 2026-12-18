#!/usr/bin/env python3
"""Negative tests for scripts/check-repo-freshness.py.

The gate owns three independent claims: the tree is at origin/main's tip, the
worktree is clean, and no dev server holds Vite's lock. Each case injects one
of those conditions into a throwaway clone so the real repository - which has
the owner's `bun run tauri dev` running in it - is never touched.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-repo-freshness.py"


class RepoFreshness(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        run = lambda *a: subprocess.run(a, cwd=self.repo, capture_output=True, text=True, check=True)
        run("git", "init", "-q")
        run("git", "config", "user.email", "gate@example.invalid")
        run("git", "config", "user.name", "gate")
        (self.repo / "a.txt").write_text("one\n", encoding="utf-8")
        run("git", "add", ".")
        run("git", "commit", "-qm", "one")
        run("git", "update-ref", "refs/remotes/origin/main", "HEAD")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.repo, capture_output=True, text=True, check=True)

    def run_gate(self, *extra: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        # The gate lives outside the worktree: a copy inside it would itself be
        # uncommitted and the case would pass for the wrong reason.
        staged = Path(self.tmp.name) / "gate/check-repo-freshness.py"
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(staged), "--root", str(self.repo), *extra],
            cwd=self.repo,
            capture_output=True,
            text=True,
            # The gate's own case must not inherit the caller's in-flight
            # allowance, or a case that should fail would silently pass.
            env={
                **os.environ,
                "SKIP_GIT_SYNC": "",
                "LINUX_DEFENDER_ALLOW_DEV_SERVER": "",
                # A PR inherits these from the runner; the baseline cases must
                # not silently turn into "commit in flight" and pass.
                "GITHUB_ACTIONS": "",
                "GITHUB_EVENT_NAME": "",
                "GITHUB_REF": "",
                **(env or {}),
            },
        )

    def test_a_clean_tree_at_origin_main_passes(self) -> None:
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)

    def test_an_unpushed_commit_fails(self) -> None:
        (self.repo / "b.txt").write_text("two\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "two")
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("is not origin/main", result.stderr)

    def test_a_commit_in_flight_is_allowed_only_when_it_is_ahead(self) -> None:
        # The pre-push hook runs the audit before the push exists, so it sets
        # SKIP_GIT_SYNC; without that the commit could never be pushed at all.
        (self.repo / "b.txt").write_text("two\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "two")
        allowed = self.run_gate("--allow-dev-server", env={"SKIP_GIT_SYNC": "1"})
        self.assertEqual(allowed.returncode, 0, allowed.stdout + allowed.stderr)
        refused = self.run_gate("--allow-dev-server")
        self.assertEqual(refused.returncode, 1, refused.stdout + refused.stderr)

    def test_a_pull_request_merge_commit_is_in_flight(self) -> None:
        # GitHub checks out a synthetic merge commit for a PR; it is ahead of
        # main by construction and must not be reported as an unpushed commit.
        (self.repo / "b.txt").write_text("two\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "two")
        result = self.run_gate(
            "--allow-dev-server",
            env={"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request"},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)

    def test_a_dependabot_refresh_dispatch_is_in_flight(self) -> None:
        # dependabot-refresh.yml dispatches consistency.yml on the bot branch.
        (self.repo / "b.txt").write_text("two\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "two")
        for ref in (
            "refs/heads/dependabot/cargo/serde-1.0",
            "refs/heads/dependabot/bun/vite-8.4.4",
            "refs/heads/dependabot/npm_and_yarn/playwright-1.66",
        ):
            result = self.run_gate(
                "--allow-dev-server",
                env={
                    "GITHUB_ACTIONS": "true",
                    "GITHUB_EVENT_NAME": "workflow_dispatch",
                    "GITHUB_REF": ref,
                },
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_workflow_dispatch_outside_dependabot_is_not_in_flight(self) -> None:
        (self.repo / "b.txt").write_text("two\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "two")
        for ref in ("refs/heads/main", "refs/heads/feature", "refs/heads/dependabot/other/x"):
            result = self.run_gate(
                "--allow-dev-server",
                env={
                    "GITHUB_ACTIONS": "true",
                    "GITHUB_EVENT_NAME": "workflow_dispatch",
                    "GITHUB_REF": ref,
                },
            )
            self.assertEqual(result.returncode, 1, ref + "\n" + result.stdout + result.stderr)

    def test_being_behind_fails_even_with_a_commit_in_flight(self) -> None:
        (self.repo / "c.txt").write_text("three\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "three")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("reset", "-q", "--hard", "HEAD~1")
        result = self.run_gate("--allow-dev-server", env={"SKIP_GIT_SYNC": "1"})
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("behind 1", result.stderr)

    def test_a_commit_origin_has_and_we_lack_fails(self) -> None:
        (self.repo / "c.txt").write_text("three\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "three")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("reset", "-q", "--hard", "HEAD~1")
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("behind 1", result.stderr)

    def test_uncommitted_work_fails(self) -> None:
        (self.repo / "a.txt").write_text("edited\n", encoding="utf-8")
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("uncommitted", result.stderr)

    def test_untracked_files_count_as_uncommitted(self) -> None:
        (self.repo / "stray.txt").write_text("x\n", encoding="utf-8")
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("uncommitted", result.stderr)

    def test_a_leftover_lock_file_fails(self) -> None:
        lock = self.repo / "desktop/node_modules/.vite/deps/_metadata.json.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("stale", encoding="utf-8")
        result = self.run_gate("--allow-dev-server")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("left", result.stderr)


if __name__ == "__main__":
    unittest.main()
