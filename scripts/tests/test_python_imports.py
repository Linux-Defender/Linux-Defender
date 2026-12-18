"""Unit tests for check-python-imports.py."""
from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-python-imports.py"

spec = importlib.util.spec_from_file_location("check_python_imports", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class MixedImportTests(TestCase):
    def test_import_and_import_from_the_same_module_is_rejected(self) -> None:
        source = "import unittest\nfrom unittest import mock\n"
        self.assertEqual(checker.mixed_imports(source), [("unittest", 1, 2)])

    def test_import_only_passes(self) -> None:
        self.assertEqual(checker.mixed_imports("import unittest\nimport unittest.mock\n"), [])

    def test_import_from_only_passes(self) -> None:
        self.assertEqual(checker.mixed_imports("from unittest import mock\n"), [])

    def test_different_modules_in_the_same_package_pass(self) -> None:
        source = "import PIL.Image\nfrom PIL import ImageGrab\n"
        self.assertEqual(checker.mixed_imports(source), [])

    def test_syntax_error_is_not_silently_ignored(self) -> None:
        with self.assertRaises(SyntaxError):
            checker.mixed_imports("import unittest\nfrom unittest import\n")


class GateTests(TestCase):
    def test_the_real_repository_passes(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = checker.main()
        self.assertEqual(code, 0, err.getvalue())
        self.assertIn("no mixed import forms", out.getvalue())


if __name__ == "__main__":
    main()
