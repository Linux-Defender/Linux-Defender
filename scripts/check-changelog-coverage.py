#!/usr/bin/env python3
"""Fail when a ledger round in HISTORY.md names no entry in CHANGELOG.md,
or when the Unreleased changelog loses its clean single-section shape.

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
HISTORY = ROOT / "docs/ledger/HISTORY.md"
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
UNRELEASED = re.compile(r"^## \[Unreleased\].*$", re.MULTILINE)
SECTION = re.compile(r"^### (.+?)\s*$", re.MULTILINE)
NEXT_VERSION = re.compile(r"^## \[", re.MULTILINE)


def unreleased_problems(changelog: str) -> list[str]:
    """Check that [Unreleased] has one heading per section and no repeat bullets.

    During refinement the top section grew three ``### Added`` blocks and two
    ``### Fixed`` blocks, with one fix written twice. A reader could not tell
    which list was current, and an entry could quietly disappear into a copy.
    """
    match = UNRELEASED.search(changelog)
    if not match:
        return ["CHANGELOG.md has no [Unreleased] section"]
    following = NEXT_VERSION.search(changelog, match.end())
    body = changelog[match.end(): following.start() if following else len(changelog)]
    # A release commit closes the old section into its version and leaves an
    # empty [Unreleased] for the next cycle (RELEASING.md step 0). Emptiness is
    # the only non-structured shape allowed; half-written notes still fail.
    if not body.strip():
        return []
    headings = [h.strip() for h in SECTION.findall(body)]
    problems: list[str] = []
    if not headings:
        problems.append("CHANGELOG.md [Unreleased] has no ### section headings")
    duplicates = sorted({name for name in headings if headings.count(name) > 1})
    for name in duplicates:
        problems.append(f"CHANGELOG.md [Unreleased] repeats the ### {name} heading")
    bullets: list[str] = []
    current: list[str] = []
    for line in body.splitlines():
        if line.startswith("- "):
            if current:
                bullets.append("\n".join(current))
            current = [line]
        elif line.startswith("  ") and current:
            current.append(line)
        elif line.strip() == "" or line.startswith(("### ", "## ")):
            if current:
                bullets.append("\n".join(current))
                current = []
    if current:
        bullets.append("\n".join(current))
    if not bullets:
        problems.append("CHANGELOG.md [Unreleased] has no bullets")
    normalized = [re.sub(r"\s+", " ", bullet).strip() for bullet in bullets]
    seen: set[str] = set()
    for bullet in normalized:
        if bullet in seen:
            problems.append(f"CHANGELOG.md [Unreleased] repeats a bullet: {bullet[:80]}")
            continue
        seen.add(bullet)
    firsts: dict[str, str] = {}
    for bullet in normalized:
        sentence = re.match(r"(.*?[.!?])(?:\s|$)", bullet)
        key = (sentence.group(1) if sentence else bullet[:120]).lower().strip()
        if len(key) < 24:
            continue
        if key in firsts:
            problems.append(
                f"CHANGELOG.md [Unreleased] repeats an opening sentence: {bullet[:80]}"
            )
        else:
            firsts[key] = bullet
    return problems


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

    shape = unreleased_problems(changelog)
    if shape:
        print("Changelog shape problems:", file=sys.stderr)
        for problem in shape:
            print(f"  {problem}", file=sys.stderr)
        return 1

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
    print(
        f"Changelog coverage OK: {total} ledger round(s) traced to the changelog; "
        "[Unreleased] has one heading per section and no repeated bullets"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
