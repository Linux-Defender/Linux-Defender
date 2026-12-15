#!/usr/bin/env python3
"""Fail when shipped site or docs copy calls the released app unfinished.

The hero preview caption read "Illustration only; Linux Defender is still in
development." on the front page of a 0.7.6 release. It survived several
review passes because it is one quiet line, so it is now a gate rather than
something to remember. "In development" is allowed only where it describes
someone else's software (upstream skills, Lighthouse categories), which this
checker excludes by path.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Shipped, human-facing copy only. Upstream skill references and vendored
# tool output are not our claims about this product.
SEARCH = [ROOT / "website/src", ROOT / "docs", ROOT / "README.md"]
SKIP_PARTS = (
    "node_modules",
    "/dist/",
    "/.lighthouseci/",
    "/.astro/",
    # The ledger must be free to quote a sentence it recorded as wrong; the
    # revival records likewise quote the old claims they superseded.
    "/docs/ledger/",
    "/docs/revival/",
)

PATTERNS = [
    r"linux defender is (still |currently )?(in|under) development",
    r"linux defender .{0,20}work in progress",
    r"linux defender .{0,20}not production",
    r"illustration only",
]


def files() -> list[Path]:
    found: list[Path] = []
    for start in SEARCH:
        if start.is_file():
            found.append(start)
            continue
        for path in start.rglob("*"):
            if path.suffix not in {".md", ".mdx", ".astro", ".ts", ".tsx", ".json"}:
                continue
            text = str(path)
            if any(part in text for part in SKIP_PARTS):
                continue
            found.append(path)
    return found


def main() -> int:
    problems: list[str] = []
    for path in files():
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for pattern in PATTERNS:
            for match in re.finditer(pattern, text):
                line = text[: match.start()].count("\n") + 1
                problems.append(str(path.relative_to(ROOT)) + ":" + str(line) + ": " + match.group(0))
    if problems:
        print("Released product described as unfinished:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1
    print("Release copy OK: no page calls Linux Defender unfinished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
