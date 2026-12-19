"""Fail-closed tests for the screenshot freshness guard.

The guard exists because the reviewed-hash manifest cannot tell that the UI moved.
So the cases that matter are: an unchanged UI passes, antialiasing noise passes,
and any real layout change fails.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import tempfile
import unittest
import unittest.mock
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_screenshot_freshness", ROOT / "scripts/check-screenshot-freshness.py"
)
freshness = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(freshness)


def write_png(path: Path, width: int, height: int, pixel) -> None:
    """Write an 8-bit RGB PNG. `pixel(x, y)` returns an (r, g, b) triple."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter: none
        for x in range(width):
            raw.extend(pixel(x, y))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        body = kind + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


class ScreenshotFreshnessTests(unittest.TestCase):
    def fixture(self, shipped_pixel=None, fresh_pixel=None, size=(40, 30), fresh_size=None):
        tmp = tempfile.TemporaryDirectory(prefix="ld-freshness-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "screenshots").mkdir()
        (root / "scripts").mkdir()
        name = "scan_view-2026-12e.png"
        solid = lambda colour: (lambda x, y: colour)
        write_png(root / "screenshots" / name, size[0], size[1], shipped_pixel or solid((10, 20, 30)))
        fresh = root / "fresh"
        fresh.mkdir()
        write_png(fresh / name, *(fresh_size or size), pixel=fresh_pixel or solid((10, 20, 30)))
        return root, fresh

    def run_guard(self, root: Path, fresh: Path) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = freshness.main(["--root", str(root), "--fresh", str(fresh)])
        return code, err.getvalue()

    def test_an_unchanged_ui_passes(self) -> None:
        root, fresh = self.fixture()
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 0, err)

    def test_antialiasing_noise_passes(self) -> None:
        """A glyph landing on another subpixel must not read as a redesign.

        Real noise measured between two captures of an unchanged UI was <= 84 px
        of a 900x700 image (0.013%); the default tolerance is 0.2%.
        """
        def one_pixel(x, y):
            return (11, 20, 30) if (x, y) == (0, 0) else (10, 20, 30)

        root, fresh = self.fixture(fresh_pixel=one_pixel)
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 0, err)

    def test_a_change_just_over_tolerance_fails(self) -> None:
        """Prove the tolerance is not doing all the work."""
        def too_much(x, y):
            # 40x30 = 1200 px, so 12 changed pixels is 1%, five times the tolerance.
            return (11, 20, 30) if x < 12 and y == 0 else (10, 20, 30)

        root, fresh = self.fixture(fresh_pixel=too_much)
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 1, err)
        self.assertIn("1.00% of pixels", err)

    def test_a_moved_button_fails(self) -> None:
        def redesign(x, y):
            return (10, 20, 30) if y < 15 else (200, 120, 40)

        root, fresh = self.fixture(fresh_pixel=redesign)
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 1)
        self.assertIn("no longer matches the live UI", err)
        self.assertIn("% of pixels", err)

    def test_a_resized_window_fails(self) -> None:
        root, fresh = self.fixture(fresh_size=(40, 31))
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 1)
        self.assertIn("is now 40x31", err)

    def test_a_missing_capture_fails(self) -> None:
        root, fresh = self.fixture()
        (fresh / "scan_view-2026-12e.png").unlink()
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 1)
        self.assertIn("was not captured at all", err)

    def test_social_art_is_not_a_ui_capture(self) -> None:
        root, fresh = self.fixture()
        write_png(root / "screenshots" / "social-preview.png", 8, 8, lambda x, y: (0, 0, 0))
        code, err = self.run_guard(root, fresh)
        self.assertEqual(code, 0, err)

    def test_capture_tells_the_harness_where_to_write(self) -> None:
        """--fresh must control the capture, not just the comparison.

        The harness used to always write /tmp/screenshot-check, so a caller that
        passed another directory compared against an empty folder and every image
        looked missing.
        """
        tmp = tempfile.TemporaryDirectory(prefix="ld-freshness-")
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "capture-out"
        completed = unittest.mock.Mock(returncode=0, stdout="", stderr="")
        with unittest.mock.patch.object(freshness.subprocess, "run", return_value=completed) as run:
            freshness.capture(Path(tmp.name), out)
        self.assertTrue(out.is_dir())
        env = run.call_args.kwargs["env"]
        self.assertEqual(env["SCREENSHOT_OUT"], str(out))

    def test_no_capture_folder_is_not_a_pass(self) -> None:
        root, _ = self.fixture()
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = freshness.main(["--root", str(root), "--fresh", str(root / "absent")])
        self.assertEqual(code, 1, "a missing capture must fail closed")


class ProvenanceTests(unittest.TestCase):
    """History is the portable half: CI's fonts make pixels machine-specific.

    The evidence is screenshots/verified.json, not the PNG commit: a UI change that
    leaves every pixel identical produces no PNG commit, and the gate still has to
    know the set was checked against it.
    """

    def repo(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-provenance-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "desktop/src/pages").mkdir(parents=True)
        (root / "desktop/src/styles.css").write_text("/* base */\n", encoding="utf-8")
        (root / "screenshots").mkdir()
        (root / "scripts").mkdir()
        self.git(root, "init", "-q")
        self.git(root, "config", "user.email", "t@example.com")
        self.git(root, "config", "user.name", "test")
        return root

    def git(self, root: Path, *args: str) -> None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=env)

    def commit(self, root: Path, message: str, when: str | None = None) -> None:
        self.git(root, "add", "-A")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        if when:
            env["GIT_COMMITTER_DATE"] = when
            env["GIT_AUTHOR_DATE"] = when
        subprocess.run(
            ["git", "-C", str(root), "commit", "-q", "-m", message],
            check=True,
            capture_output=True,
            env=env,
        )

    def record(self, root: Path, ui_commit: str | None = None, epoch: int = 0) -> None:
        shas = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%h %H %cs", "--", "desktop/src"],
            capture_output=True,
            text=True,
            check=True,
            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
        ).stdout.split()
        short, full = shas[0], shas[1]
        payload = {
            "ui_commit": ui_commit if ui_commit is not None else full,
            "ui_commit_line": f"{short} 2026-12-15",
            "verified_epoch": epoch,
        }
        (root / "screenshots/verified.json").write_text(json.dumps(payload), encoding="utf-8")

    def record_digest(self, root: Path, digest: str | None = None) -> None:
        payload = {
            "ui_digest": (
                digest if digest is not None else freshness.visual_sources_digest(root)
            ),
            "ui_commit_line": "pending 2026-12-18",
            "verified_epoch": 0,
        }
        (root / "screenshots/verified.json").write_text(json.dumps(payload), encoding="utf-8")

    def run_provenance(self, root: Path) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = freshness.main(["--root", str(root), "--provenance"])
        return code, err.getvalue()

    def test_a_set_verified_against_the_current_ui_passes(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui", when="2026-12-15T11:00:00+00:00")
        self.record(root, epoch=4102444800)  # far in the future: verified after the change
        code, err = self.run_provenance(root)
        self.assertEqual(code, 0, err)

    def test_a_ui_change_after_the_capture_fails(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui")
        self.record(root, epoch=1)  # verified in the past, so both signals object
        (root / "desktop/src/pages/Scan.tsx").write_text("v2\n", encoding="utf-8")
        self.commit(root, "ui again")
        code, err = self.run_provenance(root)
        self.assertEqual(code, 1)
        self.assertIn("ancestry and timestamp say stale", err)

    def test_a_rewritten_history_is_caught_by_the_timestamp(self) -> None:
        """Ancestry passes, the clock does not: both signals must be live."""
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui", when="2026-12-15T12:00:00+00:00")
        self.record(root, epoch=1)  # recorded before the commit it names
        code, err = self.run_provenance(root)
        self.assertEqual(code, 1, err)
        self.assertIn("timestamp say stale", err)
        self.assertNotIn("ancestry and timestamp", err)

    def test_same_commit_digest_record_passes(self) -> None:
        """A visual change plus its verification can be one workflow-triggering commit."""
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v2\n", encoding="utf-8")
        self.record_digest(root)
        self.commit(root, "ui change with verification in the same commit")
        code, err = self.run_provenance(root)
        self.assertEqual(code, 0, err)

    def test_digest_mismatch_fails(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui")
        self.record_digest(root)
        (root / "desktop/src/pages/Scan.tsx").write_text("v2\n", encoding="utf-8")
        self.commit(root, "ui changed without recapture")
        code, err = self.run_provenance(root)
        self.assertEqual(code, 1)
        self.assertIn("content digest changed", err)

    def test_record_verification_writes_the_digest(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui", when="2026-12-15T11:00:00+00:00")
        freshness.record_verification(root, when=4102444800)
        payload = json.loads((root / "screenshots/verified.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["ui_digest"], freshness.visual_sources_digest(root))
        self.assertEqual(payload["verified_epoch"], 4102444800)

    def test_a_missing_record_fails_closed(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui")
        code, err = self.run_provenance(root)
        self.assertEqual(code, 1)
        self.assertIn("nothing records which UI content", err)

    def test_a_non_visual_change_does_not_demand_a_capture(self) -> None:
        root = self.repo()
        (root / "desktop/src/pages/Scan.tsx").write_text("v1\n", encoding="utf-8")
        self.commit(root, "ui")
        self.record(root, epoch=4102444800)
        (root / "crates/linux-defender-core").mkdir(parents=True)
        (root / "crates/linux-defender-core/scan.rs").write_text("fn main() {}\n", encoding="utf-8")
        self.commit(root, "core")
        code, err = self.run_provenance(root)
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
