"""Regression tests for the REUSE and secret-scan compliance guard.

They prove `scripts/check-reuse-compliance.py` passes on the real checkout and
fails closed when REUSE metadata, license texts, gitleaks allowlists, or the
compliance workflows regress.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Git exports GIT_INDEX_FILE (the real index lock) and GIT_DIR to pre-commit
# hooks. A fixture repository that inherited them would commit into this
# checkout instead of its own temporary directory, so every git call below
# starts from an environment with no repository redirection.
FIXTURE_ENV = {
    key: value
    for key, value in os.environ.items()
    if key not in {
        "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG_PARAMETERS", "GIT_PREFIX",
    }
    and not key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))
}

CHECKER = ROOT / "scripts/check-reuse-compliance.py"
MASK = "0000000000000000000000000000000000000000000000000000000000000000"
# Assembled at runtime so this test file does not itself look like a license
# header (reuse lint scans the whole tree, including test fixtures).
SPDX_TAG = "SPDX-License-" + "Identifier"

REUSE_TOML = """version = 1
SPDX-PackageName = "Fixture"
SPDX-PackageDownloadLocation = "https://example.invalid/fixture"

[[annotations]]
path = "**"
precedence = "aggregate"
SPDX-FileCopyrightText = "2026 Fixture Contributors"
@SPDX_TAG@ = "MIT"
""".replace("@SPDX_TAG@", SPDX_TAG)

GITLEAKS_TOML = """[extend]
useDefault = true

[[allowlists]]
description = "fixture"
condition = "AND"
paths = ['''^src/main\\.rs$''']
regexes = ['''^fixture$''']
"""

REUSE_WORKFLOW = """name: REUSE
on:
  workflow_dispatch:
jobs:
  lint:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - run: pip install --require-hashes -r .github/reuse/requirements.txt
      - run: reuse lint
"""

def scan_workflow_body() -> str:
    """Read the tracked secret-scan workflow instead of embedding its body.

    Embedding the workflow body here duplicated a published checksum literal in
    a test file, which CodeQL correctly flagged as clear-text storage. Reading
    the real file keeps one source of truth and also makes the fixture fail
    when the shipped workflow regresses.
    """
    return (ROOT / ".github/workflows/secret-scan.yml").read_text(encoding="utf-8")

REQUIREMENTS = "reuse==6.3.0 \\\n    --hash=sha256:" + MASK + "\n"


def run(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        cwd=ROOT,
        env=FIXTURE_ENV,
        capture_output=True,
        text=True,
        check=False,
    )


class ReuseComplianceGuardTests(unittest.TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-reuse-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "LICENSES").mkdir()
        (root / "LICENSES/MIT.txt").write_text("MIT License\n", encoding="utf-8")
        (root / "src").mkdir()
        (root / "src/main.rs").write_text("fn main() {}\n", encoding="utf-8")
        (root / "REUSE.toml").write_text(REUSE_TOML, encoding="utf-8")
        (root / ".gitleaks.toml").write_text(GITLEAKS_TOML, encoding="utf-8")
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/reuse.yml").write_text(REUSE_WORKFLOW, encoding="utf-8")
        (root / ".github/workflows/secret-scan.yml").write_text(scan_workflow_body(), encoding="utf-8")
        (root / ".github/reuse").mkdir(parents=True)
        (root / ".github/reuse/requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=root, env=FIXTURE_ENV, check=True)
        subprocess.run(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=f@example.invalid",
             "commit", "-q", "-m", "fixture", "--allow-empty"],
            cwd=root,
            env=FIXTURE_ENV,
            check=True,
        )
        subprocess.run(["git", "add", "-A"], cwd=root, env=FIXTURE_ENV, check=True)
        return root

    def test_real_repository_passes(self) -> None:
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("REUSE/secret-scan OK", result.stdout)

    def test_missing_reuse_toml_fails_closed(self) -> None:
        root = self.fixture()
        (root / "REUSE.toml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("REUSE.toml: missing", result.stderr)

    def test_missing_license_text_fails_closed(self) -> None:
        root = self.fixture()
        (root / "LICENSES/MIT.txt").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("LICENSES/MIT.txt: referenced but missing", result.stderr)

    def test_unused_license_text_fails_closed(self) -> None:
        root = self.fixture()
        (root / "LICENSES/BSD-3-Clause.txt").write_text("BSD\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=root, env=FIXTURE_ENV, check=True)
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("declared but never referenced", result.stderr)

    def test_uncovered_file_fails_closed(self) -> None:
        root = self.fixture()
        (root / "docs").mkdir()
        (root / "docs/note.md").write_text("note\n", encoding="utf-8")
        text = (root / "REUSE.toml").read_text(encoding="utf-8")
        (root / "REUSE.toml").write_text(
            text.replace('path = "**"', 'path = "src/**"'), encoding="utf-8"
        )
        subprocess.run(["git", "add", "-A"], cwd=root, env=FIXTURE_ENV, check=True)
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no REUSE annotation covers this file", result.stderr)

    def test_dead_gitleaks_path_fails_closed(self) -> None:
        root = self.fixture()
        text = (root / ".gitleaks.toml").read_text(encoding="utf-8")
        (root / ".gitleaks.toml").write_text(
            text.replace("^src/main\\.rs$", "^does-not-exist$"), encoding="utf-8"
        )
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("matches no tracked file", result.stderr)

    def test_gitleaks_commit_must_exist(self) -> None:
        root = self.fixture()
        text = (root / ".gitleaks.toml").read_text(encoding="utf-8")
        stale = ('\n[[allowlists]]\ndescription = "stale"\ncondition = "AND"\n'
                 'commits = ["' + "a" * 40 + '"]\n')
        (root / ".gitleaks.toml").write_text(text + stale, encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not in this repository", result.stderr)

    def test_malformed_spdx_header_fails_closed(self) -> None:
        root = self.fixture()
        (root / "src/bad.rs").write_text(
            "// " + SPDX_TAG + ": MIT-2.0\nfn bad() {}\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "-A"], cwd=root, env=FIXTURE_ENV, check=True)
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("SPDX header 'MIT-2.0' has no LICENSES/ text", result.stderr)

    def test_unhashed_requirement_fails_closed(self) -> None:
        root = self.fixture()
        (root / ".github/reuse/requirements.txt").write_text("reuse==6.3.0\n", encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("has no wheel hash", result.stderr)

    def test_embedded_secret_scan_body_fails_closed(self) -> None:
        root = self.fixture()
        (root / "scripts/tests").mkdir(parents=True)
        # Concatenated so this fixture does not itself trip the rule it tests.
        (root / "scripts/tests/test_reuse_compliance.py").write_text(
            "GITLEAKS_" + "SHA256 = 0\n", encoding="utf-8"
        )
        subprocess.run(["git", "add", "-A"], cwd=root, env=FIXTURE_ENV, check=True)
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("embeds a workflow checksum literal", result.stderr)

    def test_missing_secret_scan_workflow_fails_closed(self) -> None:
        root = self.fixture()
        (root / ".github/workflows/secret-scan.yml").unlink()
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("secret-scan.yml: missing", result.stderr)


if __name__ == "__main__":
    unittest.main()
