"""Negative tests for the text-wrapping contract (upstream PR #547)."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-wrapping.py"
STYLESHEET = ROOT / "desktop/src/styles.css"

BASE = """
.page-header,
.section-header { display: flex; flex-wrap: wrap; }
.row-description { overflow-wrap: break-word; }
.path-value { overflow-wrap: anywhere; }
"""


def run(css: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as temp:
        fixture = Path(temp) / "styles.css"
        fixture.write_text(css)
        return subprocess.run(
            [sys.executable, str(CHECKER)],
            env={**os.environ, "WRAPPING_CSS": str(fixture)},
            capture_output=True,
            text=True,
        )


class WrappingTests(unittest.TestCase):
    def test_the_real_stylesheet_passes(self):
        result = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_word_splitting_badge_fails(self):
        result = run(BASE + ".status-badge { overflow-wrap: anywhere; }\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn(".status-badge", result.stderr)

    def test_a_machine_string_may_break_inside_a_segment(self):
        result = run(BASE + ".network-path { overflow-wrap: anywhere; }\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_header_that_cannot_wrap_fails(self):
        css = BASE.replace("display: flex; flex-wrap: wrap;", "display: flex;")
        result = run(css)
        self.assertEqual(result.returncode, 1)
        self.assertIn("must wrap", result.stderr)

    def test_a_comment_cannot_smuggle_a_declaration(self):
        result = run(BASE + "/* .status-badge { overflow-wrap: anywhere; } */\n")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
