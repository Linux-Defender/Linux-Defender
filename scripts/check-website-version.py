#!/usr/bin/env python3
"""Fail when the website's pinned version literal drifts from Cargo.toml.

The dated blog archive is intentionally excluded: each post records the release
it announced, so rewriting those numbers would falsify history. Current-version
claims live in the docs, the landing components, and the feed, which are all in
scope below.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    manifest = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    match = re.search(r'^version = "([^"]+)"', manifest, re.M)
    if not match:
        print("Cannot read workspace version", file=sys.stderr)
        return 1
    expected = match.group(1)
    stale: list[str] = []
    blog_archive = ROOT / "website/src/content/docs/blog"
    for path in (ROOT / "website/src").rglob("*"):
        if not path.is_file() or path.suffix not in {".astro", ".md", ".mdx", ".ts"}:
            continue
        if blog_archive in path.parents:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not any(token in line for token in ("Linux Defender", "softwareVersion")):
                continue
            # A link to a dated post records that release; it is the same fact
            # as the archive, addressed instead of embedded.
            if "/blog/" in line:
                continue
            for found in re.findall(r"(?<![\d.])\d+\.\d+\.\d+(?![\d.])", line):
                if found != expected and found != "0.0.0":
                    stale.append(f"{path.relative_to(ROOT)}:{number}: {found}")
    if stale:
        print("Website version drift:", file=sys.stderr)
        for item in sorted(set(stale)):
            print(f"  {item}", file=sys.stderr)
        print(f"Expected {expected}", file=sys.stderr)
        return 1
    print(f"Website version OK: {expected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
