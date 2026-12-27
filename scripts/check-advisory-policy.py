#!/usr/bin/env python3
"""Fail when deny.toml, osv-scanner.toml and .cargo/audit.toml drift.

deny.toml and osv-scanner.toml carry the same reviewed advisory exceptions and
reasoning. cargo-deny reads deny.toml in CI; OSV-Scanner and the OpenSSF
Scorecard read osv-scanner.toml. cargo-audit additionally scans path crates in
0.22, so its project config (.cargo/audit.toml) must review every ignored
vulnerability while keeping informational warnings visible. If one gains an
exception the others lack, one gate is misconfigured, so this check keeps them
aligned and fails closed.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # the consistency runner's Python is older than 3.11
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent
if len(sys.argv) == 3 and sys.argv[1] == "--root":
    ROOT = Path(sys.argv[2]).resolve()


def deny_ids(root: Path) -> tuple[set[str], list[str]]:
    failures: list[str] = []
    path = root / "deny.toml"
    if not path.is_file():
        return set(), ["deny.toml: missing; cargo-deny policy is not enforced"]
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return set(), [f"deny.toml: invalid TOML: {exc}"]
    entries = data.get("advisories", {}).get("ignore", [])
    if not isinstance(entries, list):
        return set(), ["deny.toml: [advisories].ignore must be an array"]
    ids: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            failures.append(f"deny.toml: [advisories].ignore entry #{index + 1} is not a table")
            continue
        advisory = entry.get("id")
        reason = entry.get("reason")
        if not isinstance(advisory, str) or not advisory.strip():
            failures.append(f"deny.toml: [advisories].ignore entry #{index + 1} has no id")
            continue
        if not isinstance(reason, str) or len(reason.split()) < 5:
            failures.append(f"deny.toml: {advisory} needs a written reason")
        ids.add(advisory)
    for section in ("licenses", "bans", "sources"):
        if section not in data:
            failures.append(f"deny.toml: [{section}] section is missing")
    return ids, failures


def osv_ids(root: Path) -> tuple[set[str], list[str]]:
    failures: list[str] = []
    path = root / "osv-scanner.toml"
    if not path.is_file():
        return set(), ["osv-scanner.toml: missing; OSV-Scanner has no reviewed policy"]
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return set(), [f"osv-scanner.toml: invalid TOML: {exc}"]
    ids: set[str] = set()
    for index, entry in enumerate(data.get("IgnoredVulns") or []):
        advisory = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(advisory, str) or not advisory.strip():
            failures.append(f"osv-scanner.toml: IgnoredVulns entry #{index + 1} has no id")
            continue
        ids.add(advisory)
    return ids, failures


def osv_sidecars(root: Path) -> list[str]:
    """Every directory with a lockfile needs its own osv-scanner.toml.

    OSV-Scanner reads the config beside the scanned file and does not descend
    into child directories. The workflow passes --config=osv-scanner.toml
    explicitly, so CI was covered, but the OpenSSF Scorecard runs its own scan
    without that flag: fuzz/Cargo.lock was scanned with no policy at all, which
    is why three "unmaintained" notices stayed reported against the project long
    after the root file recorded them. Scorecard and CI must see one policy.
    """
    failures: list[str] = []
    root_config = root / "osv-scanner.toml"
    if not root_config.is_file():
        return failures
    for lock in sorted(root.rglob("*Cargo.lock")):
        if any(part in {"target", "node_modules", ".git"} for part in lock.parts):
            continue
        directory = lock.parent
        if directory == root:
            continue
        sidecar = directory / "osv-scanner.toml"
        rel = lock.relative_to(root).as_posix()
        if not sidecar.is_file():
            failures.append(
                f"{rel} has no osv-scanner.toml beside it, so OSV-Scanner and Scorecard "
                f"scan it with no policy; copy the reviewed root file to "
                f"{sidecar.relative_to(root).as_posix()}"
            )
        elif sidecar.read_text(encoding="utf-8") != root_config.read_text(encoding="utf-8"):
            failures.append(
                f"{sidecar.relative_to(root).as_posix()} differs from osv-scanner.toml; "
                "one reviewed policy must cover every lockfile"
            )
    return failures


# Informational notices remain visible to every scanner as non-fatal warnings;
# cargo-audit must not hide them. Any advisory in deny.toml/osv-scanner.toml
# outside this set is a vulnerability exception and must also be reviewed in
# .cargo/audit.toml, because cargo-audit 0.22 scans path dependencies.
CARGO_AUDIT_INFORMATIONAL = {
    "RUSTSEC-2024-0370",
    "RUSTSEC-2026-0543",
    "RUSTSEC-2026-0370",
    "RUSTSEC-2026-0371",
    "RUSTSEC-2026-0372",
}


def audit_ids(root: Path) -> tuple[set[str], list[str]]:
    failures: list[str] = []
    path = root / ".cargo/audit.toml"
    if not path.is_file():
        return set(), [
            ".cargo/audit.toml: missing; cargo-audit has no reviewed policy for patched path crates"
        ]
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return set(), [f".cargo/audit.toml: invalid TOML: {exc}"]
    entries = data.get("advisories", {}).get("ignore")
    if not isinstance(entries, list):
        return set(), [".cargo/audit.toml: [advisories].ignore must be an array"]
    ids: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, str) or not entry.strip():
            failures.append(
                f".cargo/audit.toml: [advisories].ignore entry #{index + 1} is not an advisory id"
            )
            continue
        ids.add(entry)
    return ids, failures


LOCKFILES = ("Cargo.lock", "fuzz/Cargo.lock")


def locked_packages(root: Path) -> tuple[dict[str, list[str]], list[str]]:
    """Every crate name in the lockfiles, with the lockfiles it appears in.

    An exception only means something if the package it describes is actually
    locked; `cargo tree` is no help for optional, feature-gated dependencies,
    which stay in Cargo.lock even when nothing in the build graph enables them.
    """
    failures: list[str] = []
    seen: dict[str, list[str]] = {}
    for name in LOCKFILES:
        path = root / name
        if not path.is_file():
            failures.append(f"{name}: missing, so advisory ignores cannot be verified")
            continue
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            failures.append(f"{name}: invalid TOML: {exc}")
            continue
        for package in data.get("package") or []:
            crate = package.get("name") if isinstance(package, dict) else None
            if isinstance(crate, str):
                seen.setdefault(crate, []).append(name)
    return seen, failures


def override_names(root: Path) -> tuple[set[str], list[str]]:
    path = root / "osv-scanner.toml"
    failures: list[str] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return set(), [f"osv-scanner.toml: cannot read PackageOverrides: {exc}"]
    names: set[str] = set()
    for index, entry in enumerate(data.get("PackageOverrides") or []):
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name.strip():
            failures.append(f"osv-scanner.toml: PackageOverrides entry #{index + 1} has no name")
            continue
        names.add(name)
    return names, failures


def main() -> int:
    if tomllib is None:
        # TOML parsing needs Python 3.11+; the runner may be older.
        print(
            "Advisory policy FAIL: Python 3.11+ (tomllib) is required to parse deny.toml",
            file=sys.stderr,
        )
        return 1
    deny, failures = deny_ids(ROOT)
    osv, osv_failures = osv_ids(ROOT)
    failures.extend(osv_failures)
    for advisory in sorted(deny - osv):
        failures.append(f"{advisory}: ignored in deny.toml but not in osv-scanner.toml")
    for advisory in sorted(osv - deny):
        failures.append(f"{advisory}: ignored in osv-scanner.toml but not in deny.toml")
    audit, audit_failures = audit_ids(ROOT)
    failures.extend(audit_failures)
    expected_audit = deny - CARGO_AUDIT_INFORMATIONAL
    for advisory in sorted(expected_audit - audit):
        failures.append(
            f"{advisory}: vulnerability exception in deny.toml/osv-scanner.toml is missing from .cargo/audit.toml"
        )
    for advisory in sorted(audit - expected_audit):
        failures.append(
            f"{advisory}: ignored in .cargo/audit.toml but not a reviewed vulnerability exception in deny.toml/osv-scanner.toml"
        )
    locked, lock_failures = locked_packages(ROOT)
    failures.extend(lock_failures)
    failures.extend(osv_sidecars(ROOT))
    overrides, override_failures = override_names(ROOT)
    failures.extend(override_failures)
    for name in sorted(overrides - set(locked)):
        failures.append(
            f"osv-scanner.toml: PackageOverrides ignores {name!r}, "
            "which no lockfile contains; drop the override"
        )
    if failures:
        print("Advisory policy failures:", file=sys.stderr)
        for failure in failures:
            print(f" {failure}", file=sys.stderr)
        print(f"{len(failures)} policy failure(s)", file=sys.stderr)
        return 1
    print(
        f"Advisory policy OK: deny.toml, osv-scanner.toml and .cargo/audit.toml agree on "
        f"{len(deny)} exception(s) ({len(expected_audit)} vulnerability ignore(s) in cargo-audit); "
        f"{len(overrides)} package override(s) verified against {len(LOCKFILES)} lockfiles"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
