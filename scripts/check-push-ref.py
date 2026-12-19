#!/usr/bin/env python3
"""Fail closed when a git push would publish more than the single main branch.

The repository keeps exactly one branch (`main`) and release tags are
human-only. The pre-push hook feeds this checker git's stdin, one ref update
per line:

    <local ref> <local sha> <remote ref> <remote sha>

Rules:
- pushes to `refs/heads/main` are allowed (but deleting main is not);
- a main push may carry only ONE new commit: GitHub only creates `push`
  workflow runs for the tip commit, so batching commits would leave earlier
  commits with no workflow runs at all. Push commits one at a time;
- deleting a stray branch is allowed so cleanup never bypasses the hook;
- every other branch push and every tag push/deletion is refused, except
  creating the exact reviewed release tag named by `ALLOW_RELEASE_TAG`.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

MAIN = "refs/heads/main"
TAG_PREFIX = "refs/tags/"
NULL_SHA = "0" * 40
RELEASE_TAG = re.compile(r"v\d+\.\d+\.\d+")


def commit_count(local_sha: str, remote_sha: str) -> int | None:
    """Count commits a main update would publish, or None if git cannot tell."""
    revision = local_sha if remote_sha == NULL_SHA else f"{remote_sha}..{local_sha}"
    result = subprocess.run(
        ["git", "rev-list", "--count", revision],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def violations(lines: list[str], allowed_tag: str | None = None) -> list[str]:
    bad: list[str] = []
    allowed_ref = f"{TAG_PREFIX}{allowed_tag}" if allowed_tag else None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 4:
            bad.append(f"malformed pre-push line: {line}")
            continue
        local_ref, local_sha, remote_ref, remote_sha = parts
        if remote_ref.startswith(TAG_PREFIX):
            creating_allowed = (
                allowed_ref is not None
                and local_ref == allowed_ref
                and remote_ref == allowed_ref
                and remote_sha == NULL_SHA
                and local_sha != NULL_SHA
            )
            if not creating_allowed:
                bad.append(f"tag update refused ({local_ref} -> {remote_ref})")
        elif remote_ref == MAIN:
            if local_sha == NULL_SHA:
                bad.append("deleting main is refused")
            else:
                count = commit_count(local_sha, remote_sha)
                if count is None:
                    bad.append(
                        "cannot verify how many commits this main push carries "
                        f"({remote_sha[:8]}..{local_sha[:8]}); fetch/rebase and retry"
                    )
                elif count > 1:
                    bad.append(
                        f"main push carries {count} commits ({remote_sha[:8]}..{local_sha[:8]}); "
                        "push one commit at a time so every commit is a push tip and appears in Actions"
                    )
        elif local_sha != NULL_SHA:
            bad.append(f"{local_ref} -> {remote_ref}")
    return bad


def main() -> int:
    allowed_tag = os.environ.get("ALLOW_RELEASE_TAG", "").strip() or None
    if allowed_tag is not None and not RELEASE_TAG.fullmatch(allowed_tag):
        print("ALLOW_RELEASE_TAG must name a vMAJOR.MINOR.PATCH release tag", file=sys.stderr)
        return 1
    bad = violations(sys.stdin.readlines(), allowed_tag)
    if not bad:
        return 0
    print(
        "Push guard: one branch (main), one commit per push, one workflow run per commit tip.",
        file=sys.stderr,
    )
    for item in bad:
        print(f"  refused: {item}", file=sys.stderr)
    print(
        "Push main one commit at a time; delete stray branches instead of publishing them.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
