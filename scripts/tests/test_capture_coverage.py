"""Fail-closed tests for the capture coverage guard.

The guard exists because three capture paths each keep their own page list. Every
case adds a page, drops a view, or deletes a shipped file and expects the gate to
name it.
"""
from __future__ import annotations

import importlib.util
import io
import contextlib
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_capture_coverage", ROOT / "scripts/check-capture-coverage.py"
)
guard = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(guard)

PAGE_ID = """export type PageId =
  | "overview"
  | "scan";
"""

SHOTS = """const shots = [
  ["main_view", "overview", false],
  ["scan_view", "scan", false],
];
"""

BROWSER = """const views = ["overview", "scan"];
"""

HARNESS = """if (a === "network.snapshot") return {
  status: "available",
  captured_at: "2026-11-27T00:00:00Z",
  scope: "user",
  sockets: [],
};"""


class CaptureCoverageTests(unittest.TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-capture-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "desktop/src").mkdir(parents=True)
        (root / "scripts").mkdir()
        (root / "screenshots").mkdir()
        (root / "desktop/src/pageId.ts").write_text(PAGE_ID, encoding="utf-8")
        (root / "scripts/capture-screenshots.mjs").write_text(SHOTS, encoding="utf-8")
        (root / "scripts/capture-browser.mjs").write_text(BROWSER, encoding="utf-8")
        (root / "desktop/visual-harness.html").write_text(HARNESS, encoding="utf-8")
        for name in ("main_view", "scan_view"):
            (root / "screenshots" / f"{name}-2026-12e.png").write_bytes(b"png")
        return root

    def run_guard(self, root: Path) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = guard.main(["--root", str(root)])
        return code, err.getvalue()

    def test_a_fully_captured_app_passes(self) -> None:
        code, err = self.run_guard(self.fixture())
        self.assertEqual(code, 0, err)

    def test_a_new_page_must_be_captured(self) -> None:
        root = self.fixture()
        (root / "desktop/src/pageId.ts").write_text(
            PAGE_ID.replace('| "scan";', '| "scan"\n  | "network";'), encoding="utf-8"
        )
        code, err = self.run_guard(root)
        self.assertEqual(code, 1)
        self.assertIn("'network' page has no capture in capture-screenshots.mjs", err)
        self.assertIn("'network' page has no capture in capture-browser.mjs", err)

    def test_a_mock_the_page_rejects_is_named(self) -> None:
        root = self.fixture()
        (root / "desktop/visual-harness.html").write_text(
            HARNESS.replace('  scope: "user",\n', ""), encoding="utf-8"
        )
        code, err = self.run_guard(root)
        self.assertEqual(code, 1)
        self.assertIn("omits 'scope'", err)

    def test_a_dropped_review_view_is_rejected(self) -> None:
        root = self.fixture()
        (root / "scripts/capture-browser.mjs").write_text('const views = ["overview"];\n', encoding="utf-8")
        code, err = self.run_guard(root)
        self.assertEqual(code, 1)
        self.assertIn("'scan' page has no capture in capture-browser.mjs", err)

    def test_an_unknown_view_is_rejected(self) -> None:
        root = self.fixture()
        (root / "scripts/capture-browser.mjs").write_text(
            'const views = ["overview", "scan", "ghost"];\n', encoding="utf-8"
        )
        code, err = self.run_guard(root)
        self.assertEqual(code, 1)
        self.assertIn("captures 'ghost', which is not a PageId", err)

    def test_a_missing_shipped_file_is_rejected(self) -> None:
        root = self.fixture()
        (root / "screenshots/scan_view-2026-12e.png").unlink()
        code, err = self.run_guard(root)
        self.assertEqual(code, 1)
        self.assertIn("screenshots/scan_view-2026-12e.png is declared but not shipped", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
