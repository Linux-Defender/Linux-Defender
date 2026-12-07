#!/usr/bin/env python3
"""Fail when a caution state is painted with error colours.

The overview hero used --error-bg for `at_risk` and `unprotected`, so a
healthy machine with an old scan glowed pink and the app read "green with
some pink accents". Caution belongs to the amber tokens; error red is for
findings and failures. This parses desktop/src/styles.css into rule blocks
and rejects any selector mentioning a caution state inside a block that
uses --danger, --error-bg, or --error-line.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / "desktop/src/styles.css"

CAUTION = ("at_risk", "unprotected")
ERROR_TOKENS = ("var(--danger)", "var(--error-bg)", "var(--error-line)")

BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")


def main() -> int:
    text = STYLES.read_text(encoding="utf-8")
    # Drop comments so prose about the rule is never mistaken for a selector.
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    problems = []
    for selector, body in BLOCK.findall(text):
        selector = " ".join(selector.split())
        if not any(name in selector for name in CAUTION):
            continue
        for token in ERROR_TOKENS:
            if token in body:
                problems.append(selector + " uses " + token)
    if problems:
        print("Caution states painted as errors:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1
    print("Semantic colours OK: caution states use amber, not error red")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
