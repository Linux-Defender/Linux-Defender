#!/usr/bin/env python3
"""Fail when the docs layout stops stating who owns what.

`docs/` is split by ownership: external research in `docs/upstream/`, revival
decisions and release evidence in `docs/revival/` (request proof in
`docs/ledger/`), the fork relationship in `docs/clamui-fork/`,
contributor operations in `docs/documentation/`, the translation workflow in
`docs/translations/`, and assistant tooling in `docs/ai-tooling/`. This guard
makes that contract executable:

1. every owning folder still has a `README.md`;
2. that index declares what it owns (its first lines name the owner);
3. `docs/README.md` links it;
4. `ai/skills/linux-defender-docs/SKILL.md` still teaches the same folders, so
   an assistant is told the same rule a human reads.

Together with check-doc-indexes.py (a document must be named by its index) this
is what stops a fact from being copied into two folders or hidden in a third.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SKILL = ROOT / "ai/skills/linux-defender-docs/SKILL.md"

# folder -> phrase its index must carry, so the owner is stated, not implied.
OWNERS = {
    "upstream": "external research",
    "revival": "revival decisions and release",
    "ledger": "request proof",
    "clamui-fork": "fork relationship",
    "documentation": "contributor",
    "translations": "translation",
    "ai-tooling": "assistant",
}


def main() -> int:
    failures: list[str] = []
    root_index = (DOCS / "README.md").read_text(encoding="utf-8", errors="replace")
    if not SKILL.is_file():
        failures.append("ai/skills/linux-defender-docs/SKILL.md is missing")
        skill_text = ""
    else:
        skill_text = SKILL.read_text(encoding="utf-8", errors="replace")

    for folder, phrase in OWNERS.items():
        index = DOCS / folder / "README.md"
        if not index.is_file():
            failures.append(f"docs/{folder}/README.md is missing")
            continue
        text = index.read_text(encoding="utf-8", errors="replace")
        header = "\n".join(text.splitlines()[:12]).lower()
        if phrase not in header:
            failures.append(
                f"docs/{folder}/README.md does not declare what it owns (expected {phrase!r} near the top)"
            )
        if f"{folder}/" not in root_index:
            failures.append(f"docs/README.md does not list the {folder}/ folder")
        if f"docs/{folder}/" not in skill_text:
            failures.append(f"the docs skill does not mention docs/{folder}/")

    # A folder index that never names the others is a dead end: someone who
    # lands there cannot find the record that owns the thing they actually want.
    # These pairs are deliberately NOT required, because a link would be noise:
    # upstream<->translations, upstream<-translations, revival->translations
    # (ClamTk's catalogs are dead), documentation<->umbrella rows. What must
    # hold is that every index can reach the decision, the proof, the fork
    # (only for indices describing a project), the build guide and the hub.
    MUST_REACH = {
        "upstream": ("revival", "ledger", "clamui-fork", "documentation", "ai-tooling"),
        "revival": ("ledger", "clamui-fork", "documentation", "ai-tooling"),
        "ledger": ("revival", "clamui-fork", "upstream", "documentation", "translations", "ai-tooling"),
        "clamui-fork": ("revival", "ledger", "upstream", "documentation", "translations", "ai-tooling"),
        "documentation": ("revival", "ledger", "clamui-fork", "upstream", "translations", "ai-tooling"),
        "translations": ("ledger", "clamui-fork", "documentation", "ai-tooling"),
        "ai-tooling": ("upstream", "revival", "ledger", "clamui-fork", "documentation", "translations"),
    }
    for folder, targets in MUST_REACH.items():
        index = DOCS / folder / "README.md"
        if not index.is_file():
            continue
        text = index.read_text(encoding="utf-8", errors="replace")
        for target in targets:
            if f"{target}/" not in text:
                failures.append(
                    f"docs/{folder}/README.md never names docs/{target}/; "
                    "an index that cannot reach the owning folder is a dead end"
                )

    if failures:
        print("Doc ownership failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} doc ownership failure(s)", file=sys.stderr)
        return 1
    links = sum(len(t) for t in MUST_REACH.values())
    print(
        f"Doc ownership OK: {len(OWNERS)} folders declare what they own, in the docs index "
        f"and in the skill, and reach each other ({links} routes)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
