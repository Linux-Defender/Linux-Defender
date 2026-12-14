#!/usr/bin/env python3
"""Guard the page header height in narrow windows.

Below 720 px every page header stacks into a column. The title block keeps the
flex basis it needs for a row (`flex: 1 1 16rem`), and in a column that basis
becomes its *height*, so each page rendered roughly 225 px of empty space under
a 43 px title and pushed the content below the fold. The stacked layout must
give the title block its natural height again.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if any(os.environ.get(key) for key in ("HEADER_CSS",)) and os.environ.get("LD_TEST_OVERRIDE") != "1":
    raise SystemExit("Header layout path overrides are only allowed with LD_TEST_OVERRIDE=1")
CSS = Path(os.environ.get("HEADER_CSS", ROOT / "desktop/src/styles.css"))

# The block that stacks the headers, and the row rule it must undo.
COLUMN_MEDIA = "@media (max-width: 720px)"
STACKED = re.compile(r"\.page-header\s*,\s*\.section-header\s*\{[^}]*flex-direction:\s*column")
ROW_BASIS = re.compile(r"\.page-header\s*>\s*div[^{]*\{[^}]*flex:\s*1\s+1\s+16rem")
NEUTRALISED = re.compile(
    r"\.page-header\s*>\s*div:first-child\s*\{[^}]*flex:\s*0\s+0\s+auto"
)


def narrow_blocks(css: str) -> list[str]:
    """Every `@media (max-width: 720px)` body, in document order."""
    blocks: list[str] = []
    for match in re.finditer(re.escape(COLUMN_MEDIA) + r"\s*\{", css):
        depth = 1
        for index in range(match.end(), len(css)):
            if css[index] == "{":
                depth += 1
            elif css[index] == "}":
                depth -= 1
                if depth == 0:
                    blocks.append(css[match.end() : index])
                    break
    return blocks


def main() -> int:
    css = CSS.read_text(errors="replace") if CSS.exists() else ""
    failures: list[str] = []
    if not ROW_BASIS.search(css):
        failures.append(
            "the row layout no longer gives the title block 'flex: 1 1 16rem'; "
            "re-check the narrow rule instead of keeping a stale override"
        )
    stacking = [body for body in narrow_blocks(css) if STACKED.search(body)]
    if not stacking:
        failures.append(
            f"no {COLUMN_MEDIA} block stacks .page-header and .section-header into a column"
        )
    elif not any(NEUTRALISED.search(body) for body in stacking):
        failures.append(
            "the narrow stacking block must give .page-header > div:first-child "
            "'flex: 0 0 auto', otherwise the row basis becomes its height"
        )
    if failures:
        print("Narrow header layout failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Narrow header layout OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
