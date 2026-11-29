#!/usr/bin/env python3
"""Regression tests for scripts/check-signatures.py host-ClamAV detection."""
from __future__ import annotations

import importlib.util
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "check-signatures.py"
spec = importlib.util.spec_from_file_location("check_signatures", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)


class SignatureCheckTests(unittest.TestCase):
    def test_missing_clamscan_skips_instead_of_crashing(self):
        original = module.run

        def missing(*_args, **_kwargs):
            raise FileNotFoundError(2, "No such file or directory", "clamscan")

        module.run = missing
        try:
            self.assertEqual(module.main(), 0)
        finally:
            module.run = original

    def test_failed_scan_with_eicar_path_fails_closed(self):
        """A scan error echoing the temp path must never count as a detection."""
        original = module.run
        stamp = datetime.now().astimezone().strftime("%a %b %d %H:%M:%S %Y")

        def fake_run(cmd, *_args, **_kwargs):
            if cmd[-1] == "--version":
                return subprocess.CompletedProcess(cmd, 0, f"ClamAV 1.5.5/28194/{stamp}\n", "")
            # Real clamscan echoes the path even when the file cannot be read.
            return subprocess.CompletedProcess(
                cmd,
                2,
                "/tmp/ld-eicar-abc/eicar.txt: Can't access file\n",
                "No such file or directory\n",
            )

        module.run = fake_run
        try:
            self.assertEqual(module.main(), 1)
        finally:
            module.run = original

    def test_detection_line_with_exit_one_passes(self):
        original = module.run
        stamp = datetime.now().astimezone().strftime("%a %b %d %H:%M:%S %Y")

        def fake_run(cmd, *_args, **_kwargs):
            if cmd[-1] == "--version":
                return subprocess.CompletedProcess(cmd, 0, f"ClamAV 1.5.5/28194/{stamp}\n", "")
            return subprocess.CompletedProcess(
                cmd, 1, "/tmp/ld-eicar-abc/eicar.txt: Eicar-Test-Signature FOUND\n", ""
            )

        module.run = fake_run
        try:
            self.assertEqual(module.main(), 0)
        finally:
            module.run = original

    def test_timeout_fails_closed(self):
        original = module.run

        def timed_out(*_args, **_kwargs):
            raise subprocess.TimeoutExpired("clamscan", 120)

        module.run = timed_out
        try:
            self.assertEqual(module.main(), 1)
        finally:
            module.run = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
