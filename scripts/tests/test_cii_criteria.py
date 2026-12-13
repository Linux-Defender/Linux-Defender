"""Prove every rule in check-cii-criteria.py can fail.

The badge was earned once and the criteria are claims about files. If a rule
here cannot fail, deleting the file it protects would go unnoticed and the
claim we made to the OpenSSF program would quietly stop being true.
"""
from __future__ import annotations

import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "scripts" / "check-cii-criteria.py"


def load():
    spec = importlib.util.spec_from_file_location("check_cii_criteria", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load()


class CiiCriteriaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="ld-cii-")
        self.root = Path(self.tmp.name)
        files = {
            "LICENSE": "MIT License\n",
            "REUSE.toml": 'version = 1\n',
            "CONTRIBUTING.md": "# Contributing\n",
            "CODE_OF_CONDUCT.md": "# Code of Conduct\n",
            "SECURITY.md": "# Security Policy\n",
            "SECURITY.txt": "Contact: mailto:security@example.invalid\n",
            "CHANGELOG.md": "## [0.7.6] - 2026-12-05\n\n### Fixed\n\n- Something a user can read.\n",
            "README.md": "[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/18118/badge)](https://www.bestpractices.dev/projects/18118)\n",
            "desktop/src-tauri/Cargo.toml": '[package]\nname = "linux-defender"\nversion = "0.7.6"\n',
            "crates/linux-defender-core/Cargo.toml": '[package]\nname = "linux-defender-core"\nversion = "0.7.6"\n',
        }
        for rel, body in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        (self.root / "LICENSES").mkdir()
        (self.root / "LICENSES" / "MIT.txt").write_text("MIT\n")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def assertFails(self, needle: str) -> None:
        failures = guard.check(self.root)
        self.assertTrue(any(needle in f for f in failures), failures)

    def test_clean_tree_passes(self) -> None:
        self.assertEqual(guard.check(self.root), [])

    def test_missing_license_fails(self) -> None:
        (self.root / "LICENSE").unlink()
        self.assertFails("LICENSE is missing")

    def test_missing_contributing_fails(self) -> None:
        (self.root / "CONTRIBUTING.md").unlink()
        self.assertFails("CONTRIBUTING.md is missing")

    def test_missing_security_policy_fails(self) -> None:
        (self.root / "SECURITY.md").unlink()
        self.assertFails("SECURITY.md is missing")

    def test_empty_licenses_directory_fails(self) -> None:
        shutil.rmtree(self.root / "LICENSES")
        (self.root / "LICENSES").mkdir()
        self.assertFails("LICENSES/ is missing or empty")

    def test_version_disagreement_fails(self) -> None:
        path = self.root / "crates/linux-defender-core/Cargo.toml"
        path.write_text(path.read_text().replace('version = "0.7.6"', 'version = "0.7.5"'))
        self.assertFails("version identifiers disagree")

    def test_changelog_of_git_log_fails(self) -> None:
        (self.root / "CHANGELOG.md").write_text(
            "".join(f"{'a' * 40} fix something\n" for _ in range(5))
        )
        self.assertFails("looks like a version-control log")

    def test_changelog_without_release_tag_fails(self) -> None:
        (self.root / "CHANGELOG.md").write_text("## Unreleased\n\n- a change\n")
        self.assertFails("no vMAJOR.MINOR.PATCH release tag")

    def test_readme_without_badge_fails(self) -> None:
        (self.root / "README.md").write_text("# Linux Defender\n")
        self.assertFails("no longer links the OpenSSF badge")


if __name__ == "__main__":
    unittest.main()
