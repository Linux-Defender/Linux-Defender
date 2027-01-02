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
PREFERENCES = ROOT / "desktop/src/pages/Preferences.tsx"
WINDOW_STATE = ROOT / "desktop/src-tauri/src/window_state.rs"


class LayoutFit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / "desktop/src").mkdir(parents=True)
        shutil.copy(STYLES, self.tree / STYLES.relative_to(ROOT))
        self.preferences = self.tree / PREFERENCES.relative_to(ROOT)
        self.preferences.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(PREFERENCES, self.preferences)
        self.window_state = self.tree / WINDOW_STATE.relative_to(ROOT)
        self.window_state.parent.mkdir(parents=True)
        shutil.copy(WINDOW_STATE, self.window_state)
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

    def rewrite_preferences(self, old: str, new: str) -> None:
        before = self.preferences.read_text(encoding="utf-8")
        self.assertIn(old, before, "the test's own preferences anchor is gone")
        after = before.replace(old, new, 1)
        self.assertNotEqual(before, after, "the test's own preferences edit did not apply")
        self.preferences.write_text(after, encoding="utf-8")

    def rewrite_window(self, old: str, new: str) -> None:
        before = self.window_state.read_text(encoding="utf-8")
        self.assertIn(old, before, "the test's own window-state anchor is gone")
        after = before.replace(old, new, 1)
        self.assertNotEqual(before, after, "the test's own window-state edit did not apply")
        self.window_state.write_text(after, encoding="utf-8")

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
            ".preferences-group {\n  display: flex;\n  flex-wrap: wrap;",
            ".preferences-group {\n  display: flex;\n  flex-wrap: nowrap;",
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

    def test_scan_action_labels_that_stop_wrapping_are_rejected(self) -> None:
        self.rewrite(
            """.scan-action > span {
  min-width: 0;
  overflow: visible;
  overflow-wrap: break-word;
  text-overflow: clip;
  white-space: normal;
}
""",
            ".scan-action > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }\n",
        )
        self.assert_rejected("scan action labels must wrap")

    def test_scan_action_buttons_that_do_not_stretch_are_rejected(self) -> None:
        self.rewrite(
            """.scan-actions {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-content: stretch;
  align-items: stretch;
}
""",
            """.scan-actions {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-content: stretch;
}
""",
        )
        self.assert_rejected("equal row height")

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

    def test_a_wrapping_chip_track_is_rejected(self) -> None:
        self.rewrite(
            "  flex: 0 0 auto;\n  flex-wrap: nowrap;\n  align-items: center;\n  gap: 3px;\n  inline-size: max-content;",
            "  flex: 0 0 auto;\n  flex-wrap: wrap;\n  align-items: center;\n  gap: 3px;\n  inline-size: max-content;",
        )
        self.assert_rejected("natural max-content width")

    def test_a_compact_bar_without_hidden_track_is_rejected(self) -> None:
        self.rewrite(
            """.section-index.compact .section-index-chip-track {
  position: absolute;
  inset-block-start: 0;
  inset-inline-start: 0;
  visibility: hidden;
  pointer-events: none;
}
""",
            "",
        )
        self.assert_rejected("hide the overflowing chip track")

    def test_a_shrinking_label_track_is_rejected(self) -> None:
        self.rewrite(
            ".section-index {\n  display: grid;\n  grid-template-columns: max-content minmax(0, 1fr) max-content;",
            ".section-index {\n  display: grid;\n  grid-template-columns: auto minmax(0, 1fr) auto;",
        )
        self.assert_rejected("max-content label / section chooser / Guide index grid")

    def test_a_compact_selector_without_its_custom_box_is_rejected(self) -> None:
        self.rewrite(
            "  block-size: 26px;\n  min-height: 26px;\n  padding: 2px 26px 2px 8px;\n  appearance: none;\n  -webkit-appearance: none;",
            "  block-size: 26px;\n  min-height: 26px;\n  padding: 2px 26px 2px 8px;",
        )
        self.assert_rejected("compact section selector")

    def test_an_unclipped_measurement_lane_is_rejected(self) -> None:
        self.rewrite(
            """.section-index-links {
  position: relative;
  display: flex;
  align-items: center;
  grid-column: 2;
  grid-row: 1;
  min-width: 0;
  overflow: hidden;
}
""",
            """.section-index-links {
  position: relative;
  display: flex;
  align-items: center;
  grid-column: 2;
  grid-row: 1;
  min-width: 0;
}
""",
        )
        self.assert_rejected("section chooser lane")

    def test_a_wide_guide_index_label_left_on_phones_is_rejected(self) -> None:
        self.rewrite(
            "  .section-index-link.section-index-all { gap: 0; padding: 2px 6px; font-size: 0; }\n",
            "",
        )
        self.assert_rejected("narrow Guide index button")

    def test_a_collapsing_scan_profile_field_is_rejected(self) -> None:
        self.rewrite(
            "  flex: 1 1 22rem;\n  min-width: 0;\n  max-inline-size: 34rem;",
            "  flex: 0 0 auto;\n  min-width: 0;\n  max-inline-size: 34rem;",
        )
        self.assert_rejected("Scan Profile field")

    def test_preference_rows_that_stop_wrapping_are_rejected(self) -> None:
        self.rewrite(
            ".preference-row,\n.setting-row { align-items: flex-start; flex-wrap: wrap; }",
            ".preference-row,\n.setting-row { align-items: flex-start; }",
        )
        self.assert_rejected("preference rows must wrap")

    def test_a_shrinking_preference_select_basis_is_rejected(self) -> None:
        self.rewrite(
            "  flex: 1 1 18rem;\n  max-width: min(100%, 26rem);",
            "  flex: 1 1 15rem;\n  max-width: min(100%, 26rem);",
        )
        self.assert_rejected("preference select and field controls must reserve a flex basis")

    def test_a_preferences_category_dropdown_is_rejected(self) -> None:
        self.rewrite_preferences(
            '<nav className="preferences-navigation"',
            '<select className="preferences-category-select" aria-label="Preference categories" />\n        <nav className="preferences-navigation"',
        )
        self.assert_rejected("no compact category dropdown")

    def test_any_select_inside_the_preferences_navigation_is_rejected(self) -> None:
        self.rewrite_preferences(
            '<nav className="preferences-navigation" aria-label={_("Preference categories")}>',
            '<nav className="preferences-navigation" aria-label={_("Preference categories")}>\n          <select aria-label="Preference categories" />',
        )
        self.assert_rejected("category navigation must render wrapped tabs")

    def test_hiding_preferences_groups_at_narrow_widths_is_rejected(self) -> None:
        self.rewrite(
            "@media (max-width: 720px) {\n",
            "@media (max-width: 720px) {\n  .preferences-navigation .preferences-group { display: none; }\n",
        )
        self.assert_rejected("Preferences category groups must stay visible")

    def test_result_rows_that_stop_wrapping_are_rejected(self) -> None:
        self.rewrite(
            ".result-threat-row { align-items: flex-start; flex-wrap: wrap; }",
            ".result-threat-row { align-items: flex-start; }",
        )
        self.assert_rejected("result threat rows must wrap")

    def test_overview_latest_threats_as_two_columns_are_rejected(self) -> None:
        self.rewrite(
            ".overview-latest .summary-list {\n  grid-template-columns: minmax(0, 1fr);",
            ".overview-latest .summary-list {\n  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));",
        )
        self.assert_rejected("latest scan threats")

    def test_two_column_scan_actions_in_the_sidebar_sliver_are_rejected(self) -> None:
        self.rewrite("@media (min-width: 740px) {", "@media (min-width: 600px) {")
        self.assert_rejected("two-column scan actions")

    def test_a_compact_header_without_icon_only_folder_is_rejected(self) -> None:
        self.rewrite(
            "  .app-shell:not(.preferences-shell) .header-actions .header-action-label-scan { display: none; }\n  .app-shell:not(.preferences-shell) .header-actions .header-action-label-long { display: none; }\n",
            "  .app-shell:not(.preferences-shell) .header-actions .header-action-label-long { display: none; }\n",
        )
        self.assert_rejected("compact header must collapse")

    def test_a_native_titlebar_header_without_title_ellipsis_is_rejected(self) -> None:
        self.rewrite(
            """/* Data pages put the page name directly in .header-title (no h1 child).
   Ellipsize it instead of letting a narrow native-titlebar header paint the
   text underneath the action buttons. */
.app-shell:not(.preferences-shell) .headerbar > .header-title {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
""",
            "",
        )
        self.assert_rejected("native-titlebar header page title")

    def test_a_mid_width_folder_label_left_visible_is_rejected(self) -> None:
        self.rewrite(
            """@media (min-width: 721px) and (max-width: 880px) {
  .app-shell:not(.preferences-shell) .header-actions .header-action-label-scan { display: none; }
}
""",
            "",
        )
        self.assert_rejected("folder action label must collapse")

    def test_a_shrinking_native_folder_label_range_is_rejected(self) -> None:
        self.rewrite(
            "@media (min-width: 721px) and (max-width: 880px) {",
            "@media (min-width: 721px) and (max-width: 820px) {",
        )
        self.assert_rejected("folder action label must collapse")

    def test_a_compact_header_without_short_quick_scan_label_is_rejected(self) -> None:
        self.rewrite(
            """  .app-shell:not(.preferences-shell) .header-actions .header-action-label-short {
    display: inline;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
""",
            "",
        )
        self.assert_rejected("compact header must show")

    def test_a_compact_header_without_a_non_wrapping_actions_row_is_rejected(self) -> None:
        self.rewrite(
            """  .app-shell:not(.preferences-shell) .header-actions {
    grid-column: 1;
    grid-row: 1;
    flex-wrap: nowrap;
    gap: 3px;
    min-width: 0;
""",
            """  .app-shell:not(.preferences-shell) .header-actions {
    grid-column: 1;
    grid-row: 1;
    flex-wrap: wrap;
    gap: 3px;
    min-width: 0;
""",
        )
        self.assert_rejected("compact header actions")

    def test_a_wrapping_compact_quick_scan_label_is_rejected(self) -> None:
        self.rewrite(
            """  .app-shell:not(.preferences-shell) .header-actions .header-action-label-short {
    display: inline;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
""",
            """  .app-shell:not(.preferences-shell) .header-actions .header-action-label-short {
    display: inline;
  }
""",
        )
        self.assert_rejected("compact header must show")

    def test_a_compact_header_that_wraps_preferences_controls_is_rejected(self) -> None:
        self.rewrite(
            """  .app-shell .headerbar {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;""",
            """  .app-shell:not(.preferences-shell) .headerbar {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;""",
        )
        self.assert_rejected("compact header must keep shell title/actions")

    def test_a_compact_preferences_header_that_drops_its_row_is_rejected(self) -> None:
        self.rewrite(
            """  .preferences-shell .header-title {
    grid-column: 1;
    grid-row: 1;
    gap: 4px;
    min-width: 0;
  }""",
            """  .preferences-shell .header-title {
    gap: 4px;
    min-width: 0;
  }""",
        )
        self.assert_rejected("compact Preferences header must keep")

    def test_a_narrow_section_index_without_its_single_row_head_is_rejected(self) -> None:
        self.rewrite(
            "  .section-index-head { display: contents; }\n  .section-index-label { grid-column: 1;",
            "  .section-index-head { display: flex; }\n  .section-index-label { grid-column: 1;",
        )
        self.assert_rejected("narrow On this page")

    def test_an_oversized_old_default_window_is_rejected(self) -> None:
        self.rewrite_window(
            "pub(crate) const DEFAULT_SIZE: (f64, f64) = (900.0, 700.0);",
            "pub(crate) const DEFAULT_SIZE: (f64, f64) = (1084.0, 700.0);",
        )
        self.assert_rejected("restored 900x700 default window")

    def test_a_reverted_legacy_migration_bound_is_rejected(self) -> None:
        self.rewrite_window(
            "const LEGACY_MIGRATION_MAX: (f64, f64) = (1120.0, 760.0);",
            "const LEGACY_MIGRATION_MAX: (f64, f64) = (1084.0, 700.0);",
        )
        self.assert_rejected("legacy migration bound")

    def test_a_reverted_state_revision_is_rejected(self) -> None:
        self.rewrite_window(
            "const STATE_REVISION: u32 = 3;",
            "const STATE_REVISION: u32 = 2;",
        )
        self.assert_rejected("current-state revision")

    def test_a_migration_that_drops_maximized_is_rejected(self) -> None:
        self.rewrite_window(
            """        return Ok(WindowState {
            width: DEFAULT_SIZE.0,
            height: DEFAULT_SIZE.1,
            maximized: state.maximized,
        });""",
            """        return Ok(WindowState {
            width: DEFAULT_SIZE.0,
            height: DEFAULT_SIZE.1,
            maximized: false,
        });""",
        )
        self.assert_rejected("preserve the maximized flag")

    def test_a_stale_1084_style_comment_is_rejected(self) -> None:
        self.rewrite(
            "the default 900x700 window",
            "the default 1084x700 window",
        )
        self.assert_rejected("stale 1084x700")

    def test_a_start_here_grid_that_can_orphan_is_rejected(self) -> None:
        self.rewrite(
            ".guide-index-quick-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }",
            ".guide-index-quick-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }",
        )
        self.assert_rejected("Start here grid")


    def test_advanced_boolean_rows_shrinking_inline_are_rejected(self) -> None:
        self.rewrite(
            """.advanced-config-field > .preference-row.switch-control {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
}
""",
            ".advanced-config-field > .preference-row.switch-control { display: inline-flex; gap: 10px; }\n",
        )
        self.assert_rejected("advanced boolean rows")

    def test_a_file_picker_without_wrapping_is_rejected(self) -> None:
        self.rewrite(
            """.file-picker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}
""",
            ".file-picker { display: grid; gap: 8px; }\n",
        )
        self.assert_rejected("Database file pickers")

    def test_grouped_database_forms_losing_their_inset_are_rejected(self) -> None:
        self.rewrite(
            """.grouped-list > .form-grid {
  padding: 0 12px 12px;
}
""",
            ".grouped-list > .form-grid { padding: 0; }\n",
        )
        self.assert_rejected("Database forms inside grouped cards")

if __name__ == "__main__":
    unittest.main()
