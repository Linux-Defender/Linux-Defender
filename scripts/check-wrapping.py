#!/usr/bin/env python3
"""Keep long translations inside the window instead of splitting or clipping.

German is the usual test: "Niedrig" once split mid-word in a badge, and
"Aktualisierungsdienst" covered the title next to it (upstream PR #547).
Two rules are enough to keep that from coming back, and both are cheap to
check on the stylesheet alone:

1. Text the user reads may break between words, but `overflow-wrap: anywhere`
   splits a word that still fits on its own line, so only paths, terminals and
   other machine strings may use it.
2. Headers must wrap, so actions move below a long title instead of squeezing
   the title or running past the window.

Exit 1 on any violation, printing the offending selector.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The tests point this at a fixture stylesheet.
STYLESHEET = Path(os.environ.get("WRAPPING_CSS", ROOT / "desktop/src/styles.css"))

# Selectors whose content is a machine string (a path, a terminal, a hash): a
# long one has no spaces to wrap at, so breaking inside it is correct.
MACHINE_STRINGS = (
    "path",
    "terminal",
    "command",
    "hash",
    "pre",
    "code",
    "signature",
    "fingerprint",
    "url",
    "log",
)

# Machine strings, plus the two prose rules that deliberately never split a
# word that fits (they are the fix, not a violation).
ALLOWED_ANYWHERE = re.compile(r"(break-word|min-content|max-content)")


def blocks(text: str) -> list[tuple[str, str]]:
    """Return every (selector, body) pair, nested media rules included."""
    # Comments may contain braces ("changes {count} files"), which would
    # otherwise be read as rule boundaries.
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    found: list[tuple[str, str]] = []
    depth = 0
    start = 0
    selector = ""
    for match in re.finditer(r"[{}]", text):
        if match.group() == "{":
            if depth == 0:
                selector = text[start : match.start()].strip()
                body_start = match.end()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                found.append((selector, text[body_start : match.start()]))
                start = match.end()
    return found


def selectors_without_machine_strings(selector: str) -> bool:
    words = re.findall(r"[a-zA-Z][a-zA-Z-]*", selector.replace("-", " ").lower())
    return not any(any(part in word for part in MACHINE_STRINGS) for word in words)


def main() -> int:
    text = STYLESHEET.read_text(encoding="utf-8")
    failures: list[str] = []

    for selector, body in blocks(text):
        if "overflow-wrap: anywhere" not in body:
            continue
        if ALLOWED_ANYWHERE.search(selector):
            continue
        if not selectors_without_machine_strings(selector):
            continue
        failures.append(f"{selector}: user-facing text uses overflow-wrap: anywhere (use break-word)")

    for required in (".page-header", ".section-header"):
        # Selectors are comma-separated and each may carry a child part.
        bodies = [
            body
            for selector, body in blocks(text)
            for part in selector.split(",")
            if part.strip().split(">")[0].strip() == required
        ]
        if not any("flex-wrap: wrap" in body for body in bodies):
            failures.append(f"{required}: must wrap so a long translated title cannot overflow")

    if failures:
        print("Wrapping failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Text wrapping OK: user text breaks between words, headers wrap")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
