#!/usr/bin/env python3
"""Fail when this machine has drifted from the repository, or is already stale.

The owner wants the latest state at all times, so "already up to date" has to
be a fact rather than a guess. Three things make that checkable locally:

* the tree must be on `origin/main`'s tip, with nothing unpushed and nothing
  staged that was forgotten;
* a dev server left listening on the Tauri/Vite port makes `bun run tauri dev`
  fail with a command lock that looks like a broken project, so a leftover one
  is reported by the process that holds it;
* the worktree must not hide a lock or crash file from a previous run.

Nothing here needs the network unless `--fetch` is passed. Without it the gate
compares `HEAD` with the already-fetched `origin/main`, which is what CI and
the pre-push hook can do offline.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV_PORT = 1420
# Lock and crash artifacts a previous dev run can leave behind.
STALE_ARTIFACTS = (
    "desktop/node_modules/.vite/deps/_metadata.json.lock",
    "desktop/src-tauri/.tauri-dev.lock",
    "desktop/.vite-dev.lock",
)


# Set by --root, so the gate can be pointed at another checkout (the tests use
# this). Defaults to the repository this script is installed in.
TARGET = ROOT


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=TARGET, capture_output=True, text=True, check=True
    ).stdout.strip()


def port_holder(port: int) -> str | None:
    """Return a description of the process listening on `port`, if any."""
    ss = shutil.which("ss")
    if ss is None:
        return None
    out = subprocess.run(
        [ss, "-lptnH", f"sport = :{port}"], capture_output=True, text=True
    )
    if out.returncode != 0 or not out.stdout.strip():
        return None
    match = re.search(r'users:\(\("([^"]+)",pid=(\d+)', out.stdout)
    if match is None:
        return f"something is listening on :{port}"
    name, pid = match.group(1), match.group(2)
    command = subprocess.run(
        ["ps", "-o", "args=", "-p", pid], capture_output=True, text=True
    ).stdout.strip()
    return f"{name} (PID {pid}) {command}".strip()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="fetch origin/main first; needs the network, which CI may not allow",
    )
    parser.add_argument(
        "--allow-dev-server",
        action="store_true",
        help="the owner is running `bun run tauri dev` on purpose",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="the checkout to examine (default: the one this script lives in)",
    )
    args = parser.parse_args(argv)

    global TARGET
    TARGET = args.root.resolve()
    if not (TARGET / ".git").exists():
        print(f"Repository freshness: {TARGET} is not a git checkout", file=sys.stderr)
        return 1

    failures: list[str] = []

    if args.fetch:
        subprocess.run(["git", "fetch", "--quiet", "origin"], cwd=TARGET, check=False)

    try:
        head = git("rev-parse", "HEAD")
        upstream = git("rev-parse", "origin/main")
        dirty = [line for line in git("status", "--porcelain").splitlines() if line]
    except subprocess.CalledProcessError as error:
        print(f"Repository freshness: git failed: {error}", file=sys.stderr)
        return 1

    behind = git("rev-list", "--count", f"HEAD..origin/main")
    ahead = git("rev-list", "--count", f"origin/main..HEAD")
    # `SKIP_GIT_SYNC` is the repository's existing way of saying "this commit is
    # not on the remote yet" - the pre-push hook sets it, and so does CI. A
    # commit has to be allowed to exist before it can be pushed, so being ahead
    # is only a failure when nothing said a commit was in flight. Being behind
    # is always a failure: that work exists on the remote already.
    commit_in_flight = os.environ.get("SKIP_GIT_SYNC", "").strip() not in ("", "0")
    # A pull-request workflow checks the synthetic merge commit, which is
    # always one or more commits ahead of main. That is the normal shape of a
    # PR, not an unpushed local commit, so the in-flight allowance must apply
    # without SKIP_GIT_SYNC or every Dependabot PR fails this gate.
    ci_pull_request = (
        os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"
        and os.environ.get("GITHUB_EVENT_NAME", "").strip()
        in ("pull_request", "pull_request_target")
    )
    # dependabot-refresh.yml dispatches consistency.yml on the update branch;
    # that is an explicit verification of an in-flight bot PR, mirroring the
    # branch exemption in check-repo-state.py, not an accidental unpushed commit.
    dependabot_dispatch = (
        os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"
        and os.environ.get("GITHUB_EVENT_NAME", "").strip() == "workflow_dispatch"
        and re.fullmatch(
            r"refs/heads/dependabot/(?:cargo|bun|npm_and_yarn)/[A-Za-z0-9._/+~-]+",
            os.environ.get("GITHUB_REF", "").strip(),
        )
        is not None
    )
    commit_in_flight = commit_in_flight or ci_pull_request or dependabot_dispatch
    if head != upstream and not (commit_in_flight and ahead.isdigit() and int(ahead) > 0 and behind == "0"):
        failures.append(
            f"HEAD {head[:8]} is not origin/main {upstream[:8]} "
            f"(behind {behind}, ahead {ahead}); pull or push before calling this current"
        )
    if dirty:
        failures.append(
            f"{len(dirty)} uncommitted path(s), starting with {dirty[0]!r}"
        )

    allow_dev = args.allow_dev_server or os.environ.get(
        "LINUX_DEFENDER_ALLOW_DEV_SERVER", ""
    ).strip() not in ("", "0")
    holder = port_holder(DEV_PORT)
    if holder and not allow_dev:
        failures.append(
            f"a dev server is still listening on :{DEV_PORT}: {holder} - "
            "it holds Vite's command lock, so `bun run tauri dev` will refuse "
            "to start; stop it, or pass --allow-dev-server if it is deliberate"
        )

    for relative in STALE_ARTIFACTS:
        if (TARGET / relative).exists():
            failures.append(f"a previous dev run left {relative} behind")

    if failures:
        print("Repository is not at the current tip:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print(
        f"Repository freshness OK: HEAD is origin/main at {head[:8]}, "
        f"worktree clean, :{DEV_PORT} free"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
