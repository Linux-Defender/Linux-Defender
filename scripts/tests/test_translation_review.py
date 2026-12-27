"""The review report must show a draft for what it is: a draft."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GENERATOR = ROOT / "scripts" / "generate-translation-review.py"
REPORT = ROOT / "po" / "TRANSLATION-REVIEW.md"

SHIPPED = ("de", "es", "et", "fr", "hu", "it", "nb", "pt_BR", "sv", "tr", "vi", "zh_CN")


def load_generator():
    spec = importlib.util.spec_from_file_location("translation_review", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TranslationReviewTests(unittest.TestCase):
    def test_the_committed_report_is_current(self):
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--check"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_draft_locale_is_labelled_and_not_reviewed_as_a_gap(self):
        # DRAFT_LINGUAS is empty now that every catalog ships, so the rendering
        # rule is exercised directly instead of depending on a real draft.
        generator = load_generator()
        report = generator.generate(locales=["en", "de", "et"], drafts={"et"})
        self.assertIn("| et (draft, not shipped) |", report)
        self.assertNotIn("## et\n", report)
        self.assertIn("## Draft catalogs", report)
        self.assertIn("## de", report)
        self.assertNotIn("| de (draft, not shipped) |", report)

    def test_no_locale_is_both_shipped_and_a_draft(self):
        drafts = {
            line.split("#", 1)[0].strip()
            for line in (ROOT / "po" / "DRAFT_LINGUAS").read_text(encoding="utf-8").splitlines()
            if line.split("#", 1)[0].strip()
        }
        self.assertFalse(drafts & set(SHIPPED), f"shipped catalogs listed as drafts: {drafts & set(SHIPPED)}")

    def test_every_shipped_locale_is_still_listed_and_complete(self):
        report = REPORT.read_text(encoding="utf-8")
        for locale in SHIPPED:
            self.assertIn(f"| {locale} |", report)
            # A shipped catalog must not be reported as partially translated.
            row = next(line for line in report.splitlines() if line.startswith(f"| {locale} |"))
            self.assertIn("translated messages.", row)
            self.assertNotIn("untranslated", row)
            self.assertNotIn("fuzzy", row)


if __name__ == "__main__":
    unittest.main()
