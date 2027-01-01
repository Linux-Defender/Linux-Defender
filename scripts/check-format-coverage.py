#!/usr/bin/env python3
"""Fail when a master document drops one of the eight supported build formats.

A format mentioned as signed in SECURITY.md but absent from the installation
guide (or vice versa) makes the whole repository look inconsistent. This
checker keeps DEB, RPM, Arch helper, AppImage, Flatpak, Snap, AUR and Nix present in every
authoritative document and keeps their packaging directories/build workflows
wired, so a future edit cannot quietly half-document the matrix.

Nix ships through the flake at the repository root and the Arch Linux helper
ships through arch/. Both were added after the original seven-format guard, so
the count now tracks the formats that actually ship.
"""
from __future__ import annotations

import re

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMATS = ("deb", "rpm", "arch", "appimage", "flatpak", "snap", "aur", "nix")

MASTER_DOCS = (
    "AGENTS.md",
    "README.md",
    "SECURITY.md",
    "RELEASE_NOTES.md",
    "website/src/content/docs/docs/installation.md",
    "website/src/content/docs/docs/getting-started.md",
    "website/src/content/docs/docs/download.md",
    "website/src/content/docs/docs/contributing/development.md",
    "website/src/content/docs/docs/contributing/security.md",
    "website/src/content/docs/docs/contributing/signing.md",
    "website/src/content/docs/docs/guides/faq.md",
    "website/src/content/docs/docs/guides/history.md",
    "website/src/content/docs/docs/reference/desktop-integrations.md",
    "website/src/content/docs/docs/troubleshooting.md",
    "docs/clamui-fork/STATUS.md",
)

# Documents that describe the formats without listing every one of them. They are
# held to the count rule only: a sentence saying "all six formats" is wrong
# wherever it appears, but an index line is not required to name each format.
COUNT_ONLY_DOCS = ("docs/documentation/SCRIPTS.md",)

PACKAGING = {
    "deb": "debian/",
    "rpm": "rpm/",
    "arch": "arch/",
    "appimage": "appimage/",
    "flatpak": "flathub/",
    "snap": "snap/",
    "aur": "arch/aur/",
    "nix": "nix/",
}


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []
    for rel, names_required in [
        *((doc, True) for doc in MASTER_DOCS),
        *((doc, False) for doc in COUNT_ONLY_DOCS),
    ]:
        path = root / rel
        if not path.exists():
            failures.append(f"master document {rel} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        aliases = {"deb": ("DEB", "Debian"), "rpm": ("RPM",), "arch": ("Arch helper", "Arch Linux helper"), "appimage": ("AppImage",),
                   "flatpak": ("Flatpak",), "snap": ("Snap",), "aur": ("AUR",),
                   "nix": ("Nix", "NixOS", "flake")}
        missing = [
            fmt
            for fmt in FORMATS
            if not any(re.search(rf"\b{re.escape(alias)}s?\b", text, re.IGNORECASE)
                       for alias in aliases[fmt])
        ]
        if missing and names_required:
            failures.append(f"{rel} does not mention: {', '.join(missing)}")
        # Naming every format is not enough: a sentence that counts them can still
        # say "all six" while listing seven, which is what download.md did. Any
        # spelled-out count immediately before a format word must match the
        # number of formats the list actually holds.
        for match in re.finditer(
            r"\b(?:all\s+|the\s+|across\s+)?(six|seven|five|four|eight)(?:\*\*)?\s+"
            r"(?:(?:app|package|supported|installable)\s+)?formats?\b",
            text,
            re.IGNORECASE,
        ):
            word = match.group(1).lower()
            count = {"four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}[word]
            # "six app formats" counts the GUI formats only (the other two are
            # helper-only: RPM and Arch helper), so it is a subset claim.
            if re.search(r"\bapp\b", match.group(0), re.IGNORECASE):
                continue
            if count != len(FORMATS):
                failures.append(
                    f"{rel} says \"{match.group(0).strip()}\" but {len(FORMATS)} formats ship"
                )
        # Six of the eight formats install the GUI; RPM and the Arch helper
        # package are helper-only. A sentence that says seven paths install the app shipped in
        # getting-started.md while every count check looked only at the word
        # "formats".
        for match in re.finditer(
            r"\b(six|seven|five|four|eight)\b[^.;\n]{0,30}?\bof them\b"
            r"[^.;\n]{0,50}?\b(?:app|apps|application|applications)\b",
            text,
            re.IGNORECASE,
        ):
            word = match.group(1).lower()
            count = {"four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}[word]
            if count != 6:
                failures.append(
                    f"{rel} says \"{match.group(0).strip()}\" but 6 app packages ship "
                    f"(the other two formats are the helper-only RPM and Arch helper)"
                )
        for match in re.finditer(
            r"\b(six|seven|five|four|eight)\s+app\s+(?:packages?|formats?|paths?)\b",
            text,
            re.IGNORECASE,
        ):
            count = {"four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}[match.group(1).lower()]
            if count != 6:
                failures.append(
                    f"{rel} says \"{match.group(0).strip()}\" but 6 app packages ship"
                )

    for fmt, directory in PACKAGING.items():
        if not (root / directory).is_dir():
            failures.append(f"packaging directory {directory} for {fmt} is missing")

    integration_docs = (
        "README.md",
        "website/src/content/docs/docs/troubleshooting.md",
    )
    for rel in integration_docs:
        path = root / rel
        if not path.exists():
            failures.append(f"integration note {rel} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        if "Configure Integration" not in text:
            failures.append(f"{rel} lost the Configure Integration note")
            continue
        if "AppImage" not in text.split("Configure Integration", 1)[1][:600]:
            failures.append(f"{rel} integration note omits AppImage staging")

    release = root / "RELEASE_NOTES.md"
    if release.exists():
        text = release.read_text(encoding="utf-8").lower()
        for phrase in ("signed", "built and verified by ci", "source recipes"):
            if phrase not in text:
                failures.append(f"RELEASE_NOTES.md lost the {phrase!r} distribution distinction")

    return failures


def main() -> int:
    failures = check()
    if failures:
        print("Format coverage failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(f"Format coverage OK: all {len(FORMATS)} formats documented and packaged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
