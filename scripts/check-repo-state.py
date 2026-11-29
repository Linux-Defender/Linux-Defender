#!/usr/bin/env python3
"""Fail when the checkout drifts from the documented release-safe repo state.

One branch (`main`) and no local tags, except one annotated `vX.Y.Z` tag at HEAD while a human prepares a release. The clean-tree invariant is checked by
`audit-consistency.sh` at commit/push boundaries; this gate must also pass
while a contributor is still editing. `release-readiness.py` stays a manual,
human-gated tool.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> int:
    local = [b for b in git("branch", "--format=%(refname:short)").splitlines()
             if not b.startswith("(HEAD detached")]
    if local != ["main"]:
        print("check-repo-state: expected exactly one local branch named main", file=sys.stderr)
        return 1
    tags = git("tag", "--list").splitlines()
    release_prep = False
    if len(tags) == 1 and re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.]+)?", tags[0]):
        # Release readiness intentionally creates one local annotated tag at
        # HEAD. Allow exactly that state so hooks do not block the documented
        # human-only release flow; any other tag still fails closed.
        try:
            annotated = git("cat-file", "-t", tags[0]) == "tag"
            at_head = git("rev-list", "-n", "1", tags[0]) == git("rev-parse", "HEAD^{commit}")
            release_prep = annotated and at_head
        except subprocess.CalledProcessError:
            release_prep = False
    if tags and not release_prep:
        print(f"check-repo-state: unexpected local tags: {tags}", file=sys.stderr)
        return 1
    print(f"Repo state OK: main only, {'one release tag at HEAD' if release_prep else 'no tags'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
