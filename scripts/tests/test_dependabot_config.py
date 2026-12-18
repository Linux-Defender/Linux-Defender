#!/usr/bin/env python3
"""Prove scripts/check-dependabot-config.py fails closed.

Regression: PR #29 on 2026-12-03 was titled in quotes with no group name because
the github-actions group asked for update-types the updater cannot resolve, and
every Refresh Dependabot sources run for it ended in startup_failure.
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_dependabot_config", ROOT / "scripts" / "check-dependabot-config.py"
)
assert SPEC and SPEC.loader
CHECKER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECKER)


def write(text: str) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return Path(handle.name)


class DependabotConfigTests(unittest.TestCase):
    def test_shipped_config_passes(self) -> None:
        self.assertEqual(CHECKER.check(), [])

    def test_update_types_on_github_actions_group_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"github-actions\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
            "    groups:\n"
            "      actions:\n"
            "        patterns:\n"
            "          - \"*\"\n"
            "        update-types:\n"
            "          - \"minor\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("update-types is not supported" in p for p in problems), problems)

    def test_update_types_on_cargo_group_is_allowed(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
            "    groups:\n"
            "      cargo-minor-patch:\n"
            "        patterns:\n"
            "          - \"*\"\n"
            "        update-types:\n"
            "          - \"minor\"\n"
        )
        self.assertEqual(CHECKER.check(path), [])


    def test_biweekly_interval_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"biweekly\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("no biweekly interval" in p for p in problems), problems)

    def test_cron_without_cronjob_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"cron\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("requires a five-field cronjob" in p for p in problems), problems)

    def test_cronjob_with_weekly_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
            "      cronjob: \"0 9 1,15 * *\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("schedule.cronjob requires interval: cron" in p for p in problems), problems)

    def test_short_cooldown_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
            "    cooldown:\n"
            "      default-days: 7\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("must be an integer >= 14" in p for p in problems), problems)

    def test_disabled_rebase_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
            "    rebase-strategy: \"disabled\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("rebase-strategy must be auto" in p for p in problems), problems)

    def test_day_requires_weekly_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"monthly\"\n"
            "      day: \"monday\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("schedule.day requires interval: weekly" in p for p in problems), problems)

    def test_shipped_schedule_keeps_staggered_weekdays(self) -> None:
        data = yaml.safe_load(CHECKER.CONFIG.read_text(encoding="utf-8"))
        entries = data["updates"]
        self.assertEqual(
            [entry["schedule"].get("day") for entry in entries],
            ["monday", "tuesday", "wednesday", "thursday", "friday"],
        )
        for entry in entries:
            self.assertEqual(entry["schedule"]["interval"], "weekly")
            self.assertEqual(entry["cooldown"]["default-days"], 14)
            self.assertEqual(entry["rebase-strategy"], "auto")

    def test_missing_schedule_fails(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"cargo\"\n"
            "    directory: \"/\"\n"
        )
        problems = CHECKER.check(path)
        self.assertTrue(any("missing schedule" in p for p in problems), problems)

    def test_package_without_groups_passes(self) -> None:
        path = write(
            "version: 2\n"
            "updates:\n"
            "  - package-ecosystem: \"github-actions\"\n"
            "    directory: \"/\"\n"
            "    schedule:\n"
            "      interval: \"weekly\"\n"
        )
        self.assertEqual(CHECKER.check(path), [])


if __name__ == "__main__":
    sys.exit(0 if unittest.main(verbosity=0).result.wasSuccessful() else 1)
