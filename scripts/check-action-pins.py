#!/usr/bin/env python3
"""Fail when a pinned GitHub Action no longer matches the tag it names.

Every workflow pins an action to a 40-hex commit SHA with the tag it was
resolved from as a trailing comment (# v7). Tags move: on 2026-12-07
crazy-max/ghaction-import-gpg retagged v7 after this repository pinned it, so
the workflow kept running an older commit until the weekly zizmor run noticed.
This check resolves each comment against the upstream tag and fails on a mismatch.

Moving refs (branches or major tags: dtolnay/rust-toolchain#v1/#stable,
github/codeql-action#v4) move by design because they receive security fixes;
they are skipped. Monorepo actions
(flatpak/flatpak-github-actions/flatpak-builder#v6) tag the repository while the
action lives in a subdirectory, so the tag resolves through that path.
Run with --update to rewrite every stale pin to its current tag commit.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
PIN = re.compile(
    r"(?P<prefix>uses:\s+)(?P<repo>[A-Za-z0-9._-]+/[A-Za-z0-9._/-]+)@(?P<sha>[0-9a-f]{40})"
    r"(?P<gap>\s+)#\s*(?P<version>[^\s]+)\s*$",
    re.M,
)
# A pin comment naming one of these tracks a branch, not a release tag.
PIN_VISIBLE = re.compile(r"uses:\s*[A-Za-z0-9._-]+/[A-Za-z0-9._/-]+@[0-9a-f]{40}")
VERSION_COMMENT_VISIBLE = re.compile(r"#\s*[^\s]+\s*$")

DYNAMIC = {"stable", "beta", "nightly", "main", "master", "v4", "v3", "v2", "v1"}


def api(path: str) -> dict:
    """Ask the GitHub API through gh, which is pre-authenticated here and in CI."""
    result = subprocess.run(
        ["gh", "api", f"repos/{path}"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "gh api failed")
    return json.loads(result.stdout)


def tag_commit(repo: str, version: str) -> str | None:
    """Resolve a tag, including a subdirectory action in a monorepo."""
    owner, name = repo.split("/", 1)
    # flatpak/flatpak-github-actions tags v6 at the repository root, while the
    # action we use lives in flatpak-builder/; both spellings are tried.
    owner_repo, _, subpath = name.partition("/")
    candidates = [version]
    if subpath:
        candidates.insert(0, f"{subpath}/{version}")
    for ref in candidates:
        try:
            data = api(f"{owner}/{owner_repo}/commits/{ref}")
        except RuntimeError as error:
            # gh exits 1 for an unknown ref; anything else is a real failure.
            message = str(error)
            if "404" in message or "Not Found" in message or "422" in message:
                continue
            raise
        sha = data.get("sha")
        if isinstance(sha, str):
            return sha
    return None


def main(argv: list[str]) -> int:
    update = "--update" in argv
    # Offline mode for check-all.sh: every pin states its version comment, the
    # network resolution happens in the scheduled Workflow Audit job instead.
    if "--comments-only" in argv:
        missing: list[str] = []
        pinned = 0
        for path in sorted(WORKFLOWS.glob("*.yml")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if "uses:" not in line or not PIN_VISIBLE.search(line):
                    continue
                pinned += 1
                if not VERSION_COMMENT_VISIBLE.search(line.split("uses:", 1)[1]):
                    missing.append(f"{path.name}: {line.strip()}")
        if missing:
            print("Pinned actions without a version comment:", file=sys.stderr)
            for problem in missing:
                print(f"  {problem}", file=sys.stderr)
            return 1
        print(f"Action pin comments OK: {pinned} pinned action(s) name their version")
        return 0
    stale: list[tuple[Path, re.Match, str]] = []
    unresolved: list[str] = []
    checked = 0

    for path in sorted(WORKFLOWS.glob("*.yml")):
        text = path.read_text(encoding="utf-8")
        for match in PIN.finditer(text):
            version = match.group("version")
            if version in DYNAMIC and "/" not in match.group("repo"):
                continue
            checked += 1
            current = tag_commit(match.group("repo"), version)
            if current is None:
                unresolved.append(f"{path.name}: {match.group('repo')} has no tag {version}")
                continue
            if current != match.group("sha"):
                stale.append((path, match, current))

    if update and stale:
        for path, match, current in stale:
            text = path.read_text(encoding="utf-8")
            new = (
                f"{match.group('prefix')}{match.group('repo')}@{current}"
                f"{match.group('gap')}# {match.group('version')}"
            )
            path.write_text(text.replace(match.group(0), new, 1), encoding="utf-8")
        print(f"Action pins updated: {len(stale)} pin(s) moved to their tag commits")
        return 0

    if stale or unresolved:
        print("Action pin failure(s):", file=sys.stderr)
        for path, match, current in stale:
            print(
                f"  {path.name}: {match.group('repo')} is pinned to {match.group('sha')[:12]} "
                f"but {match.group('version')} now points to {current[:12]}; run "
                "python3 scripts/check-action-pins.py --update",
                file=sys.stderr,
            )
        for problem in unresolved:
            print(f"  {problem}", file=sys.stderr)
        return 1

    print(f"Action pins OK: {checked} pinned action(s) match their tags")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
