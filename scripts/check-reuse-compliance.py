#!/usr/bin/env python3
"""Fail when REUSE or secret-scan metadata regresses.

REUSE.toml must declare a license for every tracked file, LICENSES/ must carry
every referenced license text, .gitleaks.toml must pin reviewed false positives
that still point at live paths/commits, and the two compliance workflows must
stay wired to hash-pinned tooling. Runs as part of scripts/check-all.sh.
"""
from __future__ import annotations

import fnmatch
import re
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # the consistency runner's Python is older than 3.11
    tomllib = None

ROOT = Path(__file__).resolve().parent.parent
if len(sys.argv) == 3 and sys.argv[1] == "--root":
    ROOT = Path(sys.argv[2]).resolve()

HEX40 = re.compile(r"^[0-9a-f]{40}$")
SPDX_TAG = "SPDX-License-" + "Identifier"
SPDX_HEADER = re.compile(SPDX_TAG + r":\s*(.+)")

# Tooling that quotes the SPDX tag inside its own source; those literals are not
# this file's license header.
SPDX_QUOTING_TOOLS = frozenset(
    {
        "scripts/check-reuse-compliance.py",
    }
)


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def glob_match(pattern: str, path: str) -> bool:
    if pattern == "**":
        return True
    if pattern.endswith("/**"):
        return path == pattern[:-3] or path.startswith(pattern[:-2])
    if "**" in pattern:
        rx = "^" + pattern.replace("**", "\x00").replace("*", "[^/]*").replace("?", "[^/]")
        rx = rx.replace("\x00", ".*") + "$"
        return re.match(rx, path) is not None
    return fnmatch.fnmatchcase(path, pattern)


def as_list(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


def check_reuse(failures: list[str], files: list[str]) -> set[str]:
    path = ROOT / "REUSE.toml"
    if not path.is_file():
        failures.append("REUSE.toml: missing; every tracked file needs a declared license")
        return set()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        failures.append(f"REUSE.toml: invalid TOML: {exc}")
        return set()
    if data.get("version") != 1:
        failures.append("REUSE.toml: version must be 1")
    for key in ("SPDX-PackageName", "SPDX-PackageDownloadLocation"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            failures.append(f"REUSE.toml: {key} is missing")
    annotations = data.get("annotations")
    if not isinstance(annotations, list) or not annotations:
        failures.append("REUSE.toml: no [[annotations]] entries")
        return set()
    licenses: set[str] = set()
    covered: set[str] = set()
    for index, entry in enumerate(annotations):
        label = f"REUSE.toml annotation #{index + 1}"
        if not isinstance(entry, dict):
            failures.append(f"{label}: not a table")
            continue
        pattern = entry.get("path")
        if not isinstance(pattern, str) or not pattern.strip():
            failures.append(f"{label}: path is missing")
            continue
        precedence = entry.get("precedence")
        if precedence not in {"aggregate", "override", "closest"}:
            failures.append(f"{label}: precedence must be aggregate, override, or closest")
        if not as_list(entry.get("SPDX-FileCopyrightText")):
            failures.append(f"{label}: SPDX-FileCopyrightText is missing")
        ids = as_list(entry.get("SPDX-License-Identifier"))
        if not ids:
            failures.append(f"{label}: SPDX-License-Identifier is missing")
        licenses.update(ids)
        matched = {f for f in files if glob_match(pattern, f)}
        if not matched:
            failures.append(f"{label}: path {pattern!r} matches no tracked file")
        if precedence == "override":
            covered_method = "override"
        else:
            covered_method = "aggregate"
        if covered_method == "override":
            covered.update(matched)
        else:
            covered.update(matched)
    declared: set[str] = set()
    licenses_dir = ROOT / "LICENSES"
    for license_file in sorted(licenses_dir.glob("*.txt")) if licenses_dir.is_dir() else []:
        declared.add(license_file.stem)
        if not license_file.read_text(encoding="utf-8", errors="replace").strip():
            failures.append(f"LICENSES/{license_file.name}: empty license text")
    for license_id in sorted(licenses):
        if license_id not in declared:
            failures.append(f"LICENSES/{license_id}.txt: referenced but missing")
    for license_id in sorted(declared - licenses):
        failures.append(f"LICENSES/{license_id}.txt: declared but never referenced")
    return licenses


def check_coverage(failures: list[str], files: list[str], licenses: set[str]) -> None:
    reuse_path = ROOT / "REUSE.toml"
    if not reuse_path.is_file():
        return
    data = tomllib.loads(reuse_path.read_text(encoding="utf-8"))
    annotations = data.get("annotations") or []
    patterns = [a.get("path") for a in annotations if isinstance(a, dict)]
    for relative in files:
        if relative.startswith("LICENSES/") or relative in SPDX_QUOTING_TOOLS:
            continue
        text = ""
        try:
            text = (ROOT / relative).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        headers = SPDX_HEADER.findall(text[:4096])
        if headers:
            for raw in headers:
                for part in raw.split(" OR "):
                    license_id = part.strip()
                    if license_id and license_id not in licenses:
                        failures.append(
                            f"{relative}: SPDX header {license_id!r} has no LICENSES/ text"
                        )
            continue
        if not any(glob_match(p, relative) for p in patterns if isinstance(p, str)):
            failures.append(f"{relative}: no REUSE annotation covers this file")


def check_gitleaks(failures: list[str], files: list[str]) -> None:
    path = ROOT / ".gitleaks.toml"
    if not path.is_file():
        failures.append(".gitleaks.toml: missing; secret scanning has no reviewed allowlist")
        return
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        failures.append(f".gitleaks.toml: invalid TOML: {exc}")
        return
    if data.get("extend", {}).get("useDefault") is not True:
        failures.append(".gitleaks.toml: [extend] useDefault must be true")
    shallow = False
    try:
        probe = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--is-shallow-repository"],
            capture_output=True, text=True,
        )
        shallow = probe.returncode == 0 and probe.stdout.strip() == "true"
    except OSError:
        shallow = False
    for index, entry in enumerate(data.get("allowlists") or []):
        label = f".gitleaks.toml allowlist #{index + 1}"
        if not isinstance(entry, dict):
            failures.append(f"{label}: not a table")
            continue
        for key in ("description", "condition"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                failures.append(f"{label}: {key} is missing")
        if entry.get("condition") not in {"AND", "OR"}:
            failures.append(f"{label}: condition must be AND or OR")
        paths = as_list(entry.get("paths"))
        regexes = as_list(entry.get("regexes"))
        commits = as_list(entry.get("commits"))
        if not paths and not regexes and not commits:
            failures.append(f"{label}: matches nothing")
        for pattern in paths:
            try:
                rx = re.compile(pattern)
            except re.error as exc:
                failures.append(f"{label}: invalid path regex {pattern!r}: {exc}")
                continue
            # Commit-scoped entries target paths that only exist in history,
            # so liveness is enforced for the current tree only.
            if not commits and not any(rx.search(relative) for relative in files):
                failures.append(f"{label}: path regex {pattern!r} matches no tracked file")
        for pattern in regexes:
            try:
                re.compile(pattern)
            except re.error as exc:
                failures.append(f"{label}: invalid regex {pattern!r}: {exc}")
        for commit in commits:
            if not HEX40.match(commit):
                failures.append(f"{label}: commit {commit!r} is not a 40-hex SHA")
                continue
            result = subprocess.run(
                ["git", "-C", str(ROOT), "cat-file", "-e", f"{commit}^{{commit}}"],
                capture_output=True,
            )
            if result.returncode != 0:
                if shallow:
                    print(
                        f"SKIP: shallow clone cannot verify historical allowlist commit {commit}",
                        file=sys.stderr,
                    )
                    continue
                failures.append(f"{label}: commit {commit} is not in this repository")


def check_workflows(failures: list[str]) -> None:
    reuse = ROOT / ".github/workflows/reuse.yml"
    if not reuse.is_file():
        failures.append(".github/workflows/reuse.yml: missing; REUSE lint never runs")
    else:
        text = reuse.read_text(encoding="utf-8")
        if "reuse" not in text or "lint" not in text:
            failures.append("reuse.yml: does not run reuse lint")
        if "--require-hashes" not in text:
            failures.append("reuse.yml: reuse install is not hash-pinned")
    secret = ROOT / ".github/workflows/secret-scan.yml"
    if not secret.is_file():
        failures.append(".github/workflows/secret-scan.yml: missing; history is never scanned")
    else:
        text = secret.read_text(encoding="utf-8")
        if "--ignore-gitleaks-allow" not in text:
            failures.append("secret-scan.yml: inline gitleaks:allow comments are honoured")
        if not re.search(r"GITLEAKS_SHA256:\s*\"[0-9a-f]{64}\"", text):
            failures.append("secret-scan.yml: gitleaks download has no pinned SHA-256")
        if "sha256sum -c -" not in text:
            failures.append("secret-scan.yml: gitleaks download is not verified")
    requirements = ROOT / ".github/reuse/requirements.txt"
    if not requirements.is_file():
        failures.append(".github/reuse/requirements.txt: missing; reuse is not pinned")
    else:
        text = requirements.read_text(encoding="utf-8")
        if "reuse==" not in text:
            failures.append(".github/reuse/requirements.txt: does not pin reuse")
        # Hash-pinned requirements wrap each pin over continuation lines.
        joined = text.replace("\\\n", " ")
        for line in joined.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith("--"):
                continue
            if "--hash=sha256:" not in stripped:
                failures.append(
                    f".github/reuse/requirements.txt: {stripped[:40]!r} has no wheel hash"
                )


def check_fixtures(failures: list[str]) -> None:
    """Keep test fixtures reading the tracked workflows instead of copying them.

    A copy of the secret-scan body embeds a published checksum literal next to a
    "secret" filename, which CodeQL reports as py/clear-text-storage-sensitive-data.
    The fixture must read the real file so there is one source of truth.
    """
    test_file = ROOT / "scripts/tests/test_reuse_compliance.py"
    if not test_file.exists():
        failures.append("scripts/tests/test_reuse_compliance.py: missing")
        return
    text = test_file.read_text(encoding="utf-8")
    if "GITLEAKS_SHA256" in text:
        failures.append(
            "scripts/tests/test_reuse_compliance.py: embeds a workflow checksum literal; "
            "read the tracked workflow instead (CodeQL py/clear-text-storage-sensitive-data)"
        )


def main() -> int:
    failures: list[str] = []
    if tomllib is None:
        # TOML parsing needs Python 3.11+; the runner may be older.
        # Fail with the command instead of an opaque traceback.
        print(
            "REUSE/secret-scan FAIL: Python 3.11+ (tomllib) is required to parse REUSE.toml",
            file=sys.stderr,
        )
        return 1
    files = tracked_files()
    licenses = check_reuse(failures, files)
    check_coverage(failures, files, licenses)
    check_gitleaks(failures, files)
    check_workflows(failures)
    check_fixtures(failures)
    if failures:
        print("REUSE/secret-scan failures:", file=sys.stderr)
        for failure in failures:
            print(f" {failure}", file=sys.stderr)
        print(f"{len(failures)} compliance failure(s)", file=sys.stderr)
        return 1
    print(
        f"REUSE/secret-scan OK: {len(files)} tracked files covered by REUSE.toml "
        f"({len(licenses)} license ids), gitleaks allowlists live, workflows wired"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
