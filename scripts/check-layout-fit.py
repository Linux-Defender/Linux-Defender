#!/usr/bin/env python3
"""Fail when the app's layout stops fitting the window it is given.

Four defects were found by measuring the running app, none of them by reading
it: a preferences category wider than its own strip, an action row that left
one button alone on a line, a pair of cards that did not share a height, and
checkbox labels that were only 19px tall to click. Each is a property of the
stylesheet, so each is stated here and checked here.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / "desktop/src/styles.css"


def rules(styles: str, selector: str) -> list[str]:
    """Every declaration of a selector, wherever it sits.

    These selectors are declared several times, inside and outside media
    queries, and the browser merges all of them. Reading only the first (or
    only the last) says nothing about what the window actually gets.
    """
    return re.findall(r"(?<![\w.-])" + re.escape(selector) + r"\s*\{(.*?)\}", styles, re.S)


def declarations(styles: str, selector: str) -> str:
    return "\n".join(rules(styles, selector))


def main() -> int:
    failures: list[str] = []

    if not STYLES.exists():
        print(f"Layout: {STYLES.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    styles = STYLES.read_text(encoding="utf-8")

    # 1. A preferences category must be able to wrap, or a long category is
    #    only reachable by scrolling a strip sideways.
    group = declarations(styles, ".preferences-group")
    if not group:
        failures.append(".preferences-group has no rule, so a category can outgrow its strip")
    elif "flex-wrap: nowrap" in group and "max-width: 100%" not in group:
        failures.append(
            ".preferences-group is nowrap again; a category wider than the strip is clipped"
        )

    # 2. The scan actions share the row instead of leaving a straggler.
    actions = rules(styles, ".scan-actions")
    if not actions:
        failures.append(".scan-actions has no rule")
    elif not any("display: grid" in block for block in actions):
        failures.append(
            ".scan-actions is not a distributing grid, so a wrapped row can leave one button alone"
        )
    if not any("repeat(4, minmax(0, 1fr))" in block for block in actions):
        failures.append(".scan-actions no longer steps to four equal columns on a wide window")
    if not any("repeat(2, minmax(0, 1fr))" in block for block in actions):
        failures.append(".scan-actions no longer steps to two equal columns on a narrow window")
    if not re.search(
        r"@media \(min-width: 1280px\) \{\s*\.scan-actions \{ grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)",
        styles,
    ):
        failures.append(
            ".scan-actions no longer steps to four columns at 1280px; below that the sidebar "
            "leaves ~640px of content, so four columns clip the button labels"
        )

    # 3. The reference cards are a pair and share a height.
    grid = rules(styles, ".scan-after-grid")
    if not any("align-items: stretch" in block for block in grid):
        failures.append("the reference cards no longer share a height (align-items: stretch)")
    if "grid-auto-rows: 1fr" not in styles:
        failures.append("stacked reference cards no longer share a height")

    # 4. A clickable label is at least 24px tall.
    inline = declarations(styles, ".label-inline")
    if not inline:
        failures.append(".label-inline has no rule")
    elif not re.search(r"min-height:\s*(\d+)px", inline):
        failures.append(".label-inline has no min-height, so its checkbox row is text-height only")
    else:
        height = int(re.search(r"min-height:\s*(\d+)px", inline).group(1))
        if height < 24:
            failures.append(f".label-inline is {height}px tall, below the 24px target")

    if failures:
        print("The layout no longer fits the window:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Layout OK: categories wrap, actions distribute, card pairs match, labels are tappable")
    return 0


if __name__ == "__main__":
    sys.exit(main())
