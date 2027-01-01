#!/usr/bin/env python3
"""Verify every package format stays version-matched, rebranded, and wired.

Covers DEB, RPM helper, Arch helper, AppImage, Flatpak, Snap, AUR (app + helper),
and Nix:
manifests/build scripts, CI workflows, README badges, release asset patterns,
the host-ClamAV boundary, and the canonical app id. AUR-specific invariants
(pinned source commit, tarball hash, generated .SRCINFO) are included here so
there is one checker for all packaging instead of a special case.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = "io.github.linux_defender.linux-defender"
AUR = ROOT / "arch/aur"
APP_PKG = AUR / "PKGBUILD"
HELPER_PKG = AUR / "linux-defender-privileged-helper/PKGBUILD"

FORMATS = {
    "DEB": {
        "files": ["debian/README.md", "debian/build-deb.sh", "debian/build-privileged-helper-deb.sh",
                  "debian/DEBIAN/control", "debian/DEBIAN/control.helper"],
        "workflow": "build-deb.yml",
        "marker": "linux-defender",
    },
    "RPM helper": {
        "files": ["rpm/README.md", "rpm/build-privileged-helper-rpm.sh", "rpm/linux-defender-privileged-helper.spec"],
        "workflow": "build-rpm.yml",
        "marker": "linux-defender-apply-preferences",
    },
    "Arch helper": {
        "files": ["arch/README.md", "arch/PKGBUILD", "arch/build-privileged-helper-pkg.sh"],
        "workflow": "build-arch.yml",
        "marker": "linux-defender-apply-preferences",
    },
    "AppImage": {
        "files": ["appimage/README.md", "appimage/build-appimage.sh", "desktop/src-tauri/tauri.conf.json"],
        "workflow": "build-appimage.yml",
        "marker": APP_ID,
    },
    "Flatpak": {
        "files": ["flathub/README.md", f"flathub/{APP_ID}.yml", f"flathub/{APP_ID}.local.yml",
                  "flathub/cargo-sources.json", "flathub/bun-sources.json"],
        "workflow": "build-flatpak.yml",
        "marker": APP_ID,
    },
    "Snap": {
        "files": ["snap/README.md", "snap/snapcraft.yaml", "snap/local/linux-defender-launch"],
        "workflow": "build-snap.yml",
        "marker": APP_ID,
    },
    "AUR": {
        "files": ["arch/aur/PKGBUILD", "arch/aur/.SRCINFO", "arch/aur/README.md",
                  "arch/aur/linux-defender-privileged-helper/PKGBUILD",
                  "arch/aur/linux-defender-privileged-helper/.SRCINFO"],
        "workflow": "build-aur.yml",
        "marker": "linux-defender",
    },
    # Nix ships the same binaries, desktop entry, policy and icons as the other
    # formats through a flake plus a NixOS and a Home Manager module.
    "Nix": {
        "files": ["flake.nix", "flake.lock", "nix/README.md", "nix/package.nix",
                  "nix/nixos-module.nix", "nix/home-manager-module.nix",
                  "nix/tests/nixos.nix"],
        "workflow": "nix.yml",
        "marker": "linux-defender",
    },
}
BADGES = [
    "build-appimage.yml", "build-arch.yml", "build-aur.yml", "build-deb.yml", "build-flatpak.yml", "build-rpm.yml",
    "build-snap.yml", "packages.yml", "packaging-sync.yml", "signature-database.yml",
    "doc-links.yml", "upstream-freshness.yml", "consistency.yml", "test.yml",
]


def verify_aur_tarball_hash(failures: list[str]) -> None:
    """Confirm the AUR sha256sum matches the pinned GitHub source archive."""
    import hashlib
    import urllib.request

    pkgbuild = read(ROOT / "arch/aur/PKGBUILD")
    commit = re.search(r"^_commit=([0-9a-f]+)$", pkgbuild, re.M)
    checksum = re.search(r"^sha256sums=\('([0-9a-f]+)'\)", pkgbuild, re.M)
    if not commit or not checksum:
        failures.append("AUR PKGBUILD commit pin or sha256sum is missing")
        return
    url = f"https://github.com/Linux-Defender/Linux-Defender/archive/{commit.group(1)}.tar.gz"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "linux-defender-check"})
        with urllib.request.urlopen(request, timeout=30) as response:
            digest = hashlib.sha256()
            for chunk in iter(lambda: response.read(1 << 20), b""):
                digest.update(chunk)
    except urllib.error.HTTPError as exc:
        failures.append(f"AUR tarball URL returned HTTP {exc.code}: {url}")
        return
    except (urllib.error.URLError, TimeoutError) as exc:
        # Offline local runs may skip, but CI and explicit network checks must
        # never report success with an unverified pinned source hash.
        if os.environ.get("CHECK_NETWORK") == "1" or os.environ.get("GITHUB_ACTIONS"):
            failures.append(f"could not verify AUR tarball hash ({exc})")
        else:
            print(f"note: could not verify AUR tarball hash ({exc}); skipped (offline)")
        return
    if digest.hexdigest() != checksum.group(1):
        failures.append("AUR sha256sum does not match the pinned source tarball")

    # Both recipes build the same tree, so a pin that disagrees between the app
    # and the helper would ship two different sources under one version.
    helper = read(HELPER_PKG)
    helper_commit = re.search(r"^_commit=([0-9a-f]+)$", helper, re.M)
    helper_sum = re.search(r"^sha256sums=\('([0-9a-f]+)'\)", helper, re.M)
    helper_version = re.search(r"^pkgver=(\S+)$", helper, re.M)
    app_version = re.search(r"^pkgver=(\S+)$", pkgbuild, re.M)
    if not helper_commit or not helper_sum:
        failures.append("privileged-helper PKGBUILD commit pin or sha256sum is missing")
    elif helper_commit.group(1) != commit.group(1):
        failures.append("AUR recipes pin different commits; run scripts/pin-aur-release.py")
    elif helper_sum.group(1) != checksum.group(1):
        failures.append("AUR recipes pin different sha256sums; run scripts/pin-aur-release.py")
    if app_version and helper_version and app_version.group(1) != helper_version.group(1):
        failures.append("AUR recipes declare different pkgver values")


def verify_aur_tag(pin: str, version: str, failures: list[str]) -> None:
    """When v<version> exists, the AUR source pin must be that tag's commit."""
    tag = f"v{version}"
    result = subprocess.run(
        ["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if result.returncode == 0 and pin != result.stdout.strip():
        failures.append(
            f"AUR source pin {pin[:12]} does not match {tag} commit "
            f"{result.stdout.strip()[:12]}; run scripts/pin-aur-release.py {tag}"
        )


def verify_flatpak_fontconfig(failures: list[str]) -> None:
    """Keep the WOFF/WOFF2 blank-window workaround in both Flatpak manifests."""
    conf = ROOT / "flathub/fontconfig-local.conf"
    if not conf.is_file() or "*.woff2" not in read(conf):
        failures.append("Flatpak WOFF fontconfig workaround is missing or incomplete")
    install_line = "install -Dm644 flathub/fontconfig-local.conf /app/etc/fonts/local.conf"
    for rel in (f"flathub/{APP_ID}.yml", f"flathub/{APP_ID}.local.yml"):
        if install_line not in read(ROOT / rel):
            failures.append(f"{rel} does not install the WOFF fontconfig workaround")


def verify_arch_aur_helper_parity(failures: list[str], override: dict[str, str] | None = None) -> None:
    if (ROOT / "aur").exists():
        failures.append("AUR recipes must live under arch/aur/, not a separate top-level aur/")
    """Keep the Arch release helper and AUR source helper as one package contract.

    arch/ builds the release artifact from a prebuilt helper; arch/aur/linux-defender-
    privileged-helper/ is the self-contained AUR source recipe. They are two
    build modes for the same installed package, so package identity, description,
    license, dependency set and installed paths must stay identical.
    """
    texts = {
        "arch": read(ROOT / "arch/PKGBUILD"),
        "aur": read(ROOT / "arch/aur/linux-defender-privileged-helper/PKGBUILD"),
    }
    if override:
        texts.update(override)
    parsed: dict[str, dict[str, object]] = {}
    for label, text in texts.items():
        fields: dict[str, object] = {}
        for key in ("pkgname", "pkgdesc", "license"):
            match = re.search(rf"^{key}=(.*)$", text, re.M)
            if not match:
                failures.append(f"{label} helper PKGBUILD is missing {key}")
            else:
                value = match.group(1).strip()
                if value.startswith("(") and value.endswith(")"):
                    value = value[1:-1]
                if key == "license":
                    value = ",".join(
                        sorted(v.strip().strip("'\"") for v in value.split() if v.strip())
                    )
                else:
                    value = value.strip("'\"")
                fields[key] = value
        dep_match = re.search(r"^depends=\(([^)]*)\)", text, re.M | re.S)
        if not dep_match:
            failures.append(f"{label} helper PKGBUILD is missing depends")
            fields["depends"] = set()
        else:
            fields["depends"] = {
                item.strip().strip("'\"")
                for item in dep_match.group(1).split()
                if item.strip().strip("'\"")
            }
        expanded = text
        id_match = re.search(r"_id=(['\"]?)([^'\"\n]+)\1", text)
        if id_match:
            expanded = text.replace("$_id", id_match.group(2))
        for path in (
            "/usr/bin/linux-defender-apply-preferences",
            "/usr/share/polkit-1/actions/io.github.linux_defender.linux-defender.policy",
            "/usr/share/licenses/$pkgname/LICENSE",
        ):
            if path not in expanded:
                failures.append(f"{label} helper PKGBUILD does not install {path}")
        parsed[label] = fields
    for key in ("pkgname", "pkgdesc", "license"):
        if parsed["arch"].get(key) != parsed["aur"].get(key):
            failures.append(
                f"Arch and AUR helper PKGBUILDs disagree on {key}: "
                f"{parsed['arch'].get(key)!r} != {parsed['aur'].get(key)!r}"
            )
    if parsed["arch"].get("depends") != parsed["aur"].get("depends"):
        failures.append(
            "Arch and AUR helper PKGBUILDs disagree on depends: "
            f"{sorted(parsed['arch'].get('depends', set()))!r} != "
            f"{sorted(parsed['aur'].get('depends', set()))!r}"
        )


def verify_aur_draft_locale_exclusion(failures: list[str], pkgbuild: str | None = None) -> None:
    """AUR must install only release locales, never po/DRAFT_LINGUAS entries.

    build.rs and the Debian build skip drafts; the AUR PKGBUILD iterated raw
    po/LINGUAS and installed ja.po (a tracked draft) despite the language
    picker hiding it.
    """
    text = read(APP_PKG) if pkgbuild is None else pkgbuild
    if "< po/DRAFT_LINGUAS" not in text:
        failures.append("AUR PKGBUILD does not read po/DRAFT_LINGUAS to exclude draft locales")
    if not re.search(
        r'case\s+"\s*\$draft_langs\s*"\s+in.*?\$lang.*?continue',
        text,
        re.S,
    ):
        failures.append(
            "AUR PKGBUILD does not skip a po/LINGUAS entry present in po/DRAFT_LINGUAS"
        )


def verify_flatpak_sources(failures: list[str]) -> None:
    """Offline Flatpak sources must match the locked Cargo and Bun inputs."""
    import base64
    import json

    try:
        cargo_sources = json.loads(read(ROOT / "flathub/cargo-sources.json"))
        bun_sources = json.loads(read(ROOT / "flathub/bun-sources.json"))
    except json.JSONDecodeError as exc:
        failures.append(f"invalid Flatpak source manifest JSON: {exc}")
        return

    expected_crates: dict[str, str] = {}
    for block in read(ROOT / "Cargo.lock").split("\n\n"):
        name = re.search(r'^name = "([^"]+)"', block, re.M)
        version = re.search(r'^version = "([^"]+)"', block, re.M)
        checksum = re.search(r'^checksum = "([^"]+)"', block, re.M)
        source = re.search(r'^source = "registry\+https://github\.com/rust-lang/crates\.io-index"', block, re.M)
        if name and version and checksum and source:
            expected_crates[f"{name.group(1)}-{version.group(1)}"] = checksum.group(1)
    actual_crates: dict[str, str] = {}
    for entry in cargo_sources:
        if entry.get("type") != "archive":
            continue
        match = re.search(r"/crates/([^/]+)/([^/]+)\.crate$", entry.get("url", ""))
        if match:
            actual_crates[match.group(2)] = entry.get("sha256", "")
    for crate, checksum in expected_crates.items():
        if actual_crates.get(crate) != checksum:
            failures.append(f"flathub/cargo-sources.json missing or wrong checksum for {crate}")
    for crate in set(actual_crates) - set(expected_crates):
        failures.append(f"flathub/cargo-sources.json has stale crate source {crate}")

    aur_pkgbuild = read(ROOT / "arch/aur/PKGBUILD")
    aur_srcinfo = read(ROOT / "arch/aur/.SRCINFO")
    # The Flatpak recipe builds desktop/ with Yarn 1 inside the sandbox from
    # desktop/yarn.lock, which is a Bun export (`bun install --yarn`) fed to
    # flatpak-node-generator. When that export falls behind package.json the
    # sandbox fails with 'Couldn't find any versions for "x" that matches',
    # exactly what pull request #39 hit for vite 8.4.1, so the export is
    # checked here instead of at package time.
    package_text = read(ROOT / "desktop/package.json")
    yarn_text = read(ROOT / "desktop/yarn.lock")
    declared_ranges: dict[str, str] = {}
    for section in ("dependencies", "devDependencies"):
        block = re.search(rf'"{section}"\s*:\s*\{{(.*?)\}}', package_text, re.S)
        if block:
            for dep, version in re.findall(r'"([^"]+)"\s*:\s*"([^"]+)"', block.group(1)):
                declared_ranges[dep] = version
    for dep, version in sorted(declared_ranges.items()):
        descriptor = re.compile(rf"^\"?{re.escape(dep)}@{re.escape(version)}\"?$")
        found = False
        for line in yarn_text.splitlines():
            if not line.startswith((dep + "@", f'"{dep}@')) or not line.endswith(":"):
                continue
            descriptors = [
                part.strip().strip('"') for part in line[:-1].split(",")
            ]
            if any(descriptor.match(item) for item in descriptors):
                found = True
                break
        if not found:
            failures.append(
                f"desktop/yarn.lock is stale for {dep}@{version}; run bun install --yarn and "
                "scripts/generate-flatpak-sources.sh"
            )

    if "linux-defender-privileged-helper=$pkgver:" not in aur_pkgbuild:
        failures.append("arch/aur/PKGBUILD helper optdepends must use $pkgver")
    if "linux-defender-privileged-helper=$pkgver:" not in aur_srcinfo:
        failures.append("arch/aur/.SRCINFO helper optdepends must use $pkgver")

    expected_bun: dict[str, str] = {}
    pending_url: str | None = None
    for line in read(ROOT / "desktop/yarn.lock").splitlines():
        resolved = re.match(r'^\s+resolved "([^"]+)"', line)
        if resolved:
            pending_url = resolved.group(1)
            expected_bun[pending_url] = ""
        integrity = re.match(r'^\s+integrity sha512-([^\s]+)', line)
        if integrity and pending_url:
            expected_bun[pending_url] = base64.b64decode(integrity.group(1)).hex()
            pending_url = None
    actual_bun: dict[str, str] = {}
    for entry in bun_sources:
        if entry.get("type") == "file" and entry.get("url"):
            actual_bun[entry["url"]] = entry.get("sha512", "")
    for url, digest in expected_bun.items():
        if actual_bun.get(url) != digest:
            failures.append(f"flathub/bun-sources.json missing or wrong checksum for {url}")
    for url in set(actual_bun) - set(expected_bun):
        failures.append(f"flathub/bun-sources.json has stale package source {url}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def verify_helper_bootstrap_inputs(failures: list[str]) -> None:
    """The in-app helper installers and Snap build must not require unpinned tools.

    Modern GnuPG writes pubring.kbx, so the Debian root bootstrap must export
    the pinned key explicitly; the native package declares its verifier tools.
    Snap builds verify their Rustup/Bun downloads instead of piping scripts.
    """
    privileged = read(ROOT / "crates/linux-defender-core/src/privileged.rs")
    script = privileged.split("const FIRST_INSTALL_SCRIPT", 1)[-1].split(
        "const FIRST_RPM_INSTALL_SCRIPT", 1
    )[0]
    if "pubring.gpg" in script:
        failures.append("Debian helper bootstrap still assumes legacy GnuPG pubring.gpg")
    if '--output "$keyring" --export F0325E26C3FD0BD872B623D7507AED3D98148CD6' not in script:
        failures.append("Debian helper bootstrap does not export the pinned keyring")
    if "dpkg-sig on the host" not in script or "GnuPG on the host" not in script:
        failures.append("Debian helper bootstrap lacks actionable missing-tool errors")
    arch_script = privileged.split("const FIRST_ARCH_INSTALL_SCRIPT", 1)
    if len(arch_script) != 2:
        failures.append("Arch helper bootstrap script is missing")
    else:
        arch = arch_script[1].split("\nconst ", 1)[0]
        for token in (
            "F0325E26C3FD0BD872B623D7507AED3D98148CD6",
            "linux-defender-privileged-helper",
            "pkgver = ",
            "/usr/bin/pacman -U",
            "bsdtar",
            "GnuPG on the host",
        ):
            if token not in arch:
                failures.append(f"Arch helper bootstrap missing required token: {token}")
    control = read(ROOT / "debian/DEBIAN/control")
    depends = re.search(r"^Depends:\s*(.+)$", control, re.M)
    declared = {item.strip().split()[0] for item in depends.group(1).split(",")} if depends else set()
    for tool in ("dpkg-sig", "gnupg"):
        if tool not in declared:
            failures.append(f"debian/DEBIAN/control must declare {tool} for in-app helper verification")
    snap = read(ROOT / "snap/snapcraft.yaml")
    if re.search(r"curl[^\n|]*\|\s*(?:sh|bash)", snap):
        failures.append("snap/snapcraft.yaml pipes an unpinned installer script to a shell")
    for token in (
        "https://static.rust-lang.org/rustup/archive/1.29.4/${rustup_arch}/rustup-init",
        "https://github.com/oven-sh/bun/releases/download/bun-v1.3.14/bun-linux-${bun_arch}.zip",
        "rustup_sha256=",
        "bun_sha256=",
        "sha256sum -c -",
        "rust-toolchain.toml",
    ):
        if token not in snap:
            failures.append(f"snap/snapcraft.yaml misses pinned build input: {token}")


def main() -> int:
    failures: list[str] = []
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    corpus = "\n".join(read(ROOT / rel) for rel in tracked.stdout.splitlines() if (ROOT / rel).is_file())

    version = re.search(r'^version\s*=\s*"([^"]+)"', read(ROOT / "Cargo.toml"), re.M)
    if not version:
        failures.append("cannot read workspace version")
        version_value = ""
    else:
        version_value = version.group(1)
    declared = {
        "Tauri crate": re.search(r'^version\s*=\s*"([^"]+)"', read(ROOT / "desktop/src-tauri/Cargo.toml"), re.M),
        "desktop package": re.search(r'"version"\s*:\s*"([^"]+)"', read(ROOT / "desktop/package.json"), re.M),
        "AppStream": re.search(r'<release\s+version="([^"]+)"', read(ROOT / f"data/{APP_ID}.metainfo.xml"), re.M),
        "Flatpak notes": re.search(r"^# Linux Defender ([0-9.]+) release description", read(ROOT / "flathub/RELEASE_NOTES.md"), re.M),
        "AUR app": re.search(r"^pkgver=([0-9.]+)$", read(APP_PKG), re.M),
        "AUR helper": re.search(r"^pkgver=([0-9.]+)$", read(HELPER_PKG), re.M),
    }
    for label, found in declared.items():
        if not found or found.group(1) != version_value:
            failures.append(f"{label} version does not match workspace version {version_value}")

    for name, spec in FORMATS.items():
        for rel in spec["files"]:
            if not (ROOT / rel).exists():
                failures.append(f"{name} is missing {rel}")
        if spec["workflow"] not in corpus:
            failures.append(f"{name} workflow {spec['workflow']} is not referenced in docs/tooling")
        if not (ROOT / ".github/workflows" / spec["workflow"]).exists():
            failures.append(f"{name} workflow file is missing: {spec['workflow']}")
        format_text = "\n".join(read(ROOT / rel) for rel in spec["files"])
        if spec["marker"] not in format_text:
            failures.append(f"{name} does not use the rebranded {spec['marker']} identity")
        if re.search(r"linx[._-]systems|clamui\.com|Estemobs", format_text, re.I):
            failures.append(f"{name} contains an upstream brand in live packaging files")
        if "/var/lib/clamav" in format_text or "clamav-db" in format_text:
            failures.append(f"{name} recipe bundles host signature data")
        # The host engine and its signature database are never packaged.
        if re.search(r"\.(cvd|cld|hdb|ndb|ftm|idb|ldb)\b", format_text, re.I):
            failures.append(f"{name} recipe references a bundled signature database file")
        if re.search(r"(?:cp|install|mv)\s+\S*(?:usr/(?:s)?bin/)?(?:clamscan|clamdscan|freshclam|clamd)\b", format_text):
            failures.append(f"{name} recipe copies a host ClamAV binary into the package")

    # Cross-package helper identity and release asset names.
    helper_paths = [
        "debian/build-privileged-helper-deb.sh", "rpm/linux-defender-privileged-helper.spec",
        "arch/PKGBUILD", "arch/build-privileged-helper-pkg.sh",
        "appimage/build-appimage.sh", "arch/aur/linux-defender-privileged-helper/PKGBUILD",
    ]
    for rel in helper_paths:
        if "linux-defender-apply-preferences" not in read(ROOT / rel):
            failures.append(f"helper path missing from {rel}")
    release = read(ROOT / ".github/workflows/release.yml")
    if "files: release-assets/*" not in release or "SHA256SUMS" not in release:
        failures.append("release workflow does not attach staged rebranded assets and checksums")
    if re.search(r"clamui[_-]", release, re.I):
        failures.append("release workflow still contains pre-rename asset patterns")

    # README badges for every build/freshness workflow.
    readme = read(ROOT / "README.md")
    for workflow in BADGES:
        if workflow not in readme:
            failures.append(f"README badge missing for {workflow}")

    # Parity/status documentation must mention every packaging format.
    status = read(ROOT / "docs/clamui-fork/STATUS.md")
    docs_index = read(ROOT / "docs/README.md")
    for token in ("DEB", "RPM", "Arch", "AppImage", "Flatpak", "Snap", "AUR", "Nix"):
        if token not in status:
            failures.append(f"fork STATUS does not record {token} packaging")
    # Nix ships through the flake at the repository root, whose guide is nix/.
    for folder in ("debian", "rpm", "arch", "arch/aur", "appimage", "flathub", "snap", "nix"):
        if f"../{folder}/README.md" not in docs_index:
            failures.append(f"docs/README.md does not link {folder}/README.md")

    # AUR-specific reproducibility invariants.
    app, helper = read(APP_PKG), read(HELPER_PKG)
    for field, pattern in (
        ("source commit", r"^_commit=([0-9a-f]{40})$"),
        ("tarball hash", r"^sha256sums=\('([0-9a-f]{64})'\)$"),
    ):
        a, h = re.search(pattern, app, re.M), re.search(pattern, helper, re.M)
        if not a or not h or a.group(1) != h.group(1):
            failures.append(f"AUR app and helper disagree on {field}")
    for p in (APP_PKG, HELPER_PKG):
        if subprocess.run(["bash", "-n", str(p)], cwd=ROOT, capture_output=True).returncode != 0:
            failures.append(f"invalid PKGBUILD syntax: {p.relative_to(ROOT)}")
    if not shutil.which("makepkg"):
        # Dependency-free fallback: .SRCINFO must exist and declare the same
        # pkgver/pkgname as its PKGBUILD. This catches drift on runners that
        # cannot install pacman.
        for pkgbuild, srcinfo in ((APP_PKG, AUR / ".SRCINFO"),
                                  (HELPER_PKG, HELPER_PKG.parent / ".SRCINFO")):
            pkg_text = pkgbuild.read_text(encoding="utf-8")
            if not srcinfo.is_file():
                failures.append(f"missing AUR .SRCINFO: {srcinfo.relative_to(ROOT)}")
                continue
            src_text = srcinfo.read_text(encoding="utf-8")
            for field in ("pkgver", "pkgbase", "pkgname"):
                values = re.findall(rf"^{field}=([^\s]+)$", pkg_text, re.M)
                declared = re.findall(rf"^\s*{field}\s*=\s*(\S+)\s*$", src_text, re.M)
                if values and not all(value in declared for value in values):
                    failures.append(f".SRCINFO {field} does not match {pkgbuild.relative_to(ROOT)}")
    else:
        for p, srcinfo in ((APP_PKG, AUR / ".SRCINFO"),
                           (HELPER_PKG, HELPER_PKG.parent / ".SRCINFO")):
            result = subprocess.run(["makepkg", "--printsrcinfo"], cwd=p.parent,
                                    capture_output=True, text=True)
            if result.returncode != 0:
                failures.append(f"makepkg --printsrcinfo failed for {p.parent.relative_to(ROOT)}")
            elif read(srcinfo) != result.stdout:
                failures.append(f"stale .SRCINFO: {srcinfo.relative_to(ROOT)}")

    # The pinned source commit must be real history, not a mistyped or
    # unreviewed SHA that no one can build from, and under its declared pkgver
    # it must point at that release tag when the tag exists. A stale ancestor
    # from an earlier release is not a valid source for the package version.
    pin_match = re.search(r"^_commit=([0-9a-f]{40})$", app, re.M)
    version_match = re.search(r"^pkgver=([0-9.]+)$", app, re.M)
    if pin_match:
        pin = pin_match.group(1)
        known = subprocess.run(
            ["git", "cat-file", "-e", f"{pin}^{{commit}}"],
            cwd=ROOT, capture_output=True,
        ).returncode == 0
        if not known:
            print(f"note: AUR pin {pin[:12]} is absent from this shallow clone; ancestry not checked")
        else:
            if subprocess.run(
                ["git", "merge-base", "--is-ancestor", pin, "HEAD"],
                cwd=ROOT, capture_output=True,
            ).returncode != 0:
                failures.append(
                    f"AUR source pin {pin[:12]} is not an ancestor of HEAD "
                    "(mistyped or unreviewed commit)"
                )
            if version_match:
                verify_aur_tag(pin, version_match.group(1), failures)

    verify_arch_aur_helper_parity(failures)
    verify_aur_draft_locale_exclusion(failures)
    verify_flatpak_sources(failures)
    verify_flatpak_fontconfig(failures)
    verify_helper_bootstrap_inputs(failures)
    verify_aur_tarball_hash(failures)

    if failures:
        print("Packaging consistency failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} packaging failure(s)", file=sys.stderr)
        return 1
    print(f"Packaging consistency OK: {len(FORMATS)} formats version-matched, rebranded, and wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
