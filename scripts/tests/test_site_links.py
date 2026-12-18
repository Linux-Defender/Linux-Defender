"""Tests for the absolute self-link guard.

Only extraction is offline; the probe itself is exercised by injecting a known
404 through the real gate, not here.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-site-links.py"

spec = importlib.util.spec_from_file_location("check_site_links", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class LinkTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def extract(self, text: str) -> list[str]:
        path = self.root / "doc.md"
        path.write_text(text, encoding="utf-8")
        with mock.patch.object(checker, "SOURCES", [path]):
            return checker.links()

    def test_website_mdx_pages_are_scanned(self) -> None:
        for rel in (
            "website/src/content/docs/docs/reference/changelog.mdx",
            "website/src/content/docs/docs/reference/release-notes.mdx",
        ):
            self.assertIn(ROOT / rel, checker.SOURCES)

    def test_an_mdx_link_is_extracted(self) -> None:
        path = self.root / "page.mdx"
        path.write_text(
            "[notes](https://linux-defender.github.io/Linux-Defender/release-notes/)\n",
            encoding="utf-8",
        )
        with mock.patch.object(checker, "SOURCES", [path]):
            self.assertEqual(
                checker.links(),
                ["https://linux-defender.github.io/Linux-Defender/release-notes/"],
            )

    def test_only_our_origin_is_collected(self) -> None:
        found = self.extract(
            "[a](https://linux-defender.github.io/Linux-Defender/docs/installation/)\n"
            "[b](https://example.com/other/)\n"
        )
        self.assertEqual(found, ["https://linux-defender.github.io/Linux-Defender/docs/installation/"])

    def test_template_placeholders_are_not_links(self) -> None:
        found = self.extract(
            "[a](https://linux-defender.github.io/Linux-Defender/blog/{slug}/)\n"
            "[b](https://linux-defender.github.io/Linux-Defender/blog/<slug>/)\n"
        )
        self.assertEqual(found, [])

    def test_trailing_punctuation_is_stripped(self) -> None:
        found = self.extract("See https://linux-defender.github.io/Linux-Defender/docs/faq/.\n")
        self.assertEqual(found, ["https://linux-defender.github.io/Linux-Defender/docs/faq/"])

    def test_duplicates_collapse(self) -> None:
        url = "https://linux-defender.github.io/Linux-Defender/docs/faq/"
        found = self.extract(f"[a]({url}) and [b]({url})\n")
        self.assertEqual(found, [url])

    def run_with(self, status: str) -> int:
        # The guard prints its expected failure to stderr; keep it out of the
        # gate log so a passing run never looks like a broken link.
        with (
            mock.patch.object(checker, "probe", lambda url: (url, status)),
            mock.patch.object(checker, "links", lambda: ["https://linux-defender.github.io/Linux-Defender/x/"]),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            return checker.main()

    def test_a_404_is_reported_as_dead(self) -> None:
        self.assertEqual(self.run_with("404"), 1)

    def test_a_network_error_is_a_skip_not_a_failure(self) -> None:
        self.assertEqual(self.run_with("skip (URLError)"), 0)


if __name__ == "__main__":
    main()
