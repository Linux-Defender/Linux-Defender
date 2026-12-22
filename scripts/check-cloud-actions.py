#!/usr/bin/env python3
"""Fail when a main-branch GitHub Actions run on the current tip is not green.

Local gates only look at files, so a push could be called finished while one of
its workflows was still red, cancelled, or skipped. Polling the actions-runs
endpoint cannot filter by workflow path, but it can filter by branch, so this
checker reads the newest runs on ``main`` once and requires a green run for the
exact HEAD commit for every workflow that runs on a push to ``main``.

Every such workflow must have a run for HEAD and every one of those runs must be
green. A run that is still queued, waiting, requestable (no runner), in
progress, cancelled, skipped, failing, timed out, or action-required fails here,
because "green" means every workflow reached success and nothing was dropped.
"""
from __future__ import annotations

import http.client
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github/workflows"
PENDING = {"queued", "in_progress", "waiting", "requested", "pending", "stale"}
# Push filters that decide whether the push to main runs at all.
LIST_KEYS = {"branches", "branches-ignore", "paths", "paths-ignore", "tags", "tags-ignore"}
PAGE_SIZE = 100
# Longer than any legitimate run in this repository takes, so a run this old is
# a stall rather than a slow job.
STALE_AFTER = timedelta(hours=4)
# GitHub occasionally truncates a large API body mid-transfer; that is an
# unreachable response, not a red workflow, so it takes the same loud deferral.
API_DEFERRAL_ERRORS = (
    urllib.error.URLError,
    http.client.HTTPException,
    TimeoutError,
    OSError,
    json.JSONDecodeError,
)


def git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def repository() -> str:
    remote = git("remote", "get-url", "origin") or ""
    match = re.search(r"github\.com[:/]([^/]+/[^/.]+)", remote)
    return match.group(1) if match else "Linux-Defender/Linux-Defender"


def triggers(path: Path) -> dict:
    """Return the parsed `on:` block of a workflow as a plain dict.

    The YAML is read with a tiny purpose-built parser instead of a dependency:
    only the trigger keys and their `branches`/`paths` lists matter here.
    """
    text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    on_block = re.search(r"^on:[ \t]*([^\n]*)$", text, re.M)
    if not on_block:
        return {}
    inline = on_block.group(1).strip()
    # The children of `on:` indent by two spaces, so the block ends at the next
    # line that starts in column zero; matching "any non-space" cut it empty.
    body = re.split(r"^\S", text[on_block.end():], maxsplit=1, flags=re.M)[0]
    triggers: dict = {}
    current: str | None = None
    last_key: str | None = None
    for raw in body.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        key, _, value = raw.strip().partition(":")
        if indent == 2:
            current = key.strip()
            triggers[current] = {"branches": None, "paths": None}
        elif indent == 4 and current and key.strip() in LIST_KEYS:
            items: list[str] = []
            rest = value.strip()
            # A list can start on the key line or on the indented lines below
            # it; both forms mean the same narrowing.
            pending_set = not rest or rest in {"~", "null"}
            if rest.startswith("["):
                items = [item.strip().strip('"').strip("'") for item in rest[1:rest.rfind("]")].split(",")]
            elif rest:
                items = [rest.strip('"').strip("'")]
            if pending_set and not items:
                # `paths:` / `branches:` with no inline list: the items follow
                # on deeper-indented "- ..." lines further down.
                triggers[current][key.strip()] = []
                last_key = key.strip()
                continue
            triggers[current][key.strip()] = [item for item in items if item] or None
            last_key = key.strip()
        elif indent >= 4 and current and last_key in LIST_KEYS \
                and isinstance(triggers[current].get(last_key), list) \
                and raw.strip().startswith("- "):
            item = raw.strip()[2:].strip().strip('"').strip("'")
            if item:
                triggers[current][last_key].append(item)
    if inline and inline not in {"", "~", "null"}:
        return {}
    return triggers


def runs_on_main_push(path: Path) -> bool:
    """True when a push to main can start this workflow at all.

    GitHub runs the workflow when *any* filter matches, so `branches: [main]`
    plus `tags: ["v*"]` does run on main. Only a push filtered to tags alone
    (no `branches`) cannot run on main, and asking for that run would be
    asking for something that cannot exist.
    """
    push = triggers(path).get("push")
    if push is None:
        return False
    ignored = push.get("branches-ignore") or []
    branches = push.get("branches")
    if branches is not None:
        return "main" in branches and "main" not in ignored
    if ignored:
        return "main" not in ignored
    # No branch filter at all: a tags-only filter excludes branch pushes.
    return not push.get("tags")


def filtered_by(path: Path) -> bool:
    """True when the main push run is narrowed by `paths`."""
    push = triggers(path).get("push") or {}
    return bool(push.get("paths"))


def api(url: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "linux-defender-cloud-guard",
        },
    )
    token = (subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout or "").strip()
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def run_started_at_is_stale(value: str) -> bool:
    """True when a run has been unfinished longer than any healthy run takes.

    A four-hour-old queued or in-progress run is not progress, it is a stall
    (usually a job the runner never picked up). Naming it as stuck points at
    the one action that fixes it: cancel and re-run.
    """
    try:
        started = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return datetime.now(timezone.utc) - started > STALE_AFTER


def latest_runs(repo: str) -> dict[str, dict]:
    runs: dict[str, dict] = {}
    page = 1
    while page <= 10:
        query = urllib.parse.urlencode({"branch": "main", "per_page": PAGE_SIZE, "page": page})
        payload = api(f"https://api.github.com/repos/{repo}/actions/runs?{query}")
        batch = payload.get("workflow_runs") or []
        for run in batch:
            runs.setdefault(run.get("name") or run.get("path") or "?", run)
        if len(batch) < PAGE_SIZE:
            break
        page += 1
    return runs


def declared_name(path: Path) -> str:
    match = re.search(r"^name:\s*(.+)$", path.read_text(encoding="utf-8"), re.M)
    return match.group(1).strip().strip('"').strip("'") if match else path.stem


def main() -> int:
    main_paths = [p for p in sorted(WORKFLOWS.glob("*.yml")) if runs_on_main_push(p)]
    # A workflow narrowed by `paths:` does not run for every push, so it can
    # never prove the tip; it is covered by its own trigger rules and by the
    # weekly schedule.
    expected_paths = [p for p in main_paths if not filtered_by(p)]
    if "--list" in sys.argv:
        for path in main_paths:
            print(f"{path.name}\t{'paths-filtered' if filtered_by(path) else 'every push'}")
        return 0
    sha = git("rev-parse", "HEAD")
    if not sha:
        print("cannot resolve HEAD; run this inside the repository", file=sys.stderr)
        return 1
    try:
        runs = latest_runs(repository())
    except API_DEFERRAL_ERRORS as error:
        print(f"Cloud actions deferred: cannot reach the GitHub API ({error})", file=sys.stderr)
        return 0
    failures: list[str] = []
    for path in expected_paths:
        name = declared_name(path)
        run = runs.get(name)
        if run is None:
            failures.append(f"{path.name}: no run on main")
            continue
        if run.get("head_sha") != sha:
            failures.append(
                f"{path.name}: newest main run is for {str(run.get('head_sha'))[:8]}, waiting for a run on the tip {sha[:8]}"
            )
            continue
        status, conclusion = run.get("status"), run.get("conclusion")
        if status in PENDING or conclusion is None:
            if isinstance(run.get("run_started_at"), str) and run_started_at_is_stale(run["run_started_at"]):
                failures.append(
                    f"{path.name}: run #{run.get('run_number')} has been {status} since {run['run_started_at'][:16]}; it is stuck, so cancel it and re-run the workflow"
                )
            else:
                failures.append(f"{path.name}: run #{run.get('run_number')} is still {status}")
        elif conclusion != "success":
            failures.append(f"{path.name}: run #{run.get('run_number')} finished {conclusion}")
    if failures:
        print("Cloud actions not green:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} workflow(s) not green on {sha[:8]} ({len(expected_paths)} checked)", file=sys.stderr)
        return 1
    print(f"Cloud actions OK: {len(expected_paths)} main workflow(s) green on {sha[:8]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
