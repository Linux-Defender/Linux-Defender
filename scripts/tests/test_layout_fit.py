#!/usr/bin/env python3
"""Negative tests for scripts/check-layout-fit.py.

Every case restores one measured defect and expects the gate to name it. Each
case asserts its own edit landed first: a mutation that silently does nothing
reads as a pass, which has already cost this repository a wrong green.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-layout-fit.py"
STYLES = ROOT / "desktop/src/styles.css"


class LayoutFit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / "desktop/src").mkdir(parents=True)
        shutil.copy(STYLES, self.tree / STYLES.relative_to(ROOT))
        staged = self.tree / "scripts/check-layout-fit.py"
        staged.parent.mkdir(parents=True)
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
        self.styles = self.tree / STYLES.relative_to(ROOT)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rewrite(self, old: str, new: str) -> None:
        before = self.styles.read_text(encoding="utf-8")
        self.assertIn(old, before, "the test's own anchor is gone")
        after = before.replace(old, new, 1)
        self.assertNotEqual(before, after, "the test's own edit did not apply")
        self.styles.write_text(after, encoding="utf-8")

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.tree / "scripts/check-layout-fit.py")],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, needle: str) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(needle, result.stderr)

    def test_the_real_stylesheet_passes(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_nowrap_category_is_rejected(self) -> None:
        self.rewrite(
            ".preferences-group { flex: 0 1 auto; flex-wrap: wrap; min-width: 0; max-width: 100%; }",
            ".preferences-group { flex: 0 0 auto; flex-wrap: nowrap; }",
        )
        self.assert_rejected("clipped")

    def test_a_flowing_action_row_is_rejected(self) -> None:
        self.rewrite(
            ".scan-actions {\n  display: grid;\n  grid-template-columns: minmax(0, 1fr);",
            ".scan-actions {\n  display: flex;\n  flex-wrap: wrap;",
        )
        self.assert_rejected("distributing grid")

    def test_losing_the_four_column_step_is_rejected(self) -> None:
        self.rewrite(
            "  .scan-actions { grid-template-columns: repeat(4, minmax(0, 1fr)); }\n",
            "  .scan-actions { grid-template-columns: repeat(3, minmax(0, 1fr)); }\n",
        )
        self.assert_rejected("four equal columns")

    def test_a_four_column_step_too_early_is_rejected(self) -> None:
        """Four columns at 900px clip the labels: the sidebar leaves ~640px."""
        self.rewrite("@media (min-width: 1280px) {", "@media (min-width: 900px) {")
        self.assert_rejected("clip")

    def test_cards_that_stop_matching_are_rejected(self) -> None:
        self.rewrite(
            "  grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));\n  align-items: stretch;\n",
            "  grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));\n  align-items: start;\n",
        )
        self.assert_rejected("share a height")

    def test_stacked_cards_that_stop_matching_are_rejected(self) -> None:
        self.rewrite("  .scan-after-grid { grid-auto-rows: 1fr; }\n", "")
        self.assert_rejected("stacked reference cards")

    def test_a_text_height_label_is_rejected(self) -> None:
        self.rewrite("  min-height: 24px;\n  padding-inline: 2px;\n", "  padding-inline: 2px;\n")
        self.assert_rejected("text-height")

    def test_a_label_below_the_target_is_rejected(self) -> None:
        self.rewrite("  min-height: 24px;\n  padding-inline: 2px;\n", "  min-height: 19px;\n  padding-inline: 2px;\n")
        self.assert_rejected("below the 24px target")

    def test_a_floating_guide_index_button_is_rejected(self) -> None:
        self.rewrite(
            "  grid-column: 3;\n  grid-row: 1;\n  margin: 0;\n",
            "  grid-column: auto;\n  grid-row: 1;\n  margin-inline-start: auto;\n",
        )
        self.assert_rejected("Guide index")

    def test_a_two_row_narrow_sidebar_is_rejected(self) -> None:
        self.rewrite(
            """  .sidebar {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 4px;
    overflow-x: auto;""",
            """  .sidebar {
    display: block;
    overflow: visible;""",
        )
        self.assert_rejected("narrow sidebar")

    def test_a_wrapping_section_index_is_rejected(self) -> None:
        self.rewrite(
            "  flex-wrap: nowrap;\n  grid-column: 2;",
            "  flex-wrap: wrap;\n  grid-column: 2;",
        )
        self.assert_rejected("one horizontally scrollable row")

    def test_a_scrollable_lane_without_its_edge_fade_is_rejected(self) -> None:
        self.rewrite(
            """.section-index-links.can-scroll-right {
  -webkit-mask-image: linear-gradient(to right, #000 calc(100% - 14px), transparent);
  mask-image: linear-gradient(to right, #000 calc(100% - 14px), transparent);
}
""",
            "",
        )
        self.assert_rejected("fade its clipped edge")

    def test_a_narrow_section_index_without_its_single_row_head_is_rejected(self) -> None:
        self.rewrite(
            "  .section-index-head { display: contents; }\n  .section-index-label { grid-column: 1;",
            "  .section-index-head { display: flex; }\n  .section-index-label { grid-column: 1;",
        )
        self.assert_rejected("narrow On this page")

    def test_a_start_here_grid_that_can_orphan_is_rejected(self) -> None:
        self.rewrite(
            ".guide-index-quick-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }",
            ".guide-index-quick-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }",
        )
        self.assert_rejected("Start here grid")


if __name__ == "__main__":
    unittest.main()
