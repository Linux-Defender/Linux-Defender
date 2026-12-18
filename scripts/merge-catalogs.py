#!/usr/bin/env python3
"""Regenerate the POT and merge it into all active catalogs safely.

Runs `update-pot.sh`, `msgmerge` for every po/LINGUAS locale, and fills every
empty msgstr entry with the English source as fallback (the documented
first-pass convention in docs/translations/README.md): the messages the
template did not have before, plus the ones this merge left without a
translation because their source text changed. Existing translations are never
overwritten. Verify with check-translations.sh after.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PO = ROOT / "po"


def unquote(value: str) -> str:
    """Decode the PO/C escape sequences that can appear in msgids."""
    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    result: list[str] = []
    index = 0
    while index < len(value):
        if value[index] == "\\" and index + 1 < len(value) and value[index + 1] in escapes:
            result.append(escapes[value[index + 1]])
            index += 2
        else:
            result.append(value[index])
            index += 1
    return "".join(result)


def quoted(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
    )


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
    return msgids_of_text(path.read_text(encoding="utf-8"))


def msgids_of_text(text: str) -> set[str]:
    """Every message id in a catalog, as a msgattrib dump prints it."""
    result: set[str] = set()
    for block in blocks(text):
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


def keyword_value(lines: list[str], index: int, keyword: str) -> str:
    """Read a quoted keyword value, including its continuation lines."""
    head = lines[index]
    parts = [] if head in (keyword, f'{keyword} ""') else [head[len(keyword) + 1 :].strip('"')]
    cursor = index + 1
    while cursor < len(lines) and lines[cursor].startswith('"'):
        parts.append(lines[cursor].strip('"'))
        cursor += 1
    return unquote("".join(parts))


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
            if lines[end].startswith("msgid_plural"):
                plural = keyword_value(lines, end, "msgid_plural")
            end += 1
        if msgid in targets and end < len(lines):
            if lines[end].startswith("msgstr["):
                # Every plural form needs its own slot; collapsing them into a
                # single msgstr would produce an invalid catalog. Measure the
                # whole region first: a slot that wraps onto continuation lines
                # already holds a translation (English ones often begin with a
                # newline), and rewriting only its first line would duplicate
                # text and break msgfmt.
                region_end = end
                while region_end < len(lines) and (
                    lines[region_end].startswith("msgstr")
                    or lines[region_end].startswith('"')
                ):
                    region_end += 1
                slots = [n for n in range(end, region_end) if lines[n].startswith("msgstr[")]
                unwrapped = region_end - end == len(slots)
                if slots and unwrapped and all(lines[n].endswith('""') for n in slots):
                    for n in slots:
                        form = int(re.match(r"msgstr\[(\d+)\]", lines[n]).group(1))
                        text = msgid if form == 0 else (plural or msgid)
                        slot = lines[n][: lines[n].index(" ")]
                        lines[n] = f'{slot} "{quoted(text)}"'
                    filled += 1
            elif lines[end] == 'msgstr ""' and (
                end + 1 >= len(lines) or not lines[end + 1].startswith('"')
            ):
                lines[end] = f'msgstr "{quoted(msgid)}"'
                filled += 1
        index = end + 1
    return "\n".join(lines), filled


def msgmerge(catalog: Path) -> bool:
    """Merge the template into one catalog, reporting diagnostics in CI form."""
    result = subprocess.run(
        ["msgmerge", "--update", "--no-fuzzy-matching", str(catalog), "po/linux-defender.pot"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        print(f"::error::msgmerge failed for {catalog.relative_to(ROOT)}")
        return False
    return True


def untranslated(catalog: Path) -> set[str]:
    """Message ids the catalog still has no translation for."""
    result = subprocess.run(
        ["msgattrib", "--untranslated", str(catalog)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return set()
    return msgids_of_text(result.stdout)


def main() -> int:
    """Regenerate the template, merge it into every catalog, fill the gaps.

    Only entries that have no translation are filled with the English fallback:
    the messages this template did not have before, and the ones the merge
    emptied because their source text changed. A reviewed translation is never
    overwritten.
    """
    previous = PO / "linux-defender.pot"
    known = msgids(previous) if previous.exists() else set()
    subprocess.run(["bash", "scripts/update-pot.sh"], cwd=ROOT, check=True)
    new = msgids(PO / "linux-defender.pot") - known

    linguas = [line.strip() for line in (PO / "LINGUAS").read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.strip().startswith("#")]
    draft_path = PO / "DRAFT_LINGUAS"
    drafts = {
        line.strip()
        for line in (draft_path.read_text(encoding="utf-8").splitlines() if draft_path.exists() else [])
        if line.strip() and not line.strip().startswith("#")
    }
    if missing := [locale for locale in linguas if not (PO / f"{locale}.po").exists()]:
        print(f"::error::po/LINGUAS lists catalogs that do not exist: {', '.join(missing)}")
        return 1
    # The source-language catalog is compiled for English but is not in
    # LINGUAS (Weblate's add-on drops it), so it needs the same merge to stay
    # byte-for-byte complete rather than leaving new messages untranslated.
    catalogs = [PO / f"{locale}.po" for locale in linguas]
    source = PO / "en.po"
    if source.exists():
        catalogs.append(source)
    filled_total = 0
    all_messages = msgids(PO / "linux-defender.pot")
    for catalog in catalogs:
        # `msgmerge --update` drops fuzzy marks, so a message whose source text
        # changed would otherwise land empty and slip past the `new` set. The
        # entries this merge leaves without a translation are this run's too.
        if not msgmerge(catalog):
            return 1
        # A translation only gets the entries this run introduced or left
        # untranslated; the source catalog must never keep an empty message,
        # because English is its own translation.
        if catalog == source:
            wanted = all_messages
        elif catalog.stem in drafts:
            # Draft catalogs are intentionally partial. Never fill their gaps
            # with English, including new messages; msgmerge leaves them empty
            # so the draft's translated count stays honest.
            wanted = set()
        else:
            wanted = new | untranslated(catalog)
        if not wanted:
            continue
        updated, filled = fill_empty_entries(catalog.read_text(encoding="utf-8"), wanted)
        catalog.write_text(updated, encoding="utf-8")
        filled_total += filled
    print(f"Merged the template into {len(linguas)} translations and the source catalog; "
          f"{len(new)} new message(s), {filled_total} empty slot(s) filled with the English fallback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
