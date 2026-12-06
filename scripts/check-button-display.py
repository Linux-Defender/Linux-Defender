#!/usr/bin/env python3
"""Fail when a Tailwind `hidden` utility loses to a component `display`.

`.btn-primary`/`.btn-ghost` are defined as @utility btn with
`display: inline-flex`. Tailwind's `hidden` has the same specificity, so a
`class="btn-primary hidden sm:inline-flex"` element never hides: it stayed
visible on phones, widened the header, and made every page scroll sideways.
The fix is `!hidden`/`sm:!inline-flex`, and this guard keeps it that way.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AFFECTED = ("btn-primary", "btn-ghost", "btn")


def classes(attr: str) -> list[str]:
    return attr.split()


def main() -> int:
    failures: list[str] = []
    for path in sorted((ROOT / "website/src").rglob("*.astro")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r'class="([^"]{0,400})"', text):
            tokens = classes(match.group(1))
            if not any(t in AFFECTED for t in tokens):
                continue
            for token in tokens:
                # A responsive display utility only matters when it must REMOVE
                # the element; the base (unprefixed) hidden is the broken case.
                if token == "hidden":
                    line = text[: match.start()].count("\n") + 1
                    rel = path.relative_to(ROOT)
                    failures.append(
                        f"{rel}:{line}: 'hidden' loses to the button display rule; use '!hidden'"
                    )
    if failures:
        print("Tailwind display-conflict problems:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("Button display utilities OK: no unprefixed `hidden` on button classes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())