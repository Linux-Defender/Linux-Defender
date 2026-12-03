"""Negative tests for the Overview metric-grid layout contract."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-metric-grid-layout.py"


def run(cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


class MetricGridLayoutTests(unittest.TestCase):
    def test_real_contract_passes(self):
        result = run(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_balanced_columns_fails_closed(self):
        css = (ROOT / "desktop/src/styles.css").read_text()
        tsx = (ROOT / "desktop/src/pages/Overview.tsx").read_text()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "desktop/src/pages").mkdir(parents=True)
            (root / "desktop/src/styles.css").write_text(
                css.replace("repeat(2, minmax(0, 1fr))", "repeat(auto-fit, minmax(180px, 1fr))")
            )
            (root / "desktop/src/pages/Overview.tsx").write_text(tsx)
            env = {
                "METRIC_CSS": str(root / "desktop/src/styles.css"),
                "METRIC_TSX": str(root / "desktop/src/pages/Overview.tsx"),
                "LD_TEST_OVERRIDE": "1",
            }
            result = run(root, env)
            self.assertEqual(result.returncode, 1)
            self.assertIn("two balanced columns", result.stderr)

    def test_overview_missing_class_fails_closed(self):
        css = (ROOT / "desktop/src/styles.css").read_text()
        tsx = (ROOT / "desktop/src/pages/Overview.tsx").read_text()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "desktop/src/pages").mkdir(parents=True)
            (root / "desktop/src/styles.css").write_text(css)
            (root / "desktop/src/pages/Overview.tsx").write_text(
                tsx.replace("statistics-grid statistics-grid-four", "statistics-grid")
            )
            env = {
                "METRIC_CSS": str(root / "desktop/src/styles.css"),
                "METRIC_TSX": str(root / "desktop/src/pages/Overview.tsx"),
                "LD_TEST_OVERRIDE": "1",
            }
            result = run(root, env)
            self.assertEqual(result.returncode, 1)
            self.assertIn("statistics-grid-four", result.stderr)

    def test_statistics_week_default_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            statistics = Path(temp) / "Statistics.tsx"
            statistics.write_text(
                (ROOT / "desktop/src/pages/Statistics.tsx")
                .read_text()
                .replace('useState<Timeframe>("all")', 'useState<Timeframe>("week")')
            )
            result = run(ROOT, {
                "METRIC_STATISTICS_TSX": str(statistics),
                "LD_TEST_OVERRIDE": "1",
            })
            self.assertEqual(result.returncode, 1)
            self.assertIn("Statistics default timeframe", result.stderr)

    def test_overview_week_request_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            overview = Path(temp) / "Overview.tsx"
            overview.write_text(
                (ROOT / "desktop/src/pages/Overview.tsx")
                .read_text()
                .replace('{ timeframe: "all" }', '{ timeframe: "week" }')
            )
            result = run(ROOT, {
                "METRIC_TSX": str(overview),
                "LD_TEST_OVERRIDE": "1",
            })
            self.assertEqual(result.returncode, 1)
            self.assertIn("Overview Scan Statistics must request all-time", result.stderr)


if __name__ == "__main__":
    unittest.main()
