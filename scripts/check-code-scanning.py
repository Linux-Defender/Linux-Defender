#!/usr/bin/env python3
"""Fail when CodeQL has an open alert for the code on the current tip.

Every other gate in this repository reads files. That means a defect CodeQL can
see can sit in the Security tab indefinitely while the local checks stay green
and every workflow succeeds: nothing ever asked. This checker asks.

Two states are distinguished:

* **open on the tip** - CodeQL analysed this commit and still reports the alert.
  This fails, because the code in front of us is the code with the defect.
* **open on an older commit** - the alert was recorded before the current tip
  and CodeQL has not re-analysed yet. The code may already be fixed, so this is
  reported loudly but does not fail; the next analysis of `main` closes it.

The GitHub API is unreachable in some sandboxes, so that case defers with a
message instead of pretending the alert list is empty.
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com/repos/Linux-Defender/Linux-Defender/code-scanning/alerts"
PAGE_SIZE = 100


def git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip() or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def token() -> str | None:
    try:
        value = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True
        ).stdout.strip()
    except (FileNotFoundError, OSError):
        return None
    return value or None


def alert_commit(alert: dict) -> str:
    instance = alert.get("most_recent_instance") or {}
    return str(instance.get("commit_sha") or alert.get("most_recent_instance", {}).get("commit_sha") or "")


def summarize(alerts: list[dict], head: str) -> tuple[list[str], list[str]]:
    """Split open alerts into (still present on HEAD, older analysis).

    Pure so the decision can be tested without the network.
    """
    on_tip: list[str] = []
    stale: list[str] = []
    for alert in alerts:
        rule = (alert.get("rule") or {}).get("id", "unknown-rule")
        instance = alert.get("most_recent_instance") or {}
        location = instance.get("location") or {}
        path = location.get("path", "?")
        line = location.get("start_line", "?")
        number = alert.get("number", "?")
        description = (alert.get("rule") or {}).get("description", "")
        detail = f"#{number} {rule} at {path}:{line}"
        if description:
            detail += f" ({description})"
        commit = alert_commit(alert)
        if head and commit == head:
            on_tip.append(detail)
        elif head and commit and _is_ancestor(commit, head):
            stale.append(f"{detail} - analysed at {commit[:8]}, before the tip")
        else:
            # Unknown commit: treat as present rather than assume it is gone.
            on_tip.append(detail)
    return on_tip, stale


def _is_ancestor(commit: str, head: str) -> bool:
    try:
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", commit, head],
            cwd=ROOT, capture_output=True, check=True,
        )
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def fetch_alerts() -> list[dict]:
    alerts: list[dict] = []
    page = 1
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "linux-defender-code-scanning-guard"}
    auth = token()
    if auth:
        headers["Authorization"] = f"Bearer {auth}"
    while True:
        url = f"{API}?state=open&per_page={PAGE_SIZE}&page={page}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError("unexpected response shape")
        alerts.extend(batch)
        if len(batch) < PAGE_SIZE:
            return alerts
        page += 1


def main() -> int:
    head = git("rev-parse", "HEAD")
    if not head:
        print("cannot resolve HEAD; run this inside the repository", file=sys.stderr)
        return 1
    try:
        alerts = fetch_alerts()
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        print(f"Code scanning deferred: cannot reach the GitHub API ({error})", file=sys.stderr)
        return 0
    on_tip, stale = summarize(alerts, head)
    if "--list" in sys.argv:
        for detail in on_tip:
            print(f"tip\t{detail}")
        for detail in stale:
            print(f"older\t{detail}")
        return 0
    if stale:
        print("Code scanning: alert(s) recorded before the tip, awaiting re-analysis:", file=sys.stderr)
        for detail in stale:
            print(f"  {detail}", file=sys.stderr)
    if on_tip:
        print("Code scanning is not clean:", file=sys.stderr)
        for detail in on_tip:
            print(f"  {detail}", file=sys.stderr)
        print(f"{len(on_tip)} open alert(s) on {head[:8]}", file=sys.stderr)
        return 1
    print(f"Code scanning OK: no open alert on {head[:8]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
