#!/usr/bin/env python3
"""Keep app and website host-ClamAV setup guidance identical and upstream-synced."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "desktop/src/pages/Components.tsx"
SITE = ROOT / "website/src/content/docs/docs/reference/scan-backends.md"
AUDIT_GUIDE = ROOT / "website/src/content/docs/docs/guides/security-audit.md"
INSTALL_GUIDE = ROOT / "website/src/content/docs/docs/installation.md"
INSTALL_MIRROR = ROOT / "website/mdx-reference/installation.mdx"
MATRIX = ROOT / "docs/clamui-fork/PARITY-MATRIX.md"
POT = ROOT / "po/linux-defender.pot"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def main() -> int:
    failures: list[str] = []
    app, site = read(APP), read(SITE)
    for label in (
        "Ubuntu/Debian",
        "Fedora Workstation",
        "Fedora Atomic",
        "Arch Linux",
        "openSUSE Tumbleweed/Leap",
        # Added 2026-12-15: the list stopped at the five the gate already
        # knew, so NixOS, Snap, Alpine, Gentoo and Void shipped with no
        # guidance in either place and nobody could see it.
        "NixOS / Nix",
        "Any distribution (Snap)",
        "Alpine Linux",
        "Gentoo",
        "Void Linux",
    ):
        if label not in app:
            failures.append(f"app component guides miss {label}")
        if label not in site:
            failures.append(f"website daemon guide misses {label}")
    for command in (
        "sudo apt install clamav", "sudo dnf install clamav",
        "sudo rpm-ostree install clamav", "sudo pacman -S clamav",
        "sudo zypper install clamav",
        "sudo apt install clamav-freshclam", "sudo dnf install clamav-freshclam",
        "sudo rpm-ostree install clamav-freshclam",
        "sudo apt install clamav-daemon", "sudo dnf install clamd clamav-freshclam",
        "sudo systemctl enable --now clamav-daemon",
        "sudo systemctl enable --now clamd@scan",
        "sudo rpm-ostree install clamd clamav-freshclam",
        "clamdscan --config-file=/etc/clamd.d/scan.conf --ping 3",
        "nix profile install nixpkgs#clamav",
        "sudo snap install clamav",
        "sudo apk add clamav",
        "sudo emerge app-antivirus/clamav",
        "sudo xbps-install clamav",
    ):
        if command not in app:
            failures.append(f"app component guidance lost: {command}")
        if command not in site:
            failures.append(f"website daemon guidance lost: {command}")
    warning = "Setup instructions are copy-only. Linux Defender never installs packages or starts services for you."
    for token in ("audit.install_target", "audit.service_action", "Install {name}", "Start {name}"):
        if token not in app:
            failures.append(f"Components lost its explicit setup action wiring: {token}")
    if warning in app:
        failures.append("Components still claims setup is copy-only")
    if "Open Security Audit" in app or 'navigate("audit")' in app:
        failures.append("Components must not link to the Audit page")
    guide = read(AUDIT_GUIDE)
    for token in ("Install {name}", "Run all security scans", "Start fail2ban", "Stop fail2ban", "ClamAV daemon", "Run {tool}"):
        if token not in guide:
            failures.append(f"website audit guide lost automatic-setup guidance: {token}")
    if "copy-only" in guide or "never installs packages" in guide:
        failures.append("website audit guide still claims setup is copy-only")
    for path, label in ((INSTALL_GUIDE, "installation guide"), (INSTALL_MIRROR, "installation MDX mirror")):
        install = read(path)
        for token in ("Install {name}", "Start/Stop clamd", "administrator authorization", "never installs or starts anything on app open or exit"):
            if token not in install:
                failures.append(f"website {label} lost current Components setup guidance: {token}")
        if "The page never installs or starts anything" in install:
            failures.append(f"website {label} still claims the Components page is copy-only")
    pot = read(POT)
    for token in ("Install {name}", "Installed {name}", "Installed {name}. Reboot to finish.", "Administrator authorization for installing packages is unavailable."):
        if token not in pot:
            failures.append(f"gettext template is missing setup-action string: {token}")
    if "Setup instructions are copy-only" in pot:
        failures.append("copy-only warning is still in the POT")

    matrix = read(MATRIX)
    if "14362e804b65f44e9e4e777a1c13b98c36b1a926" not in matrix:
        failures.append("parity matrix does not record the reviewed upstream snapshot 14362e8")
    if "component guides" not in matrix:
        failures.append("parity matrix does not record the host-tool guide disposition")

    if failures:
        print("Host-tool guidance failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} guidance failure(s)", file=sys.stderr)
        return 1
    print("Host-tool guidance OK: app/site commands and upstream disposition aligned")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
