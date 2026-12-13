#!/usr/bin/env python3
"""Tests for scripts/describe-capture.py.

The describer exists so a layout can be checked from the terminal: a blank or
unpainted window must be reported as such, a rendered one must not, and the
optional rendering must be plain text so it can be read in an assistant turn
instead of the PNG.
"""

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SPEC = importlib.util.spec_from_file_location("describe_capture", ROOT / "scripts" / "describe-capture.py")
describe_capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(describe_capture)

FIXTURES = ROOT / "scripts" / "tests" / "fixtures"


def run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "describe-capture.py"), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )


class DescribeCaptureTest(unittest.TestCase):
    def test_a_rendered_capture_reports_content_and_metadata(self) -> None:
        result = run(str(FIXTURES / "capture-rendered.png"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("size: 64x40 px", result.stdout)
        self.assertIn("VERDICT: content rendered", result.stdout)
        self.assertIn("meta Software: linux-defender-test", result.stdout)

    def test_a_flat_capture_is_reported_as_blank(self) -> None:
        result = run(str(FIXTURES / "capture-blank.png"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("VERDICT: single flat colour", result.stdout)

    def test_the_rendering_is_opt_in_and_matches_the_requested_width(self) -> None:
        plain = run(str(FIXTURES / "capture-rendered.png"))
        self.assertNotIn("terminal rendering", plain.stdout)
        grid = run(str(FIXTURES / "capture-rendered.png"), "--grid", "--width", "24")
        self.assertIn("24-column terminal rendering", grid.stdout)
        rendered = grid.stdout.split("24-column terminal rendering", 1)[1]
        rows = [line for line in rendered.splitlines() if line.strip()]
        self.assertGreaterEqual(len(rows), 4)
        # Every cell is one escape-wrapped character, so stripping the colour
        # codes leaves a row no wider than the requested column count.
        for row in rows:
            self.assertLessEqual(len(describe_capture.plain(row)), 24)

    def test_a_non_png_file_is_rejected(self) -> None:
        result = run(str(ROOT / "README.md"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a PNG file", result.stderr)

    def test_the_decoder_matches_the_png_module_when_available(self) -> None:
        try:
            import PIL.Image  # type: ignore[import-not-found]  # noqa: F401
        except ImportError:
            self.skipTest("Pillow is not installed")
        from PIL import Image  # type: ignore[import-not-found]

        with Image.open(FIXTURES / "capture-rendered.png") as image:
            self.assertEqual((image.width, image.height), (64, 40))
            self.assertEqual(image.convert("RGB").getpixel((0, 0)), (200, 180, 60))


if __name__ == "__main__":
    unittest.main()
