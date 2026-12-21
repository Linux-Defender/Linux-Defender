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


def media_bodies(styles: str, query: str) -> list[str]:
    """Every body of an @media block matching a literal query fragment."""
    bodies: list[str] = []
    pattern = re.compile(r"@media\s*\(\s*" + re.escape(query) + r"\s*\)\s*\{")
    for match in pattern.finditer(styles):
        depth = 1
        index = match.end()
        while index < len(styles) and depth:
            if styles[index] == "{":
                depth += 1
            elif styles[index] == "}":
                depth -= 1
            index += 1
        if depth == 0:
            bodies.append(styles[match.end() : index - 1])
    return bodies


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

    # 5. The compact On this page bar keeps label, chips and Guide index in
    #    one grid row; the Guide index button must not float onto its own row.
    index_grid = rules(styles, ".section-index")
    if not any("display: grid" in block and "grid-template-columns: auto minmax(0, 1fr) auto" in block for block in index_grid):
        failures.append(
            ".section-index is not the compact label / chips / Guide index grid, so the Guide index button can float onto its own row"
        )
    if "display: contents" not in declarations(styles, ".section-index-head"):
        failures.append(".section-index-head must group the label and Guide index button")
    guide_rules = rules(styles, ".section-index-link.section-index-all")
    if not any("grid-column: 3" in block for block in guide_rules):
        failures.append("the Guide index button no longer shares the first row of the On this page bar")
    if any("margin-inline-start: auto" in block for block in guide_rules):
        failures.append("the Guide index button still floats right with margin-inline-start: auto")

    # 5b. The chip lane never wraps into a thicker bar; off-screen chips scroll
    #     horizontally inside their lane while the label and Guide index stay put.
    chip_rules = rules(styles, ".section-index-links")
    if not any("flex-wrap: nowrap" in block and "overflow-x: auto" in block for block in chip_rules):
        failures.append(
            "the On this page chips must stay on one horizontally scrollable row instead of wrapping thicker"
        )
    chip_link_rules = rules(styles, ".section-index-link")
    if not any("flex: 0 0 auto" in block and "white-space: nowrap" in block for block in chip_link_rules):
        failures.append(
            "On this page chips must keep their natural width and wrap internally instead of shrinking"
        )
    fade_rules = rules(styles, ".section-index-links.can-scroll-right")
    if not any("mask-image" in block and "linear-gradient" in block for block in fade_rules):
        failures.append(
            "the On this page chip lane must fade its clipped edge when more chips are off-screen"
        )

    # 6. Narrow windows: one scrollable sidebar rail, the same one-row On this
    #    page bar, and no duplicate shell title.
    narrow = media_bodies(styles, "max-width: 720px")
    if not any(
        any("flex-direction: row" in block and "overflow-x: auto" in block for block in rules(body, ".sidebar"))
        for body in narrow
    ):
        failures.append("the narrow sidebar must be one horizontally scrollable row instead of clipped stacked strips")
    if not any(
        any("display: contents" in block for block in rules(body, ".section-index-head"))
        for body in narrow
    ):
        failures.append("the narrow On this page bar must keep .section-index-head in the same single row")
    if any(
        any("display: flex" in block for block in rules(body, ".section-index-head"))
        for body in narrow
    ):
        failures.append("the narrow On this page bar must not stack .section-index-head above the chips")
    if not any(
        any("grid-column: 2" in block and "grid-row: 1" in block for block in rules(body, ".section-index-links"))
        for body in narrow
    ):
        failures.append("the narrow On this page chips must stay in the middle lane of the single row")
    if not any(
        any("display: none" in block for block in rules(body, ".app-shell:not(.preferences-shell) .headerbar > .header-title"))
        for body in narrow
    ):
        failures.append("the narrow header must hide the duplicate shell title on non-Preferences pages")

    # 7. Guide index Start here cards: balanced 2x2, four across only with room.
    quick_grid = rules(styles, ".guide-index-quick-grid")
    if not any("repeat(2, minmax(0, 1fr))" in block for block in quick_grid):
        failures.append("the Guide index Start here grid must stay a balanced two-column grid")
    wide_quick = [
        rule
        for body in media_bodies(styles, "min-width: 1100px")
        for rule in rules(body, ".guide-index-quick-grid")
    ]
    if not any("repeat(4, minmax(0, 1fr))" in block for block in wide_quick):
        failures.append("the Guide index Start here grid no longer steps to four columns at 1100px")

    if failures:
        print("The layout no longer fits the window:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Layout OK: categories wrap, actions distribute, card pairs match, labels are tappable, section index and narrow rail stay compact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
