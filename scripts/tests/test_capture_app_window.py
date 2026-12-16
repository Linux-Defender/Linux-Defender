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

    def test_xvfb_mode_is_documented(self) -> None:
        result = self.run_script("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--xvfb", result.stdout)
        self.assertIn("xvfb-run", result.stdout)

    def test_xvfb_reexec_strips_the_flag_and_disables_compositing(self) -> None:
        with tempfile.TemporaryDirectory() as stub_bin:
            stub = Path(stub_bin) / "xvfb-run"
            stub.write_text(
                "#!/bin/sh\n"
                'echo "STUB $*" >&2\n'
                'echo "SOFTWARE $LIBGL_ALWAYS_SOFTWARE" >&2\n'
                'echo "COMPOSITING $WEBKIT_DISABLE_COMPOSITING_MODE" >&2\n',
                encoding="utf-8",
            )
            stub.chmod(0o755)
            env = {
                key: value
                for key, value in os.environ.items()
                if key not in {"DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE"}
            }
            env["PATH"] = f"{stub_bin}:/usr/bin:/bin"
            result = subprocess.run(
                ["/bin/bash", str(SCRIPT), "/tmp/xvfb-proof.png", "--xvfb", "--wait=7"],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("STUB -a -s -screen 0 1680x1050x24", result.stderr)
        self.assertIn("/tmp/xvfb-proof.png", result.stderr)
        self.assertNotIn("--xvfb", result.stderr)
        self.assertIn("SOFTWARE 1", result.stderr)
        self.assertIn("COMPOSITING 1", result.stderr)

    def test_xvfb_without_the_runner_fails_clearly(self) -> None:
        # A tiny PATH proves the message comes from this check, not from a
        # broken host install; the script must exit before touching anything.
        with tempfile.TemporaryDirectory() as empty:
            env = {
                key: value
                for key, value in os.environ.items()
                if key not in {"DISPLAY", "WAYLAND_DISPLAY", "XDG_SESSION_TYPE"}
            }
            env["PATH"] = empty
            result = subprocess.run(
                ["/bin/bash", str(SCRIPT), "--xvfb", str(Path(empty) / "out.png")],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("xvfb-run", result.stderr)
        self.assertFalse((Path(empty) / "out.png").exists())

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
