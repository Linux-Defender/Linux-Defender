#!/usr/bin/env python3
"""Fail when install/download/build guidance drifts across distributions/formats.

Covers the README, installation guide, development guide, daemon guide, and all
six packaging READMEs. Every supported family/format must be described, and no
format may claim to bundle the host ClamAV engine or database.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNINSTALL = ROOT / "uninstall.sh"


def read(rel: str) -> str:
    path = ROOT / rel
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def main() -> int:
    failures: list[str] = []
    readme = read("README.md")
    install = read("website/src/content/docs/docs/installation.md")
    dev = read("website/src/content/docs/docs/contributing/development.md")
    daemons = read("website/src/content/docs/docs/reference/scan-backends.md")

    # Host ClamAV install commands for every documented family.
    for label, command in (
        ("Debian/Ubuntu", "sudo apt install clamav clamav-freshclam"),
        ("Arch/CachyOS", "sudo pacman -S --needed clamav"),
        ("Fedora", "sudo dnf install clamav clamav-freshclam"),
        ("Fedora Atomic", "sudo rpm-ostree install clamav clamav-freshclam"),
        ("openSUSE", "sudo zypper install clamav"),
    ):
        if command not in readme:
            failures.append(f"README.md misses host ClamAV command for {label}")

    # Install guide: release status + compatibility table cover every format.
    for token in ("Snap", "AUR", "Flatpak", "AppImage", "DEB", "RPM"):
        if token not in install:
            failures.append(f"installation.md omits {token} from release status")
    for row in ("CachyOS / Arch", "Debian / Ubuntu", "Fedora", "Fedora Atomic",
                "openSUSE Tumbleweed/Leap", "AUR (Arch derivatives)", "Snap",
                "Flatpak", "AppImage"):
        if f"| {row} |" not in install:
            failures.append(f"installation.md compatibility table misses {row}")

    # Cross-distro and per-format guidance must stay in the installation guide.
    for token in (
        "CachyOS or Arch Linux", "clamscan --version", "freshclam --version",
        "clamdscan --ping", "dpkg --print-architecture", "do not mix versions",
        "no Linux Defender GUI RPM", "rpm-ostree install", "sudo reboot",
        "chmod +x Linux-Defender-", ".zsync", "AppImageUpdate",
        "flatpak run io.github.linuxdefender.linuxdefender",
        "--filesystem=/path/to/directory", "flatpak-spawn --host",
        "snap install --dangerous --classic", "/snap/bin/linux-defender.scheduled-scan",
        "dpkg-sig --verify", "rpm --checksig", "gpgv --keyring",
    ):
        if token == "CachyOS or Arch Linux":
            if token in install.split("---", 2)[1] if install.count("---") >= 2 else token in install:
                failures.append("installation.md frontmatter still frames the guide as Arch-only")
            continue
        if token not in install:
            failures.append(f"installation.md misses per-format guidance token: {token}")
    for row_prefix in ("| Native DEB |", "| Fedora/RHEL RPM |", "| Flatpak, AppImage, AUR, source |", "| Snap |"):
        if row_prefix not in install:
            failures.append(f"installation.md misses privileged-helper row {row_prefix}")

    # Daemon commands: all five families.
    for command in (
        "sudo systemctl enable --now clamav-daemon",
        "sudo systemctl enable --now clamd@scan",
        "sudo systemctl enable --now clamd",
    ):
        if command not in daemons:
            failures.append(f"scan-backends.md misses daemon command {command}")

    # Development prerequisites for all build families.
    for section in ("### Debian or Ubuntu", "### Fedora", "### Fedora Atomic", "### openSUSE"):
        if section not in dev:
            failures.append(f"development.md misses prerequisites section {section}")
    if "webkit2gtk4.1-devel" not in dev or "webkit2gtk3-devel" not in dev:
        failures.append("development.md misses WebKitGTK 4.1 prerequisite commands")

    # Every format README must state the host-ClamAV boundary.
    for rel in (
        "debian/README.md", "rpm/README.md", "appimage/README.md",
        "flathub/README.md", "snap/README.md", "aur/README.md",
    ):
        text = read(rel)
        if "ClamAV" not in text or not any(
            word in text.lower() for word in ("bundle", "host clamav", "host tools")
        ):
            failures.append(f"{rel} misses the host-ClamAV/no-bundling boundary")

    # snap README must not claim system libraries or a strict host boundary.
    snap = read("snap/README.md")
    for stale in ("uses the system", "through the snap boundary"):
        if stale in snap:
            failures.append(f"snap/README.md retains stale claim: {stale}")

    # Installing without a documented way back is a one-way door. Removal is
    # per format, and the local native path is the checked-in script that keeps
    # user data - which the guide must say, because a reader will otherwise
    # assume the worst and keep an app they no longer want.
    install = read("website/src/content/docs/docs/installation.md")
    for needle in (
        "## Remove Linux Defender",
        "flatpak uninstall io.github.linuxdefender.linuxdefender",
        "snap remove linux-defender",
        "sudo apt remove linux-defender",
        "./uninstall.sh",
        "uninstall.sh --system",
    ):
        if needle not in install:
            failures.append(f"installation.md is missing removal guidance: {needle}")
    if "never deletes your settings" not in install:
        failures.append("installation.md does not say that removal keeps user data")
    if UNINSTALL.is_file():
        script = UNINSTALL.read_text(encoding="utf-8")
        if "Your Linux Defender settings and data were retained" not in script:
            failures.append("uninstall.sh no longer promises to retain user data")

    if failures:
        print("Install guidance failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} install guidance failure(s)", file=sys.stderr)
        return 1
    print("Install guidance OK: all distros and formats documented consistently")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
