#!/usr/bin/env python3
"""Fail when a Python file imports one module both ways.

CodeQL rule `py/import-and-import-from` reports a note when the same module is
loaded with `import x` and `from x import y`. The note is not a security bug,
but it is a real finding that only appears after `main` is pushed, so the tree
must not be able to carry one past the local gates. The rule compares the full
module named on each side: `import PIL.Image` with `from PIL import ImageGrab`
is deliberately allowed (it names different modules and is used in this tree),
while `import unittest` with `from unittest import mock` is rejected.
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def mixed_imports(source: str) -> list[tuple[str, int, int]]:
    """Return (module, import_line, import_from_line) for every mixed module."""
    tree = ast.parse(source)
    plain: dict[str, int] = {}
    froms: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                plain.setdefault(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            froms.setdefault(node.module, node.lineno)
    return sorted(
        (module, plain[module], froms[module])
        for module in plain.keys() & froms.keys()
    )


def tracked_python_files(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.py"],
        cwd=root,
        capture_output=True,
        check=True,
    )
    return [name for name in result.stdout.decode("utf-8").split("\0") if name]


def main() -> int:
    failures: list[str] = []
    files = tracked_python_files(ROOT)
    for relative in files:
        path = ROOT / relative
        try:
            source = path.read_text(encoding="utf-8")
            hits = mixed_imports(source)
        except (OSError, SyntaxError, UnicodeDecodeError) as error:
            failures.append(f"{relative}: cannot inspect imports ({error})")
            continue
        for module, import_line, from_line in hits:
            failures.append(
                f"{relative}: module {module!r} imported at line {import_line} "
                f"with 'import' and at line {from_line} with 'from ... import'"
            )
    if failures:
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"FAIL: {len(failures)} mixed Python import(s)", file=sys.stderr)
        return 1
    print(f"Python import style OK: {len(files)} file(s), no mixed import forms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
