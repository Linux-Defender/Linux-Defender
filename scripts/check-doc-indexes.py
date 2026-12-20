#!/usr/bin/env python3
"""Fail when an internal doc is not reachable from its folder's index.

This prevents the 'forgotten file' class of drift: every document under docs/
must be named by the index of the folder that owns it, so a contributor (or an
AI) can find it, and every owning folder must be named by docs/README.md. The
published website sidebar is checked separately by check-all.sh, and every
tracked document is cross-checked by generate-doc-map.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
# Direct children of docs/ that hold their own documents and therefore need
# their own index. A new folder must be listed here or its documents are
# invisible to the guard, so keep this as the single coverage list.
INDEXED_FOLDERS = ("ai-tooling", "clamui-fork", "documentation", "ledger", "release", "revival", "translations", "upstream")
ROOT_INDEXED_FILES = ()  # root-level guides are indexed by README.md


def main() -> int:
    failures: list[str] = []
    root_index = (DOCS / "README.md").read_text(encoding="utf-8", errors="replace")

    known = set()
    for name in INDEXED_FOLDERS:
        index_rel = f"docs/{name}/README.md"
        known.add(index_rel)
        index = ROOT / index_rel
        if not index.is_file():
            failures.append(f"missing index: {index_rel}")
            continue
        text = index.read_text(encoding="utf-8", errors="replace")
        for doc in sorted((ROOT / "docs" / name).glob("*.md")):
            if doc == index:
                continue
            if doc.name not in text:
                failures.append(f"{doc.relative_to(ROOT)} is not linked from {index_rel}")
        if name not in root_index:
            failures.append(f"docs/{name}/ is not linked from docs/README.md")

    # A document sitting directly in docs/ needs no index of its own, but it
    # must be named by docs/README.md (UI-INVENTORY.md is).
    for doc in sorted(DOCS.glob("*.md")):
        if doc.name in {"README.md", "DOC-MAP.md"} or doc.name in ROOT_INDEXED_FILES:
            continue
        if doc.name not in root_index:
            failures.append(f"{doc.relative_to(ROOT)} is not linked from docs/README.md")

    # The coverage list itself must follow the tree, so a folder added without
    # an index is caught rather than silently skipped.
    for folder in sorted(p for p in DOCS.iterdir() if p.is_dir()):
        if folder.name not in INDEXED_FOLDERS:
            failures.append(f"docs/{folder.name}/ is not in INDEXED_FOLDERS (add an index or list it)")

    # Every index must also point back up, so a reader who lands in a folder can
    # always walk to the project root instead of dead-ending there.
    for index in sorted([DOCS / "README.md"] + [ROOT / f"docs/{n}/README.md" for n in INDEXED_FOLDERS] + [ROOT / "ai/README.md"]):
        if not index.is_file():
            continue
        text = index.read_text(encoding="utf-8", errors="replace")
        if index == DOCS / "README.md" or index == ROOT / "ai/README.md":
            upward = "../README.md"
        else:
            upward = "../../README.md"
        if upward not in text:
            failures.append(f"{index.relative_to(ROOT)} does not link back to the project README")

    if failures:
        print("Doc index failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} doc index failure(s)", file=sys.stderr)
        return 1
    print(f"Doc indexes OK: {len(INDEXED_FOLDERS)} folders, every internal document is reachable from an index")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
