#!/usr/bin/env python3
"""Fail when packaging stops shipping the MIT license or stages build-only keys.

Every format must include the project LICENSE in its package; the signing key
is a build-time input compiled into the binary and must never be shipped.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_ID = "io.github.linux_defender.linux-defender"
FLATHUB_MANIFEST = f"flathub/{APP_ID}.yml"
FLATHUB_LOCAL_MANIFEST = f"flathub/{APP_ID}.local.yml"

LICENSE_FILES = (
    "debian/build-deb.sh",
    "debian/build-privileged-helper-deb.sh",
    "rpm/linux-defender-privileged-helper.spec",
    "rpm/build-privileged-helper-rpm.sh",
    "arch/PKGBUILD",
    "arch/build-privileged-helper-pkg.sh",
    "appimage/build-appimage.sh",
    FLATHUB_MANIFEST,
    FLATHUB_LOCAL_MANIFEST,
    "snap/snapcraft.yaml",
    "arch/aur/PKGBUILD",
    "arch/aur/linux-defender-privileged-helper/PKGBUILD",
)


def read(rel: str) -> str:
    path = ROOT / rel
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def main() -> int:
    failures: list[str] = []
    for rel in LICENSE_FILES:
        text = read(rel)
        if "LICENSE" not in text:
            failures.append(f"{rel}: project LICENSE is not staged")
    for rel in LICENSE_FILES:
        if "signing-key.asc" in read(rel):
            failures.append(f"{rel}: build-only signing key is staged into a package")
    license_dir_line = f"/app/share/licenses/{APP_ID}/LICENSE"
    for rel in (FLATHUB_MANIFEST, FLATHUB_LOCAL_MANIFEST):
        if license_dir_line not in read(rel):
            failures.append(
                f"{rel}: Flathub requires LICENSE under /app/share/licenses/{APP_ID}"
            )
    # The Flathub submission manifest is never built by this repository's CI
    # (only the `.local` twin is), so pin its directives to the twin's. Comments
    # legitimately differ (submission notes vs developer notes); a changed
    # build directive in only one file would ship a version Flathub reviewers
    # never exercised.
    def directives(text: str) -> list[str]:
        return [
            line.rstrip()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]

    if directives(read(FLATHUB_MANIFEST)) != directives(read(FLATHUB_LOCAL_MANIFEST)):
        failures.append(
            f"{FLATHUB_MANIFEST}: build directives differ from the built {FLATHUB_LOCAL_MANIFEST}"
        )
    if "linux-defender-privileged-helper=$pkgver:" not in read("arch/aur/PKGBUILD"):
        failures.append("arch/aur/PKGBUILD: optional helper must be version-pinned")
    if failures:
        print("Packaging license failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Packaging license OK: all formats ship LICENSE, build keys are not staged, Flathub manifest matches the built twin")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
