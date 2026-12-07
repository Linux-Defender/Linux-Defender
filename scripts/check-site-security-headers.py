#!/usr/bin/env python3
"""Checks the portable security headers and the giscus frame allowance.

GitHub Pages ignores website/public/_headers, but Cloudflare and Netlify honour
it, so the file is the portable contract. It shipped without frame-src, which
falls back to default-src self and silently blocks the giscus iframe elsewhere
while working on Pages. When the comment widget is on, the CSP must allow
exactly https://giscus.app and nothing wider.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def first_block(text: str) -> str:
    """Return the site-wide block, under a bare /* line."""
    collected: list[str] = []
    inside = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped == "/" + "*":
            inside = True
            continue
        if inside and line and not line[0].isspace():
            break
        if inside:
            collected.append(stripped)
    return chr(10).join(collected)


def main() -> int:
    headers = ROOT / "website" / "public" / "_headers"
    comments = ROOT / "website" / "src" / "components" / "Comments.astro"
    problems: list[str] = []

    if not headers.is_file():
        print("Site security headers: website/public/_headers is missing", file=sys.stderr)
        return 1

    block = first_block(headers.read_text(encoding="utf-8"))
    lowered = block.lower()
    for header in ("x-content-type-options", "referrer-policy", "permissions-policy",
                   "x-frame-options", "content-security-policy"):
        if header + ":" not in lowered:
            problems.append("the site-wide block lost " + header)

    csp = next((line for line in block.splitlines() if line.lower().startswith("content-security-policy:")), "")
    ancestors = "frame-ancestors " + chr(39) + "none" + chr(39)
    if ancestors not in csp:
        problems.append("CSP lost frame-ancestors none")

    source = comments.read_text(encoding="utf-8") if comments.is_file() else ""
    if "const GISCUS_ENABLED = true" in source:
        if "frame-src https://giscus.app" not in csp:
            problems.append(
                "GISCUS_ENABLED is true but the CSP has no frame-src https://giscus.app; "
                "on any host that honours _headers the widget would be blocked"
            )
    elif "frame-src" in csp and "giscus" in csp:
        problems.append("giscus is switched off but the CSP still allows its frame")

    # The blog feed is served from this site as /blog/feed/, so no third-party
    # frame is needed and every frame the policy allows must be one we own.
    if "frame-src" in csp and "http" in csp.split("frame-src", 1)[1].split(";", 1)[0]:
        allowed = [token for token in csp.split("frame-src", 1)[1].split(";", 1)[0].split()
                   if token.startswith("http")]
        unexpected = [token for token in allowed if token != "https://giscus.app"]
        if unexpected:
            problems.append("CSP allows unrelated frames: " + ", ".join(unexpected))

    if problems:
        print("Site security header failures:", file=sys.stderr)
        for problem in problems:
            print("  " + problem, file=sys.stderr)
        return 1

    mode = "giscus frame allowed" if "giscus" in csp else "no third-party frames"
    print("Site security headers OK: portable CSP present, " + mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
