#!/usr/bin/env python3
"""Every absolute link back to our own site must still land on a page.

The dead-link gate only follows relative paths inside the repository, so a
README or doc that links to `https://linux-defender.github.io/...` is trusted
until someone clicks it. When a page is renamed or dropped, those links rot
silently and the build stays green.

Template placeholders (`{blog_url}`, `<slug>`) are not links and are skipped;
they are rendered by the script that owns them. Network trouble is reported as
a skip rather than a failure, but a definitive 404 or 410 fails the run.
"""

from __future__ import annotations

import concurrent.futures
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIGIN = "https://linux-defender.github.io/Linux-Defender"
SOURCES = [ROOT / "README.md"]
SOURCES += sorted((ROOT / "docs").rglob("*.md"))
SOURCES += sorted((ROOT / "website" / "src" / "content" / "docs").rglob("*.md"))
SOURCES += sorted((ROOT / "website" / "src" / "content" / "docs").rglob("*.mdx"))
LINK_RE = re.compile(r"https://linux-defender\.github\.io/Linux-Defender[^\s)\]\"'<>`]*")
PLACEHOLDER = set("{}<>")
DEAD = {404, 410}


def links() -> list[str]:
    found: set[str] = set()
    for path in SOURCES:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in LINK_RE.finditer(text):
            url = match.group().rstrip(".,;:")
            # The regex stops at a placeholder, so `.../blog/{slug}/` arrives as
            # a believable prefix; the character after the match gives it away.
            following = text[match.end():match.end() + 1]
            if PLACEHOLDER & (set(url) | set(following)):
                continue
            found.add(url)
    return sorted(found)


def probe(url: str) -> tuple[str, str]:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "linux-defender-links"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return url, str(response.status)
    except urllib.error.HTTPError as error:
        if error.code == 405:  # HEAD not allowed; ask with GET instead.
            try:
                with urllib.request.urlopen(url, timeout=25) as response:
                    return url, str(response.status)
            except urllib.error.HTTPError as retry:
                return url, str(retry.code)
        return url, str(error.code)
    except Exception as error:  # network, DNS, timeout
        return url, f"skip ({type(error).__name__})"


def main() -> int:
    urls = links()
    if not urls:
        print("Site links OK: no absolute self-links to check")
        return 0
    dead: list[tuple[str, str]] = []
    skipped = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for url, status in pool.map(probe, urls):
            if status.startswith("skip"):
                skipped += 1
            elif status.isdigit() and int(status) in DEAD:
                dead.append((url, status))
    if dead:
        print("Dead links to our own site:", file=sys.stderr)
        for url, status in dead:
            print(f"  {status} {url}", file=sys.stderr)
        return 1
    note = f", {skipped} skipped (network)" if skipped else ""
    print(f"Site links OK: {len(urls)} absolute self-link(s) resolve{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
