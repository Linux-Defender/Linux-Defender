#!/usr/bin/env python3
"""Fail when install/download/build guidance drifts across distributions/formats.

Covers the README, installation guide, development guide, daemon guide, all eight
packaging READMEs, and the surfaces that restate the same facts: the landing-page
hero, the install cards, the app's About dialog and the format recommender. Every
supported family/format must be described, and no format may claim to bundle the
host ClamAV engine or database.

Set LD_AUDIT_ROOT to audit a copy of the tree instead.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

# The repository root is normally the script's parent, but tests and audits point
# the guard at a copy (LD_AUDIT_ROOT) so they can prove a rule fails without
# editing the tracked tree.
import os

ROOT = Path(os.environ.get("LD_AUDIT_ROOT") or Path(__file__).resolve().parent.parent).resolve()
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
    download = read("website/src/content/docs/docs/download.md")
    faq = read("website/src/content/docs/docs/guides/faq.md")
    troubleshooting = read("website/src/content/docs/docs/troubleshooting.md")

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
        "flatpak run io.github.linux_defender.linux-defender",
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
    for row_prefix in ("| Native DEB |", "| Fedora/RHEL RPM |", "| Arch Linux helper |", "| Flatpak, AppImage, AUR, source |", "| Snap |"):
        if row_prefix not in install:
            failures.append(f"installation.md misses privileged-helper row {row_prefix}")

    # Flatpak/AppImage helper behavior and the release automation boundary must
    # stay explicit in user-facing guidance, not just the package READMEs.
    for label, text in (
        ("installation.md", install),
        ("download.md", download),
        ("guides/faq.md", faq),
        ("troubleshooting.md", troubleshooting),
    ):
        if "Flatpak and AppImage release assets do not include" not in text:
            failures.append(f"{label} misses Flatpak/AppImage privileged-helper guidance")
        if "nothing installs or starts" not in text.lower():
            failures.append(f"{label} misses the no-automatic-install/start helper boundary")
    for label, text in (("installation.md", install), ("download.md", download)):
        if "Release automation does not run live privileged/Polkit actions" not in text:
            failures.append(f"{label} misses the live verification boundary")
    # Upgraded Flatpaks can leave the legacy app-ID bundle installed beside the
    # current one; both launchers say "Linux Defender" and About reports the
    # running version. Keep the exact cleanup and launch commands visible.
    for label, text in (
        ("README.md", readme),
        ("flathub/README.md", read("flathub/README.md")),
        ("installation.md", install),
        ("website/mdx-reference/installation.mdx", read("website/mdx-reference/installation.mdx")),
        ("guides/faq.md", faq),
        ("website/mdx-reference/guides_faq.mdx", read("website/mdx-reference/guides_faq.mdx")),
        ("troubleshooting.md", troubleshooting),
        ("website/mdx-reference/troubleshooting.mdx", read("website/mdx-reference/troubleshooting.mdx")),
    ):
        for token in (
            "flatpak uninstall io.github.linuxdefender.linuxdefender",
            "flatpak run io.github.linux_defender.linux-defender",
            "About shows the version",
        ):
            if token not in text:
                failures.append(f"{label} misses legacy Flatpak cleanup guidance: {token}")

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
        "debian/README.md", "rpm/README.md", "arch/README.md", "appimage/README.md",
        "flathub/README.md", "snap/README.md", "arch/aur/README.md",
    ):
        text = read(rel)
        if "ClamAV" not in text or not any(
            word in text.lower() for word in ("bundle", "host clamav", "host tools")
        ):
            failures.append(f"{rel} misses the host-ClamAV/no-bundling boundary")
    for rel in ("appimage/README.md", "flathub/README.md", "snap/README.md"):
        text = " ".join(read(rel).split()).lower()
        for token in ("privileged helper", "polkit", "nothing installs or starts"):
            if token not in text:
                failures.append(f"{rel} misses helper boundary guidance: {token}")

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
        "flatpak uninstall io.github.linux_defender.linux-defender",
        "snap remove linux-defender",
        "sudo pacman -R linux-defender-privileged-helper",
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

    # The landing page and the app's About dialog state the same product facts as
    # the guides. Nothing read them before, so the hero advertised six formats
    # and no Nix while all seven shipped, and the About dialog listed only the
    # licence. Every shipped format must appear in each surface that names them.
    shipped = ("DEB", "RPM", "Arch helper", "AppImage", "Flatpak", "Snap", "AUR", "Nix")
    hero = read("website/src/components/Hero.astro")
    tabs = read("website/src/components/InstallTabs.astro")
    about = read("desktop/src/App.tsx")
    if not hero:
        failures.append("website/src/components/Hero.astro is missing")
    else:
        for token in shipped:
            if token not in hero:
                failures.append(f"Hero.astro does not name the shipped format {token}")
        for fact in ("Host ClamAV, never bundled", "License", "Runtime", "Formats"):
            if fact not in hero:
                failures.append(f"Hero.astro lost the product fact {fact}")
    for token in shipped:
        if token not in tabs:
            failures.append(f"InstallTabs.astro does not name the shipped format {token}")
    if 'badge: "Preview"' in tabs or "ships from the next release" in tabs:
        failures.append("InstallTabs.astro regressed to preview or next-release AppImage/Snap wording")
    for token in ("privileged helper", "Polkit", "Nothing installs or starts", "x86_64", "aarch64"):
        if token.lower() not in tabs.lower():
            failures.append(f"InstallTabs.astro misses release/helper guidance: {token}")
    # A format can be mentioned in prose while its install card is gone. The card
    # id is the structural anchor, so require one per shipped format.
    for card in ("install-deb", "install-rpm", "install-appimage", "install-flatpak",
                 "install-snap", "install-arch", "install-arch-helper", "install-nix"):
        if f'id: "{card}"' not in tabs:
            failures.append(f"InstallTabs.astro has no install card for {card}")
    # Every install card needs an in-page anchor, and every hero chip must land on
    # a real card: a chip pointing at a deleted id scrolled nowhere.
    card_ids = set(re.findall(r'id: "(install-[\w-]+)"', tabs))
    for card_id in sorted(card_ids):
        if f'id="{card_id}"' not in tabs and f'id={{{"format.id"}}}' not in tabs:
            failures.append(f"InstallTabs.astro has no element with id {card_id}")
    # Parse the chips array itself. A bare substring test passed while the chip
    # was deleted, because the format name survives in comments and prose.
    chips_block = hero.split("const formats = [", 1)[1].split("];", 1)[0] if "const formats = [" in hero else ""
    chips = dict(re.findall(r'\{ label: "([^"]+)", href: "#([\w-]+)" \}', chips_block))
    if not chips:
        failures.append("Hero.astro has no parseable format chips")
    # Every shipped format needs its own chip, not just a mention somewhere in the
    # file: prose and comments keep the name alive after the chip is deleted.
    chip_labels = set(chips)
    for token in shipped:
        if token == "Arch helper":
            if not any("arch helper" in label.lower() for label in chip_labels):
                failures.append("Hero.astro has no Arch helper chip")
            continue
        if token == "AUR" and "Arch Linux" in chip_labels:
            continue          # the Arch chip covers both AUR and the Arch helper
        if token == "DEB" and ".deb" in chip_labels:
            continue          # the .deb chip is the DEB card
        if not any(token.lower() in label.lower() for label in chip_labels):
            failures.append(f"Hero.astro has no format chip for {token}")
    # "Source" points at the build-and-test section, not an install card, so only
    # install-* targets are checked against card ids.
    for label, href in chips.items():
        if href.startswith("install-") and href not in card_ids:
            failures.append(f"Hero.astro chip {label} links #{href} but no install card has that id")
    # The About dialog is the in-app copy of the hero facts.
    for token in shipped:
        if token not in about:
            failures.append(f"App.tsx About dialog does not name the shipped format {token}")
    for fact in ("Host ClamAV, never bundled", "Formats", "Runtime"):
        if fact not in about:
            failures.append(f"App.tsx About dialog lost the product fact {fact}")
    # The recommender must actually answer for every host family the guides
    # document, so it is run against stubbed os-release files instead of being
    # grepped: a branch that exists but never fires is still broken.
    recommend_path = ROOT / "scripts/recommend-format.sh"
    if not recommend_path.is_file():
        failures.append("scripts/recommend-format.sh is missing")
    else:
        script = recommend_path.read_text(encoding="utf-8")
        for family, expected in (
            ("nixos", "Nix flake"),
            ("arch", "AUR"),
            ("fedora", "RPM"),
            ("debian", "DEB"),
            ("opensuse-tumbleweed", "AppImage"),
        ):
            with tempfile.TemporaryDirectory(prefix="ld-recommend-") as tmp:
                stub = Path(tmp) / "os-release"
                stub.write_text(f"ID={family}\n", encoding="utf-8")
                # Point the script's os-release read at the stub; behaviour is
                # otherwise unchanged, so this exercises the real case arms.
                probe = Path(tmp) / "probe.sh"
                probe.write_text(script.replace("/etc/os-release", str(stub)), encoding="utf-8")
                result = subprocess.run(["bash", str(probe)], capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                failures.append(f"recommend-format.sh failed for {family}: {result.stderr.strip()[:120]}")
            elif expected not in result.stdout:
                failures.append(f"recommend-format.sh recommends nothing matching {expected} for {family}")
        if "All eight formats" not in script:
            failures.append("recommend-format.sh no longer states that all eight formats exist")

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
