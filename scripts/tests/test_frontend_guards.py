#!/usr/bin/env python3
"""Mutation tests for scripts/check-frontend-guards.py.

The checker exists because one unguarded optional chain blanked every view in
the app. A checker that stopped matching would leave that failure mode open
while still printing OK, so each rule is proven by reintroducing the drift.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-frontend-guards.py"
PAGE = Path("desktop/src/pages/SettingsPreferences.tsx")


class FrontendGuardTests(unittest.TestCase):
    def tree(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "scripts").mkdir()
        shutil.copy2(CHECKER, root / "scripts" / CHECKER.name)
        source = root / PAGE
        source.parent.mkdir(parents=True)
        shutil.copy2(ROOT / PAGE, source)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "add", str(PAGE)], cwd=root, check=True)
        return root

    def invoke(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(root / "scripts" / CHECKER.name)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_unmodified_tree_passes(self) -> None:
        result = self.invoke(self.tree())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Frontend guards OK", result.stdout)

    def test_one_level_optional_chain_fails(self) -> None:
        """The exact shape that blanked Preferences."""
        root = self.tree()
        page = root / PAGE
        text = page.read_text(encoding="utf-8")
        self.assertIn("(themes?.themes ?? []).map", text)
        page.write_text(text.replace("(themes?.themes ?? []).map", "themes?.themes.map", 1), encoding="utf-8")
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("themes?.themes.map", result.stderr)

    def test_null_coalesced_form_is_accepted(self) -> None:
        root = self.tree()
        page = root / PAGE
        text = page.read_text(encoding="utf-8")
        self.assertIn("(themes?.themes ?? []).map", text)
        result = self.invoke(root)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_known_static_arrays_are_not_flagged(self) -> None:
        root = self.tree()
        page = root / PAGE
        text = page.read_text(encoding="utf-8")
        page.write_text(text + "\nconst probe = PRESETS?.map;\n", encoding="utf-8")
        result = self.invoke(root)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_post_es2022_runtime_api_fails(self) -> None:
        root = self.tree()
        page = root / PAGE
        text = page.read_text(encoding="utf-8")
        page.write_text(text + "\nconst compat = Promise.withResolvers<void>();\n", encoding="utf-8")
        result = self.invoke(root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Promise.withResolvers", result.stderr)
        self.assertIn("post-ES2022", result.stderr)

    def test_comment_lines_are_ignored(self) -> None:
        root = self.tree()
        page = root / PAGE
        text = page.read_text(encoding="utf-8")
        page.write_text(text + "\n// themes?.themes.map is the bug this guards\n", encoding="utf-8")
        result = self.invoke(root)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
