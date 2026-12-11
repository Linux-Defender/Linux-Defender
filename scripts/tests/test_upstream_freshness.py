"""Unit tests for check-upstream-freshness.py's rate-limit handling."""
from __future__ import annotations

import importlib.util
import urllib.error
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-upstream-freshness.py"

spec = importlib.util.spec_from_file_location("check_upstream_freshness", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def _throttled(url: str) -> str:
    raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)


class DefaultBranchTests(TestCase):
    """A rate limit must not be reported as a broken skill source."""

    def test_a_throttled_api_falls_back_to_the_authenticated_client(self) -> None:
        with (
            mock.patch.object(checker, "fetch", side_effect=_throttled),
            mock.patch.object(checker, "gh_default_branch", return_value="main"),
        ):
            self.assertEqual(checker.default_branch("owner/repo"), "main")

    def test_a_throttled_api_with_no_fallback_raises_instead_of_guessing(self) -> None:
        with (
            mock.patch.object(checker, "fetch", side_effect=_throttled),
            mock.patch.object(checker, "gh_default_branch", return_value=None),
        ):
            with self.assertRaises(urllib.error.HTTPError):
                checker.default_branch("owner/repo")

    def test_the_api_answer_is_used_when_it_arrives(self) -> None:
        with (
            mock.patch.object(checker, "fetch", return_value='{"default_branch": "trunk"}'),
            mock.patch.object(checker, "gh_default_branch") as gh,
        ):
            self.assertEqual(checker.default_branch("owner/repo"), "trunk")
            gh.assert_not_called()

    def test_a_missing_default_branch_is_an_error_not_a_fallback(self) -> None:
        with (
            mock.patch.object(checker, "fetch", return_value="{}"),
            mock.patch.object(checker, "gh_default_branch") as gh,
        ):
            with self.assertRaises(RuntimeError):
                checker.default_branch("owner/repo")
            gh.assert_not_called()

    def test_gh_default_branch_rejects_a_failed_call(self) -> None:
        failed = mock.Mock(returncode=1, stdout="", stderr="boom")
        with mock.patch.object(checker.subprocess, "run", return_value=failed):
            self.assertIsNone(checker.gh_default_branch("owner/repo"))

    def test_gh_default_branch_rejects_empty_output(self) -> None:
        empty = mock.Mock(returncode=0, stdout="\n", stderr="")
        with mock.patch.object(checker.subprocess, "run", return_value=empty):
            self.assertIsNone(checker.gh_default_branch("owner/repo"))


if __name__ == "__main__":
    main()
