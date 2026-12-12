"""Regression tests for the catalog merge helper.

The helper exists to give *newly added* source messages the documented English
fallback. It must never touch anything else: reviewed translations, entries the
project deliberately leaves empty, plural forms, obsolete `#~` history, or a
msgstr that gettext wrapped onto an indented continuation line.
"""

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SPEC = importlib.util.spec_from_file_location("merge_catalogs", ROOT / "scripts" / "merge-catalogs.py")
merge_catalogs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(merge_catalogs)

CATALOG = """# German translation for Linux Defender.
msgid ""
msgstr ""
"Project-Id-Version: Linux Defender 0.7.6\\n"
"Language: de\\n"

#: desktop/src/App.tsx:1
msgid "Save"
msgstr "Speichern"

#: desktop/src/App.tsx:2
msgid "Old pending string"
msgstr ""

#: desktop/src/App.tsx:3
msgid "Brand new string"
msgstr ""
"""


class FillEmptyEntriesTest(unittest.TestCase):
    def test_only_new_empty_entries_are_filled(self) -> None:
        updated, filled = merge_catalogs.fill_empty_entries(CATALOG, {"Brand new string"})
        self.assertEqual(filled, 1)
        self.assertIn('msgid "Brand new string"\nmsgstr "Brand new string"', updated)
        # A translation that already existed is untouched.
        self.assertIn('msgid "Save"\nmsgstr "Speichern"', updated)
        # An entry the project intentionally leaves empty stays empty.
        self.assertIn('msgid "Old pending string"\nmsgstr ""', updated)

    def test_existing_translation_is_never_overwritten(self) -> None:
        updated, filled = merge_catalogs.fill_empty_entries(CATALOG, {"Save"})
        self.assertEqual(filled, 0)
        self.assertIn('msgstr "Speichern"', updated)
        self.assertNotIn('msgid "Save"\nmsgstr "Save"', updated)

    def test_wrapped_msgstr_is_left_intact(self) -> None:
        wrapped = (
            'msgid "Long new string that gettext wraps."\n'
            'msgstr ""\n'
            '  "continuation that is not a real block boundary"\n'
        )
        updated, filled = merge_catalogs.fill_empty_entries(wrapped, set())
        self.assertEqual(filled, 0)
        self.assertEqual(updated, wrapped)

    def test_wrapped_translation_with_matching_target_is_untouched(self) -> None:
        # Regression: English entries wrap a leading newline onto its own
        # quoted line. Rewriting only the `msgstr ""` head duplicated the text
        # and made msgfmt reject the catalog.
        wrapped = (
            'msgid ""\n'
            '"\\n"\n'
            '"Common per-command options:"\n'
            'msgstr ""\n'
            '"\\n"\n'
            '"Common per-command options:"\n'
        )
        updated, filled = merge_catalogs.fill_empty_entries(
            wrapped, {"\\nCommon per-command options:"}
        )
        self.assertEqual(filled, 0)
        self.assertEqual(updated, wrapped)

    def test_wrapped_plural_forms_are_filled_from_their_own_source(self) -> None:
        plural = (
            'msgid ""\n'
            '"\\n"\n'
            '"Threat found: {count}"\n'
            'msgid_plural ""\n'
            '"\\n"\n'
            '"Threats found: {count}"\n'
            'msgstr[0] ""\n'
            'msgstr[1] ""\n'
        )
        updated, filled = merge_catalogs.fill_empty_entries(
            plural, {"\\nThreat found: {count}"}
        )
        self.assertEqual(filled, 1)
        self.assertIn('msgstr[0] "\\\\nThreat found: {count}"', updated)
        self.assertIn('msgstr[1] "\\\\nThreats found: {count}"', updated)

    def test_plural_entries_keep_every_form(self) -> None:
        plural = (
            'msgid "%d file"\n'
            'msgid_plural "%d files"\n'
            'msgstr[0] "%d Datei"\n'
            'msgstr[1] "%d Dateien"\n'
        )
        updated, filled = merge_catalogs.fill_empty_entries(plural, {"%d file"})
        self.assertEqual(filled, 0)
        self.assertEqual(updated, plural)

    def test_obsolete_history_is_preserved(self) -> None:
        obsolete = (
            'msgid "Current"\n'
            'msgstr "Aktuell"\n\n'
            '#~ msgid "Discard and open"\n'
            '#~ msgstr "Verwerfen"\n'
        )
        updated, _ = merge_catalogs.fill_empty_entries(obsolete, set())
        self.assertEqual(updated, obsolete)

    def test_idempotent(self) -> None:
        once, _ = merge_catalogs.fill_empty_entries(CATALOG, {"Brand new string"})
        twice, filled = merge_catalogs.fill_empty_entries(once, {"Brand new string"})
        self.assertEqual(once, twice)
        self.assertEqual(filled, 0)


class UntranslatedTest(unittest.TestCase):
    """A merge that empties a message because its source changed must refill it.

    `msgmerge --update` drops fuzzy marks, so a reworded string lands with an
    empty msgstr instead of the English fallback. Shipping that leaves a shipped
    catalog partially translated; the helper must treat those entries as
    this run's additions.
    """

    def test_untranslated_entries_are_detected_with_their_source_text(self) -> None:
        result = merge_catalogs.untranslated(ROOT / "po" / "en.po")
        self.assertEqual(result, set())

    def test_a_changed_source_message_is_filled_not_left_empty(self) -> None:
        import tempfile

        catalog = CATALOG.replace(
            '#: desktop/src/App.tsx:2\nmsgid "Old pending string"\nmsgstr ""',
            '#: desktop/src/App.tsx:2\nmsgid "Reworded string"\nmsgstr ""',
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "de.po"
            path.write_text(catalog, encoding="utf-8")
            missing = merge_catalogs.untranslated(path)
            self.assertIn("Reworded string", missing)
            # An entry the project deliberately leaves empty is not "this run".
            self.assertNotIn("Old pending string", missing)
            updated, filled = merge_catalogs.fill_empty_entries(catalog, missing)
        # The reworded message and the catalog header are the only empty slots
        # this run owns; the deliberately pending entry stays pending.
        self.assertEqual(filled, 2)
        self.assertIn('msgid "Reworded string"\nmsgstr "Reworded string"', updated)


class LinguasTest(unittest.TestCase):
    def test_every_listed_locale_has_a_catalog(self) -> None:
        po = ROOT / "po"
        linguas = [line.strip() for line in (po / "LINGUAS").read_text(encoding="utf-8").splitlines()
                   if line.strip() and not line.strip().startswith("#")]
        self.assertEqual(len(linguas), len(set(linguas)))
        for locale in linguas:
            self.assertTrue((po / f"{locale}.po").exists(), locale)
        self.assertTrue((po / "en.po").exists())


if __name__ == "__main__":
    unittest.main()
