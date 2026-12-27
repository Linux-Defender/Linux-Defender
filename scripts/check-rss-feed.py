#!/usr/bin/env python3
"""Validate the built RSS feed.

starlight-blog builds the channel <link> from `site` alone, so it published
the bare host (no base) and a reader resolved the feed against the wrong
root. astro.config.mjs rewrites the channel link at build time; this checks
the result and skips cleanly when the site has not been built.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEED = ROOT / "website/dist/blog/rss.xml"
BASE = "https://linux-defender.github.io/Linux-Defender"


def check_subscription_routes() -> list[str]:
    """A button must never drop a browser into raw XML.

    The feed is advertised in every page head, which is what readers use. A
    page may still link the XML for people who want to paste it somewhere, but
    only when that same page also offers the reader page, so a click always has
    a path that renders as HTML.
    """
    site = FEED.parent.parent
    problems: list[str] = []
    pages = sorted(page for page in site.rglob("*.html") if page.is_file())
    if not pages:
        return problems
    raw = BASE + "/blog/rss.xml"
    reader = BASE + "/blog/feed/"
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="ignore")
        # Only a clickable anchor matters here; the <link rel="alternate"> in every
        # head is the correct advertisement and never sends a browser anywhere.
        body = text.split("<body", 1)[-1]
        if 'href="' + raw in body and reader not in body:
            problems.append(
                str(page.relative_to(site)) + " links the raw feed without offering " + reader
            )
    feed_page = site / "blog" / "feed" / "index.html"
    if not feed_page.is_file():
        problems.append("blog/feed/index.html is missing although the site links it")
    else:
        html = feed_page.read_text(encoding="utf-8", errors="ignore")
        expected = reader
        canonical = (
            f'rel="canonical" href="{expected}"' in html
            or f'href="{expected}" rel="canonical"' in html
        )
        if not canonical:
            problems.append(f"blog/feed/index.html canonical link must be {expected}")
    return problems


def main() -> int:
    if not FEED.is_file():
        print("RSS feed OK: no build present, nothing to validate")
        return 0
    problems = []
    try:
        tree = ET.parse(FEED)
    except ET.ParseError as error:
        print("RSS feed is not valid XML: " + str(error), file=sys.stderr)
        return 1
    channel = tree.getroot().find("channel")
    if channel is None:
        print("RSS feed has no channel element", file=sys.stderr)
        return 1
    link = (channel.findtext("link") or "").rstrip("/")
    if link != BASE:
        problems.append("channel link is " + (link or "(empty)") + ", expected " + BASE)
    items = channel.findall("item")
    if not items:
        problems.append("feed has no item entries")
    for index, item in enumerate(items, start=1):
        title = item.findtext("title") or ("item " + str(index))
        item_link = item.findtext("link") or ""
        if not item_link.startswith(BASE):
            problems.append(title + ": link " + (item_link or "(empty)") + " escapes the site base")
        if not item.findtext("pubDate"):
            problems.append(title + ": missing pubDate")
        if not item.findtext("guid"):
            problems.append(title + ": missing guid")
    if problems:
        print("RSS feed problems:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1
    problems.extend(check_subscription_routes())
    if problems:
        print("RSS feed problems:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1
    print(
        "RSS feed OK: " + str(len(items)) + " item(s), channel link carries the base path, "
        "every raw-feed link also offers the reader page"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
