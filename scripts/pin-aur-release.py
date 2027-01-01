#!/usr/bin/env python3
"""Re-pin the AUR recipes to a released tag and prove the checksum first.

Both recipes build from a GitHub tree archive pinned by commit, so the
recorded sha256 can only be computed once the tag exists. This script fetches
the archive for the requested tag, verifies it is the tree GitHub serves,
rewrites _commit, pkgver, the source URL and sha256sums in both PKGBUILDs,
regenerates .SRCINFO, and fails closed on any disagreement.

Usage:
    python3 scripts/pin-aur-release.py v0.7.6
    python3 scripts/pin-aur-release.py --check   # offline: pins still agree
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECIPES = [ROOT / "arch/aur/PKGBUILD", ROOT / "arch/aur/linux-defender-privileged-helper/PKGBUILD"]
ARCHIVE = "https://github.com/Linux-Defender/Linux-Defender/archive/{commit}.tar.gz"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def field(text: str, name: str) -> str:
    match = re.search(rf"^{name}=(.+)$", text, re.M)
    if not match:
        raise SystemExit(f"missing {name} in recipe")
    return match.group(1).strip()


def pins() -> list[tuple[Path, str, str, str]]:
    """Return (path, pkgver, commit, sha256) for every recipe."""
    out = []
    for path in RECIPES:
        text = read(path)
        pkgver = field(text, "pkgver")
        commit = field(text, "_commit")
        sha = re.search(r"sha256sums=\('([0-9a-f]{64})'\)", text)
        if not sha:
            raise SystemExit(f"{path} has no single-entry sha256sums")
        out.append((path, pkgver, commit, sha.group(1)))
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", nargs="?", help="release tag, for example v0.7.6")
    parser.add_argument("--check", action="store_true", help="only verify the two recipes agree")
    args = parser.parse_args()

    current = pins()
    versions = {pkgver for _, pkgver, _, _ in current}
    commits = {commit for _, _, commit, _ in current}
    sums = {sha for _, _, _, sha in current}
    problems = []
    if len(versions) != 1:
        problems.append(f"recipes disagree on pkgver: {sorted(versions)}")
    if len(commits) != 1:
        problems.append(f"recipes disagree on _commit: {sorted(commits)}")
    if len(sums) != 1:
        problems.append(f"recipes disagree on sha256: {sorted(sums)}")
    if args.check or not args.tag:
        for problem in problems:
            print(problem, file=sys.stderr)
        if problems:
            return 1
        path, pkgver, commit, sha = current[0]
        print(f"AUR pins agree: {pkgver} @ {commit[:12]} sha256 {sha[:12]}...")
        manifest = re.search(r'^version = "([^"]+)"', read(ROOT / 'Cargo.toml'), re.M)
        if manifest and manifest.group(1) != pkgver:
            print(f"note: recipes pin {pkgver}, workspace is {manifest.group(1)}", file=sys.stderr)
        return 0

    tag = args.tag if args.tag.startswith("v") else f"v{args.tag}"
    version = tag[1:]
    manifest = re.search(r'^version = "([^"]+)"', read(ROOT / 'Cargo.toml'), re.M)
    if not manifest or manifest.group(1) != version:
        print(f"{tag} does not match the workspace version; release it first", file=sys.stderr)
        return 1

    sha_out = subprocess.run(
        ["git", "rev-list", "-n", "1", tag], cwd=ROOT, capture_output=True, text=True
    )
    if sha_out.returncode != 0:
        print(f"tag {tag} is not present locally; fetch tags first", file=sys.stderr)
        return 1
    commit = sha_out.stdout.strip()
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        print(f"cannot resolve {tag} to a commit: {commit!r}", file=sys.stderr)
        return 1

    url = ARCHIVE.format(commit=commit)
    print(f"fetching {url}")
    with urllib.request.urlopen(url, timeout=120) as response:
        payload = response.read()
    sha = hashlib.sha256(payload).hexdigest()
    print(f"archive sha256: {sha}")

    for path, _, old_commit, old_sha in current:
        text = read(path)
        text = re.sub(r'^pkgver=.*$', 'pkgver=' + version, text, flags=re.M)
        text = re.sub(r'^_commit=.*$', '_commit=' + commit, text, flags=re.M)
        text = re.sub(r"sha256sums=\('[0-9a-f]{64}'\)", "sha256sums=('" + sha + "')", text)
        text = text.replace(old_commit, commit).replace(old_sha, sha)
        path.write_text(text, encoding="utf-8")
        print(f"pinned {path.relative_to(ROOT)}")

    for directory in (ROOT / "arch/aur", ROOT / "arch/aur/linux-defender-privileged-helper"):
        result = subprocess.run(
            ["makepkg", "--printsrcinfo"], cwd=directory, capture_output=True, text=True
        )
        if result.returncode != 0:
            print(f"makepkg --printsrcinfo failed in {directory.name}: {result.stderr.strip()}", file=sys.stderr)
            return 1
        (directory / '.SRCINFO').write_text(result.stdout, encoding='utf-8')
        print(f"regenerated {directory.name}/.SRCINFO")

    check = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check-packaging-consistency.py")], capture_output=True, text=True
    )
    sys.stdout.write(check.stdout)
    sys.stderr.write(check.stderr)
    return check.returncode


if __name__ == "__main__":
    raise SystemExit(main())