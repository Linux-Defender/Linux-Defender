#!/usr/bin/env python3
"""Fail when Audit's top-level hierarchy or always-visible guidance regresses.

The Audit view was reorganized more than once, and Deep scans kept slipping
back to the bottom of the page while category descriptions and Learn more links
disappeared whenever a card collapsed. The Playwright organization flow proves
the rendered result; this fast static gate catches the source edit before a
browser or CI run exists.

Expected reading order: status card -> Deep scans -> Essentials -> Hardening
checks -> Acknowledged. Inside a hardening category, the description, readable
status label, check count and Learn more link must stay in the header, outside
the `open` conditional that hides the check body.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "desktop/src/pages/Audit.tsx"

SECTIONS = {
    "the status card": "audit-status ${heroStatus",
    "Deep scans": 'className="audit-category audit-deep-launcher"',
    "Essentials": 'className="audit-category audit-essentials"',
    "Hardening checks": 'className="audit-category audit-hardening"',
    "Acknowledged": 'className="audit-optional audit-acknowledged"',
}

CATEGORY_LABELS = (
    "Firewall Details",
    "Access Control",
    "Automatic Updates",
    "ClamAV Updates & Schedules",
    "Intrusion Detection",
    "SSH Security",
    "Application Firewalls",
)

ALWAYS_VISIBLE = {
    "description": 'className="audit-group-description"',
    "check count": 'className="audit-group-count"',
    "status label": 'className={`audit-group-status ${section.overall_status}`}',
    "guide link": 'className={collapsible ? "button audit-guide-link" : "button"}',
}


def main() -> int:
    failures: list[str] = []
    if not PAGE.exists():
        print(f"Audit hierarchy: {PAGE.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    page = PAGE.read_text(encoding="utf-8")

    positions: dict[str, int] = {}
    for label, needle in SECTIONS.items():
        count = page.count(needle)
        if count != 1:
            failures.append(f"{label} anchor occurs {count} time(s), expected exactly once")
            continue
        positions[label] = page.find(needle)
    if len(positions) == len(SECTIONS):
        ordered = sorted(SECTIONS, key=positions.get)
        if ordered != list(SECTIONS):
            failures.append(
                "Audit must read status card -> Deep scans -> Essentials -> Hardening "
                f"checks -> Acknowledged; found {' -> '.join(ordered)}"
            )

    for required in ('_("Deep scans")', '_("Essentials")', '_("Hardening checks")', "Protected status"):
        if required not in page:
            failures.append(f"Audit no longer carries the required hierarchy copy {required!r}")
    for label in CATEGORY_LABELS:
        if f'"{label}"' not in page:
            failures.append(f"stable hardening category label {label!r} is missing")

    # Isolate the hardening category renderer so a collapsed card cannot hide
    # the guidance that explains what it contains.
    start = page.find("return <section className={groupClass}")
    body_marker = page.find('<div className="grouped-list audit-list"', start)
    if start < 0 or body_marker < 0 or "hidden={collapsible && !open}" not in page[body_marker:body_marker + 200]:
        failures.append("the hardening category renderer no longer exposes its collapsible body toggle")
    else:
        header = page[start:body_marker]
        if re.search(r"\bopen\s*(?:&&|\?)", header):
            failures.append("hardening category guidance is conditionally hidden behind the expanded state")
        for label, needle in ALWAYS_VISIBLE.items():
            count = header.count(needle)
            if count < 1:
                failures.append(
                    f"the category {label} is missing from the always-visible header"
                )

    if failures:
        print("Audit hierarchy failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print(
        "Audit hierarchy OK: status -> Deep scans -> Essentials -> Hardening checks -> "
        "Acknowledged; collapsed categories keep description, status, count and guide link"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
