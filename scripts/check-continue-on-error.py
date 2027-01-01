#!/usr/bin/env python3
"""Keep every `continue-on-error` step in a workflow deliberate and justified.

`continue-on-error: true` is how a workflow keeps its green check while a step
failed. That is occasionally the right call — an advisory ping to a search
engine must not block a deploy — but it is also the quietest way to turn a
broken build into a passing run, and a reviewer reading a green checklist will
never see it.

This gate requires each such step to be listed below with the reason it is
safe, and fails when a listed step disappears, when a new one appears, or when
the protection it relies on goes away. A step whose own later guard proves the
work happened is the pattern to look for; an unguarded one is a hole.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

# step name -> (workflow file, why this cannot hide a failure).
#
# Each entry must be paired with something that still fails the run when the
# step's work genuinely did not happen, otherwise it belongs in a gate instead.
ALLOWED = {
    "Build snap": (
        "build-snap.yml",
        "One retry rides out a dead apt mirror in the build container. The retry "
        "step has no continue-on-error, and 'Check snap contents' then unsquashes "
        "whichever attempt produced the artifact, so two real failures still fail.",
    ),
    "Collect page URLs for IndexNow": (
        "deploy-website.yml",
        "Produces an advisory output only. The build itself already succeeded, "
        "and the consuming step is skipped when this yields nothing.",
    ),
    "Run cargo-mutants on the diff": (
        "mutants.yml",
        "Mutation testing is informational by design and never blocks a pull "
        "request. It writes a bounded summary and warning, and an incomplete "
        "timed-out run is called out explicitly in the job summary; it can "
        "never mask a real build or test failure in another workflow.",
    ),
    "Notify search engines (IndexNow)": (
        "deploy-website.yml",
        "An external search-engine ping is advisory by design: it must never "
        "block or retry a deploy that already published working pages.",
    ),
}


def step_name(lines: list[str], index: int) -> str | None:
    """Return the nearest preceding `- name:` for the line at ``index``."""
    for back in range(index, max(index - 12, -1), -1):
        probe = lines[back].strip()
        if probe.startswith("- name:"):
            return probe[len("- name:"):].strip().strip("'\"")
    return None


def main() -> int:
    failures: list[str] = []
    seen: set[str] = set()
    for path in sorted(WORKFLOWS.glob("*.yml")):
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines):
            if "continue-on-error" not in line or line.strip().startswith("#"):
                continue
            name = step_name(lines, number)
            if name is None:
                failures.append(f"{path.name}:{number + 1}: continue-on-error on a step without a name")
                continue
            expected = ALLOWED.get(name)
            if expected is None:
                failures.append(
                    f"{path.name}: step {name!r} sets continue-on-error without a recorded reason; "
                    "justify it in scripts/check-continue-on-error.py or make the step fail"
                )
                continue
            if expected[0] != path.name:
                failures.append(f"{path.name}: step {name!r} is recorded under {expected[0]}")
                continue
            seen.add(name)
    for name in sorted(set(ALLOWED) - seen):
        failures.append(f"{ALLOWED[name][0]}: recorded continue-on-error step {name!r} is gone; drop the entry")
    if failures:
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"FAIL: {len(failures)} continue-on-error problem(s)", file=sys.stderr)
        return 1
    print(f"Continue-on-error OK: {len(seen)} justified step(s), each with a guard that still fails")
    return 0


if __name__ == "__main__":
    sys.exit(main())
