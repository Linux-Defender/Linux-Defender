#!/usr/bin/env python3
"""Fail when shipped site or docs copy drifts on release status or store claims.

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
SEARCH = [
    ROOT / "website/src",
    ROOT / "docs",
    ROOT / "README.md",
    ROOT / "SECURITY.md",
    ROOT / "CHANGELOG.md",
    ROOT / "RELEASE_NOTES.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "RELEASING.md",
    ROOT / "DESIGN.md",
]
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

# Positive store-listing claims. Negated statements ("no Flathub listing is
# published", "not submitted to the AUR") are allowed and checked below.
STORE_CLAIMS = [
    r"available on (?:the )?flathub",
    r"published on (?:the )?flathub",
    r"flathub listing is (?:live|available|published)",
    r"available on (?:the )?snap store",
    r"published on (?:the )?snap store",
    r"snap store (?:listing|publication) is (?:live|available|published)",
    r"available on (?:the )?aur\b",
    r"published on (?:the )?aur\b",
    r"aur package is (?:live|available|published)",
]

STALE_SIGNING = [
    r"the release bundles are not gpg-signed",
    r"the bundles are not gpg-signed, so verify the checksum",
    r"flatpak bundles are checksum-verified and installed with\s+flatpak; they are not gpg-signed release assets",
]

RELEASE_NOTES = ROOT / "RELEASE_NOTES.md"
NOTES_DIR = Path("docs/release")
SELF_REFERENCES = [
    r"latest published release,\s*following\s+`?v?([0-9]+\.[0-9]+\.[0-9]+)`?",
    r"on top of (?:the )?signed\s+`?v?([0-9]+\.[0-9]+\.[0-9]+)`?",
    r"on top of\s+`?v?([0-9]+\.[0-9]+\.[0-9]+)`?",
]


def negated(text: str, start: int) -> bool:
    window = text[max(0, start - 48):start]
    return bool(re.search(r"\b(?:no|not|never|neither|without|none)\b[^.;]{0,36}$", window))


def release_notes_problems() -> list[str]:
    problems: list[str] = []
    notes_files = [RELEASE_NOTES]
    notes_dir = ROOT / NOTES_DIR
    if notes_dir.is_dir():
        notes_files.extend(sorted(notes_dir.glob("NOTES-*.md")))
    for path in notes_files:
        if not path.is_file():
            continue
        try:
            label = str(path.relative_to(ROOT))
        except ValueError:
            label = path.name
        text = path.read_text(encoding="utf-8", errors="ignore")
        headline = re.search(r"^#?\s*Linux Defender ([0-9]+\.[0-9]+\.[0-9]+)", text, re.M)
        if not headline:
            if path == RELEASE_NOTES:
                problems.append(f"{label} has no Linux Defender version headline")
            continue
        version = headline.group(1)
        for pattern in SELF_REFERENCES:
            for match in re.finditer(pattern, text, re.I):
                if match.group(1) == version:
                    line = text[: match.start()].count("\n") + 1
                    problems.append(
                        f"{label}:{line}: \"{match.group(0)}\" references its own version {version}"
                    )
    return problems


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
        for pattern in STORE_CLAIMS:
            for match in re.finditer(pattern, text):
                if negated(text, match.start()):
                    continue
                line = text[: match.start()].count("\n") + 1
                problems.append(
                    str(path.relative_to(ROOT)) + ":" + str(line) + ": unverified store claim: " + match.group(0)
                )
        for pattern in STALE_SIGNING:
            for match in re.finditer(pattern, text):
                line = text[: match.start()].count("\n") + 1
                problems.append(
                    str(path.relative_to(ROOT)) + ":" + str(line) + ": stale signing claim: " + match.group(0)
                )
    problems.extend(release_notes_problems())
    if problems:
        print("Release copy problems:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1
    print("Release copy OK: no unfinished-product or self-referential release copy")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
