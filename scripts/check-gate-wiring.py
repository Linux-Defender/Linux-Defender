#!/usr/bin/env python3
"""Fail when a static check is not wired into a gate, or a gate points nowhere.

Two drift classes this catches that the other checkers cannot see:

  * a new ``scripts/check-*`` is added but never invoked, so the "guard" never
    runs and the drift it was written to prevent comes back; and
  * a gate or workflow keeps invoking a script that was renamed or deleted,
    which either fails CI later or silently stops checking anything.

``scripts/check-all.sh`` remains the single source of truth for static checks;
this checker only verifies that everything is reachable from a gate.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = ROOT / ".github/workflows"
GATES = (
    ROOT / "scripts/check-all.sh",
    ROOT / "scripts/audit-consistency.sh",
    ROOT / "scripts/check-translations.sh",
    ROOT / "scripts/update-all.sh",
    ROOT / "scripts/hooks/pre-commit",
    ROOT / "scripts/hooks/pre-push",
    ROOT / "scripts/deep-audit.sh",
)
CHECKER = re.compile(r"^scripts/(?:check-[A-Za-z0-9_.-]+|tests/test_[A-Za-z0-9_.-]+)\.(?:py|sh|ts)$")
# These checkers are deliberately informational: their workflows open a review
# issue instead of blocking commits. Every other checker must be reachable from
# a blocking gate (check-all.sh, audit-consistency.sh, translation checks,
# update-all.sh, or a git hook), not merely from a weekly workflow.
INFORMATIONAL = {
    "scripts/check-packaging-freshness.py": ".github/workflows/packaging-sync.yml",
    "scripts/check-signature-feeds.py": ".github/workflows/signature-database.yml",
    "scripts/check-upstream-freshness.py": ".github/workflows/upstream-freshness.yml",
    # Needs Nix with flakes and the pinned nixpkgs prefetch-yarn-deps tool;
    # the workflow is the blocking gate for the yarn.lock -> fetchYarnDeps hash.
    "scripts/check-nix-yarn-hash.sh": ".github/workflows/nix.yml",
    # A read-only host report: CI runners may not have the host engine at all.
    "scripts/check-clamav-host.sh": None,
    # The cloud gate asks GitHub for the status of the *pushed* commit. It runs
    # after a push (and inside deep-audit.sh), never in pre-commit/pre-push or
    # CI: there is no run to prove yet, and an API hiccup must never block a
    # commit. It defers instead of failing when the API is unreachable.
    "scripts/check-cloud-actions.py": None,
    # Same shape as the cloud gate: it asks GitHub about the commit that was
    # pushed, so it runs after a push and inside deep-audit.sh, never in
    # pre-commit/pre-push or CI. It defers instead of failing when the API is
    # unreachable, and never turns a network hiccup into a blocked commit.
    "scripts/check-code-scanning.py": None,
}
BLOCKING_GATES = {
    "scripts/check-all.sh",
    "scripts/audit-consistency.sh",
    "scripts/check-translations.sh",
    "scripts/update-all.sh",
    "scripts/deep-audit.sh",
    "scripts/hooks/pre-commit",
    "scripts/hooks/pre-push",
    # Workflows whose network check is deliberately blocking on schedule/PR:
    # retagged actions and dead upstream inventory URLs must fail here.
    ".github/workflows/zizmor.yml",
    ".github/workflows/doc-links.yml",
}
# A reference that swallows failure (`|| echo ADVISORY...`, `|| true`) is not
# a blocking gate, and `--comments-only` only checks offline comments, not the
# online tag resolution.
ADVISORY = re.compile(r"\|\|\s*(?:echo\s+[\"']?ADVISORY|true\b)", re.IGNORECASE)
INVOCATION = re.compile(
    r"(?:python3?|bun|node|sh|bash)?\s*(?:\.?/scripts/|scripts/|\$SCRIPT_DIR/)"
    r"([A-Za-z0-9_.\-/]+\.(?:py|sh|ts))"
)


def tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout.splitlines()


def main() -> int:
    tracked = set(tracked_files())
    checkers = sorted(path for path in tracked if CHECKER.match(path))

    missing_gates = [path for path in GATES if not path.exists()]
    gate_paths = [path for path in GATES if path.exists()]
    gate_paths += sorted(WORKFLOW_DIR.glob("*.yml")) + sorted(WORKFLOW_DIR.glob("*.yaml"))
    if not gate_paths:
        print("No gate files found (check-all.sh, audit-consistency.sh, workflows)", file=sys.stderr)
        return 1

    referenced: dict[str, set[str]] = {}
    all_referenced: dict[str, set[str]] = {}
    for gate in gate_paths:
        source = str(gate.relative_to(ROOT))
        for line in gate.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith(("#", '"', "- \"")):
                continue
            command = stripped.lstrip("!")
            command = re.sub(r"(^|\s)#.*$", "", command)
            command = re.sub(
                r"^(?:if\s+[^;]+;\s+then\s+|then\s+|else\s+|fi\s*;?\s*)", "", command
            )
            advisory = bool(ADVISORY.search(command))
            for match in INVOCATION.finditer(command):
                name = match.group(1)
                checker_name = f"scripts/{name}"
                all_referenced.setdefault(checker_name, set()).add(source)
                if advisory:
                    continue
                if checker_name == "scripts/check-action-pins.py" and "--comments-only" in command:
                    continue
                referenced.setdefault(checker_name, set()).add(source)

    failures: list[str] = []
    for gate in missing_gates:
        failures.append(f"declared gate {gate.relative_to(ROOT)} is missing")
    for missing in sorted(set(all_referenced) - tracked):
        failures.append(
            f"{', '.join(sorted(all_referenced[missing]))} invokes {missing}, which is not tracked"
        )
    for checker in checkers:
        if checker in INFORMATIONAL:
            expected = INFORMATIONAL[checker]
            if expected and expected not in all_referenced.get(checker, set()):
                failures.append(f"{checker} is no longer invoked by {expected}")
            continue
        blocking_sources = {
            source for source in referenced.get(checker, set()) if source in BLOCKING_GATES
        }
        if not blocking_sources:
            failures.append(
                f"{checker} is not invoked by a blocking gate "
                "(check-all.sh, audit-consistency.sh, translation checks, update-all.sh, or hooks)"
            )

    if failures:
        print("Gate wiring failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(
            "Wire new checkers into scripts/check-all.sh (the single source of truth) "
            "and keep gate references pointing at existing files.",
            file=sys.stderr,
        )
        return 1

    print(f"Gate wiring OK: {len(checkers)} checkers referenced by {len(gate_paths)} gates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
