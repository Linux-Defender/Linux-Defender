#!/usr/bin/env python3
"""The website's interface preview must list the app's real destinations.

The homepage illustration calls itself a preview of the desktop layout, so
visitors read it as a map of the app. It had drifted: it showed eight items,
omitted Components and Statistics, and promoted Preferences into the primary
list even though the app keeps it in a separate "More views" group. Nothing in
the repository compared the two, so the drift was invisible.

This check reads the single sources of truth -- the `destinations` array and the
sidebar-footer group in desktop/src/App.tsx -- and requires the illustration to
list exactly those labels, in that order, with the divider between the groups.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "desktop" / "src" / "App.tsx"
PREVIEW = ROOT / "website" / "src" / "components" / "ProductPreview.astro"

DESTINATIONS_RE = re.compile(r"const destinations[^=]*=\s*\[(.*?)\n\];", re.S)
DESTINATION_ID_RE = re.compile(r'\{\s*id:\s*"([a-z]+)"')
FOOTER_RE = re.compile(r'\(\s*\[([^\]]*)\]\s*as const\)')
LABEL_RE = re.compile(r'case\s+"([a-z]+)":\s*return\s+_\(\s*"([^"]+)"\s*\)\s*;')
PREVIEW_ASIDE_RE = re.compile(
    r'<aside[^>]*aria-label="Illustrative navigation"[^>]*>(.*?)</aside>', re.S
)
PREVIEW_ITEM_RE = re.compile(r'<div[^>]*>([^<]+)</div>')
DIVIDER_RE = re.compile(r'<div[^>]*aria-hidden="true"[^>]*></div>|<div[^>]*border-t[^>]*></div>')


def fail(message: str) -> int:
    print(f"CHECK FAIL: {message}", file=sys.stderr)
    return 1


def primary_ids(app: str) -> list[str]:
    block = DESTINATIONS_RE.search(app)
    if not block:
        raise SystemExit("CHECK FAIL: cannot find the destinations array in App.tsx")
    return DESTINATION_ID_RE.findall(block.group(1))


def footer_ids(app: str) -> list[str]:
    match = FOOTER_RE.search(app)
    if not match:
        return []
    return re.findall(r'"([a-z]+)"', match.group(1))


def labels(app: str) -> dict[str, str]:
    return {page: text for page, text in LABEL_RE.findall(app)}


def preview_items(markup: str) -> tuple[list[str], int | None]:
    """Return the visible item labels and the index of the group divider."""
    aside = PREVIEW_ASIDE_RE.search(markup)
    if not aside:
        raise SystemExit("CHECK FAIL: cannot find the illustrative navigation aside")
    body = re.sub(r"<!--.*?-->", "", aside.group(1), flags=re.S)
    marker = "@@GROUP-DIVIDER@@"
    body = DIVIDER_RE.sub(marker, body)
    groups = body.split(marker)
    items: list[str] = []
    divider_at: int | None = None
    for index, group in enumerate(groups):
        found = [" ".join(text.split()) for text in PREVIEW_ITEM_RE.findall(group)]
        found = [text for text in found if text]
        if index == 1 and divider_at is None:
            divider_at = len(items)
        items.extend(found)
    return items, divider_at


def main() -> int:
    app = APP.read_text(encoding="utf-8")
    markup = PREVIEW.read_text(encoding="utf-8")

    primary = primary_ids(app)
    more = footer_ids(app)
    known = labels(app)

    if not primary:
        return fail("the app lists no primary destinations")
    missing = [page for page in primary + more if page not in known]
    if missing:
        return fail(f"App.tsx has no page label for: {', '.join(missing)}")

    expected = [known[page] for page in primary] + [known[page] for page in more]
    actual, divider_at = preview_items(markup)

    if actual != expected:
        only_app = [name for name in expected if name not in actual]
        only_site = [name for name in actual if name not in expected]
        detail = []
        if only_app:
            detail.append(f"missing from the preview: {', '.join(only_app)}")
        if only_site:
            detail.append(f"shown but not in the app: {', '.join(only_site)}")
        if not detail:
            detail.append("same names in a different order")
        return fail(
            "the website interface preview no longer matches the app's navigation "
            f"({'; '.join(detail)}). App order: {', '.join(expected)}"
        )

    if more:
        if divider_at != len(primary):
            return fail(
                "the preview must separate the "
                f"{len(primary)} primary destinations from the {len(more)} 'more views' items"
            )
    elif divider_at is not None:
        return fail("the preview shows a group divider the app does not have")

    print(
        f"Preview navigation OK: {len(primary)} primary + {len(more)} more views "
        "match desktop/src/App.tsx"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
