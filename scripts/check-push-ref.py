#!/usr/bin/env python3
"""Fail closed when a git push would publish more than the single main branch.

The repository keeps exactly one branch (`main`) and release tags are
human-only. The pre-push hook feeds this checker git's stdin, one ref update
per line:

    <local ref> <local sha> <remote ref> <remote sha>

Rules:
- pushes to `refs/heads/main` are allowed (but deleting main is not);
- deleting a stray branch is allowed so cleanup never bypasses the hook;
- every other branch push and every tag push/deletion is refused.
"""
from __future__ import annotations

import sys

MAIN = "refs/heads/main"
TAG_PREFIX = "refs/tags/"
NULL_SHA = "0" * 40


def violations(lines: list[str]) -> list[str]:
    bad: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 4:
            bad.append(f"malformed pre-push line: {line}")
            continue
        local_ref, local_sha, remote_ref, _remote_sha = parts
        if remote_ref.startswith(TAG_PREFIX):
            bad.append(f"tag update refused ({local_ref} -> {remote_ref})")
        elif remote_ref == MAIN:
            if local_sha == NULL_SHA:
                bad.append("deleting main is refused")
        elif local_sha != NULL_SHA:
            bad.append(f"{local_ref} -> {remote_ref}")
    return bad


def main() -> int:
    bad = violations(sys.stdin.readlines())
    if not bad:
        return 0
    print("Push guard: this repository keeps exactly one branch (main).", file=sys.stderr)
    for item in bad:
        print(f"  refused: {item}", file=sys.stderr)
    print("Push main directly; delete stray branches instead of publishing them.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
