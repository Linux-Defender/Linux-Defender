"""Tests for the blog discussion guard.

The offline half is what runs in CI, so it is what these tests exercise: one
documented body, one term per post, and the term still derived from the route.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-blog-discussions.py"

spec = importlib.util.spec_from_file_location("check_blog_discussions", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

POST = '''\
---
title: "Linux Defender 0.7.6 released"
date: 2026-12-06T17:30:00-05:00
---
Body.
'''

DOC = '''\
# Blog comments

<!-- blog-discussion-body -->
```text
This thread is the comment box for [{title}](https://linux-defender.github.io/Linux-Defender/blog/{slug}/).
```
<!-- /blog-discussion-body -->

<!-- blog-discussion-comment -->
```text
Comments are live. {version}.
```
<!-- /blog-discussion-comment -->
'''

ROUTE = 'const commentsTerm = `Linux Defender blog: ${id}`;\n'


class DiscussionTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.blog = self.root / "website/src/content/docs/blog"
        self.blog.mkdir(parents=True)
        self.doc = self.root / "docs/BLOG-COMMENTS.md"
        self.doc.parent.mkdir(parents=True)
        self.route = self.root / "website/src/components/StarlightMarkdownContent.astro"
        self.route.parent.mkdir(parents=True)
        self.write_post("2026-12-06-linux-defender-0-7-6", POST)
        self.doc.write_text(DOC, encoding="utf-8")
        self.route.write_text(ROUTE, encoding="utf-8")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_post(self, slug: str, text: str) -> None:
        (self.blog / f"{slug}.md").write_text(text, encoding="utf-8")

    def run_guard(self) -> tuple[int, str]:
        err = io.StringIO()
        with (
            mock.patch.object(checker, "BLOG", self.blog),
            mock.patch.object(checker, "DOC", self.doc),
            mock.patch.object(checker, "ROUTE", self.route),
            mock.patch("sys.argv", ["check-blog-discussions.py"]),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_a_consistent_post_passes(self) -> None:
        code, err = self.run_guard()
        self.assertEqual(code, 0, err)

    def test_the_term_is_derived_from_the_route(self) -> None:
        with mock.patch.object(checker, "BLOG", self.blog):
            post = checker.posts()[0]
        self.assertEqual(post["term"], "Linux Defender blog: blog/2026-12-06-linux-defender-0-7-6")
        self.assertEqual(post["url"], "https://linux-defender.github.io/Linux-Defender/blog/2026-12-06-linux-defender-0-7-6/")

    def test_a_missing_body_marker_fails(self) -> None:
        self.doc.write_text(DOC.replace("<!-- /blog-discussion-body -->", ""), encoding="utf-8")
        with mock.patch.object(checker, "DOC", self.doc), self.assertRaises(SystemExit):
            checker.template(checker.BODY_MARKERS)

    def test_an_undated_slug_fails(self) -> None:
        self.write_post("draft-post", POST)
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("not a dated slug", err)

    def test_a_changed_term_derivation_fails(self) -> None:
        self.route.write_text('const commentsTerm = `blog: ${id}`;\n', encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("no longer derives the term", err)

    def test_a_body_without_placeholders_fails(self) -> None:
        self.doc.write_text(DOC.replace("[{title}](https://linux-defender.github.io/Linux-Defender/blog/{slug}/)", "the post"), encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("must interpolate", err)

    def test_two_posts_render_two_distinct_terms(self) -> None:
        self.write_post("2026-12-06-linux-defender-0-7-5", POST.replace("0.7.6", "0.7.5"))
        terms = [post["term"] for post in checker.posts()]
        self.assertEqual(len(terms), len(set(terms)))
        code, err = self.run_guard()
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    main()
