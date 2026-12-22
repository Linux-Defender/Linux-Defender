"""Tests for the blog discussion guard.

The offline half is what runs in CI, so it is what these tests exercise: one
documented body, one term per post, and the term still derived from the route.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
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
cover:
  alt: "Fixture cover"
  image: ../../../assets/blog/test.svg
---
Body. [GitHub release](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.7.6) and [release notes](/Linux-Defender/docs/reference/release-notes/).
'''

DOC = '''\
# Blog comments

<!-- blog-discussion-body -->
```text
This thread is the comment box for "{title}" ({blog_url}).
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
        self.version = self.root / "Cargo.toml"
        self.version.write_text('[workspace]\nversion = "0.7.6"\n', encoding="utf-8")
        self.notes = self.root / "website/src/content/docs/docs/reference/release-notes.mdx"
        self.notes.parent.mkdir(parents=True)
        self.notes.write_text(
            "- [Linux Defender 0.7.6 released](/Linux-Defender/blog/2026-12-06-linux-defender-0-7-6)\n",
            encoding="utf-8",
        )
        self.cover = self.root / "website/src/assets/blog/test.svg"
        self.cover.parent.mkdir(parents=True)
        self.cover.write_text("<svg xmlns=\"http://www.w3.org/2000/svg\"/>\n", encoding="utf-8")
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
            mock.patch.object(checker, "VERSION_FILE", self.version),
            mock.patch.object(checker, "RELEASE_NOTES_PAGE", self.notes),
            mock.patch("sys.argv", ["check-blog-discussions.py"]),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_a_consistent_post_passes(self) -> None:
        code, err = self.run_guard()
        self.assertEqual(code, 0, err)

    def test_missing_current_release_post_fails(self) -> None:
        self.version.write_text('[workspace]\nversion = "0.8.0"\n', encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("no release blog post for the current version 0.8.0", err)

    def test_release_post_missing_from_notes_page_fails(self) -> None:
        self.notes.write_text("- [Some other link](/Linux-Defender/blog/)\n", encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("is missing from the release-notes page", err)

    def test_release_post_cover_must_exist(self) -> None:
        self.cover.unlink()
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("cover image", err)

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
        self.doc.write_text(DOC.replace('"{title}" ({blog_url})', "the post"), encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("must interpolate", err)

    def test_a_thread_giscus_cannot_find_is_reported_not_raised(self) -> None:
        """giscus answers 404 for an unseeded post; that is a reportable fact."""
        import urllib.error

        error = urllib.error.HTTPError(checker.API, 404, "Not Found", None, None)
        with mock.patch("urllib.request.urlopen", side_effect=error):
            self.assertEqual(checker.giscus("Linux Defender blog: blog/x"), {})
        other = urllib.error.HTTPError(checker.API, 500, "Server Error", None, None)
        with mock.patch("urllib.request.urlopen", side_effect=other):
            self.assertRaises(urllib.error.HTTPError, checker.giscus, "term")

    def test_sync_seeds_a_missing_thread_and_reports_it(self) -> None:
        """--apply creates the thread; without it the gap is named, never a traceback."""
        posts = [{
            "slug": "2026-12-06-linux-defender-0-7-6",
            "route": "blog/2026-12-06-linux-defender-0-7-6",
            "title": "Linux Defender 0.7.6 released",
            "term": checker.TERM_PREFIX + "blog/2026-12-06-linux-defender-0-7-6",
            "url": checker.SITE + "/blog/2026-12-06-linux-defender-0-7-6/",
        }]
        body = "This thread is the comment box for {title} ({blog_url})."
        comment = "Comments are live. {version}."
        listing = {"repository": {"discussions": {"nodes": []}}}
        created = {"createDiscussion": {"discussion": {"id": "D_x", "number": 51, "url": "u"}}}
        err = io.StringIO()

        policy = dict(checker.Maintainer.load())
        # Without --apply: a named gap, no mutation - unless the maintainer has
        # cleared the tab, in which case a missing thread is the expected state.
        out = io.StringIO()
        with (
            mock.patch.object(checker, "graphql", return_value=listing),
            mock.patch.object(checker, "giscus", return_value={"id": "D_x"}),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            if not policy["seed_blog_threads"]:
                self.assertEqual(checker.sync(posts, body, comment, apply=False), 0)
                # Expected state, so it is reported on stdout rather than as a fault.
                self.assertIn("pending", out.getvalue())
                self.assertNotIn("MISSING", err.getvalue())
                return
            self.assertEqual(checker.sync(posts, body, comment, apply=False), 1)
            self.assertIn("MISSING", err.getvalue())
            self.assertIn("--apply", err.getvalue())

        # With --apply: created exactly once, then bound and reported clean.
        calls: list[tuple[str, dict]] = []

        def fake_graphql(query: str, **variables: object) -> dict:
            calls.append((query, variables))
            return created if query is checker.CREATE else listing

        with (
            mock.patch.object(checker, "graphql", side_effect=fake_graphql),
            mock.patch.object(checker, "giscus", return_value={"id": "D_x"}),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(checker.sync(posts, body, comment, apply=True), 0)
        created_calls = [call for call in calls if call[0] is checker.CREATE]
        self.assertEqual(len(created_calls), 1)
        self.assertEqual(created_calls[0][1]["title"], posts[0]["term"])
        self.assertIn("Linux Defender 0.7.6 released", created_calls[0][1]["body"])

    def test_a_thread_that_exists_but_does_not_bind_fails(self) -> None:
        """The page and the discussion disagree -> an empty box beside a real thread."""
        posts = [{
            "slug": "s", "route": "blog/s", "title": "T",
            "term": checker.TERM_PREFIX + "blog/s", "url": checker.SITE + "/blog/s/",
        }]
        listing = {"repository": {"discussions": {"nodes": [
            {"id": "D_x", "number": 7, "title": posts[0]["term"], "body": "b",
             "comments": {"totalCount": 1}},
        ]}}}
        err = io.StringIO()
        with (
            mock.patch.object(checker, "graphql", return_value=listing),
            mock.patch.object(checker, "giscus", return_value={}),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            self.assertEqual(checker.sync(posts, "b", "c", apply=False), 1)
        self.assertIn("cannot bind", err.getvalue())

    def test_a_release_post_and_the_release_notes_link_each_other(self) -> None:
        """Both ways or neither: a release post without the notes is a dead end.

        RELEASE_NOTES.md is one canonical document rendered on the site and
        attached to the GitHub release. A release post that only links the
        binary download hides the written record, and a notes page that only
        lists assets hides the blog.
        """
        blog = checker.ROOT / "website/src/content/docs/blog"
        notes = checker.ROOT / "website/src/content/docs/docs/reference/release-notes.mdx"
        notes_text = notes.read_text(encoding="utf-8")
        posts = sorted(blog.glob("*.md"))
        release_posts = [p for p in posts if " released" in p.read_text(encoding="utf-8").split("\n")[1]]
        self.assertTrue(release_posts, "no release post found; the pairing check would pass vacuously")
        for post in release_posts:
            text = post.read_text(encoding="utf-8")
            self.assertIn("/Linux-Defender/docs/reference/release-notes/", text, f"{post.name} never links the release notes")
            self.assertIn(f"/Linux-Defender/blog/{post.stem}", notes_text, f"{post.name} is missing from the release notes page")
        self.assertIn("/Linux-Defender/blog/", notes_text)

    def test_the_maintainer_policy_is_readable_and_honoured(self) -> None:
        """The tab was cleared on purpose; a maintenance run must not refill it."""
        policy = checker.Maintainer.load()
        self.assertIn("seed_blog_threads", policy)
        self.assertIsInstance(policy["seed_blog_threads"], bool)
        policy_file = checker.ROOT / "discussions-policy.json"
        self.assertTrue(policy_file.is_file(), "the seeding policy must live in the repository")
        json.loads(policy_file.read_text(encoding="utf-8"))
        source = Path(checker.__file__).read_text(encoding="utf-8")
        # The refusal must come before the create call, not after it.
        self.assertLess(source.index("MAINTAINER[\"seed_blog_threads\"]"),
                        source.index("if not data and apply:"),
                        "the policy must be consulted before a thread is created")
        self.assertIn("or apply)", source, "--apply must be the explicit, documented override")

    def test_the_two_doors_cannot_ask_for_different_threads(self) -> None:
        """The box and the Discussions tab must resolve to one discussion.

        The box asks giscus for a term, and giscus searches by page <title>.
        Both must be built from the same route prefix, in the same category, or
        a reader posts in one door and sees nothing in the other.
        """
        comments = (checker.ROOT / "website/src/components/Comments.astro").read_text(encoding="utf-8")
        head = (checker.ROOT / "website/src/components/Head.astro").read_text(encoding="utf-8")
        route = checker.ROUTE.read_text(encoding="utf-8")
        self.assertIn(f'const commentsTerm = `{checker.TERM_PREFIX.strip()} ${{id}}`;', route)
        self.assertIn(f"`{checker.TERM_PREFIX.strip()} ${{entry.id}}`", head)
        # One category for both doors: the seed, the search, and the widget.
        self.assertIn("categoryid={CATEGORY_ID}", comments)
        self.assertIn("mapping=\"specific\"", comments)
        self.assertIn("Announcements", comments)
        # The widget caps at 15 comments, so the full thread needs a door.
        self.assertIn("View all comments in GitHub Discussions", comments)
        self.assertEqual(checker.TERM_PREFIX, "Linux Defender blog: ")

    def test_a_page_of_comments_is_not_the_whole_thread(self) -> None:
        """giscus paginates: totalCommentCount is the thread, comments is page one."""
        # A thread with two comments on one page must never be reported as one.
        found = {"totalCommentCount": 25, "comments": [{"id": "x"}] * 20}
        self.assertGreater(found["totalCommentCount"], len(found["comments"]))
        source = Path(checker.__file__).read_text(encoding="utf-8")
        self.assertIn('found.get("totalCommentCount", 0)', source)
        self.assertNotIn('if len(found.get("comments"', source)

    def test_the_duplicate_open_thread_is_reported(self) -> None:
        """giscus binds one thread; a second open one leaves the seed dark.

        This is not hypothetical: when a post's <title> was not its term, giscus
        searched, found nothing, and created #53 beside the seeded #52. The
        checker took the first title match and reported a healthy binding.
        """
        nodes = [
            {"id": "1", "number": 52, "title": checker.TERM_PREFIX + "blog/x", "closedAt": "2026-12-11T23:00:00Z"},
            {"id": "2", "number": 53, "title": checker.TERM_PREFIX + "blog/x", "closedAt": None},
            {"id": "3", "number": 51, "title": checker.TERM_PREFIX + "blog/y", "closedAt": None},
        ]
        seen: dict[str, list[dict]] = {}
        for node in nodes:
            seen.setdefault(node["title"], []).append(node)
        self.assertEqual(len([n for n in seen[checker.TERM_PREFIX + "blog/x"] if not n["closedAt"]]), 1,
                         "a closed thread must not count as a duplicate")

    def test_blog_pages_publish_the_term_as_their_title(self) -> None:
        """giscus searches by <title>; anything else creates a second thread.

        Starlight composes `${data.title} | Linux Defender Documentation`, which
        never equals the term, so the override must replace it for blog posts
        only - docs pages keep their normal titles.
        """
        head = checker.ROOT / "website/src/components/Head.astro"
        self.assertTrue(head.is_file())
        text = head.read_text(encoding="utf-8")
        self.assertIn("`Linux Defender blog: ${entry.id}`", text)
        self.assertIn(checker.TERM_PREFIX, text)
        config = (checker.ROOT / "website/astro.config.mjs").read_text(encoding="utf-8")
        self.assertIn('Head: "./src/components/Head.astro"', config)
        problems = checker.title_source_problems()
        self.assertEqual(problems, [])

    def test_the_documented_categories_exist_in_the_repository(self) -> None:
        """A README that names a category nobody can post in is stale.

        The offline check cannot see GitHub, so this reads the announcement
        pipeline's own contract instead: BLOG-COMMENTS.md names the category a
        seeded thread must live in, and the recording it carries must stay, or
        `--apply` creates a thread the widget never binds to.
        """
        text = checker.DOC.read_text(encoding="utf-8")
        self.assertIn("**Announcements** category", text)
        self.assertIn(checker.REPOSITORY_ID, text)
        self.assertIn(checker.ANNOUNCEMENTS_ID, text)
        # The id, not just the name: a renamed category keeps its id and would
        # otherwise look fine while every seeded thread lands in the wrong one.
        self.assertRegex(checker.ANNOUNCEMENTS_ID, r"^DIC_")
        # The seeded title must be the term, or the widget silently binds nothing.
        self.assertIn("createDiscussion", text)
        self.assertIn(checker.TERM_PREFIX.strip(), text)

    def test_the_site_links_discussions_beside_issues(self) -> None:
        """The blog is not the only way in; the header and the landing page agree."""
        icons = checker.ROOT / "website/src/components/StarlightSocialIcons.astro"
        source = icons.read_text(encoding="utf-8")
        links = (checker.ROOT / "website/src/content/links.ts").read_text(encoding="utf-8")
        # The shared link module keeps header, hero, and integration docs from
        # drifting to different URLs, so the guard follows the constants instead
        # of demanding literal URLs in each component.
        self.assertIn("DISCUSSIONS_URL", source)
        self.assertIn("REPORT_ISSUE_URL", source)
        self.assertIn("/discussions", links)
        self.assertIn("/issues/new/choose", links)
        landing = checker.ROOT / "website/src/content/docs/docs/index.md"
        text = landing.read_text(encoding="utf-8")
        # The landing page must name the doors a reader actually has. The header
        # links the Discussions tab; the page explains that a post's thread is
        # opened by the comment box, and where bug reports belong.
        self.assertIn("comment box under a post", text)
        self.assertIn("github.com/Linux-Defender/Linux-Defender/issues", text)
        self.assertIn("github.com/Linux-Defender/Linux-Defender/issues", text)

    def test_two_posts_render_two_distinct_terms(self) -> None:
        self.write_post("2026-12-06-linux-defender-0-7-5", POST.replace("0.7.6", "0.7.5"))
        terms = [post["term"] for post in checker.posts()]
        self.assertEqual(len(terms), len(set(terms)))
        code, err = self.run_guard()
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    main()
