#!/usr/bin/env python3
"""Fail when the checkout drifts from the documented release-safe repo state.

One branch (`main`) and only annotated semantic-version tags that point into
the current history. At most one release-preparation tag may point at HEAD.
The clean-tree invariant is checked by `audit-consistency.sh` at commit/push
boundaries; this gate must also pass while a contributor is editing.
`release-readiness.py` stays a manual, human-gated tool.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> int:
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        # Pull-request jobs check out refs/pull/<n>/merge in detached HEAD
        # mode, so the single-local-main-branch release invariant does not
        # apply. Validate the PR's target instead; pushes and tag workflows
        # must still run against main or a release tag.
        base_ref = os.environ.get("GITHUB_BASE_REF", "")
        ref = os.environ.get("GITHUB_REF", "")
        if base_ref and base_ref != "main":
            print("check-repo-state: pull request target must be main", file=sys.stderr)
            return 1
        # The Dependabot refresh workflow dispatches verification on the
        # update branch, where there is no base ref and the single-branch
        # invariant cannot hold. Other branches still fail: only the bot
        # namespace is exempt, and local runs keep the strict check.
        dependabot_branch = re.fullmatch(
            r"refs/heads/dependabot/(?:cargo|bun|npm_and_yarn)/[A-Za-z0-9._/+~-]+", ref
        )
        if not base_ref and ref != "refs/heads/main" and not dependabot_branch and not re.fullmatch(
            r"refs/tags/v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.]+)?", ref
        ):
            print("check-repo-state: CI ref must be main or a versioned release tag", file=sys.stderr)
            return 1
    else:
        local = [b for b in git("branch", "--format=%(refname:short)").splitlines()
                 if not b.startswith("(HEAD detached")]
        if local != ["main"]:
            print("check-repo-state: expected exactly one local branch named main", file=sys.stderr)
            return 1
    tags = git("tag", "--list").splitlines()
    release_prep = False
    head = git("rev-parse", "HEAD^{commit}")
    invalid_tags: list[str] = []
    tags_at_head: list[str] = []
    for tag in tags:
        if not re.fullmatch(r"v\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.]+)?", tag):
            invalid_tags.append(tag)
            continue
        try:
            annotated = git("cat-file", "-t", tag) == "tag"
            commit = git("rev-list", "-n", "1", tag)
            reachable = subprocess.run(
                ["git", "merge-base", "--is-ancestor", commit, head], cwd=ROOT,
                check=False, capture_output=True,
            ).returncode == 0
            if not annotated or not reachable:
                invalid_tags.append(tag)
            elif commit == head:
                tags_at_head.append(tag)
        except subprocess.CalledProcessError:
            invalid_tags.append(tag)
    if invalid_tags or len(tags_at_head) > 1:
        bad = invalid_tags + (tags_at_head if len(tags_at_head) > 1 else [])
        print(f"check-repo-state: unexpected local tags: {bad}", file=sys.stderr)
        return 1
    release_prep = len(tags_at_head) == 1
    if os.environ.get("GITHUB_ACTIONS", "").lower() == "true":
        branch_mode = "Dependabot update branch" if os.environ.get("GITHUB_REF", "").startswith("refs/heads/dependabot/") else "CI target main"
    else:
        branch_mode = "main only"
    tag_mode = "one release tag at HEAD" if release_prep else f"{len(tags)} reachable release tag(s)"
    print(f"Repo state OK: {branch_mode}, {tag_mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
