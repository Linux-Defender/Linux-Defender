#!/usr/bin/env python3
"""Guard Overview/Statistics totals and prevent the Overview metric grid drifting.

The Overview renders exactly four Scan Statistics cards. At the default
900x700 window the shared auto-fit grid produced three cards plus a single card
alone on its own row, which reads as a broken layout. This guard pins the
deliberate rule: two balanced columns until four genuinely fit, then four.
Overview uses all-time totals, so Statistics must also open on its all-time
view; otherwise the same labels show different counts on the two pages.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if any(os.environ.get(key) for key in ("METRIC_CSS", "METRIC_TSX", "METRIC_STATISTICS_TSX")) and os.environ.get("LD_TEST_OVERRIDE") != "1":
    raise SystemExit("Metric grid path overrides are only allowed with LD_TEST_OVERRIDE=1")
CSS = Path(os.environ.get("METRIC_CSS", ROOT / "desktop/src/styles.css"))
OVERVIEW_TSX = Path(os.environ.get("METRIC_TSX", ROOT / "desktop/src/pages/Overview.tsx"))
STATISTICS_TSX = Path(os.environ.get("METRIC_STATISTICS_TSX", ROOT / "desktop/src/pages/Statistics.tsx"))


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
    overview = OVERVIEW_TSX.read_text(errors="replace") if OVERVIEW_TSX.exists() else ""
    statistics = STATISTICS_TSX.read_text(errors="replace") if STATISTICS_TSX.exists() else ""

    if 'className="statistics-grid statistics-grid-four"' not in overview:
        failures.append(
            "Overview four-card grid must use the statistics-grid-four class"
        )
    if 'request<unknown>("logs.statistics", { timeframe: "all" })' not in overview:
        failures.append("Overview Scan Statistics must request all-time totals")
    if '{_("All Time")}' not in overview:
        failures.append("Overview Scan Statistics must label its all-time totals")
    if 'useState<Timeframe>("all")' not in statistics:
        failures.append("Statistics default timeframe must match Overview's all-time summary")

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
