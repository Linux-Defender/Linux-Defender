#!/usr/bin/env python3
"""Fail when a capture path stops covering every page the app has.

There are three ways to see this app, and each one keeps its own list:

* `desktop/visual-harness.html` in Chromium - `capture-browser.mjs` for a review
  pass, and `capture-screenshots.mjs` for the shipped AppStream set;
* the real Tauri/WebKitGTK window - `capture-app-window.sh`, which covers
  whatever page the window is showing;
* `describe-capture.py`, which turns any of those PNGs into text, so a layout can
  be checked when images cannot be read at all.

Those lists have no reason to agree with `desktop/src/pageId.ts` except that
someone maintains them, which is exactly how a page ships uncaptured and nobody
notices. This gate makes the agreement a build failure:

* every `PageId` must be captured by both browser paths;
* neither list may name a page that does not exist;
* every capture must have its shipped file on disk.

It needs no server and no browser, so it lives in `check-all.sh`.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def page_ids(root: Path) -> list[str]:
    """The union members of `PageId`, which is what the router can render."""
    source = read(root / "desktop/src/pageId.ts")
    union = re.search(r"export type PageId\s*=\s*(.*?);", source, re.S)
    if not union:
        return []
    return re.findall(r'["\']([a-z][a-z0-9_-]*)["\']', union.group(1))


def shipped_shots(root: Path) -> list[tuple[str, str]]:
    """`[shipped_file, harness_view, ...]` rows from the AppStream capture."""
    source = read(root / "scripts/capture-screenshots.mjs")
    body = re.search(r"const shots = \[(.*?)\n\];", source, re.S)
    if not body:
        return []
    return [
        (file, view)
        for file, view in re.findall(r'\["([a-z0-9_]+)",\s*"([a-z0-9_-]+)"', body.group(1))
    ]


def browser_views(root: Path) -> list[str]:
    """The view list the review capture walks."""
    source = read(root / "scripts/capture-browser.mjs")
    body = re.search(r"const views = \[(.*?)\];", source, re.S)
    if not body:
        return []
    return re.findall(r'["\']([a-z][a-z0-9_-]*)["\']', body.group(1))


NETWORK_FIELDS = ("status", "captured_at", "scope", "sockets")


def harness_mock_failures(root: Path) -> list[str]:
    """The review harness must return a snapshot the page accepts.

    A mock missing `scope` is not a smaller snapshot: `snapshotFrom` in
    `Network.tsx` rejects it, the page shows "Could not load network
    connections", and the review capture ships an error card for a page that
    works. That is how this guard was found, so the fields the page tests are
    named here instead of being left to whoever edits the mock next.
    """
    source = read(root / "desktop/visual-harness.html")
    block = re.search(r'if \(a === "network\.snapshot"\) return \{(.*?)\n\s*\};', source, re.S)
    if not block:
        return ["desktop/visual-harness.html no longer mocks network.snapshot"]
    body = block.group(1)
    missing = [field for field in NETWORK_FIELDS if not re.search(rf"\b{field}\s*:", body)]
    return [
        f"the visual-harness network.snapshot mock omits '{field}'; the page rejects "
        "the snapshot and renders its retry error instead"
        for field in missing
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    root: Path = args.root

    failures: list[str] = []
    pages = page_ids(root)
    shots = shipped_shots(root)
    review = browser_views(root)

    if not pages:
        failures.append("desktop/src/pageId.ts no longer declares a PageId union")
    if not shots:
        failures.append("scripts/capture-screenshots.mjs no longer declares its shots list")
    if not review:
        failures.append("scripts/capture-browser.mjs no longer declares its views list")
    failures.extend(harness_mock_failures(root))
    if failures:
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    known = set(pages)
    for label, views in (("capture-screenshots.mjs", [view for _, view in shots]),
                         ("capture-browser.mjs", review)):
        unknown = sorted(set(views) - known)
        for view in unknown:
            failures.append(f"{label} captures '{view}', which is not a PageId")
        missing = [page for page in pages if page not in views]
        for page in missing:
            failures.append(
                f"the '{page}' page has no capture in {label}; a page that ships "
                "uncaptured is a page nobody looked at"
            )

    captured = {view for _, view in shots}
    for page in pages:
        if page not in captured:
            failures.append(f"the '{page}' page has no shipped screenshot")
    for file, _ in shots:
        if not (root / "screenshots" / f"{file}-2026-12e.png").is_file():
            failures.append(f"screenshots/{file}-2026-12e.png is declared but not shipped")

    if failures:
        print("Capture coverage failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(
        f"Capture coverage OK: {len(pages)} page(s) captured by both browser paths, "
        f"{len(shots)} shipped shot(s), every file present, network mock complete"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
