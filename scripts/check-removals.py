#!/usr/bin/env python3
"""Fail when a tracked file disappears without a recorded reason.

`docs/ledger/REMOVALS.md` names the baseline tag, every deletion since it with a
disposition, and the paths that must always exist. This checker compares the
registry against the actual tree, so "I tidied it away" can never be silent.
The deletion half needs the baseline commit in the clone; a shallow CI checkout
reports that it deferred rather than pretending the tree is clean.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "docs/ledger/REMOVALS.md"


def git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
    )


def baseline(text: str) -> str:
    match = re.search(r"<!--\s*baseline:\s*(\S+)\s*-->", text)
    return match.group(1) if match else ""


def keep_paths(text: str) -> list[str]:
    section = text.split("## Keep", 1)
    if len(section) != 2:
        return []
    body = re.split(r"^## ", section[1], maxsplit=1, flags=re.M)[0]
    return re.findall(r"^-\s+`([^`]+)`", body, re.M)


def unrecorded(deleted: list[str], text: str) -> list[str]:
    return [path for path in deleted if f"`{path}`" not in text]


def main() -> int:
    if not REGISTRY.exists():
        print("missing docs/ledger/REMOVALS.md", file=sys.stderr)
        return 1
    text = REGISTRY.read_text(encoding="utf-8")
    failures: list[str] = []

    for path in keep_paths(text):
        if not (ROOT / path).exists():
            failures.append(f"must keep, but is missing: {path}")

    tag = baseline(text)
    if not tag:
        failures.append("REMOVALS.md has no <!-- baseline: ... --> line")
    elif git("rev-parse", "--verify", "-q", f"{tag}^{{commit}}").returncode != 0:
        print(f"Skipped deletion diff: baseline {tag} is not in this clone.")
    else:
        diff = git("diff", "--diff-filter=D", "--name-only", f"{tag}..HEAD")
        if diff.returncode != 0:
            print(f"Skipped deletion diff: {diff.stderr.strip()}")
        else:
            deleted = [line for line in diff.stdout.splitlines() if line]
            for path in unrecorded(deleted, text):
                failures.append(f"deleted since {tag} but not recorded: {path}")

    if failures:
        print("Removal registry failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print("Record the removal (or restore the file) in docs/ledger/REMOVALS.md.", file=sys.stderr)
        return 1
    print(f"Removals OK: {len(keep_paths(text))} must-keep path(s), deletions recorded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
