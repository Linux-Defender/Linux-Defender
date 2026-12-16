"""Fail-closed tests for the native-window capture script.

The script exists to photograph the app window, not the desktop. These cases
hold that line: no window means a clear failure and no file, and the
whole-screen tools stay behind an explicit opt-in.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "capture-app-window.sh"


class CaptureAppWindowTests(unittest.TestCase):
    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in {"DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE"}
        }
        return subprocess.run(
            ["bash", str(SCRIPT), *args],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def test_help_exits_cleanly(self) -> None:
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--launch", result.stdout)

    def test_unknown_option_is_rejected(self) -> None:
        result = self.run_script("--not-a-flag")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown option", result.stderr)

    def test_no_window_writes_no_file(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-native-") as tmp:
            out = Path(tmp) / "window.png"
            result = self.run_script(str(out), "--wait=1")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("no Linux Defender window found", result.stderr)
            self.assertFalse(out.exists(), "a failed capture must not leave a file")

    def test_screen_capture_is_opt_in(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("--allow-screen", text)
        self.assertIn("--active-window", text)
        # Every whole-screen tool must appear after the opt-in flag is read.
        opt_in = text.index("--allow-screen")
        for tool in ('grim "$OUT"', "import -window root"):
            self.assertGreater(
                text.index(tool), opt_in, f"{tool} ran before the explicit opt-in"
            )


if __name__ == "__main__":
    unittest.main()
