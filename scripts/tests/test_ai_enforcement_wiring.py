#!/usr/bin/env python3
"""Negative tests for the optional assistant adapters and their generator.

The generator is the single source for every compatibility adapter; the
wiring checker fails when a generated file drifts. These tests prove the
guard fails closed: a corrupted adapter is reported, and a clean resync
clears it. They need no third-party packages and never touch the real tree.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GENERATOR = ROOT / "scripts" / "sync-ai-adapters.py"


def run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(root / "scripts" / "sync-ai-adapters.py"), *args],
        cwd=root, capture_output=True, text=True,
    )


def fixture(tmp: Path) -> Path:
    (tmp / "scripts").mkdir(parents=True)
    shutil.copy2(GENERATOR, tmp / "scripts" / "sync-ai-adapters.py")
    return tmp


def test_every_adapter_points_at_the_canonical_files() -> None:
    spec = __import__("importlib.util", fromlist=["util"]).spec_from_file_location(
        "sync_ai_adapters", GENERATOR)
    module = __import__("importlib.util", fromlist=["util"]).module_from_spec(spec)
    spec.loader.exec_module(module)
    files = module.build()
    assert files, "generator produced no adapters"
    for rel, text in files.items():
        if not (rel.endswith((".md", ".mdc", ".json")) or rel == ".rules"):
            raise AssertionError(f"unexpected adapter file: {rel}")
        if rel.endswith(".json"):
            json.loads(text)
            continue
        if "AGENTS.md" not in text or "AI-ENFORCEMENT.md" not in text:
            raise AssertionError(f"{rel} does not point at the canonical files")
        if "Non-negotiable before you reply" in text:
            raise AssertionError(f"{rel} copies the rules")


def test_sync_then_drift_is_detected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = fixture(Path(raw))
        assert run(tmp).returncode == 0
        assert run(tmp, "--check").returncode == 0
        target = tmp / ".deepseek" / "AGENTS.md"
        target.write_text(target.read_text(encoding="utf-8") + "\nstale edit\n", encoding="utf-8")
        result = run(tmp, "--check")
        assert result.returncode == 1, "drifted adapter was not reported"
        assert ".deepseek/AGENTS.md" in result.stderr
        assert run(tmp).returncode == 0
        assert run(tmp, "--check").returncode == 0


def test_missing_adapter_is_detected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = fixture(Path(raw))
        assert run(tmp).returncode == 0
        (tmp / ".cursor" / "mcp.json").unlink()
        assert run(tmp, "--check").returncode == 1


def main() -> int:
    tests = [
        test_every_adapter_points_at_the_canonical_files,
        test_sync_then_drift_is_detected,
        test_missing_adapter_is_detected,
    ]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} adapter generator tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
