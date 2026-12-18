"""The dependency inventory verifier must stay read-only by default."""
from __future__ import annotations

import importlib.util
import io
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-dependencies-inventory.py"

spec = importlib.util.spec_from_file_location("check_dependencies_inventory", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class DependencyInventoryTests(TestCase):
    def test_default_check_is_read_only_and_write_regenerates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "dependencies.txt"
            output.write_text("stale\n", encoding="utf-8")
            with mock.patch.object(checker, "OUTPUT", output):
                with mock.patch.object(sys, "argv", ["check-dependencies-inventory.py"]):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(checker.main(), 1)
                self.assertEqual(output.read_text(encoding="utf-8"), "stale\n")
                with mock.patch.object(sys, "argv", ["check-dependencies-inventory.py", "--write"]):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(checker.main(), 0)
                self.assertIn("Linux Defender - dependency inventory", output.read_text(encoding="utf-8"))
                with mock.patch.object(sys, "argv", ["check-dependencies-inventory.py", "--check"]):
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(checker.main(), 0)


if __name__ == "__main__":
    main()
