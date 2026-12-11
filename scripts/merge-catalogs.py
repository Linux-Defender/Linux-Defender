#!/usr/bin/env python3
"""Regenerate the POT and merge it into all active catalogs safely.

Runs `update-pot.sh`, `msgmerge` for every po/LINGUAS locale, and fills only
newly added empty msgstr entries with the English source as fallback (the
documented first-pass convention in docs/translations/README.md). Existing
translations are never overwritten. Verify with check-translations.sh after.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PO = ROOT / "po"


def unquote(value: str) -> str:
    return value.replace('\\"', '"').replace("\\\\", "\\")


def quoted(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def blocks(text: str) -> list[str]:
    """Split a catalog on blank lines, tolerating indented continuation lines.

    `str.split("\\n\\n")` alone mis-counts a catalog that wraps a long
    `msgstr` onto an indented continuation line, because the wrap is not a real
    block boundary. Re-join any chunk whose first line is not a keyword line.
    """
    merged: list[str] = []
    for chunk in text.split("\n\n"):
        if merged and chunk and not re.match(r"^(#|msgid|msgstr|msgctxt|\"|$)", chunk):
            merged[-1] = f"{merged[-1]}\n\n{chunk}"
        else:
            merged.append(chunk)
    return merged


def msgids(path: Path) -> set[str]:
    result: set[str] = set()
    for block in blocks(path.read_text(encoding="utf-8")):
        lines = block.splitlines()
        for index, line in enumerate(lines):
            if not line.startswith("msgid "):
                continue
            parts = [] if line == 'msgid ""' else [re.match(r'msgid "(.*)"$', line).group(1)]
            cursor = index + 1
            while cursor < len(lines) and lines[cursor].startswith('"'):
                parts.append(re.match(r'"(.*)"$', lines[cursor]).group(1))
                cursor += 1
            result.add(unquote("".join(parts)))
            break
    return result


def fill_empty_entries(text: str, targets: set[str]) -> tuple[str, int]:
    """Give each still-empty `targets` entry the English source as fallback.

    Only the msgstr line itself is rewritten; every other byte msgmerge
    produced (headers, references, ordering, obsolete `#~` history) is left
    untouched, so a long wrapped msgstr can never be corrupted by block
    re-quoting.
    """
    lines = text.split("\n")
    filled = 0
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.startswith("msgid "):
            index += 1
            continue
        parts = [] if line in ("msgid", 'msgid ""') else [line[len("msgid "):].strip('"')]
        cursor = index + 1
        while cursor < len(lines) and lines[cursor].startswith('"'):
            parts.append(lines[cursor].strip('"'))
            cursor += 1
        msgid = unquote("".join(parts))
        end = cursor
        plural = None
        while end < len(lines) and not lines[end].startswith("msgstr"):
            if lines[end].startswith("msgid_plural "):
                plural = unquote(lines[end][len("msgid_plural "):].strip('"'))
            end += 1
        if msgid in targets and end < len(lines):
            if lines[end].startswith("msgstr["):
                # Every plural form needs its own slot; collapsing them into a
                # single msgstr would produce an invalid catalog.
                forms: list[int] = []
                stop = end
                while stop < len(lines) and re.match(r'msgstr\[(\d+)\] ', lines[stop]):
                    forms.append(int(re.match(r'msgstr\[(\d+)\] ', lines[stop]).group(1)))
                    stop += 1
                if forms and all(lines[n].endswith('""') for n in range(end, stop)):
                    for n in range(end, stop):
                        slot = lines[n][: lines[n].index(" ")]
                        lines[n] = f'{slot} "{quoted(plural or msgid)}"'
                    filled += 1
            elif lines[end] == 'msgstr ""':
                lines[end] = f'msgstr "{quoted(msgid)}"'
                filled += 1
        index = end + 1
    return "\n".join(lines), filled


def main() -> int:
    """Regenerate the template, merge it into every catalog, fill new failures.

    Only messages the template did not have before are filled with the English
    fallback: an entry that already existed keeps whatever the catalog has for
    it (translated, or empty because the project documents it as a pending
    fallback), so reviewed translations can never be overwritten.
    """
    previous = PO / "linux-defender.pot"
    known = msgids(previous) if previous.exists() else set()
    subprocess.run(["bash", "scripts/update-pot.sh"], cwd=ROOT, check=True)
    new = msgids(PO / "linux-defender.pot") - known

    linguas = [line.strip() for line in (PO / "LINGUAS").read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.strip().startswith("#")]
    if missing := [locale for locale in linguas if not (PO / f"{locale}.po").exists()]:
        print(f"::error::po/LINGUAS lists catalogs that do not exist: {', '.join(missing)}")
        return 1
    filled_total = 0
    for locale in linguas:
        catalog = PO / f"{locale}.po"
        subprocess.run(["msgmerge", "--update", "--no-fuzzy-matching", str(catalog), "po/linux-defender.pot"],
                       cwd=ROOT, check=True)
        if not new:
            continue
        updated, filled = fill_empty_entries(catalog.read_text(encoding="utf-8"), new)
        catalog.write_text(updated, encoding="utf-8")
        filled_total += filled
    print(f"Merged the template into {len(linguas)} catalogs; "
          f"{len(new)} new message(s), {filled_total} empty slot(s) filled with the English fallback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
