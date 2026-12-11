#!/usr/bin/env python3
"""The parity matrix must name the pin the lock records.

`parity-lock.json` is the reviewed state; the matrix is the explanation a reader
actually reads. When a review advances the pin but the matrix keeps its old
rows, the document confidently describes a state that no longer exists — the
exact failure that left a 2026-12-10 review unrecorded while the table still
ended at 2026-12-08.

This check is offline on purpose: it compares the two files, not the network.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "parity-lock.json"
MATRIX = ROOT / "docs" / "clamui-fork" / "PARITY-MATRIX.md"
STATUS = ROOT / "docs" / "clamui-fork" / "STATUS.md"
PIN = re.compile(r"\b[0-9a-f]{40}\b")
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def main() -> int:
    if not LOCK.is_file() or not MATRIX.is_file():
        print("FAIL: parity-lock.json or PARITY-MATRIX.md is missing", file=sys.stderr)
        return 1

    sources = json.loads(LOCK.read_text(encoding="utf-8"))["sources"]
    matrix = MATRIX.read_text(encoding="utf-8")
    failures: list[str] = []

    for name, meta in sorted(sources.items()):
        commit = meta.get("commit")
        reviewed = meta.get("reviewedAt")
        if not commit or not reviewed:
            failures.append(f"{name}: parity-lock.json entry lost its commit or reviewedAt")
            continue
        if name != "clamui":
            # Only the fork relationship is explained row by row.
            continue
        if commit not in matrix:
            short = commit[:8]
            failures.append(
                f"the reviewed clamui pin {short} ({reviewed}) is not in the matrix; "
                f"record what the review found before moving on"
            )
        if reviewed not in matrix:
            failures.append(f"the matrix does not mention the {reviewed} review date")
        if not any(short in matrix for short in (commit[:8],)):
            failures.append(f"the matrix never names the reviewed commit {commit[:8]}")

    dates = sorted(DATE.findall(matrix))
    if dates and "current" not in matrix.lower():
        failures.append("no row is marked as the current review; a reader cannot tell what is authoritative")

    status = STATUS.read_text(encoding="utf-8") if STATUS.is_file() else ""
    if status and "PARITY-MATRIX" not in status:
        failures.append("STATUS.md no longer links the parity matrix")

    if failures:
        print("Parity matrix failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print(
        f"Parity matrix OK: reviews the pinned clamui commit and the {dates[-1]} review date, "
        f"{len(sources)} reviewed source(s) in the lock"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
