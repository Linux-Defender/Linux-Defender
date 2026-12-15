#!/usr/bin/env python3
"""Fail when the Scan tab buries its result, or hides its actions behind glyphs.

The Scan tab once put four 32px icon-only buttons at the very bottom, below two
reference cards, with the latest result under all of it. Nothing caught it
because nothing stated the expectation. This gate states it: inside the Files
panel the action row must come first, the result must follow it, and both must
stay above the reference cards; every scan action must carry visible text.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "desktop/src/pages/Scan.tsx"
STYLES = ROOT / "desktop/src/styles.css"


def main() -> int:
    failures: list[str] = []

    if not PAGE.exists():
        print(f"Scan layout: {PAGE.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    page = PAGE.read_text(encoding="utf-8")

    # The order is what tells the reader where to look: actions, then the
    # result they produced, then the reference material.
    anchors = {
        "the action row": page.find('className="actions scan-actions"'),
        "the latest result": page.find('className="scan-result-summary grouped-list"'),
        "the reference cards": page.find('className="scan-after-grid"'),
    }
    for label, index in anchors.items():
        if index < 0:
            failures.append(f"{label} is missing from the Scan page")
    if not failures:
        positions = list(anchors.values())
        if positions != sorted(positions):
            order = sorted(anchors, key=anchors.get)
            failures.append(
                "the Scan tab must read actions, then the latest result, then the "
                f"reference cards; found {' -> '.join(order)}"
            )

    # A row of nameless glyphs is not an interface. Every action needs text.
    actions = re.search(
        r'className="actions scan-actions"(.*?)\n    </div>', page, re.S
    )
    if actions is None:
        failures.append("the action row is no longer a single block, so it cannot be checked")
    else:
        block = actions.group(1)
        buttons = re.findall(r"<button\b.*?</button>", block, re.S)
        if len(buttons) < 4:
            failures.append(
                f"the action row holds {len(buttons)} button(s); Start Scan, EICAR, "
                "Check File and Check Folder are all expected"
            )
        for button in buttons:
            # The visible name is the span after the icon; the handler may also
            # call _() for its own messages, so only the span is evidence.
            span = re.search(r"<span>\{(?:[^}]*?_\()", button)
            if span is None:
                label = re.search(r'aria-label=\{?\s*[_("]+([^")]+)', button)
                failures.append(
                    f"a scan action renders no visible text ({label.group(1) if label else 'unnamed'}); "
                    "add a <span> so the button says what it does"
                )
            if 'aria-label=' in button:
                failures.append(
                    "a scan action still relies on aria-label alone; the visible "
                    "text should carry the name"
                )

    # The row must be allowed to breathe instead of collapsing to 32px glyphs.
    if STYLES.exists():
        styles = STYLES.read_text(encoding="utf-8")
        if ".scan-action" not in styles:
            failures.append(".scan-action has no styling, so the labelled buttons are unstyled")
        else:
            rule = re.search(r"\.scan-action\s*\{(.*?)\}", styles, re.S)
            if rule and "min-height" not in rule.group(1):
                failures.append(".scan-action has no min-height, so the row can shrink below a tap target")
        if ".scan-after-grid" not in styles:
            failures.append("the reference-card grid has no styling")
    else:
        failures.append("desktop/src/styles.css is missing")

    if failures:
        print("Scan tab layout is out of step with what the page should read like:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Scan layout OK: actions, then result, then reference cards; every action is labelled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
