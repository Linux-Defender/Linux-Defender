#!/usr/bin/env python3
"""Fail when the Overview metric grid regresses to an orphan card.

The Overview renders exactly four Scan Statistics cards. At the default
900x700 window the shared auto-fit grid produced three cards plus a single card
alone on its own row, which reads as a broken layout. This guard pins the
deliberate rule: two balanced columns until four genuinely fit, then four.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if any(os.environ.get(key) for key in ("METRIC_CSS", "METRIC_TSX")) and os.environ.get("LD_TEST_OVERRIDE") != "1":
    raise SystemExit("Metric grid path overrides are only allowed with LD_TEST_OVERRIDE=1")
CSS = Path(os.environ.get("METRIC_CSS", ROOT / "desktop/src/styles.css"))
TSX = Path(os.environ.get("METRIC_TSX", ROOT / "desktop/src/pages/Overview.tsx"))


def block(css: str, selector: str, media: str | None = None) -> str | None:
    source = css
    if media is not None:
        match = re.search(re.escape(media) + r"\s*\{(.*?)\n\}", css, re.DOTALL)
        if not match:
            return None
        source = match.group(1)
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", source)
    return match.group(1) if match else None


def main() -> int:
    failures: list[str] = []
    css = CSS.read_text(errors="replace") if CSS.exists() else ""
    tsx = TSX.read_text(errors="replace") if TSX.exists() else ""

    if 'className="statistics-grid statistics-grid-four"' not in tsx:
        failures.append(
            "Overview four-card grid must use the statistics-grid-four class"
        )

    base = block(css, ".statistics-grid-four")
    if base is None:
        failures.append("missing CSS rule: .statistics-grid-four")
    elif "repeat(2, minmax(0, 1fr))" not in base:
        failures.append(
            ".statistics-grid-four must declare two balanced columns "
            "'repeat(2, minmax(0, 1fr))'"
        )

    wide = block(css, ".statistics-grid-four", "@media (min-width: 1000px)")
    if wide is None:
        failures.append(
            "missing @media (min-width: 1000px) .statistics-grid-four rule"
        )
    elif "repeat(4, minmax(0, 1fr))" not in wide:
        failures.append(
            "wide .statistics-grid-four must declare 'repeat(4, minmax(0, 1fr))'"
        )

    if failures:
        print("Metric grid layout failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Metric grid layout OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
