#!/usr/bin/env python3
"""Fail when deny.toml drifts from osv-scanner.toml.

Both files carry the same reviewed advisory exceptions and the same reasoning.
cargo-deny reads deny.toml in CI; OSV-Scanner and the OpenSSF Scorecard read
osv-scanner.toml. If one gains an exception the other lacks, one gate is
misconfigured, so this check keeps them identical and fails closed.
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
    locked, lock_failures = locked_packages(ROOT)
    failures.extend(lock_failures)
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
        f"Advisory policy OK: deny.toml and osv-scanner.toml agree on {len(deny)} exception(s); "
        f"{len(overrides)} package override(s) verified against {len(LOCKFILES)} lockfiles"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
