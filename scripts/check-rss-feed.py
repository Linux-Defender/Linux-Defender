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
    print("RSS feed OK: " + str(len(items)) + " item(s), channel link carries the base path")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
