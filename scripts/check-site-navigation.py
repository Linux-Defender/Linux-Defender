#!/usr/bin/env python3
"""Every published site page must be reachable from the sidebar or a known root.

Starlight builds a page whether or not the sidebar lists it, so a page dropped
from the navigation is still live but unreachable: a reader who lands on it has
no trail back, and nothing in the gate notices. The content folder is the source
of truth; this check compares it with `website/astro.config.mjs` and fails on
either kind of drift -- a page nobody can navigate to, or a sidebar entry that
points at a page that no longer exists (which fails the build only when the
sidebar is first opened).

Unlisted root pages are named here with the reason they are unlisted, so the
exception list cannot grow by accident.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "website/src/content/docs"
CONFIG = ROOT / "website/astro.config.mjs"
SIDEBAR_ENTRY = re.compile(r'"(docs(?:\.mdx?)?/[A-Za-z0-9._/-]+)"')
# Pages that are published without a sidebar slot, and why. Keys are page ids
# relative to the content root, exactly as `pages()` names them: a page directly
# in the content folder keeps its bare name, and anything inside the docs folder
# is named from that folder, so its own index is "docs/index".
UNLISTED = {
    "404": "the utility page the site renders for a bad URL",
    "docs/index": "the documentation landing page, reached by the sidebar entry that is called docs",
}


def pages(content: Path = CONTENT) -> set[str]:
    """Every published page id, relative to the content folder, without extension."""
    found: set[str] = set()
    for path in content.rglob("*"):
        if not path.is_file() or path.suffix not in {".md", ".mdx"}:
            continue
        parts = path.relative_to(content).parts
        if parts[0] == "blog":
            continue
        if parts[0] == "docs":
            # The sidebar names everything inside the docs folder from its
            # content root, not from the Starlight docs folder.
            found.add("/".join(parts[:-1] + (path.stem,)))
        else:
            found.add(path.stem)
    return found


def listed(config: Path = CONFIG) -> set[str]:
    found = set()
    for entry in SIDEBAR_ENTRY.findall(config.read_text(encoding="utf-8")):
        if entry == "docs":
            found.add("docs/index")
            continue
        found.add(entry[:-4] if entry.endswith(".md") else entry)
    return found


def check(content: Path = CONTENT, config: Path = CONFIG) -> list[str]:
    if not content.is_dir():
        return [f"{content} is missing"]
    if not config.is_file():
        return [f"{config} is missing"]
    failures: list[str] = []
    published = pages(content)
    sidebar = listed(config)
    known = set(UNLISTED)
    published_list = sorted(published)
    if not sidebar:
        # A regex that silently stopped matching would make this guard pass by
        # checking nothing at all.
        return [f"{config} lists no docs/ pages; the sidebar parser is broken"]
    for page in sorted(published - sidebar - known):
        failures.append(f"{page} is published but missing from the website sidebar")
    for entry in sorted(sidebar - published):
        failures.append(f"the website sidebar lists {entry}, which is not a published page")
    # Exceptions are page ids. Each is checked in both directions: a page the
    # sidebar now lists is no longer an exception, and an exception whose page
    # stopped being published would quietly weaken this guard.
    for page in sorted(UNLISTED):
        if [entry for entry in sidebar if entry == page]:
            failures.append(f"{page} is unlisted in this guard but the sidebar lists it; update one of them")
        if not [found for found in published_list if found == page]:
            failures.append(f"{page} is listed as an unlisted page in this guard but is not published")
    return failures


def main() -> int:
    failures = check()
    if failures:
        print("Website navigation failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} navigation failure(s)", file=sys.stderr)
        return 1
    print(f"Website navigation OK: {len(pages())} published pages, every one in the sidebar")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
