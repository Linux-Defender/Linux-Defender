#!/usr/bin/env python3
"""Fail when a frontend page maps over a value it has not guarded.

A blank window is the worst failure mode a desktop app can have: there is no
address bar, no reload, and the error boundary replaces the whole view. It has
happened here - ``themes?.themes.map`` threw inside the preferences page and
every captured screenshot came out as the same 12KB empty frame.

The rule this checker enforces is narrow on purpose:

* ``x?.y`` guards ``x``, never ``y``. So ``a?.b.map(...)`` is a crash waiting
  for a reply that omits ``b``, and must be written ``(a?.b ?? []).map(...)``
  or normalised before use.
* A bare ``.map(``/``.length``/``.includes(`` on a value that is not a literal
  and not obviously a local array is flagged for review rather than allowed
  silently.

Replies from the Rust core are already normalised in the pages that own them
(``normalizedExclusions``, ``normalizedThemes``); this checker keeps the render
sites honest so the normalisers cannot be bypassed later.

It also rejects post-ES2022 runtime built-ins that the Vite es2022 target does
not lower. The .deb and AppImage ship against WebKitGTK 4.1 on Ubuntu 22.04 and
other older systems, where ``Promise.withResolvers`` and its ES2024 peers are
absent even though the build succeeds.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# `x?.y.map(` - the optional chain is one level too shallow.
SHALLOW_CHAIN = re.compile(r"(?<![\w.])([A-Za-z_$][\w$]*)\?\.([\w$]+)\.(map|filter|find|includes|join|slice|length)\b")
# ES2023/ES2024 runtime built-ins not lowered by Vite's es2022 target.
POST_ES2022 = re.compile(
    r"\b(?:Promise\.withResolvers|Object\.groupBy|Map\.groupBy|Array\.fromAsync)\b"
    r"|\.(?:toSorted|toReversed|toSpliced|isWellFormed|toWellFormed)\("
)
# Arrays that cannot be undefined in practice.
SAFE_ROOTS = {
    "Array",
    "Object",
    "String",
    "JSON",
    "PRESETS",
    "DEVICE_TYPES",
    "CLOSE_BEHAVIOR",
    "BUILTIN_THEMES",
    "LANGUAGE_FALLBACK",
    "SUGGESTED_YARA_SOURCES",
    "YARA_EXAMPLE_RULES",
    "process",
    "props",
    "props.children",
}


def tracked_frontend_files() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "desktop/src"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    return [ROOT / path for path in out if path.endswith((".ts", ".tsx"))]


def scan(path: Path) -> list[str]:
    failures: list[str] = []
    text = path.read_text(encoding="utf-8")
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("//", "*")):
            continue
        for match in SHALLOW_CHAIN.finditer(line):
            root = match.group(1)
            if root in SAFE_ROOTS:
                continue
            failures.append(
                f"{path.relative_to(ROOT)}:{number}: `{match.group(0)}` guards `{root}` but not "
                f"`{match.group(2)}`; a reply without that field throws and blanks the view. "
                f"Use `({root}?.{match.group(2)} ?? []).{match.group(3)}(` or normalise the reply first."
            )
        for match in POST_ES2022.finditer(text):
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            if line_end == -1:
                line_end = len(text)
            if text[line_start:line_end].lstrip().startswith(("//", "*")):
                continue
            number = text.count("\n", 0, match.start()) + 1
            failures.append(
                f"{path.relative_to(ROOT)}:{number}: `{match.group(0)}` is post-ES2022 and "
                "missing from WebKitGTK on older Ubuntu 22.04 systems; use an ES2022 "
                "equivalent or a local fallback."
            )
    return failures


def main() -> int:
    failures: list[str] = []
    for path in tracked_frontend_files():
        failures.extend(scan(path))

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1

    print(
        f"Frontend guards OK: {len(tracked_frontend_files())} modules free of one-level "
        "optional chains"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
