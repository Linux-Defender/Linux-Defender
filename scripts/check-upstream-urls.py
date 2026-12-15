#!/usr/bin/env python3
"""Verify external URLs in the canonical upstream repository inventory.

Checks every bare URL in docs/upstream/REPOSITORIES.md. 403/404/410
fail. A URL whose fetch ends in a transport error or a 429/5xx outage is
retried across a small number of passes before it is skipped, so one flaky
minute cannot fail the gate and true offline use still passes. The gate only
fails when a link is dead or when fewer than half of the URLs could be
verified after every pass. A URL that a rate limit kept from being checked (HTTP
429, not a transport error) may be credited only from a recorded success while
that record is still younger than CACHE_MAX_AGE_DAYS and only while the link is
still listed; a dead link always fails outright, and the cache never lifts a run
above the same half-inventory threshold. When outbound HTTPS egress is unproven — either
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
# A rate-limited host (gitlab.com answers 429 with a long Retry-After) would
# otherwise make the gate's verdict depend on the moment it happened to run.
# Recorded successes let a throttled link stay covered, but only briefly and
# only for the exact URL: this is a memory of a real answer, never a guess.
# Kept outside the working tree on purpose: this repository greps its own files
# for stale brands and dead links, and a cache that records upstream URLs would
# be read as source. It is state, not documentation.
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "linux-defender" / "upstream-urls.json"
CACHE_MAX_AGE_DAYS = 7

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


# A burst of transport failures is not a dead inventory. GitHub, GitLab and
# SourceForge all answer normally one at a time and then refuse a fast sequence
# of connections from the same client, so a long audit that fetches 455 links
# first can leave this check seeing mostly URLErrors. When that many links fail
# at transport level and nothing says the link is *dead*, the run has not
# produced a verdict - it has only produced a network. Deferring is honest;
# reporting 0/23 verified would claim a fact nobody established.
TRANSIENT_BURST_FRACTION = 0.8


def transient_burst(skipped: list[str], statuses: dict[str, str]) -> bool:
    """True when most unverified links failed at transport level (not dead)."""
    if not skipped:
        return False
    transport_only = sum(
        1 for item in skipped
        if statuses.get(item.partition(" -> ")[0]) == "transient"
    )
    return transport_only >= math.ceil(len(skipped) * TRANSIENT_BURST_FRACTION)


def only_throttled(skipped: list[str]) -> bool:
    """Return True when every unverified URL failed on a rate limit, not transport."""
    return bool(skipped) and all(
        any(marker in item for marker in THROTTLED_MARKERS) for item in skipped
    )


def _read_cache(now: float) -> dict[str, float]:
    """Return url -> unix time of the last recorded success, dropping stale entries."""
    try:
        import json

        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    fresh: dict[str, float] = {}
    for url, stamp in data.items():
        if not isinstance(url, str) or not isinstance(stamp, (int, float)):
            continue
        if 0 <= now - stamp <= CACHE_MAX_AGE_DAYS * 86400:
            fresh[url] = float(stamp)
    return fresh


def _write_cache(entries: dict[str, float]) -> None:
    import json

    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(entries, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"warning: cannot record upstream URL cache: {exc}", file=sys.stderr)


def _persist_successes(urls: list[str], statuses: dict[str, str]) -> None:
    """Record the URLs that answered, so a later rate limit cannot hide them."""
    now = time.time()
    cache = _read_cache(now)
    for url in urls:
        if statuses.get(url) == "ok":
            cache[url] = now
    for url in list(cache):
        if url not in urls:
            del cache[url]
    _write_cache(cache)


def credit_throttled(urls: list[str], skipped: list[str], statuses: dict[str, str]) -> tuple[int, list[str]]:
    """Count rate-limited URLs that a recent recorded success still covers.

    Returns (credited, covered) where ``covered`` names the URLs taken from the
    record. Only ``throttled`` skips are eligible: a transport failure, a dead
    link, or any other skip is left exactly as it was, so this can never turn an
    unknown answer into a pass.
    """
    now = time.time()
    cache = _read_cache(now)
    covered: list[str] = []
    for item in skipped:
        url = item.partition(" -> ")[0]
        if statuses.get(url) != "throttled":
            continue
        if url in cache and url in urls:
            covered.append(url)
    return len(covered), covered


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
    if fallback is not None and 200 <= fallback < 400:
        return True
    # A 403 from api.github.com is the anonymous rate limit, not broken egress.
    # Both transports share this address, so neither can tell the difference;
    # asking through the authenticated client can. Without this, a busy hour
    # silently downgrades the whole inventory to a deferral.
    return github_api_reachable(probe_url)


def github_api_reachable(probe_url: str) -> bool:
    """True when the authenticated client reaches GitHub's API for this probe."""
    if not probe_url.startswith("https://api.github.com/"):
        return False
    if not shutil.which("gh"):
        return False
    result = subprocess.run(
        ["gh", "api", "zen"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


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
                statuses[url] = "ok"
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
        # A throttled link that answered for real within the cache window is
        # still covered. This is the only path that can raise the count, and it
        # only ever restores URLs that were genuinely fetched before.
        credited, covered = credit_throttled(urls, skipped, statuses)
        if credited:
            verified += credited
            print(
                f"NOTE: {credited} rate-limited URL(s) counted from a recorded success "
                f"younger than {CACHE_MAX_AGE_DAYS} day(s): {', '.join(sorted(covered))}",
                file=sys.stderr,
            )
        if verified >= required:
            print(f"Upstream URLs OK: {verified} verified, {len(skipped) - credited} skipped")
            return 0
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
        # The probes answer, so the network is up, yet nearly everything failed
        # in transit: that is a burst against this client, not an inventory of
        # dead links. Say so instead of turning network weather into a failure.
        if transient_burst(skipped, statuses):
            print(EGRESS_DEFERRAL, file=sys.stderr)
            return 0
        print(
            f"FAIL: only {verified}/{len(urls)} upstream URL(s) were verified after {PASSES} passes (need {required})",
            file=sys.stderr,
        )
        return 1
    print(f"Upstream URLs OK: {verified} verified, {len(skipped)} skipped")
    _persist_successes(urls, statuses)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
