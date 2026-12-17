"""Tests for the removal registry's parsing and matching."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_removals", ROOT / "scripts" / "check-removals.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class RemovalRegistryTests(unittest.TestCase):
    def test_unrecorded_reports_every_missing_path(self) -> None:
        text = "| `a.py` | moved | x |\n"
        self.assertEqual(MODULE.unrecorded(["a.py", "b.py"], text), ["b.py"])
        self.assertEqual(MODULE.unrecorded(["a.py"], text), [])

    def test_keep_paths_stop_at_the_next_heading(self) -> None:
        text = "## Keep\n\n- `one.md`\n- `two.py`\n\n## Other\n- `three`\n"
        self.assertEqual(MODULE.keep_paths(text), ["one.md", "two.py"])

    def test_baseline_is_read_from_the_marker(self) -> None:
        self.assertEqual(MODULE.baseline("<!-- baseline: v0.7.6 -->"), "v0.7.6")
        self.assertEqual(MODULE.baseline("no marker"), "")

    def test_the_real_registry_records_every_current_deletion(self) -> None:
        text = (ROOT / "docs/ledger/REMOVALS.md").read_text(encoding="utf-8")
        self.assertEqual(MODULE.unrecorded(["sys"], text), [])
        self.assertEqual(MODULE.unrecorded(["docs/revival/FINAL-REPORT.md"], text), [])


if __name__ == "__main__":
    unittest.main()
