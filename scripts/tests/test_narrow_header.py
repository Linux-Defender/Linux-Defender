"""Negative tests for the narrow-window page header height contract."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-narrow-header.py"
STYLES = ROOT / "desktop" / "src" / "styles.css"


def run(css: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "styles.css"
        path.write_text(css)
        return subprocess.run(
            [sys.executable, str(CHECKER)],
            capture_output=True,
            text=True,
            env={"HEADER_CSS": str(path), "LD_TEST_OVERRIDE": "1", "PATH": "/usr/bin:/bin"},
        )


class NarrowHeaderGuard(unittest.TestCase):
    def test_the_shipped_stylesheet_passes(self) -> None:
        result = run(STYLES.read_text())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_stacked_title_keeping_its_row_basis_fails(self) -> None:
        # This is the bug: `flex: 1 1 16rem` stacked into a column is a height.
        broken = STYLES.read_text().replace(
            "  .page-header > div:first-child { flex: 0 0 auto; }\n", ""
        )
        self.assertNotEqual(broken, STYLES.read_text(), "the override was not found")
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("flex: 0 0 auto", result.stderr)

    def test_removing_the_stacking_block_fails(self) -> None:
        broken = STYLES.read_text().replace(
            "  .page-header,\n  .section-header { flex-direction: column; gap: 8px; }\n",
            "",
        )
        self.assertNotEqual(broken, STYLES.read_text(), "the stacking rule was not found")
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_dropping_the_row_basis_fails(self) -> None:
        # If the row rule disappears the narrow override is stale, not correct.
        broken = STYLES.read_text().replace("flex: 1 1 16rem", "flex: 1 1 10rem")
        self.assertNotEqual(broken, STYLES.read_text())
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
