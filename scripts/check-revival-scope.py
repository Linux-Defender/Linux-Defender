#!/usr/bin/env python3
"""Fail when `docs/revival/` stops being only the ClamTk line.

The owner asked, twice, that the revival folder hold the *dead* projects we came
from - ClamTk - and nothing else. Twice it drifted anyway: a parity matrix, a
rebrand audit, a host setup guide and a 352K ledger of request proof all
accumulated there, because "revival" reads like "everything about the work".
Release records were the last thing to leave: they answer "is it ready to ship",
which is about shipping, not about the dead line.

A paragraph saying so was evidently not enough, so this is the paragraph as a
check. `docs/revival/` may hold exactly:

  README.md            the folder index
  clamtk/**            the abandoned line it came from

Anything about a *live* project belongs in `docs/clamui-fork/` or
`docs/upstream/`; anything about *how the work went* belongs in `docs/ledger/`;
contributor operations belong in `docs/documentation/`. Adding a folder here
means amending this list in the same commit, on purpose, with a reason.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIVAL = ROOT / "docs/revival"

# Every path under docs/revival/ that is allowed to exist. A new entry here is
# a deliberate decision, which is the whole point of the guard.
ALLOWED_FILES = {
    "README.md",
    "clamtk/README.md",
    "clamtk/ISSUES.md",
    "clamtk/RESEARCH.md",
}
ALLOWED_DIRS = {"clamtk"}

# The folders that own everything this one does not. A reader who lands here by
# mistake must be able to leave, so the index has to link every one of them.
# "Revival" reads like "all the work"; these are what stop that reading.
EXITS = ("../clamui-fork/README.md", "../upstream/README.md", "../ledger/README.md", "../release/README.md")


def main() -> int:
    failures: list[str] = []

    if not REVIVAL.is_dir():
        print("Revival scope FAILED: docs/revival/ is missing")
        return 1

    for path in sorted(REVIVAL.rglob("*")):
        rel = path.relative_to(REVIVAL).as_posix()
        if path.is_dir():
            if rel not in ALLOWED_DIRS:
                failures.append(
                    f"docs/revival/{rel}/ is a folder this guard does not expect; "
                    "decide which folder owns it and add it to ALLOWED_DIRS on purpose"
                )
            continue
        if rel not in ALLOWED_FILES:
            failures.append(
                f"docs/revival/{rel} is not the ClamTk line; "
                "give it the folder that owns its kind of record"
            )

    for name in sorted(ALLOWED_FILES):
        if not (REVIVAL / name).is_file():
            failures.append(f"docs/revival/{name} is missing but this guard expects it")

    # The index must keep saying what the folder is for, and must point at the
    # folders that own everything else, so a reader cannot mistake it for a hub.
    index = REVIVAL / "README.md"
    if index.is_file():
        text = index.read_text(encoding="utf-8", errors="replace")
        head = "\n".join(text.splitlines()[:12]).lower()
        if "abandoned" not in head:
            failures.append("docs/revival/README.md no longer says the line is abandoned")
        for target in EXITS:
            if target not in text:
                failures.append(
                    f"docs/revival/README.md no longer links {target}; "
                    "a reader who lands here has no way to the folder that owns that record"
                )

    if failures:
        print("Revival scope FAILED:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1

    print(
        f"Revival scope OK: {len(ALLOWED_FILES)} records - the ClamTk line, "
        f"with exits to {len(EXITS)} owning folders"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
