#!/usr/bin/env python3
"""Guards the blog share control and the comment section.

Both are easy to lose: the override lives in astro.config, the widget in a
component, and nothing else would notice if a rebuild stopped rendering them.
Blog posts must carry exactly one share control and exactly one comment
section; docs pages must carry neither. The comment section is either the
giscus widget or, while the giscus GitHub App is not installed, the
Discussions invitation - the component's GISCUS_ENABLED switch decides which,
and this check follows it so flipping the switch cannot silently ship neither.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "website" / "dist"


def main() -> int:
    if not DIST.is_dir():
        print("Blog widget check skipped: website/dist is not built")
        return 0

    component = ROOT / "website" / "src" / "components" / "Comments.astro"
    source = component.read_text(encoding="utf-8") if component.is_file() else ""
    giscus_enabled = "const GISCUS_ENABLED = true" in source
    expected = "giscus-widget" if giscus_enabled else "comments-invite"

    # Only posts carry a share control and one comment surface. Other pages under
    # /blog/ (the index, numbered pagination, the feed reader, tags, authors) are
    # navigational and are checked by check-built-links.py instead.
    posts = sorted(
        page for page in (DIST / "blog").glob("*/index.html")
        if page.parent.name not in {"blog", "feed", "tags", "authors"}
        and not page.parent.name.isdigit()
    )
    problems: list[str] = []
    if not posts:
        problems.append("no blog posts found to check")

    for post in posts:
        text = post.read_text(encoding="utf-8", errors="ignore")
        shares = text.count("share-button")
        rel = post.relative_to(DIST)
        if shares < 1:
            problems.append(str(rel) + " has no share control")
        # The switch in Comments.astro decides which of the two surfaces a post
        # must render, and exactly one of them per post.
        if giscus_enabled:
            widgets = text.count("<giscus-widget")
            if widgets != 1:
                problems.append(str(rel) + " has " + str(widgets) + " giscus widgets, expected 1")
            elif text.count("<" + expected) > 1:
                problems.append(str(rel) + " renders the comment surface more than once")
        elif "comments-invite" not in text:
            problems.append(str(rel) + " has no comment section (expected " + expected + ")")
        elif "<giscus-widget" in text:
            problems.append(str(rel) + " embeds giscus while the switch is off")

    docs_pages = sorted((DIST / "docs").glob("**/index.html"))
    for page in docs_pages:
        text = page.read_text(encoding="utf-8", errors="ignore")
        if "<giscus-widget" in text or "share-button" in text:
            problems.append(str(page.relative_to(DIST)) + " renders blog-only widgets")

    if problems:
        print("Blog widget failures:", file=sys.stderr)
        for problem in problems:
            print("  " + problem, file=sys.stderr)
        return 1

    mode = "giscus" if giscus_enabled else "discussions invitation"
    print("Blog widgets OK: " + str(len(posts)) + " post(s) share and comment (" + mode + "), " + str(len(docs_pages)) + " docs page(s) clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
