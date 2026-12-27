#!/usr/bin/env python3
"""Fail when the documented dev/build path is no longer wired to its inputs.

Checks the command contributors actually run (`bun run --cwd desktop tauri dev`)
end to end: the Tauri dev command, Vite dev URL, frontend install/build, the
patched vendored glib and zbus crates, and the crate manifests referenced by the
audit.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Hash of every tracked file in the vendored glib crate (sorted path + content).
# Any change to the reviewed upstream tree must be deliberate and refresh this.
VENDORED_GLIB_HASH = "15aaa6110a293a37a73ca6201fc75204b406838becd9712890592f92d2ff2dec"
# Hash of every tracked file in the vendored zbus 5 crate (sorted path + content).
# zbus 5.19.0 is patched for RUSTSEC-2026-0724 because no fixed 5.x exists.
VENDORED_ZBUS_HASH = "ff49dc068928bc69be5c962430318593beea5984532329cb03eff090c0af9d73"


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

    # Vendored zbus 5 security backport (RUSTSEC-2026-0724) must stay wired for
    # the workspace and the fuzz crate, which both still resolve zbus 5.
    if 'zbus = { path = "vendor/zbus-5.19.0" }' not in cargo:
        failures.append("vendored zbus 5.19.0 patch is not wired in Cargo.toml")
    fuzz_cargo = read("fuzz/Cargo.toml")
    if 'zbus = { path = "../vendor/zbus-5.19.0" }' not in fuzz_cargo:
        failures.append("vendored zbus 5.19.0 patch is not wired in fuzz/Cargo.toml")
    zbus_vendor = ROOT / "vendor/zbus-5.19.0"
    if not (zbus_vendor / "Cargo.toml").is_file():
        failures.append("vendor/zbus-5.19.0/Cargo.toml is missing")
    field_code = read("vendor/zbus-5.19.0/src/message/field_code.rs")
    if "#[serde(other)]" not in field_code or "Unknown" not in field_code:
        failures.append("vendored zbus unknown header field code tolerance is missing")
    fields_rs = read("vendor/zbus-5.19.0/src/message/fields.rs")
    if "FieldCode::Unknown => ()" not in fields_rs:
        failures.append("vendored zbus no longer ignores unknown header fields")
    header_rs = read("vendor/zbus-5.19.0/src/message/header.rs")
    if "flags_serde" not in header_rs or "from_bits_truncate" not in header_rs:
        failures.append("vendored zbus unknown flag bit tolerance is missing")
    zbus_test = read("crates/linux-defender-core/tests/zbus_security.rs")
    for marker in (
        "unknown_header_field_and_flag_bits_are_ignored",
        "known_flags_still_round_trip",
        "zero_header_field_code_is_still_invalid",
    ):
        if marker not in zbus_test:
            failures.append(f"zbus security regression test lost: {marker}")
    zbus_tracked = subprocess.run(
        ["git", "ls-files", "vendor/zbus-5.19.0"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    zbus_digest = hashlib.sha256()
    for rel in sorted(zbus_tracked):
        zbus_digest.update(rel.encode())
        zbus_digest.update(b"\0")
        zbus_digest.update((ROOT / rel).read_bytes())
        zbus_digest.update(b"\0")
    if zbus_digest.hexdigest() != VENDORED_ZBUS_HASH:
        failures.append(
            "vendored zbus tree changed; review the upstream backport and refresh VENDORED_ZBUS_HASH"
        )
    for rel in (".cargo/audit.toml", "deny.toml", "osv-scanner.toml", "fuzz/osv-scanner.toml"):
        if "RUSTSEC-2026-0724" not in read(rel):
            failures.append(f"{rel} is missing the reviewed RUSTSEC-2026-0724 backport entry")

    # Lockfile must still contain the patched glib/zbus and every workspace crate.
    lock = read("Cargo.lock")
    fuzz_lock = read("fuzz/Cargo.lock")
    if 'name = "glib"' not in lock or 'version = "0.18.5"' not in lock:
        failures.append("Cargo.lock does not resolve glib 0.18.5")
    if not re.search(
        r'\[\[package\]\]\nname = "zbus"\nversion = "5\.19\.0"\ndependencies = \[', lock
    ):
        failures.append("Cargo.lock does not resolve zbus 5.19.0 from the vendored path crate")
    if 'name = "zbus"\nversion = "6.9.0"\nsource = "registry+' not in lock:
        failures.append("Cargo.lock does not resolve fixed zbus 6.9.0")
    if not re.search(
        r'\[\[package\]\]\nname = "zbus"\nversion = "5\.19\.0"\ndependencies = \[', fuzz_lock
    ):
        failures.append("fuzz/Cargo.lock does not resolve zbus 5.19.0 from the vendored path crate")
    for crate in ("linux-defender-core", "linux-defender"):
        if f'name = "{crate}"' not in lock:
            failures.append(f"Cargo.lock missing workspace crate: {crate}")

    if failures:
        print("Build wiring failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} build wiring failure(s)", file=sys.stderr)
        return 1
    print("Build wiring OK: tauri dev -> Vite 1420 -> frontend dist; graceful stop; vendored glib/zbus patches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
