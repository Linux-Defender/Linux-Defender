#!/usr/bin/env python3
"""Generate and verify the dependency inventory.

`dependencies.txt` is a derived artifact: every listed version comes from the
workspace manifests, Cargo.lock and desktop/package.json. Verify by default
(`--check` is accepted as an explicit alias) and regenerate with `--write`.
A stale inventory fails the single static gate instead of silently drifting,
and a plain audit run never mutates the tracked file.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "dependencies.txt"


def toml_requirements() -> list[tuple[str, str]]:
    text = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    body = text.split("[workspace.dependencies]", 1)[1].split("\n[", 1)[0]
    result: list[tuple[str, str]] = []
    for line in body.splitlines():
        match = re.match(r'([a-zA-Z0-9_-]+)\s*=\s*"([^"]+)"', line)
        if match:
            result.append((match.group(1), match.group(2)))
        else:
            match = re.match(r'([a-zA-Z0-9_-]+)\s*=\s*\{\s*version\s*=\s*"([^"]+)"', line)
            if match:
                result.append((match.group(1), match.group(2)))
    return result


def locked_versions() -> dict[str, str]:
    text = (ROOT / "Cargo.lock").read_text(encoding="utf-8")
    versions: dict[str, str] = {}

    def rank(value: str) -> tuple[int, ...]:
        return tuple(int(part) if part.isdigit() else 0 for part in re.split(r"[.+-]", value)[:4])

    for block in text.split("[[package]]"):
        name = re.search(r'^name\s*=\s*"([^"]+)"', block, re.M)
        version = re.search(r'^version\s*=\s*"([^"]+)"', block, re.M)
        if not (name and version):
            continue
        key = name.group(1)
        if key not in versions or rank(version.group(1)) > rank(versions[key]):
            versions[key] = version.group(1)
    return versions


def render() -> str:
    package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
    locked = locked_versions()
    lines = [
        "Linux Defender - dependency inventory",
        "",
        "Generated from Cargo.toml, Cargo.lock and desktop/package.json.",
        "Verify with: python3 scripts/check-dependencies-inventory.py --check",
        "",
        "Scope and version notation",
        "--------------------------",
        "This is an inventory, not an installation mechanism. The Rust list shows",
        "the declared workspace requirement and the exact version resolved in",
        "Cargo.lock. The frontend list shows the declared range in package.json;",
        "desktop/bun.lock is the canonical resolved record. The website is a",
        "separate project with its own package.json and lockfile.",
        "",
        "Host runtime and optional integrations",
        "--------------------------------------",
        "- Every format uses host ClamAV: clamscan for scanning and freshclam for",
        "  signatures. Daemon scanning additionally needs host clamd/clamdscan.",
        "  Linux Defender never bundles the engine or its signature database.",
        "- Protected configuration goes only through the trusted host helper,",
        "  its polkit policy and pkexec. The RPM and Arch helper packages are",
        "  helper/policy only.",
        "- Secrets stay in the OS keyring; no key is stored in settings payloads.",
        "",
        "Direct Rust dependencies - declared requirement -> Cargo.lock version",
        "---------------------------------------------------------------------",
    ]
    for name, requirement in toml_requirements():
        lines.append(f"  {name} {requirement} -> {locked.get(name, 'unresolved')}")
    lines += [
        "",
        "Direct desktop frontend dependencies - declared in desktop/package.json",
        "------------------------------------------------------------------------",
    ]
    for section in ("dependencies", "devDependencies"):
        for name, requirement in package.get(section, {}).items():
            lines.append(f"  {name} {requirement} ({section})")
    lines += [
        "",
        "Canonical sources",
        "----------------",
        "Cargo.toml; crates/linux-defender-core/Cargo.toml; desktop/src-tauri/Cargo.toml;",
        "Cargo.lock; desktop/package.json; desktop/bun.lock; debian/; rpm/; arch/;",
        "flathub/; appimage/; snap/; arch/aur/; and scripts/check-dependencies-inventory.py.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    expected = render()
    if "--write" in sys.argv:
        OUTPUT.write_text(expected, encoding="utf-8")
        shown = OUTPUT.relative_to(ROOT) if OUTPUT.is_relative_to(ROOT) else OUTPUT
        print(f"Wrote {shown}")
        return 0
    actual = OUTPUT.read_text(encoding="utf-8") if OUTPUT.is_file() else ""
    if actual != expected:
        print(
            "Dependency inventory is stale; run python3 scripts/check-dependencies-inventory.py --write",
            file=sys.stderr,
        )
        return 1
    print(f"Dependencies inventory OK: {len(OUTPUT.read_text(encoding='utf-8').splitlines())} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
