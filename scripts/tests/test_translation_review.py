"""The review report must show a draft for what it is: a draft."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GENERATOR = ROOT / "scripts" / "generate-translation-review.py"
REPORT = ROOT / "po" / "TRANSLATION-REVIEW.md"

SHIPPED = ("de", "es", "fr", "hu", "it", "nb", "pt_BR", "sv", "vi", "zh_CN")


class TranslationReviewTests(unittest.TestCase):
    def test_the_committed_report_is_current(self):
        result = subprocess.run(
            [sys.executable, str(GENERATOR), "--check"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_draft_locale_is_labelled_and_not_reviewed_as_a_gap(self):
        report = REPORT.read_text(encoding="utf-8")
        drafts = [
            line.split("#", 1)[0].strip()
            for line in (ROOT / "po" / "DRAFT_LINGUAS").read_text(encoding="utf-8").splitlines()
            if line.split("#", 1)[0].strip()
        ]
        self.assertTrue(drafts, "this test needs at least one draft locale")
        for draft in drafts:
            self.assertIn(f"| {draft} (draft, not shipped) |", report)
            self.assertNotIn(f"## {draft}\n", report)
        self.assertIn("## Draft catalogs", report)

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
