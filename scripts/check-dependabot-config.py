#!/usr/bin/env python3
"""Fail when a Dependabot group cannot be resolved by the updater.

Dependabot opens grouped pull requests for the ecosystems in
`.github/dependabot.yml`. When a group lists `update-types` that the
ecosystem does not support, the updater resolves nothing and the PR still
opens: PR #29, "Bump softprops/action-gh-release from 3.0.4 to 3.0.5 in the
github-actions-minor-patch group", was created on 2026-12-03 with its title
wrapped in quotes and no group name, and every `Refresh Dependabot sources`
run for that PR ended in `startup_failure`. GitHub documents
`update-types` for bundler, cargo, composer, docker, gomod, gradle, maven,
mix, npm, nuget, pip, pub, swift, and terraform only, so the github-actions
group must use `patterns` without `update-types`.

This is the local half of the redundant check asked for after those runs
failed; the remote half is the `Refresh Dependabot sources` run itself plus
the `Main Health` tracker, which turn a red update into a visible issue.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("FAIL: PyYAML is required; install pyyaml==6.0.4", file=sys.stderr)
    raise SystemExit(1)

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".github" / "dependabot.yml"

# Ecosystems whose updater does not accept `update-types` inside a group.
NO_UPDATE_TYPES = {"github-actions"}


def check(config: Path = CONFIG) -> list[str]:
    failures: list[str] = []
    if not config.exists():
        return ["missing .github/dependabot.yml"]
    try:
        data = yaml.safe_load(config.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        return [f".github/dependabot.yml does not parse: {error}"]
    if not isinstance(data, dict) or data.get("version") != 2:
        failures.append(".github/dependabot.yml must declare version: 2")
        return failures
    updates = data.get("updates")
    if not isinstance(updates, list) or not updates:
        failures.append(".github/dependabot.yml has no updates entries")
        return failures
    for entry in updates:
        ecosystem = entry.get("package-ecosystem")
        directory = entry.get("directory")
        if not ecosystem or not directory:
            failures.append(f"updates entry without package-ecosystem/directory: {entry}")
            continue
        if "schedule" not in entry:
            failures.append(f"{ecosystem} {directory}: missing schedule")
        groups = entry.get("groups") or {}
        for name, group in groups.items():
            patterns = group.get("patterns") or []
            if not patterns:
                if ecosystem not in NO_UPDATE_TYPES:
                    failures.append(f"{ecosystem} group {name}: no patterns")
                continue
            if ecosystem in NO_UPDATE_TYPES and "update-types" in group:
                failures.append(
                    f"{ecosystem} group {name}: update-types is not supported by the "
                    "updater; drop it or grouped PRs open ungrouped and break refresh"
                )
    return failures


def main() -> int:
    failures = check()
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    ecosystems = ", ".join(entry["package-ecosystem"] for entry in data["updates"])
    print("Dependabot config OK: " + str(len(data["updates"])) + " update entries for " + ecosystems)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())