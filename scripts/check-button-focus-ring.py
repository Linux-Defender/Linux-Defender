#!/usr/bin/env python3
"""Guard keyboard focus visibility on filled buttons.

The shared focus style is an outline drawn around the button. On a filled
button that outline sits on top of the button's own fill, where blue on red
has a contrast of about 1.1:1, so a focused Delete button was nearly
indistinguishable from an unfocused one. Every filled variant must add an
inner ring in its own foreground colour, and only filled variants may use it.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if any(os.environ.get(key) for key in ("FOCUS_CSS",)) and os.environ.get("LD_TEST_OVERRIDE") != "1":
    raise SystemExit("Focus ring path overrides are only allowed with LD_TEST_OVERRIDE=1")
CSS = Path(os.environ.get("FOCUS_CSS", ROOT / "desktop/src/styles.css"))

BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
RING = re.compile(r"box-shadow:\s*inset\s+0\s+0\s+0\s+2px\s+var\((--[a-z-]+)\)")

# Selector token -> the foreground token its inner ring must use, so the ring
# is always the colour of the text sitting on that fill.
REQUIRED = {
    ".primary": "--accent-fg",
    "button.danger": "--danger-fg",
    "button.destructive": "--danger-fg",
}
# Selectors that look filled but are soft tints; a filled ring there would
# paint the ring in the wrong colour.
FORBIDDEN = (".navigation-item",)


def focus_rules(text: str) -> dict[str, str]:
    """Selector token -> ring colour, for every `:focus-visible` rule."""
    rings: dict[str, str] = {}
    for selector, body in BLOCK.findall(text):
        if ":focus-visible" not in selector:
            continue
        ring = RING.search(body)
        if not ring:
            continue
        for part in selector.split(","):
            part = " ".join(part.split())
            for token in REQUIRED:
                if part.startswith(token):
                    rings[token] = ring.group(1)
    return rings


def main() -> int:
    text = CSS.read_text(encoding="utf-8") if CSS.exists() else ""
    # Comments explain the rule; never let them satisfy it.
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rings = focus_rules(text)
    failures: list[str] = []
    for token, colour in REQUIRED.items():
        found = rings.get(token)
        if found is None:
            failures.append(
                f"{token}:focus-visible must add an inner ring "
                f"'box-shadow: inset 0 0 0 2px var({colour})'"
            )
        elif found != colour:
            failures.append(
                f"{token}:focus-visible inner ring must be var({colour}), found var({found})"
            )
    for selector, body in BLOCK.findall(text):
        if "inset 0 0 0 2px" not in body:
            continue
        if not selector.strip().endswith(":focus-visible"):
            failures.append(
                "an inner focus ring must only apply to :focus-visible rules, "
                f"found in: {' '.join(selector.split())}"
            )
        if any(token in selector for token in FORBIDDEN):
            failures.append(
                "soft-tinted elements must not use a filled inner ring, "
                f"found in: {' '.join(selector.split())}"
            )
    if failures:
        print("Filled button focus ring failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Filled button focus ring OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
