"""Unit tests for check-continue-on-error.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-continue-on-error.py"

spec = importlib.util.spec_from_file_location("check_continue_on_error", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class StepNameTests(TestCase):
    def test_finds_the_step_name_above_the_directive(self) -> None:
        lines = ["  - name: Build snap", "    id: snapcraft", "    continue-on-error: true"]
        self.assertEqual(checker.step_name(lines, 2), "Build snap")

    def test_strips_quotes(self) -> None:
        lines = ["  - name: 'Notify search engines (IndexNow)'", "    continue-on-error: true"]
        self.assertEqual(checker.step_name(lines, 1), "Notify search engines (IndexNow)")

    def test_returns_none_when_no_name_precedes_it(self) -> None:
        lines = ["jobs:", "  a:", "    continue-on-error: true"]
        self.assertIsNone(checker.step_name(lines, 2))


class GateTests(TestCase):
    def _run(self, allow: dict) -> tuple[int, str]:
        import contextlib
        import io

        err = io.StringIO()
        with mock.patch.object(checker, "ALLOWED", allow), contextlib.redirect_stderr(err):
            return checker.main(), err.getvalue()

    def test_the_real_repository_passes(self) -> None:
        code, err = self._run(checker.ALLOWED)
        self.assertEqual(code, 0, err)

    def test_a_recorded_step_that_vanished_fails(self) -> None:
        allow = dict(checker.ALLOWED)
        allow["A step that does not exist"] = ("build-snap.yml", "reason")
        code, err = self._run(allow)
        self.assertEqual(code, 1)
        self.assertIn("is gone", err)

    def test_empty_allowlist_rejects_every_real_step(self) -> None:
        code, err = self._run({})
        self.assertEqual(code, 1)
        self.assertIn("without a recorded reason", err)

    def test_comments_mentioning_the_directive_are_ignored(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wf = root / "sample.yml"
            wf.write_text(
                "jobs:\n  a:\n    steps:\n      # continue-on-error is not set here\n"
                "      - name: Fine step\n        run: true\n",
                encoding="utf-8",
            )
            with mock.patch.object(checker, "WORKFLOWS", root), mock.patch.object(checker, "ALLOWED", {}):
                self.assertEqual(checker.main(), 0)


if __name__ == "__main__":
    main()
