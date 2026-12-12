"""Negative tests for the nothing-lost inventory guard."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CHECKER = ROOT / "scripts" / "check-nothing-lost.py"
SNAPSHOT = ROOT / "scripts" / "nothing-lost.json"


def run(snapshot: dict[str, list[str]] | None) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "nothing-lost.json"
        if snapshot is not None:
            path.write_text(json.dumps(snapshot))
        env = {**os.environ, "NOTHING_LOST_SNAPSHOT": str(path)}
        return subprocess.run(
            [sys.executable, str(CHECKER)], env=env, capture_output=True, text=True
        )


def recorded() -> dict[str, list[str]]:
    return json.loads(SNAPSHOT.read_text())


class NothingLostTests(unittest.TestCase):
    def test_the_real_inventory_passes(self):
        result = subprocess.run([sys.executable, str(CHECKER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_deleted_setting_is_named(self):
        snapshot = recorded()
        snapshot["settings"] = [*snapshot["settings"], "a_setting_that_was_removed"]
        result = run(snapshot)
        self.assertEqual(result.returncode, 1)
        self.assertIn("a_setting_that_was_removed", result.stderr)

    def test_a_deleted_operation_is_named(self):
        snapshot = recorded()
        snapshot["operations"] = [*snapshot["operations"], "scanner.deleted"]
        result = run(snapshot)
        self.assertEqual(result.returncode, 1)
        self.assertIn("scanner.deleted", result.stderr)

    def test_a_new_entry_is_allowed_but_reported(self):
        snapshot = recorded()
        snapshot["pages"] = [page for page in snapshot["pages"] if page != "results"]
        snapshot["settings"] = []
        snapshot["operations"] = []
        snapshot["locales"] = []
        snapshot["cli_commands"] = []
        snapshot["core_features"] = []
        snapshot["tauri_features"] = []
        snapshot["tauri_commands"] = []
        snapshot["core_modules"] = []
        result = run(snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("new", result.stderr)

    def test_an_absent_snapshot_fails_closed(self):
        result = run(None)
        self.assertEqual(result.returncode, 1)
        self.assertIn("--write", result.stderr)

    def test_every_inventory_is_present_in_the_snapshot(self):
        snapshot = recorded()
        for name in ("settings", "operations", "pages", "locales", "cli_commands",
                     "core_features", "tauri_features", "tauri_commands", "core_modules"):
            self.assertIn(name, snapshot)
            self.assertTrue(snapshot[name], f"{name} recorded nothing")


if __name__ == "__main__":
    unittest.main()
