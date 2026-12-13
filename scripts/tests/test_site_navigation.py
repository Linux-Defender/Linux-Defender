"""Tests for the website navigation guard.

Each direction is planted in a scratch copy of the real content folder and
config so the test exercises the checker, not a mock of it.
"""

from __future__ import annotations

import importlib.util
import shutil
import tempfile
from pathlib import Path
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-site-navigation.py"

spec = importlib.util.spec_from_file_location("check_site_navigation", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class NavigationTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.content = base / "content"
        shutil.copytree(checker.CONTENT, self.content)
        self.config = base / "astro.config.mjs"
        shutil.copy(checker.CONFIG, self.config)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_the_repository_is_fully_navigable(self) -> None:
        self.assertEqual(checker.check(), [])

    def test_a_published_page_missing_from_the_sidebar_is_rejected(self) -> None:
        (self.content / "docs/guides/a-fresh-page.md").write_text("---\ntitle: New\n---\n", encoding="utf-8")
        failures = checker.check(self.content, self.config)
        self.assertTrue(any("a-fresh-page" in failure for failure in failures), failures)

    def test_a_sidebar_entry_for_a_dropped_page_is_rejected(self) -> None:
        config = self.config.read_text(encoding="utf-8")
        config = config.replace('"docs/guides/tray",', '"docs/guides/tray", "docs/guides/no-longer-here",', 1)
        self.config.write_text(config, encoding="utf-8")
        failures = checker.check(self.content, self.config)
        self.assertTrue(any("no-longer-here" in failure for failure in failures), failures)

    def test_an_unlisted_exception_that_is_listed_is_rejected(self) -> None:
        # Have the sidebar list a page the guard records as unlisted. The entry
        # is otherwise healthy, so only the exception bookkeeping can catch it.
        config = self.config.read_text(encoding="utf-8")
        self.config.write_text(
            config.replace('"docs/guides/tray",', '"docs/guides/tray", "docs/index",', 1),
            encoding="utf-8",
        )
        failures = checker.check(self.content, self.config)
        self.assertTrue(any("update one of them" in failure for failure in failures), failures)

    def test_a_stale_exception_is_rejected(self) -> None:
        # An exception for a page that no longer exists would quietly weaken
        # the check, so the guard reports it instead of ignoring it.
        (self.content / "404.md").unlink()
        failures = checker.check(self.content, self.config)
        self.assertTrue(any("is not published" in failure for failure in failures), failures)

    def test_a_sidebar_parser_that_stops_matching_is_rejected(self) -> None:
        self.config.write_text("export default { sidebar: [] };\n", encoding="utf-8")
        failures = checker.check(self.content, self.config)
        self.assertTrue(any("parser is broken" in failure for failure in failures), failures)


if __name__ == "__main__":
    main()
