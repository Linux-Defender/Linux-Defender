#!/usr/bin/env python3
"""Negative tests for scripts/check-scan-layout.py.

Each case copies the page into a throwaway tree, restores the layout the gate
exists to prevent, and expects a failure. Every case first asserts that its own
edit landed, because a mutation that silently does nothing reads as a pass.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GATE = ROOT / "scripts/check-scan-layout.py"
PAGE = ROOT / "desktop/src/pages/Scan.tsx"
PANEL = ROOT / "desktop/src/ScanProgressPanel.tsx"
STYLES = ROOT / "desktop/src/styles.css"


class ScanLayout(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name)
        (self.tree / "desktop/src/pages").mkdir(parents=True)
        shutil.copy(PAGE, self.tree / PAGE.relative_to(ROOT))
        shutil.copy(PANEL, self.tree / PANEL.relative_to(ROOT))
        shutil.copy(STYLES, self.tree / STYLES.relative_to(ROOT))
        staged = self.tree / "scripts/check-scan-layout.py"
        staged.parent.mkdir(parents=True)
        staged.write_text(GATE.read_text(encoding="utf-8"), encoding="utf-8")
        self.page_path = self.tree / PAGE.relative_to(ROOT)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rewrite(self, change) -> None:
        before = self.page_path.read_text(encoding="utf-8")
        after = change(before)
        self.assertNotEqual(before, after, "the test's own edit did not apply")
        self.page_path.write_text(after, encoding="utf-8")

    def run_gate(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.tree / "scripts/check-scan-layout.py")],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, needle: str) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(needle, result.stderr)

    def test_the_real_page_passes(self) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_the_result_below_the_cards_is_rejected(self) -> None:
        def change(text: str) -> str:
            # Put the reference cards before the result, as the page used to.
            cards = re.search(r'    <div className="scan-after-grid">.*?\n    </div>\n', text, re.S)
            assert cards, "the cards block is gone"
            block = cards.group(0)
            text = text.replace(block, "", 1)
            return text.replace(
                '    {result && <><section ref={latestScanRef}',
                block + '    {result && <><section ref={latestScanRef}',
                1,
            )

        self.rewrite(change)
        self.assert_rejected("must read actions, then the latest result")

    def test_the_actions_below_everything_is_rejected(self) -> None:
        def change(text: str) -> str:
            row = re.search(r'    <div className="actions scan-actions">.*?\n    </div>\n', text, re.S)
            assert row, "the action row is gone"
            block = row.group(0)
            text = text.replace(block, "", 1)
            anchor = '    {missingDatabase &&'
            return text.replace(anchor, block + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("must read actions, then the latest result")

    def test_auto_hash_card_above_the_result_is_rejected(self) -> None:
        def change(text: str) -> str:
            card = re.search(
                r'    <section className="preference-section scan-after-card scan-auto-hash-card".*?\n    </section>\n\n',
                text,
                re.S,
            )
            assert card, "the automatic hash check card is gone"
            block = card.group(0)
            text = text.replace(block, "", 1)
            anchor = '    {result && <><section ref={latestScanRef}'
            assert anchor in text
            return text.replace(anchor, block + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("must sit below the Latest scan result and directly above the post-scan reference cards")

    def test_auto_hash_card_without_preferences_shortcut_is_rejected(self) -> None:
        def change(text: str) -> str:
            button = re.search(r'\n        <button className="button scan-auto-preferences".*?</button>', text, re.S)
            assert button, "the preferences shortcut is gone"
            return text.replace(button.group(0), "", 1)

        self.rewrite(change)
        self.assert_rejected("link to VirusTotal preferences")

    def test_auto_hash_card_with_misleading_wait_toggle_label_is_rejected(self) -> None:
        def change(text: str) -> str:
            needle = '{_("Automatic hash check")}\n          <small>{autoHashWaitNote()}</small>'
            assert needle in text
            return text.replace(needle, '{_("Wait for the hash check before finishing")}\n          <small>{autoHashWaitNote()}</small>', 1)

        self.rewrite(change)
        self.assert_rejected("label the toggle Automatic hash check")

    def test_auto_hash_card_without_wait_explanation_is_rejected(self) -> None:
        def change(text: str) -> str:
            needle = "<small>{autoHashWaitNote()}</small>"
            assert needle in text
            return text.replace(needle, "<small>{}</small>", 1)

        self.rewrite(change)
        self.assert_rejected("explain that every scan waits for the hash check")

    def test_auto_hash_card_without_slow_warning_is_rejected(self) -> None:
        def change(text: str) -> str:
            needle = '<p className="notice warning" role="note">{autoHashTimeWarning()}</p>'
            assert needle in text
            return text.replace(needle, "", 1)

        self.rewrite(change)
        self.assert_rejected("warn that automatic hash checks can take a while")

    def test_scan_overview_below_a_notice_is_rejected(self) -> None:
        def change(text: str) -> str:
            notice = next(line for line in text.splitlines() if line.strip().startswith("{notice && <div"))
            text = text.replace(notice + "\n", "", 1)
            anchor = '    <SummaryCard\n'
            assert anchor in text
            return text.replace(anchor, notice + "\n" + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("Scan overview must sit directly under On this page")

    def test_scan_overview_below_the_tabs_is_rejected(self) -> None:
        def change(text: str) -> str:
            summary = re.search(r'    <SummaryCard\n.*?\n    />\n', text, re.S)
            assert summary, "the Scan overview card is gone"
            block = summary.group(0)
            text = text.replace(block, "", 1)
            anchor = '    <div id="scan-files-panel"'
            assert anchor in text
            return text.replace(anchor, block + anchor, 1)

        self.rewrite(change)
        self.assert_rejected("above the Files & Folders")

    def test_latest_scan_that_does_not_scroll_into_view_is_rejected(self) -> None:
        def change(text: str) -> str:
            return text.replace('target.scrollIntoView({ block: "center" })', 'target.scrollIntoView({ block: "start" })', 1)

        self.rewrite(change)
        self.assert_rejected("scroll the Latest scan card into view")

    def test_latest_scan_that_cannot_receive_focus_is_rejected(self) -> None:
        def change(text: str) -> str:
            return text.replace("ref={latestScanRef} tabIndex={-1}", "ref={latestScanRef}", 1)

        self.rewrite(change)
        self.assert_rejected("make the Latest scan card focusable")

    def test_quick_scan_staying_on_website_tab_is_rejected(self) -> None:
        def remove_one(text: str) -> str:
            needle = 'if (pending.start) {\n      setScanMode("files");'
            self.assertIn(needle, text)
            return text.replace(needle, "if (pending.start) {", 1)

        self.rewrite(remove_one)
        self.assert_rejected("switch to Files & Folders")

    def test_an_icon_only_button_is_rejected(self) -> None:
        def change(text: str) -> str:
            return text.replace(
                '<Icon name="shield" /><span>{_("Run EICAR Test")}</span>',
                '<Icon name="shield" />',
                1,
            )

        self.rewrite(change)
        self.assert_rejected("renders no visible text")

    def test_aria_label_alone_is_rejected(self) -> None:
        def change(text: str) -> str:
            return text.replace(
                '<button className="button scan-action" type="button" onClick={() => void runEicar()}',
                '<button className="button scan-action" type="button" aria-label="EICAR" onClick={() => void runEicar()}',
                1,
            )

        self.rewrite(change)
        self.assert_rejected("relies on aria-label alone")

    def test_a_missing_action_span_is_rejected(self) -> None:
        def change(text: str) -> str:
            return text.replace(
                '<Icon name="folder" /><span>{_("Scan a folder with VirusTotal")}</span>',
                '<Icon name="folder" /><span>{}</span>',
                1,
            )

        self.rewrite(change)
        self.assert_rejected("renders no visible text")

    def test_indeterminate_progress_without_animation_is_rejected(self) -> None:
        styles = self.tree / STYLES.relative_to(ROOT)
        before = styles.read_text(encoding="utf-8")
        after = before.replace("@keyframes progress-indeterminate {", "@keyframes progress-indeterminate-removed {", 1)
        self.assertNotEqual(before, after, "the progress animation is gone already")
        styles.write_text(after, encoding="utf-8")
        self.assert_rejected("animate the indeterminate progress bar")


    def test_progress_without_progressbar_role_is_rejected(self) -> None:
        panel = self.tree / PANEL.relative_to(ROOT)
        before = panel.read_text(encoding="utf-8")
        after = before.replace('role="progressbar"', 'role="presentation"')
        self.assertNotEqual(before, after, "the progressbar role is gone already")
        panel.write_text(after, encoding="utf-8")
        self.assert_rejected("expose the custom progress bar to assistive technology")

    def test_determinate_progress_without_transform_fill_is_rejected(self) -> None:
        styles = self.tree / STYLES.relative_to(ROOT)
        before = styles.read_text(encoding="utf-8")
        after = before.replace("transition: transform 180ms linear;", "transition: none;", 1)
        self.assertNotEqual(before, after, "the determinate transition is gone already")
        styles.write_text(after, encoding="utf-8")
        self.assert_rejected("ease the determinate progress fill with a transform transition")

    def test_indeterminate_progress_without_transform_animation_is_rejected(self) -> None:
        styles = self.tree / STYLES.relative_to(ROOT)
        before = styles.read_text(encoding="utf-8")
        after = before.replace("transform: translateX(-110%);", "opacity: 0;", 1)
        self.assertNotEqual(before, after, "the transform animation is gone already")
        styles.write_text(after, encoding="utf-8")
        self.assert_rejected("animate the indeterminate progress bar")

    def test_approximate_progress_without_adjustment_note_is_rejected(self) -> None:
        panel = self.tree / PANEL.relative_to(ROOT)
        before = panel.read_text(encoding="utf-8")
        after = before.replace(
            "File estimate is approximate; progress may adjust as scanning continues.",
            "File estimate is approximate; progress is indeterminate.",
            1,
        )
        self.assertNotEqual(before, after, "the approximate adjustment note is gone already")
        panel.write_text(after, encoding="utf-8")
        self.assert_rejected("explain that a valid approximate estimate may adjust")

    def test_unstyled_actions_are_rejected(self) -> None:
        styles = self.tree / STYLES.relative_to(ROOT)
        before = styles.read_text(encoding="utf-8")
        after = before.replace(".scan-action {", ".scan-action-unused {", 1)
        self.assertNotEqual(before, after, "the style rule is gone already")
        styles.write_text(after, encoding="utf-8")
        self.assert_rejected(".scan-action has no")

    def test_a_row_that_cannot_grow_is_rejected(self) -> None:
        styles = self.tree / STYLES.relative_to(ROOT)
        before = styles.read_text(encoding="utf-8")
        rule = re.search(r"(\.scan-action\s*\{)(.*?)(\})", before, re.S)
        assert rule, "the .scan-action rule is gone"
        stripped = rule.group(2).replace("min-height: 36px;", "")
        self.assertNotEqual(rule.group(2), stripped, "the min-height is gone already")
        styles.write_text(before.replace(rule.group(0), rule.group(1) + stripped + rule.group(3), 1), encoding="utf-8")
        self.assert_rejected("no min-height")


if __name__ == "__main__":
    unittest.main()
