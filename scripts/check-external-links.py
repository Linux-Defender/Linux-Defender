#!/usr/bin/env python3
"""Fail when tracked Markdown/MDX contains dead external HTTP(S) links.

Inline code spans and fenced code blocks are stripped first: placeholder URLs
such as `https://.../exports/<auth-key>/...` are documentation examples, not
links to visit. Imported skill payloads under `.agents/` are omitted because
they are upstream-owned and hash-locked. Transport errors are retried and then reported/skipped so offline checks work;
transient 5xx/429 outages are retried three times before being skipped, while
403/404/410 fail - a link to a challenge page or nowhere is not usable, with two
proven exceptions that re-check the target instead of trusting the code: package
registries by their API, and X/Twitter profiles with a browser user agent. The
current workspace version's release tag may be unpublished while its required
release blog post is being prepared, so that exact 404 is skipped until the tag
exists; other missing release tags still fail. An environment with no outbound
HTTPS defers explicitly and exits clean, while a reachable network still fails
on dead links or on an all-skipped pass. Kept
separate from check-all.sh because it performs network requests;
audit-consistency.sh and a weekly CI job run it.
"""
from __future__ import annotations

import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {".git", "node_modules", "target", "dist", ".astro", "vendor", "__pycache__", ".agents"}
URL_RE = re.compile(r"https?://[^\s)>\]]+")
CODE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
WORKFLOW_URL_RE = re.compile(
    r"github\.com/[^/]+/[^/]+/actions/workflows/([A-Za-z0-9_.-]+\.yml)(?:/badge\.svg)?"
)
BLOB_URL_RE = re.compile(
    r"github\.com/[^/]+/[^/]+/blob/main/(.+?)(?:#.*)?$"
)
CURRENT_RELEASE_RE = re.compile(
    r"^https://github\.com/Linux-Defender/Linux-Defender/releases/tag/v(\d+\.\d+\.\d+)$"
)


def current_version() -> str | None:
    """Return the workspace version whose release tag may still be unpublished."""
    manifest = ROOT / "Cargo.toml"
    if not manifest.is_file():
        return None
    match = re.search(r'^version\s*=\s*"([^"]+)"', manifest.read_text(encoding="utf-8"), re.M)
    return match.group(1) if match else None

PROBE_URL = "https://api.github.com/zen"
PROBE_ATTEMPTS = 2

def network_egress_available() -> bool:
    """Return True when a tiny HTTPS request to GitHub succeeds.

    Distinguishes "this environment has no outbound HTTPS" (the check must
    defer, never pretend a silent skip is a verified link) from "the host
    answered and some link is dead" (which still fails).
    """
    req = urllib.request.Request(PROBE_URL, headers={
        "User-Agent": "linux-defender-doc-link-check",
    })
    for attempt in range(PROBE_ATTEMPTS):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                return 200 <= response.status < 400
        except Exception:
            if attempt < PROBE_ATTEMPTS - 1:
                time.sleep(1)
    return False



CRATES_PAGE_RE = re.compile(r"^https://crates\.io/crates/([A-Za-z0-9_-]+)(?:[/?#]|$)")
NPM_PAGE_RE = re.compile(r"^https://www\.npmjs\.com/package/([^#?]+?)(?:[#?]|$)")


def registry_verification(url: str) -> str | None:
    """Return the registry API URL that proves a bot-blocked page is live.

    crates.io and npmjs.com answer 403/404 to non-browser link checkers even
    for pages that exist. Their registries expose the same package to a
    machine check, so a dead page still fails while a live one is skipped
    with an explicit, honest reason.
    """
    crates = CRATES_PAGE_RE.match(url)
    if crates:
        return f"https://crates.io/api/v1/crates/{crates.group(1)}"
    npm = NPM_PAGE_RE.match(url)
    if npm:
        name = npm.group(1).split("#", 1)[0].split("?", 1)[0]
        return f"https://registry.npmjs.org/{name}"
    return None


X_PROFILE_RE = re.compile(r"^https://(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})(?:[/?#]|$)")

# x.com answers 403 to a non-browser client for public profiles that exist, so
# a plain header check cannot tell a live account from a dead one. A browser
# User-Agent gets the real answer: 200 live, 404 gone.
BROWSER_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


def x_profile_is_live(url: str) -> bool | None:
    """True/False for a definite answer, None when the probe says nothing."""
    match = X_PROFILE_RE.match(url)
    if not match:
        return None
    req = urllib.request.Request(
        f"https://x.com/{match.group(1)}",
        method="GET",
        headers={"User-Agent": BROWSER_UA, "Accept": "text/html"},
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return 200 <= resp.status < 400
    except urllib.error.HTTPError as exc:
        if exc.code in {403, 429}:
            return None  # rate limited or still challenged; do not guess
        return False
    except Exception:
        return None


def registry_is_live(api_url: str) -> bool:
    req = urllib.request.Request(api_url, method="GET", headers={
        "User-Agent": "linux-defender-doc-link-check",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def tracked_docs() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / p for p in out.stdout.splitlines()
            if p.endswith((".md", ".mdx")) and not any(part in SKIP_PARTS for part in Path(p).parts)]


def check(url: str) -> tuple[str, str, str]:
    req = urllib.request.Request(url, method="GET", headers={
        "User-Agent": "linux-defender-doc-link-check",
        "Range": "bytes=0-0",
    })
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return (url, "ok", str(resp.status))
        except urllib.error.HTTPError as exc:
            workflow = WORKFLOW_URL_RE.search(url)
            if exc.code == 404 and workflow and (ROOT / ".github/workflows" / workflow.group(1)).exists():
                return (url, "skip", "workflow exists locally; not yet published")
            blob = BLOB_URL_RE.search(url)
            if exc.code == 404 and blob and (ROOT / blob.group(1)).exists():
                return (url, "skip", "file exists locally; not yet published")
            current_release = CURRENT_RELEASE_RE.search(url)
            if (
                exc.code == 404
                and current_release
                and current_release.group(1) == current_version()
            ):
                return (
                    url,
                    "skip",
                    "current release tag is not published yet; the release post links it before tagging",
                )
            if exc.code in {429, 500, 502, 503, 504}:
                if attempt < 2:
                    time.sleep(1 + attempt)  # transient upstream outage, retry
                    continue
                return (url, "skip", f"HTTP {exc.code} after 3 attempts (upstream outage)")
            if exc.code in {403, 404}:
                api = registry_verification(url)
                if api and registry_is_live(api):
                    return (url, "skip", "page blocks link checkers; package verified via registry API")
                # One browser-UA probe answers for both codes: a 403 means the
                # account page blocks plain clients, a 404 that it is gone. Asking
                # twice wasted a request against x.com's rate limiter, which is
                # why the weekly run started failing (2026-12-07).
                if exc.code in {403, 404} and X_PROFILE_RE.match(url):
                    live = x_profile_is_live(url)
                    if live is True:
                        return (url, "skip", "social profile blocks link checkers; browser user agent says it exists")
                    if live is False:
                        return (url, "dead", str(exc.code))
                    # A challenged or rate-limited probe proves nothing; retrying
                    # would only spend more of the same budget.
                    return (url, "skip", "social profile probe was challenged or rate limited")
            return (url, "dead", str(exc.code))  # 403/404/410 are dead links
        except Exception as exc:
            if attempt < 2:
                time.sleep(1 + attempt)  # transient DNS/TLS/timeout, retry
                continue
            return (url, "skip", type(exc).__name__)
    return (url, "skip", "unknown")


def main() -> int:
    if not network_egress_available():
        print(
            "SKIP: no outbound HTTPS egress in this environment; "
            "external link check deferred",
            file=sys.stderr,
        )
        return 0

    docs = tracked_docs()
    locations: dict[str, set[str]] = {}
    for doc in docs:
        text = CODE_RE.sub(" ", doc.read_text(encoding="utf-8", errors="replace"))
        for url in URL_RE.findall(text):
            url = url.rstrip(".,;:")
            locations.setdefault(url, set()).add(doc.relative_to(ROOT).as_posix())

    dead: list[str] = []
    skipped: list[str] = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(check, url) for url in sorted(locations)]
        for future in as_completed(futures):
            url, status, detail = future.result()
            where = ", ".join(sorted(locations[url]))
            if status == "dead":
                dead.append(f"{url} -> HTTP {detail} ({where})")
            elif status == "skip":
                skipped.append(f"{url} -> {detail} ({where})")

    for item in sorted(skipped):
        print(f"SKIP (offline?): {item}", file=sys.stderr)
    if not locations:
        print("No external links found to check", file=sys.stderr)
        return 1
    if len(skipped) == len(locations):
        if not network_egress_available():
            print(
                "SKIP: no outbound HTTPS egress in this environment; "
                "external link check deferred",
                file=sys.stderr,
            )
            return 0
        print("All external links were skipped; network outage cannot prove links are live", file=sys.stderr)
        return 1
    if dead:
        print("Dead external links:", file=sys.stderr)
        for item in sorted(dead):
            print(f"  {item}", file=sys.stderr)
        print(f"{len(dead)} dead external link(s)", file=sys.stderr)
        return 1
    print(f"External links OK: {len(locations)} URL(s) checked in {len(docs)} docs, {len(skipped)} skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
