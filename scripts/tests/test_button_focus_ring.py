"""Negative tests for the filled-button focus ring contract."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-button-focus-ring.py"
STYLES = ROOT / "desktop" / "src" / "styles.css"
RING = "button.danger:focus-visible,\nbutton.destructive:focus-visible { box-shadow: inset 0 0 0 2px var(--danger-fg); }\n"


def run(css: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "styles.css"
        path.write_text(css)
        return subprocess.run(
            [sys.executable, str(CHECKER)],
            capture_output=True,
            text=True,
            env={"FOCUS_CSS": str(path), "LD_TEST_OVERRIDE": "1", "PATH": "/usr/bin:/bin"},
        )


class ButtonFocusRingGuard(unittest.TestCase):
    def test_the_shipped_stylesheet_passes(self) -> None:
        result = run(STYLES.read_text())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_red_button_without_a_ring_fails(self) -> None:
        broken = STYLES.read_text().replace(RING, "")
        self.assertNotEqual(broken, STYLES.read_text(), "the ring rule was not found")
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("button.danger:focus-visible", result.stderr)

    def test_a_ring_in_the_wrong_colour_fails(self) -> None:
        broken = STYLES.read_text().replace("2px var(--danger-fg)", "2px var(--accent-fg)")
        self.assertNotEqual(broken, STYLES.read_text())
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("--danger-fg", result.stderr)

    def test_a_ring_outside_focus_fails(self) -> None:
        # A permanent inner ring would read as a pressed button.
        broken = STYLES.read_text().replace(
            RING, ".button.danger { box-shadow: inset 0 0 0 2px var(--danger-fg); }\n"
        )
        self.assertNotEqual(broken, STYLES.read_text())
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(":focus-visible", result.stderr)

    def test_a_ring_on_a_soft_tint_fails(self) -> None:
        broken = STYLES.read_text().replace(
            ".primary:focus-visible {",
            ".navigation-item:focus-visible { box-shadow: inset 0 0 0 2px var(--accent-fg); }\n.primary:focus-visible {",
        )
        self.assertNotEqual(broken, STYLES.read_text())
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("soft-tinted", result.stderr)

    def test_a_comment_does_not_satisfy_the_rule(self) -> None:
        broken = STYLES.read_text().replace(
            RING,
            "/* box-shadow: inset 0 0 0 2px var(--danger-fg); */\n",
        )
        self.assertNotEqual(broken, STYLES.read_text())
        result = run(broken)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
