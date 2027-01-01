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


class ArchAurHelperParityTests(TestCase):
    def test_repository_helper_recipes_match(self) -> None:
        failures: list[str] = []
        checker.verify_arch_aur_helper_parity(failures)
        self.assertEqual(failures, [])

    def test_description_drift_is_rejected(self) -> None:
        failures: list[str] = []
        original_read = checker.read

        def fake_read(path: Path) -> str:
            text = original_read(path)
            if path == checker.ROOT / "arch/aur/linux-defender-privileged-helper/PKGBUILD":
                return text.replace(
                    "host ClamAV configuration", "host ClamAV configuration (drifted)"
                )
            return text

        with mock.patch.object(checker, "read", side_effect=fake_read):
            checker.verify_arch_aur_helper_parity(failures)
        self.assertTrue(any("disagree on pkgdesc" in f for f in failures), failures)

    def test_dependency_drift_is_rejected(self) -> None:
        failures: list[str] = []
        original_read = checker.read

        def fake_read(path: Path) -> str:
            text = original_read(path)
            if path == checker.ROOT / "arch/PKGBUILD":
                return text.replace("depends=(glibc libgcc polkit)", "depends=(glibc polkit)")
            return text

        with mock.patch.object(checker, "read", side_effect=fake_read):
            checker.verify_arch_aur_helper_parity(failures)
        self.assertTrue(any("disagree on depends" in f for f in failures), failures)


class HelperBootstrapInputTests(TestCase):
    def test_repository_bootstrap_inputs_pass(self) -> None:
        failures: list[str] = []
        checker.verify_helper_bootstrap_inputs(failures)
        self.assertEqual(failures, [])

    def test_legacy_pubring_assumption_is_rejected(self) -> None:
        failures: list[str] = []
        original_read = checker.read
        def fake_read(path: Path) -> str:
            text = original_read(path)
            if path.name == "privileged.rs":
                return text.replace(
                    "keyring=$stage/trusted.gpg",
                    'keyring=$stage/trusted.gpg\n/usr/bin/cp -- "$gnupg/pubring.gpg" "$keyring"',
                    1,
                )
            return text
        with mock.patch.object(checker, "read", side_effect=fake_read):
            checker.verify_helper_bootstrap_inputs(failures)
        self.assertTrue(any("pubring.gpg" in failure for failure in failures), failures)

    def test_snap_curl_pipe_is_rejected(self) -> None:
        failures: list[str] = []
        original_read = checker.read
        def fake_read(path: Path) -> str:
            text = original_read(path)
            if path.name == "snapcraft.yaml":
                return text + "\ncurl -fsSL https://example.invalid/install.sh | sh\n"
            return text
        with mock.patch.object(checker, "read", side_effect=fake_read):
            checker.verify_helper_bootstrap_inputs(failures)
        self.assertTrue(any("pipes an unpinned" in failure for failure in failures), failures)


if __name__ == "__main__":
    main()
