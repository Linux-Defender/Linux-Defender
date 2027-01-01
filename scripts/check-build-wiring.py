#!/usr/bin/env python3
"""Fail when the documented dev/build path is no longer wired to its inputs.

Checks the command contributors actually run (`bun run --cwd desktop tauri dev`)
end to end: the Tauri dev command, Vite dev URL, frontend install/build, the
patched vendored glib crate, the minimum fixed zbus/zvariant releases, and the
crate manifests referenced by the audit.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Hash of every tracked file in the vendored glib crate (sorted path + content).
# Any change to the reviewed upstream tree must be deliberate and refresh this.
VENDORED_GLIB_HASH = "15aaa6110a293a37a73ca6201fc75204b406838becd9712890592f92d2ff2dec"
# zbus 5/6 and zvariant must stay on releases with the RUSTSEC-2026-0724/0740/0741
# fixes and the RUSTSEC-2026-0752 deadlock fix (5.19.3 / 6.12.0).
MIN_ZBUS_5 = (5, 19, 3)
MIN_ZBUS_6 = (6, 12, 0)
MIN_ZVARIANT_5 = (5, 15, 2)
RESOLVED_ZBUS_ADVISORIES = (
    "RUSTSEC-2026-0724",
    "RUSTSEC-2026-0740",
    "RUSTSEC-2026-0741",
    "RUSTSEC-2026-0752",
)


def read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def main() -> int:
    failures: list[str] = []

    # Tauri dev command must point at Vite and at the Tauri crate's binary.
    tauri_conf = read("desktop/src-tauri/tauri.conf.json")
    try:
        conf = json.loads(tauri_conf)
    except json.JSONDecodeError as exc:
        failures.append(f"invalid tauri.conf.json: {exc}")
        conf = {}
    build = conf.get("build", {})
    raw_before = build.get("beforeDevCommand", "")
    # Tauri accepts either a string or { script, cwd }.
    before = raw_before.get("script", "") if isinstance(raw_before, dict) else str(raw_before)
    dev_url = build.get("devUrl", "")
    frontend = build.get("frontendDist", "")
    # `bun run --cwd desktop dev` resolves through desktop/package.json, where
    # the `dev` script is Vite; accept that form as well as a direct vite call.
    if not ("vite" in str(before) or re.search(r"--cwd\s+desktop\s+dev\b", str(before))):
        failures.append(f"beforeDevCommand does not run the desktop Vite dev server: {before!r}")
    if "127.0.0.1" not in str(dev_url) or "1420" not in str(dev_url):
        failures.append(f"devUrl must be the pinned 127.0.0.1:1420 dev server: {dev_url!r}")
    if "dist" not in str(frontend):
        failures.append(f"frontendDist must embed the built frontend: {frontend!r}")
    vite = read("desktop/vite.config.ts")
    if "1420" not in vite or "strictPort" not in vite:
        failures.append("desktop/vite.config.ts must pin port 1420 with strictPort")

    # The dev/build command must have all of its frontend inputs installable.
    pkg = json.loads(read("desktop/package.json") or "{}")
    scripts = pkg.get("scripts", {})
    for script in ("dev", "check", "build", "tauri"):
        if script not in scripts:
            failures.append(f"desktop/package.json missing script: {script}")
    if "tauri-graceful.sh" not in str(scripts.get("tauri", "")):
        failures.append(
            "desktop/package.json `tauri` script must run scripts/tauri-graceful.sh so dev stops cleanly"
        )
    if not (ROOT / "desktop/bun.lock").exists():
        failures.append("desktop/bun.lock missing (frozen install cannot run)")

    # Ctrl+C/SIGTERM during `tauri dev` must stop one isolated session with
    # SIGINT and exit 0; otherwise Bun prints `script "dev" exited with code
    # 143` and Tauri reports beforeDevCommand terminated with a non-zero code.
    graceful = read("scripts/tauri-graceful.sh")
    if not graceful:
        failures.append("scripts/tauri-graceful.sh is missing")
    for marker in (
        "setsid bun",
        "trap forward_stop INT TERM HUP",
        'kill -INT -- "-$child"',
        'exec bun "$TAURI_JS" "$@"',
    ):
        if marker not in graceful:
            failures.append(f"scripts/tauri-graceful.sh lost graceful dev marker: {marker}")

    # The canonical one-command local flow must stay intact in local-run.sh.
    runner = read("scripts/local-run.sh")
    for marker in ("--pull", "git pull --ff-only", "bun install --frozen-lockfile",
                   "port 1420", "tauri dev", "--verify", "--audit"):
        if marker not in runner:
            failures.append(f"scripts/local-run.sh lost canonical command marker: {marker}")

    # Vendored glib security patch must be wired via [patch.crates-io].
    cargo = read("Cargo.toml")
    if "[patch.crates-io]" not in cargo:
        failures.append("Cargo.toml has no [patch.crates-io] section")
    if 'glib = { path = "vendor/glib-0.18.5" }' not in cargo:
        failures.append("vendored glib 0.18.5 patch is not wired in Cargo.toml")
    vendored = ROOT / "vendor/glib-0.18.5"
    if not (vendored / "Cargo.toml").is_file():
        failures.append("vendor/glib-0.18.5/Cargo.toml is missing")
    source = (vendored / "src/collections/ptr_slice.rs").read_text(errors="replace") if (vendored / "src/collections/ptr_slice.rs").exists() else ""
    if "ptr::read" not in source:
        failures.append("vendored glib PtrSlice soundness fix (ptr::read) is missing")
    glib_lib = read("vendor/glib-0.18.5/src/lib.rs")
    for lint in ("mismatched_lifetime_syntaxes", "unused_parens"):
        if f"#![allow({lint})]" not in glib_lib:
            failures.append(
                f"vendored glib crate root no longer suppresses the {lint} warning"
            )
    tracked = subprocess.run(
        ["git", "ls-files", "vendor/glib-0.18.5"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    digest = hashlib.sha256()
    for rel in sorted(tracked):
        digest.update(rel.encode())
        digest.update(b"\0")
        digest.update((ROOT / rel).read_bytes())
        digest.update(b"\0")
    if digest.hexdigest() != VENDORED_GLIB_HASH:
        failures.append(
            "vendored glib tree changed; review the upstream patch and refresh VENDORED_GLIB_HASH"
        )

    # Fixed crates.io releases replace the old vendored zbus 5 backport. Keep
    # local path overrides and stale vendor trees out so lockfiles and audits
    # describe the exact published crates.
    fuzz_cargo = read("fuzz/Cargo.toml")
    for rel, text in (("Cargo.toml", cargo), ("fuzz/Cargo.toml", fuzz_cargo)):
        if re.search(r"(?m)^[^\n#]*\bzbus\w*\s*=.*\bpath\s*=", text):
            failures.append(
                f"{rel} wires zbus through a local path; use the fixed crates.io releases"
            )
    if list((ROOT / "vendor").glob("zbus*")):
        failures.append("stale vendored zbus tree remains under vendor/")
    zbus_test = read("crates/linux-defender-core/tests/zbus_security.rs")
    for marker in (
        "unknown_header_field_and_flag_bits_are_ignored",
        "known_flags_still_round_trip",
        "zero_header_field_code_is_still_invalid",
    ):
        if marker not in zbus_test:
            failures.append(f"zbus security regression test lost: {marker}")
    for rel in (".cargo/audit.toml", "deny.toml", "osv-scanner.toml", "fuzz/osv-scanner.toml"):
        policy = read(rel)
        for advisory in RESOLVED_ZBUS_ADVISORIES:
            if advisory in policy:
                failures.append(
                    f"{rel} still carries resolved advisory {advisory}; remove the exception after locking fixed releases"
                )
    if read("osv-scanner.toml") != read("fuzz/osv-scanner.toml"):
        failures.append("fuzz/osv-scanner.toml must match osv-scanner.toml")
    try:
        osv_data = tomllib.loads(read("osv-scanner.toml"))
    except tomllib.TOMLDecodeError:
        osv_data = {}
    osv_overrides = [
        str(override.get("name", ""))
        for override in osv_data.get("PackageOverrides", [])
    ]
    if osv_overrides != ["glib"]:
        failures.append(
            "osv-scanner.toml package overrides must remain scoped to the patched vendored glib only"
        )

    # Lockfiles must contain the patched glib, minimum fixed zbus/zvariant
    # releases from crates.io, and every workspace crate.
    lock = read("Cargo.lock")
    fuzz_lock = read("fuzz/Cargo.lock")
    if 'name = "glib"' not in lock or 'version = "0.18.5"' not in lock:
        failures.append("Cargo.lock does not resolve glib 0.18.5")

    def locked_packages(text: str) -> list[dict]:
        try:
            return list(tomllib.loads(text).get("package", []))
        except tomllib.TOMLDecodeError:
            return []

    def version_tuple(version: str) -> tuple[int, int, int] | None:
        match = re.match(r"^(\d+)\.(\d+)\.(\d+)", version)
        return (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None

    def require_fixed_lock(
        packages: list[dict],
        label: str,
        crate: str,
        major: int,
        minimum: tuple[int, int, int],
    ) -> None:
        matches = [
            package
            for package in packages
            if package.get("name") == crate
            and str(package.get("version", "")).startswith(f"{major}.")
        ]
        if not matches:
            failures.append(f"{label} does not resolve {crate} {major}.x")
            return
        for package in matches:
            version = str(package.get("version", ""))
            parsed = version_tuple(version)
            if parsed is None or parsed < minimum:
                failures.append(
                    f"{label} resolves {crate} {version}; minimum fixed version is "
                    f"{major}.{minimum[1]}.{minimum[2]}"
                )
            if not str(package.get("source", "")).startswith("registry+"):
                failures.append(
                    f"{label} resolves {crate} {version} outside crates.io; remove local zbus patches"
                )

    root_packages = locked_packages(lock)
    fuzz_packages = locked_packages(fuzz_lock)
    require_fixed_lock(root_packages, "Cargo.lock", "zbus", 5, MIN_ZBUS_5)
    require_fixed_lock(root_packages, "Cargo.lock", "zbus", 6, MIN_ZBUS_6)
    require_fixed_lock(root_packages, "Cargo.lock", "zvariant", 5, MIN_ZVARIANT_5)
    require_fixed_lock(fuzz_packages, "fuzz/Cargo.lock", "zbus", 5, MIN_ZBUS_5)
    require_fixed_lock(fuzz_packages, "fuzz/Cargo.lock", "zvariant", 5, MIN_ZVARIANT_5)
    for crate in ("linux-defender-core", "linux-defender"):
        if f'name = "{crate}"' not in lock:
            failures.append(f"Cargo.lock missing workspace crate: {crate}")

    if failures:
        print("Build wiring failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} build wiring failure(s)", file=sys.stderr)
        return 1
    print(
        "Build wiring OK: tauri dev -> Vite 1420 -> frontend dist; graceful stop; "
        "vendored glib patch and fixed zbus/zvariant lock policy"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
