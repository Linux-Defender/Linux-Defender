"""Regression tests for clean `tauri dev` shutdown and warning-free vendored glib.

The Tauri CLI owns Vite through beforeDevCommand and cargo/rustc through its
dev command. Stopping the outer process with SIGTERM used to make Bun report
`script "dev" exited with code 143` and Tauri report a non-zero
beforeDevCommand. `scripts/tauri-graceful.sh` isolates a dev session, turns any
stop signal into one SIGINT for that session, drains it, and exits 0.
"""
from __future__ import annotations

import json
import os
import signal
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / "scripts/tauri-graceful.sh"
GUARD = ROOT / "scripts/check-build-wiring.py"
PACKAGE = ROOT / "desktop/package.json"
FAKE_BUN = r"""#!/usr/bin/env python3
import os
import signal
import sys
import time
from pathlib import Path

Path(os.environ["ARGS_LOG"]).write_text("\n".join(sys.argv[1:]) + "\n", encoding="utf-8")
if os.environ.get("FAKE_MODE") == "fail":
    sys.exit(9)
event = Path(os.environ["EVENT_LOG"])

def log(line):
    with event.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")

log(f"START {os.getpid()}")

def handle(signum, _frame):
    names = {signal.SIGINT: "INT", signal.SIGTERM: "TERM", signal.SIGHUP: "HUP"}
    if signum == signal.SIGINT and os.environ.get("FAKE_IGNORE_INT") == "1":
        log("INT_IGNORED")
        return
    log(names[signum])
    sys.exit(0 if signum == signal.SIGINT else 143)

for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, handle)
while True:
    time.sleep(0.05)
"""


def wait_for(path: Path, needle: str, timeout: float = 5.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            if needle in text:
                return text
        time.sleep(0.02)
    raise AssertionError(f"timed out waiting for {needle!r} in {path}")


def pid_gone(pid: int, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.02)
    return False


def kill_group(pid: int | None) -> None:
    if pid is None:
        return
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


class TauriGracefulTest(unittest.TestCase):
    def test_wrapper_is_wired_executable_and_guarded(self) -> None:
        self.assertTrue(WRAPPER.is_file())
        self.assertTrue(WRAPPER.stat().st_mode & stat.S_IXUSR)
        package = json.loads(PACKAGE.read_text(encoding="utf-8"))
        self.assertIn("tauri-graceful.sh", package["scripts"]["tauri"])
        text = WRAPPER.read_text(encoding="utf-8")
        for marker in (
            "setsid bun",
            "trap forward_stop INT TERM HUP",
            'kill -INT -- "-$child"',
            "drain_group",
            'exec bun "$TAURI_JS" "$@"',
        ):
            self.assertIn(marker, text)
        guard = GUARD.read_text(encoding="utf-8")
        self.assertIn("tauri-graceful.sh", guard)
        self.assertIn("mismatched_lifetime_syntaxes", guard)
        self.assertIn("unused_parens", guard)

    def _temp_checkout(self, tmp: str) -> tuple[Path, Path, Path]:
        root = Path(tmp)
        (root / "scripts").mkdir(parents=True)
        (root / "desktop/node_modules/@tauri-apps/cli").mkdir(parents=True)
        wrapper = root / "scripts/tauri-graceful.sh"
        wrapper.write_bytes(WRAPPER.read_bytes())
        wrapper.chmod(0o755)
        tauri_js = root / "desktop/node_modules/@tauri-apps/cli/tauri.js"
        tauri_js.write_text("// fake tauri entrypoint\n", encoding="utf-8")
        bin_dir = root / "bin"
        bin_dir.mkdir()
        fake_bun = bin_dir / "bun"
        fake_bun.write_text(FAKE_BUN, encoding="utf-8")
        fake_bun.chmod(0o755)
        return wrapper, tauri_js, bin_dir

    def _env(self, bin_dir: Path, args_log: Path, event_log: Path, mode: str = "signal") -> dict[str, str]:
        env = os.environ.copy()
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
        env["ARGS_LOG"] = str(args_log)
        env["EVENT_LOG"] = str(event_log)
        env["FAKE_MODE"] = mode
        return env

    def test_non_dev_command_passes_through_status_and_args(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wrapper, tauri_js, bin_dir = self._temp_checkout(tmp)
            args_log = Path(tmp) / "args.log"
            event_log = Path(tmp) / "events.log"
            env = self._env(bin_dir, args_log, event_log, mode="fail")
            result = subprocess.run(
                ["bash", str(wrapper), "--version"],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 9)
            logged = args_log.read_text(encoding="utf-8").splitlines()
            self.assertEqual(logged, [str(tauri_js), "--version"])
            self.assertFalse(event_log.exists())

    def test_dev_signal_is_forwarded_as_sigint_and_exits_cleanly(self) -> None:
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signal=signum.name), tempfile.TemporaryDirectory() as tmp:
                wrapper, tauri_js, bin_dir = self._temp_checkout(tmp)
                args_log = Path(tmp) / "args.log"
                event_log = Path(tmp) / "events.log"
                env = self._env(bin_dir, args_log, event_log)
                proc = subprocess.Popen(
                    ["bash", str(wrapper), "dev"],
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                child_pid: int | None = None
                try:
                    events = wait_for(event_log, "START ")
                    start_line = [line for line in events.splitlines() if line.startswith("START ")][0]
                    child_pid = int(start_line.split()[1])
                    self.assertEqual(args_log.read_text(encoding="utf-8").splitlines()[0], str(tauri_js))
                    proc.send_signal(signum)
                    stdout, stderr = proc.communicate(timeout=10)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
                    kill_group(child_pid)
                    if proc.stdout is not None:
                        proc.stdout.close()
                    if proc.stderr is not None:
                        proc.stderr.close()
                self.assertEqual(proc.returncode, 0, stderr)
                final_events = event_log.read_text(encoding="utf-8").splitlines()
                self.assertIn("INT", final_events)
                self.assertNotIn("TERM", final_events)
                self.assertNotIn("HUP", final_events)
                self.assertIn("Stopping Linux Defender development session...", stderr)
                self.assertEqual(stdout, "")
                self.assertTrue(pid_gone(child_pid), f"fake bun {child_pid} survived stop")

    def test_second_stop_signal_escalates_to_sigterm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wrapper, _tauri_js, bin_dir = self._temp_checkout(tmp)
            args_log = Path(tmp) / "args.log"
            event_log = Path(tmp) / "events.log"
            env = self._env(bin_dir, args_log, event_log)
            env["FAKE_IGNORE_INT"] = "1"
            proc = subprocess.Popen(
                ["bash", str(wrapper), "dev"],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            child_pid: int | None = None
            try:
                events = wait_for(event_log, "START ")
                start_line = [line for line in events.splitlines() if line.startswith("START ")][0]
                child_pid = int(start_line.split()[1])
                proc.send_signal(signal.SIGTERM)
                wait_for(event_log, "INT_IGNORED")
                proc.send_signal(signal.SIGTERM)
                stdout, stderr = proc.communicate(timeout=10)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                kill_group(child_pid)
                if proc.stdout is not None:
                    proc.stdout.close()
                if proc.stderr is not None:
                    proc.stderr.close()
            self.assertEqual(proc.returncode, 0, stderr)
            events = event_log.read_text(encoding="utf-8").splitlines()
            self.assertIn("INT_IGNORED", events)
            self.assertIn("TERM", events)
            self.assertIn("Stopping Linux Defender development session...", stderr)
            self.assertEqual(stdout, "")

    def test_unexpected_dev_failure_keeps_nonzero_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wrapper, _tauri_js, bin_dir = self._temp_checkout(tmp)
            args_log = Path(tmp) / "args.log"
            event_log = Path(tmp) / "events.log"
            env = self._env(bin_dir, args_log, event_log, mode="fail")
            result = subprocess.run(
                ["bash", str(wrapper), "dev"],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 9)
            self.assertNotIn("Stopping Linux Defender development session...", result.stderr)


if __name__ == "__main__":
    unittest.main()
