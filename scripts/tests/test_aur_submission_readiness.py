#!/usr/bin/env python3
"""Positive and negative tests for the AUR submission readiness guard."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check-aur-submission-readiness.py"


def run(root: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["LD_AUDIT_ROOT"] = str(root)
    return subprocess.run([str(CHECKER)], env=env, text=True, capture_output=True)


class AurSubmissionReadinessTests(unittest.TestCase):
    def fixture(self) -> Path:
        root = Path(tempfile.mkdtemp(prefix="ld-aur-readiness-"))
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        shutil.copy(ROOT / "Cargo.toml", root / "Cargo.toml")
        shutil.copytree(ROOT / "arch/aur", root / "arch/aur")
        return root

    def test_real_tree_passes(self) -> None:
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("AUR submission readiness OK", result.stdout)

    def test_missing_maintainer_fails(self) -> None:
        root = self.fixture()
        path = root / "arch/aur/PKGBUILD"
        path.write_text(path.read_text().replace("# Maintainer:", "# owner:"), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing AUR Maintainer header", result.stderr)

    def test_stale_srcinfo_fails(self) -> None:
        root = self.fixture()
        path = root / "arch/aur/.SRCINFO"
        path.write_text(path.read_text().replace("\tpkgver = 0.8.5", "\tpkgver = 0.0.0"), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("pkgver does not match", result.stderr)

    def test_mismatched_recipes_fail(self) -> None:
        root = self.fixture()
        path = root / "arch/aur/linux-defender-privileged-helper/PKGBUILD"
        text = path.read_text()
        path.write_text(text.replace("sha256sums=('", "sha256sums=('0"), encoding="utf-8")
        result = run(root)
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
