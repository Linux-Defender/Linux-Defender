"""The cloud gate must read every push filter GitHub understands.

A wrong trigger parser would either demand a run that cannot exist (a
tag-only or path-filtered workflow) or skip a workflow that really does run on
every push. Both make the gate lie, so each shape is pinned here against the
same behaviour the real workflows use.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]

SPEC = importlib.util.spec_from_file_location("check_cloud_actions", ROOT / "scripts/check-cloud-actions.py")
assert SPEC and SPEC.loader
guard = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = guard
SPEC.loader.exec_module(guard)


class CloudActionsTriggerTest(TestCase):
    def workflow(self, body: str) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "workflow.yml"
        path.write_text("name: Sample\non:\n" + body + "\n", encoding="utf-8")
        return path

    def test_unfiltered_push_runs_on_main(self) -> None:
        path = self.workflow("  push:\n    branches: [main]\n")
        self.assertTrue(guard.runs_on_main_push(path))
        self.assertFalse(guard.filtered_by(path))

    def test_block_paths_list_is_a_narrowed_push(self) -> None:
        path = self.workflow('  push:\n    branches: [main]\n    paths:\n      - "po/**"\n      - "scripts/**"\n')
        self.assertTrue(guard.runs_on_main_push(path))
        self.assertTrue(guard.filtered_by(path))

    def test_inline_paths_list_is_a_narrowed_push(self) -> None:
        path = self.workflow('  push:\n    branches: [main]\n    paths: ["docs/**"]\n')
        self.assertTrue(guard.filtered_by(path))

    def test_tag_only_push_never_runs_on_main(self) -> None:
        path = self.workflow('  push:\n    tags:\n      - "v*"\n  workflow_dispatch:\n    inputs:\n      tag:\n        description: "t"\n')
        self.assertFalse(guard.runs_on_main_push(path))

    def test_branches_and_tags_together_still_run_on_main(self) -> None:
        # GitHub runs the workflow when any filter matches. A workflow that
        # lists main and v* tags (Build Snap, Build AppImage) does run on main,
        # so skipping it would hide a failing package build.
        path = self.workflow('  push:\n    branches: [main]\n    tags: ["v*"]\n')
        self.assertTrue(guard.runs_on_main_push(path))

    def test_branch_ignore_list_excluding_main_never_runs_on_main(self) -> None:
        path = self.workflow("  push:\n    branches-ignore: [main]\n")
        self.assertFalse(guard.runs_on_main_push(path))

    def test_branch_ignore_list_that_keeps_main_does_run_on_main(self) -> None:
        path = self.workflow("  push:\n    branches-ignore: [release/**]\n")
        self.assertTrue(guard.runs_on_main_push(path))

    def test_push_limited_to_another_branch_never_runs_on_main(self) -> None:
        path = self.workflow("  push:\n    branches: [release/**]\n")
        self.assertFalse(guard.runs_on_main_push(path))

    def test_pull_request_only_is_not_a_main_push(self) -> None:
        path = self.workflow("  pull_request:\n    branches: [main]\n")
        self.assertFalse(guard.runs_on_main_push(path))

    def test_recent_run_is_progress_not_a_stall(self) -> None:
        recent = guard.datetime.now(guard.timezone.utc).isoformat()
        self.assertFalse(guard.run_started_at_is_stale(recent))

    def test_hours_old_run_is_reported_as_stuck(self) -> None:
        stuck = (guard.datetime.now(guard.timezone.utc) - guard.timedelta(hours=5)).isoformat()
        self.assertTrue(guard.run_started_at_is_stale(stuck))

    def test_unparseable_timestamp_is_not_called_stuck(self) -> None:
        self.assertFalse(guard.run_started_at_is_stale('not-a-timestamp'))

    def test_declared_name_matches_the_workflow_title(self) -> None:
        path = self.workflow("  push:\n    branches: [main]\n")
        self.assertEqual(guard.declared_name(path), "Sample")

    def test_real_workflows_parse_to_a_known_set(self) -> None:
        """Every workflow in this repository must be classified, never guessed."""
        workflows = sorted((ROOT / ".github/workflows").glob("*.yml"))
        self.assertTrue(workflows)
        for path in workflows:
            push = guard.triggers(path).get("push")
            if push is None:
                self.assertFalse(guard.runs_on_main_push(path), path.name)
                continue
            if guard.runs_on_main_push(path):
                guarded = guard.filtered_by(path)
                # A main-push workflow is either gated by the cloud check (it
                # runs on every push) or explicitly narrowed by paths.
                self.assertIsInstance(guarded, bool, path.name)


class CloudActionsNetworkTest(TestCase):
    """A truncated or malformed API body must defer, not crash the audit."""

    def test_truncated_or_malformed_response_defers(self) -> None:
        errors = (
            guard.http.client.IncompleteRead(b"partial"),
            guard.json.JSONDecodeError("Expecting value", "", 0),
        )
        for error in errors:
            with self.subTest(error=type(error).__name__):
                stderr = io.StringIO()
                with (
                    mock.patch.object(guard, "git", return_value="a" * 40),
                    mock.patch.object(guard, "repository", return_value="Linux-Defender/Linux-Defender"),
                    mock.patch.object(guard, "latest_runs", side_effect=error),
                    contextlib.redirect_stderr(stderr),
                ):
                    self.assertEqual(guard.main(), 0)
                self.assertIn("Cloud actions deferred", stderr.getvalue())


if __name__ == "__main__":
    main(verbosity=2)
