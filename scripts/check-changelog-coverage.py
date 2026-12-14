#!/usr/bin/env python3
"""Fail when a ledger round in HISTORY.md names no entry in CHANGELOG.md.

Every round of work is written down twice for two readers: the ledger records
how a defect was found and proven, and the changelog tells whoever installs
the next release what changed. The ledger is the one an assistant maintains,
so the changelog is the one that gets forgotten - ten user-facing fixes and an
accessibility change once sat in the ledger alone, and a release cut from
[Unreleased] would have shipped them silently.

A round counts as covered when a changelog bullet names one of its identifiers:
a backticked file, function, constant or command from the round's heading and
body. The comparison is deliberately generous about *which* identifier, and
strict about the bar itself: a round with nothing user-facing to say records
that in its heading ("keeping the trees equal", "no user-facing change") and is
exempt, which is a decision a person writes down rather than one the gate
infers from the prose.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "docs/revival/ledger/HISTORY.md"
CHANGELOG = ROOT / "CHANGELOG.md"

# A round heading that says it changed nothing a user can see, or names a
# standing section of the ledger rather than a round of work. Matched against
# the heading only, so a round cannot silence the gate from its body text.
INTERNAL = re.compile(
    r"\bno user-facing change\b|\bkeeping the trees? equal\b|\bkeeping the "
    r"trees? honest\b|\bbookkeeping\b"
    r"|^ClamUI latest-source|^What the project now contains|^Next work, in order"
    r"|^Consolidated revival-chat requirement ledger",
    re.IGNORECASE,
)

# Identifiers worth matching: backticked spans, and the paths/functions that
# appear in a heading outside backticks.
IDENTIFIER = re.compile(r"`([^`\n]{3,80})`")
HEADING = re.compile(r"^## (?P<date>(?:\d{4}-\d{2}-\d{2}|\d{4}-\d{2}-\d{2}\S*)?) ?(?P<title>.*)$", re.MULTILINE)


def rounds(text: str) -> list[tuple[str, str, str]]:
    """Return (heading, title, body) for each round, newest first."""
    heads = list(HEADING.finditer(text))
    out = []
    for index, match in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
        body = text[match.end():end]
        out.append((match.group(0), match.group("title"), body))
    return out


def identifiers(title: str, body: str) -> set[str]:
    # A round may be a list of claims or a short prose paragraph; either way the
    # backticked spans are the file, function or command it is about. Strictly
    # longer than three characters, so an empty span or `x` never matches.
    found = {m.group(1).strip() for m in IDENTIFIER.finditer(body)}
    found |= {m.group(1).strip() for m in IDENTIFIER.finditer(title)}
    return {item for item in found if len(item) >= 4}


def main() -> int:
    if not HISTORY.exists() or not CHANGELOG.exists():
        print("changelog coverage: HISTORY.md or CHANGELOG.md is missing", file=sys.stderr)
        return 1
    history = HISTORY.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")

    uncovered: list[str] = []
    for heading, title, body in rounds(history):
        if INTERNAL.search(title):
            continue
        wanted = identifiers(title, body)
        if not wanted:
            uncovered.append(f"{heading} (names nothing to match on)")
            continue
        if not any(item in changelog for item in wanted):
            uncovered.append(heading)

    if uncovered:
        print(
            "Ledger rounds with no CHANGELOG.md entry "
            "(name one of their files, functions or commands in the round, "
            "or say in the heading that nothing user-facing changed):",
            file=sys.stderr,
        )
        for heading in uncovered:
            print(f"  {heading}", file=sys.stderr)
        print(f"{len(uncovered)} uncovered round(s)", file=sys.stderr)
        return 1

    total = len(rounds(history))
    print(f"Changelog coverage OK: {total} ledger round(s) traced to the changelog")
    return 0


if __name__ == "__main__":
    sys.exit(main())
