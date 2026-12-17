"""Regression tests for the orphan-file guard's reference matching."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_dead_files", ROOT / "scripts" / "check-dead-files.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class DeadFileReferenceTests(unittest.TestCase):
    def test_a_module_name_is_not_a_reference_to_an_extensionless_file(self) -> None:
        # The bug: `import sys` kept a tracked personal artifact named `sys`
        # "alive" for months, so the checker reported no orphans.
        self.assertFalse(
            MODULE.has_reference(Path("/repo/sys"), "sys", "import sys\nimport os\n")
        )

    def test_a_quoted_or_path_shaped_name_is_a_reference(self) -> None:
        for corpus in ("see `sys`", "run ./sys", "open 'sys'", 'path "sys"'):
            with self.subTest(corpus=corpus):
                self.assertTrue(
                    MODULE.has_reference(Path("/repo/sys"), "sys", corpus)
                )

    def test_ordinary_files_still_match_by_name_and_stem(self) -> None:
        self.assertTrue(
            MODULE.has_reference(
                Path("/repo/check-all.sh"), "check-all.sh", "bash scripts/check-all.sh"
            )
        )
        self.assertTrue(
            MODULE.has_reference(Path("/repo/widget.ts"), "widget.ts", "import widget")
        )
        self.assertFalse(
            MODULE.has_reference(Path("/repo/widget.ts"), "widget.ts", "nothing here")
        )


if __name__ == "__main__":
    unittest.main()
