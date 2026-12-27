#!/usr/bin/env python3
"""Fail when the multi-select documentation drifts from the shipped actions.

`desktop-integrations.md` tells the reader that a Scan action scans every
selected path while VirusTotal keeps only the first. That claim is a property
of the action files, and the files can change without the sentence noticing:
Nemo decides with `Selection=`, Nautilus and Thunar pass `%F`, and the scan
launchers loop over every argument. This gate reads both sides and fails when
the documented behaviour no longer matches what ships.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "website/src/content/docs/docs/reference/desktop-integrations.md"
ACTIONS = ROOT / "assets/integrations-native"
REQUIRED_HEADING = "### Selecting more than one file"


def action_text(name: str) -> str | None:
    path = ACTIONS / name
    return path.read_text(encoding="utf-8") if path.exists() else None


def main() -> int:
    failures: list[str] = []

    if not DOC.exists():
        print(f"Multi-select docs: {DOC.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    doc = DOC.read_text(encoding="utf-8")

    if REQUIRED_HEADING not in doc:
        failures.append(f"{REQUIRED_HEADING!r} is missing, so selection is undocumented")

    # A Scan action must accept any selection, and must reach the launcher with
    # every selected path rather than a single one.
    scan = action_text("io.github.linux_defender.linux-defender.nemo_action")
    if scan is None:
        failures.append("the Nemo Scan action is missing")
    else:
        if not re.search(r"^Selection=any$", scan, re.M):
            failures.append(
                "the Nemo Scan action no longer selects folders as well as files "
                "(expected `Selection=any`), but the docs still promise it"
            )
        if not re.search(r"^Exec=.*%F\s*$", scan, re.M):
            failures.append(
                "the Nemo Scan action no longer passes every selected path "
                "(`%F`), but the docs still promise one run for the whole selection"
            )

    # VirusTotal stays single-file; the docs say so, so the action must agree.
    vt = action_text("io.github.linux_defender.linux-defender-virustotal.nemo_action")
    if vt is None:
        failures.append("the Nemo VirusTotal action is missing")
    elif not re.search(r"^Selection=s$", vt, re.M):
        failures.append(
            "the Nemo VirusTotal action no longer takes a single selection, "
            "so the one-file claim in the docs is wrong"
        )

    # The documented claim names the launcher rule that implements it.
    if "parse_startup_targets" not in doc:
        failures.append(
            "the docs no longer name `parse_startup_targets`, the rule that "
            "carries the multi-path behaviour"
        )

    # Nautilus handles a whole selection in a loop; a single-argument launcher
    # would silently scan only the first path and contradict the docs.
    nautilus = ROOT / "assets/integrations-native/linux-defender-scan-nautilus.sh"
    if nautilus.exists():
        script = nautilus.read_text(encoding="utf-8")
        if 'for file in "$@"' not in script:
            failures.append(
                "the Nautilus scan script no longer loops over its arguments, "
                "but the docs say every selected path is scanned"
            )
    else:
        failures.append("the Nautilus scan script is missing")

    if failures:
        print("Multi-select documentation is out of step with the actions:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Multi-select docs OK: the documented selection matches the shipped actions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
