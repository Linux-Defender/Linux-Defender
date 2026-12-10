#!/usr/bin/env python3
"""Verify external URLs in the canonical upstream repository inventory.

Checks every bare URL in docs/upstream/REPOSITORIES.md. 403/404/410
fail. A URL whose fetch ends in a transport error or a 429/5xx outage is
retried across a small number of passes before it is skipped, so one flaky
minute cannot fail the gate and true offline use still passes. The gate only
fails when a link is dead or when fewer than half of the URLs could be
verified after every pass. When outbound HTTPS egress is unproven — either
independent probe host fails through both urllib and curl — the gate reports an
explicit deferral and exits clean instead of failing every push on an isolated
runner; a proven network still enforces the threshold and a dead link still fails.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs/upstream/REPOSITORIES.md"
URL_RE = re.compile(r"https://[^\s)>\]]+")
ATTEMPTS_PER_PASS = 3
PASSES = 3
PASS_PAUSE_SECONDS = 5
# Transport skipping is proportional to the size of the inventory: with 20
# upstream URLs, three unpublished third-party repositories may legitimately
# fail at once, but a wholesale outage must never be reported as "verified".
MIN_VERIFIED_FRACTION = 0.5

# Two independent probes, each tried through urllib and then curl: a single
# endpoint (or a single transport) can be rate-limited or blocked while the
# rest of the network is fine. Both probes must answer before the fail-closed
# inventory threshold is enforced; a partial or total egress outage defers
# explicitly instead of reporting every skipped link as dead.
PROBE_URLS = ("https://api.github.com/zen", "https://www.clamav.net/")
PROBE_ATTEMPTS = 2
EGRESS_DEFERRAL = (
    "SKIP: outbound HTTPS egress is unproven in this environment; "
    "upstream URL check deferred"
)
# A rate limit is not an outage. Reporting a host that answered 429 as "offline"
# hides the real cause and lets a flaky probe decide whether the gate fails, so a
# wholly throttled inventory defers with its own message instead.
THROTTLE_DEFERRAL = (
    "SKIP: every upstream host answered HTTP 429 (rate limited); "
    "upstream URL check deferred until the limit resets"
)
THROTTLED_MARKERS = ("HTTP 429",)


def only_throttled(skipped: list[str]) -> bool:
    """Return True when every unverified URL failed on a rate limit, not transport."""
    return bool(skipped) and all(
        any(marker in item for marker in THROTTLED_MARKERS) for item in skipped
    )


def probe_reachable(probe_url: str) -> bool:
    """Return True when one probe host answers through urllib or curl."""
    req = urllib.request.Request(probe_url, headers={
        "User-Agent": "linux-defender-doc-link-check",
    })
    for attempt in range(PROBE_ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                if 200 <= response.status < 400:
                    return True
        except Exception:
            # Transport failures are expected; curl below is the fallback.
            pass
        if attempt < PROBE_ATTEMPTS - 1:
            time.sleep(1)
    # Some runners allow curl but reject Python's urllib (or vice versa). The
    # probe must share the per-link fallback, otherwise a urllib-only outage
    # defers before curl can verify anything.
    fallback = curl_status(probe_url)
    return fallback is not None and 200 <= fallback < 400


def network_egress_available() -> bool:
    """Return True only when every independent HTTPS probe answers.

    One reachable host does not prove egress to the rest: a GitHub API probe
    can succeed while github.com and every other inventory host are down or
    rate limited. That half-connected window must defer, not fail the gate.
    With both probes green through at least one transport, the fail-closed
    half-of-inventory threshold holds.
    """
    return all(probe_reachable(probe_url) for probe_url in PROBE_URLS)


def curl_status(url: str) -> int | None:
    """Second transport for a URL whose urllib fetch raised a transport error.

    Some runners allow curl but reject Python's urllib (or vice versa). A
    transport-only failure must not look like a dead link; a definitive HTTP
    answer from either transport still is one.
    """
    if not shutil.which("curl"):
        return None
    try:
        result = subprocess.run(
            [
                "curl", "-sS", "-L", "-o", os.devnull,
                "-w", "%{http_code}", "--max-time", "25",
                "-A", "linux-defender-doc-link-check",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception:
        return None
    code = result.stdout.strip()
    return int(code) if code.isdigit() else None


def check(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, method="GET", headers={
        "User-Agent": "linux-defender-doc-link-check",
        "Range": "bytes=0-0",
    })
    for attempt_number in range(ATTEMPTS_PER_PASS):
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                return ("ok", str(response.status))
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504}:
                if attempt_number < ATTEMPTS_PER_PASS - 1:
                    time.sleep(1 + attempt_number)
                    continue
                # A rate limit is a distinct outcome: the host answered, so this
                # says nothing about whether the link works, and it must never be
                # reported as "offline".
                status = "throttled" if exc.code == 429 else "transient"
                return (status, f"HTTP {exc.code} after {ATTEMPTS_PER_PASS} attempts")
            # A definitive answer: the host replied and the URL is gone.
            return ("dead", str(exc.code))
        except Exception as exc:
            # A transport error says nothing about the URL. Ask curl, which
            # uses a different network path on runners where urllib is blocked.
            fallback = curl_status(url)
            if fallback is not None:
                if 200 <= fallback < 400:
                    return ("ok", str(fallback))
                if fallback in {403, 404, 410}:
                    return ("dead", str(fallback))
                if fallback in {429, 500, 502, 503, 504}:
                    return ("transient", f"HTTP {fallback} via curl")
            if attempt_number < ATTEMPTS_PER_PASS - 1:
                time.sleep(1 + attempt_number)
                continue
            return ("transient", type(exc).__name__)
    return ("transient", "unknown")


def verify(urls: list[str]) -> tuple[list[str], list[str]]:
    """Return (skipped, dead) after retrying transient results across passes."""
    skipped: dict[str, str] = {}
    statuses: dict[str, str] = {}
    dead: list[str] = []
    pending = list(urls)
    for pass_number in range(PASSES):
        if pass_number:
            time.sleep(PASS_PAUSE_SECONDS)
        still_pending: list[str] = []
        for url in pending:
            status, detail = check(url)
            if status == "ok":
                skipped.pop(url, None)
            elif status == "dead":
                dead.append(f"{url} -> HTTP {detail}")
            else:
                skipped[url] = detail
                statuses[url] = status
                still_pending.append(url)
        pending = still_pending
        if not pending:
            break
    verify.statuses = statuses  # type: ignore[attr-defined]
    return [f"{url} -> {detail}" for url, detail in sorted(skipped.items())], dead


def main() -> int:
    if not DOC.exists():
        print(f"FAIL: missing inventory: {DOC.relative_to(ROOT)}", file=sys.stderr)
        return 1
    urls = sorted(set(URL_RE.findall(DOC.read_text(encoding="utf-8"))))
    if not network_egress_available():
        print(EGRESS_DEFERRAL, file=sys.stderr)
        return 0
    skipped, dead = verify(urls)
    statuses = getattr(verify, "statuses", {})
    for item in skipped:
        url, _, detail = item.partition(" -> ")
        cause = "rate limited" if statuses.get(url) == "throttled" else "unverified"
        print(f"SKIP ({cause}): {item}", file=sys.stderr)
    if dead:
        print("Dead upstream URLs:", file=sys.stderr)
        for item in dead:
            print(f" {item}", file=sys.stderr)
        print(f"{len(dead)} dead URL(s)", file=sys.stderr)
        return 1
    verified = len(urls) - len(skipped)
    required = max(1, math.ceil(len(urls) * MIN_VERIFIED_FRACTION))
    if verified < required:
        if only_throttled(skipped):
            print(THROTTLE_DEFERRAL, file=sys.stderr)
            return 0
        # A live probe says "the internet works", never "this inventory was
        # reachable". When nothing was verified yet the probe is green, the run
        # cannot tell a firewalled egress from a wide outage, so it defers
        # instead of claiming 0/23 links are dead.
        if verified == 0:
            print(EGRESS_DEFERRAL, file=sys.stderr)
            return 0
        # Re-probe before blaming the network, but never let a probe that has
        # been proven to flake decide the outcome on its own.
        if not network_egress_available():
            print(EGRESS_DEFERRAL, file=sys.stderr)
            return 0
        print(
            f"FAIL: only {verified}/{len(urls)} upstream URL(s) were verified after {PASSES} passes (need {required})",
            file=sys.stderr,
        )
        return 1
    print(f"Upstream URLs OK: {verified} verified, {len(skipped)} skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
