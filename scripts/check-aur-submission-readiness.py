#!/usr/bin/env python3
"""Fail when the AUR submission recipes drift from a ready, human-submittable state.

This does not contact the AUR and never submits anything. It proves the local
recipes have maintainer metadata, matching version/commit/checksum pins, valid
Arch and AUR fields, and consistent `.SRCINFO` output before a maintainer copies
them to the AUR account. The actual AUR push remains a documented human step.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(os.environ.get("LD_AUDIT_ROOT") or Path(__file__).resolve().parent.parent).resolve()
RECIPES = (
    (ROOT / "arch/aur/PKGBUILD", ROOT / "arch/aur/.SRCINFO", "linux-defender"),
    (
        ROOT / "arch/aur/linux-defender-privileged-helper/PKGBUILD",
        ROOT / "arch/aur/linux-defender-privileged-helper/.SRCINFO",
        "linux-defender-privileged-helper",
    ),
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def main() -> int:
    failures: list[str] = []
    version_match = re.search(r'^version\s*=\s*"([^"]+)"', read(ROOT / "Cargo.toml"), re.M)
    if not version_match:
        failures.append("Cargo.toml has no workspace version")
        version = ""
    else:
        version = version_match.group(1)

    commits: set[str] = set()
    checksums: set[str] = set()
    for pkgbuild_path, srcinfo_path, expected_name in RECIPES:
        rel = pkgbuild_path.relative_to(ROOT)
        pkgbuild = read(pkgbuild_path)
        srcinfo = read(srcinfo_path)
        if not pkgbuild:
            failures.append(f"{rel}: missing PKGBUILD")
            continue
        if not srcinfo:
            failures.append(f"{srcinfo_path.relative_to(ROOT)}: missing .SRCINFO")
        if not re.search(r"^#\s*Maintainer:", pkgbuild, re.M):
            failures.append(f"{rel}: missing AUR Maintainer header")
        name = re.search(r"^pkgname=([A-Za-z0-9._+-]+)$", pkgbuild, re.M)
        if not name or name.group(1) != expected_name:
            failures.append(f"{rel}: pkgname must be {expected_name}")
        pkgver = re.search(r"^pkgver=([^\s#]+)$", pkgbuild, re.M)
        if not pkgver or pkgver.group(1) != version:
            failures.append(f"{rel}: pkgver must match workspace version {version}")
        if not re.search(r"^pkgrel=[0-9]+$", pkgbuild, re.M):
            failures.append(f"{rel}: pkgrel must be a positive integer")
        for field in ("pkgdesc", "url", "license", "arch", "depends", "makedepends", "_commit", "source", "sha256sums"):
            if not re.search(rf"^{re.escape(field)}=", pkgbuild, re.M):
                failures.append(f"{rel}: missing {field}")
        if "source=(" not in pkgbuild or "github.com/Linux-Defender/Linux-Defender/archive/$_commit.tar.gz" not in pkgbuild:
            failures.append(f"{rel}: source must pin the release commit archive")
        if "signing-key.asc" in pkgbuild or ".cvd" in pkgbuild or ".cld" in pkgbuild:
            failures.append(f"{rel}: AUR source recipe must not bundle signing keys or ClamAV databases")
        if "x86_64" not in pkgbuild and "any" not in pkgbuild:
            failures.append(f"{rel}: missing supported Arch architecture")
        commit_match = re.search(r"^_commit=([0-9a-f]{40})$", pkgbuild, re.M)
        if not commit_match:
            failures.append(f"{rel}: _commit must be a full 40-character commit SHA")
        else:
            commits.add(commit_match.group(1))
        checksum_match = re.search(r"^sha256sums=\('([0-9a-f]{64})'\)$", pkgbuild, re.M)
        if not checksum_match:
            failures.append(f"{rel}: sha256sums must pin one SHA-256 checksum")
        else:
            checksums.add(checksum_match.group(1))

        if srcinfo:
            if not re.search(rf"^pkgbase = {re.escape(expected_name)}$", srcinfo, re.M):
                failures.append(f"{srcinfo_path.relative_to(ROOT)}: pkgbase does not match {expected_name}")
            if not re.search(rf"^\tpkgver = {re.escape(version)}$", srcinfo, re.M):
                failures.append(f"{srcinfo_path.relative_to(ROOT)}: pkgver does not match {version}")
            for arch in ("x86_64", "aarch64"):
                if f"\tarch = {arch}\n" not in srcinfo:
                    failures.append(f"{srcinfo_path.relative_to(ROOT)}: missing arch {arch}")
            if "\tsource = " not in srcinfo and expected_name != "linux-defender-privileged-helper":
                failures.append(f"{srcinfo_path.relative_to(ROOT)}: source missing")
            if "signing-key.asc" in srcinfo or ".cvd" in srcinfo or ".cld" in srcinfo:
                failures.append(f"{srcinfo_path.relative_to(ROOT)}: must not reference signing keys or ClamAV databases")

    if len(commits) > 1:
        failures.append("app and helper AUR recipes pin different release commits")
    if len(checksums) > 1:
        failures.append("app and helper AUR recipes pin different archive SHA-256 values")
    readme = read(ROOT / "arch/aur/README.md")
    for token in ("AUR", "scripts/pin-aur-release.py", "makepkg --printsrcinfo"):
        if token not in readme:
            failures.append(f"arch/aur/README.md misses AUR submission readiness guidance: {token}")

    if failures:
        print("AUR submission readiness failures:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("AUR submission readiness OK (human AUR account submission still required)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
