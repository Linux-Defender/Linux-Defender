#!/usr/bin/env python3
"""Keep the OpenSSF Best Practices badge honest.

Project 18118 at bestpractices.dev holds the passing badge. That claim is only
worth anything while the repository keeps the facts we gave it, so this checks
the ones that live in the tree and can be read without the network:

  * a license in a standard location, and per-file license metadata
  * CONTRIBUTING.md, CODE_OF_CONDUCT.md and SECURITY.md
  * release notes that are prose, not a version-control log dump
  * release tags that parse as SemVer
  * one version across every surface that states one
  * README keeps linking the badge

The network side of the badge (that bestpractices.dev still answers Met) cannot
be asserted from a git checkout and is verified by hand in
docs/revival/ledger/CII-BEST-PRACTICES.md. What this guards is the alias: we
promise the criteria and then quietly drop a file or a tag.

Every rule here is proven to fail: scripts/tests/test_cii_criteria.py mutates a
copy of the tree for each one.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = {
    "LICENSE": "floss_license and license_location",
    "REUSE.toml": "license_location, per-file SPDX metadata",
    "CONTRIBUTING.md": "contribution",
    "CODE_OF_CONDUCT.md": "discussion and community standards",
    "SECURITY.md": "vulnerability_report_process",
    "SECURITY.txt": "machine-readable RFC 9116 contact",
    "CHANGELOG.md": "release_notes",
}

# Surfaces that state the project version. They must not disagree.
VERSION_FILES = (
    "desktop/src-tauri/Cargo.toml",
    "crates/linux-defender-core/Cargo.toml",
)

BADGE = "bestpractices.dev/projects/18118"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def check(root: Path) -> list[str]:
    failures: list[str] = []

    for name, criterion in REQUIRED_FILES.items():
        if not (root / name).exists():
            failures.append(f"{name} is missing, which breaks the {criterion} criterion")

    licenses = root / "LICENSES"
    if not licenses.is_dir() or not any(licenses.iterdir()):
        failures.append("LICENSES/ is missing or empty, which breaks the REUSE license_location evidence")

    # release_notes: it must be prose, not the raw output of git log. A log dump
    # is mostly 40-character hashes and dates at line starts.
    changelog = _read(root / "CHANGELOG.md")
    if changelog:
        log_shaped = [
            line
            for line in changelog.splitlines()
            if re.match(r"^\s*(commit\s+)?[0-9a-f]{40}\b", line) or re.match(r"^\s*\d{4}-\d{2}-\d{2} .*<[^>]+@", line)
        ]
        if len(log_shaped) > 3:
            failures.append(
                f"CHANGELOG.md looks like a version-control log ({len(log_shaped)} log-shaped lines); "
                "the release_notes criterion requires a human-readable summary"
            )
        if not re.search(r"^##\s", changelog, re.MULTILINE):
            failures.append("CHANGELOG.md has no release sections, so release_notes cannot be evidenced")

    # version_unique: every surface that states a version must agree.
    versions: dict[str, str] = {}
    for rel in VERSION_FILES:
        text = _read(root / rel)
        if not text:
            continue
        section = text.split("[dependencies]", 1)[0].split("[build-dependencies]", 1)[0]
        match = re.search(r'^version\s*=\s*"([^"]+)"', section, re.MULTILINE)
        if match:
            versions[rel] = match.group(1)
    if len(set(versions.values())) > 1:
        rendered = ", ".join(f"{k}={v}" for k, v in versions.items())
        failures.append(f"version identifiers disagree ({rendered}), which breaks version_unique")

    # version_tags: release tags must be SemVer, because that is what we told the
    # program. Read the tag names recorded in the release notes, which survive a
    # shallow clone.
    tags = set(re.findall(r"\bv?(\d+)\.(\d+)\.(\d+)\b", changelog))
    if not tags:
        failures.append("CHANGELOG.md records no vMAJOR.MINOR.PATCH release tag, so version_tags has no evidence")

    readme = _read(root / "README.md")
    if readme and BADGE not in readme:
        failures.append(f"README.md no longer links the OpenSSF badge ({BADGE}) that the project holds")

    return failures


def main() -> int:
    failures = check(ROOT)
    if failures:
        print("CII criteria FAIL:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(f"CII criteria OK: {len(REQUIRED_FILES)} required files, licenses, version and badge intact")
    # Not a failure: the badge is passing either way. Printed on every run so the
    # one correction owed to the site cannot be forgotten.
    print(
        "CII note: project 18118 records crypto_password_storage=Met; it should be N/A "
        "(no inbound password authentication). See docs/revival/ledger/CII-BEST-PRACTICES.md."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
