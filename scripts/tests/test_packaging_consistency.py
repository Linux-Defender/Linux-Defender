"""Tests for packaging consistency guards."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-packaging-consistency.py"

spec = importlib.util.spec_from_file_location("check_packaging_consistency", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class AurTagPinTests(TestCase):
    def test_matching_tag_commit_passes(self) -> None:
        pin = "a" * 40
        failures: list[str] = []
        with mock.patch.object(
            checker.subprocess, "run",
            return_value=SimpleNamespace(returncode=0, stdout=pin + "\n"),
        ):
            checker.verify_aur_tag(pin, "0.7.6", failures)
        self.assertEqual(failures, [])

    def test_mismatched_tag_commit_fails(self) -> None:
        tag_commit = "a" * 40
        failures: list[str] = []
        with mock.patch.object(
            checker.subprocess, "run",
            return_value=SimpleNamespace(returncode=0, stdout=tag_commit + "\n"),
        ):
            checker.verify_aur_tag("b" * 40, "0.7.6", failures)
        self.assertEqual(len(failures), 1)
        self.assertIn("does not match v0.7.6 commit", failures[0])

    def test_missing_tag_is_skipped_until_release_exists(self) -> None:
        failures: list[str] = []
        with mock.patch.object(
            checker.subprocess, "run",
            return_value=SimpleNamespace(returncode=1, stdout=""),
        ):
            checker.verify_aur_tag("b" * 40, "9.9.9", failures)
        self.assertEqual(failures, [])


class AurDraftLocaleTests(TestCase):
    def test_repository_recipe_excludes_drafts(self) -> None:
        failures: list[str] = []
        checker.verify_aur_draft_locale_exclusion(failures)
        self.assertEqual(failures, [])

    def test_recipe_that_reads_raw_linguas_is_rejected(self) -> None:
        failures: list[str] = []
        checker.verify_aur_draft_locale_exclusion(
            failures,
            'while IFS= read -r lang; do echo "$lang"; done < po/LINGUAS\n',
        )
        self.assertTrue(
            any("po/DRAFT_LINGUAS" in failure for failure in failures), failures
        )
        self.assertTrue(
            any("does not skip a po/LINGUAS entry" in failure for failure in failures),
            failures,
        )

    def test_recipe_that_reads_drafts_without_skipping_is_rejected(self) -> None:
        failures: list[str] = []
        checker.verify_aur_draft_locale_exclusion(
            failures,
            'while read -r lang; do echo "$lang"; done < po/DRAFT_LINGUAS\n',
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("does not skip a po/LINGUAS entry", failures[0])


if __name__ == "__main__":
    main()
