#!/usr/bin/env python3
"""Negative tests for the accessibility and Lighthouse wiring guard.

Each test copies the real wiring into a temporary tree, breaks one contract,
and proves scripts/check-website-a11y.py fails closed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

FILES = [
    "scripts/axe-support.mjs",
    "scripts/check-website-a11y.py",
    "website/lighthouserc.cjs",
    "website/scripts/axe.mjs",
    "website/scripts/lighthouse.mjs",
    "website/scripts/axe-exemptions.json",
    "website/public/scrollable-regions.js",
    "website/astro.config.mjs",
    "website/src/layouts/Base.astro",
    "website/src/styles/global.css",
    "website/src/styles/starlight.css",
    "desktop/vite.a11y.config.ts",
    "desktop/a11y/axe.mjs",
    "desktop/a11y/flows.mjs",
    "desktop/a11y/README.md",
    "desktop/a11y/axe-exemptions.json",
    "desktop/a11y/index.html",
    "desktop/a11y/main.ts",
    "desktop/a11y/mock-ipc.ts",
    "desktop/a11y/package.json",
    ".github/workflows/website.yml",
    ".github/workflows/a11y-desktop.yml",
    "README.md",
    "CONTRIBUTING.md",
    "docs/README.md",
    "ACCESSIBILITY.md",
    "website/README.md",
    "website/src/content/docs/docs/contributing/development.md",
    "docs/documentation/WATCHERS.md",
    "docs/documentation/SCRIPTS.md",
]


def fixture(tmp: Path) -> None:
    for rel in FILES:
        target = tmp / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)


def run(tmp: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(tmp / "scripts" / "check-website-a11y.py")],
        cwd=tmp, capture_output=True, text=True,
    )


def test_clean_tree_passes() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        result = run(tmp)
        assert result.returncode == 0, result.stderr



def test_phone_header_clipping_returns() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        css = tmp / "website/src/styles/starlight.css"
        css.write_text(
            css.read_text(encoding="utf-8").replace("    white-space: normal;\n", ""),
            encoding="utf-8",
        )
        result = run(tmp)
        assert result.returncode == 1
        assert "white-space: normal" in result.stderr

def test_missing_style_makes_the_wiring_incomplete() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        (tmp / "website/public/scrollable-regions.js").unlink()
        result = run(tmp)
        assert result.returncode == 1
        assert "scrollable-regions.js" in result.stderr


def test_budget_drift_is_reported() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        config = tmp / "website/lighthouserc.cjs"
        config.write_text(config.read_text().replace("minScore: 0.95", "minScore: 0.8"), encoding="utf-8")
        result = run(tmp)
        assert result.returncode == 1
        assert "0.95" in result.stderr


def test_duplicate_script_budget_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        config = tmp / "website/lighthouserc.cjs"
        text = config.read_text()
        # A second script key in one object literal is exactly the silent
        # overwrite CodeQL reported; the matrix must keep one key per entry.
        duplicate = (
            '"resource-summary:script:size": ["error", { maxNumericValue: 200 * 1024 }],\n'
            '            "resource-summary:script:size": ["error", { maxNumericValue: 100 * 1024 }],'
        )
        text = text.replace(
            '"resource-summary:script:size": ["error", { maxNumericValue: 200 * 1024 }],',
            duplicate,
        )
        config.write_text(text)
        result = run(tmp)
        assert result.returncode == 1
        assert "once per matrix entry" in result.stderr


def test_exemption_without_a_reason_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        path = tmp / "desktop/a11y/axe-exemptions.json"
        path.write_text(json.dumps([{"rule": "label-content-name-mismatch"}]), encoding="utf-8")
        result = run(tmp)
        assert result.returncode == 1
        assert "exemption without a rule and reason" in result.stderr


def test_desktop_flow_step_drift_is_reported() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        path = tmp / ".github/workflows/a11y-desktop.yml"
        path.write_text(path.read_text().replace("bun run flows", "bun run a11y"), encoding="utf-8")
        result = run(tmp)
        assert result.returncode == 1
        assert "bun run flows" in result.stderr


def test_workflow_step_drift_is_reported() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        path = tmp / ".github/workflows/website.yml"
        path.write_text(path.read_text().replace("bun run lighthouse", "lhci autorun"), encoding="utf-8")
        result = run(tmp)
        assert result.returncode == 1
        assert "bun run lighthouse" in result.stderr


def test_missing_accessibility_statement_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        (tmp / "ACCESSIBILITY.md").unlink()
        result = run(tmp)
        assert result.returncode == 1
        assert "ACCESSIBILITY.md" in result.stderr


def test_unlinked_accessibility_statement_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        contributing = tmp / "CONTRIBUTING.md"
        contributing.write_text(
            contributing.read_text(encoding="utf-8").replace("ACCESSIBILITY.md", "CONTRIBUTING.md"),
            encoding="utf-8",
        )
        result = run(tmp)
        assert result.returncode == 1
        assert "CONTRIBUTING.md does not link" in result.stderr


def test_accessibility_statement_claim_drift_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        statement = tmp / "ACCESSIBILITY.md"
        statement.write_text(
            statement.read_text(encoding="utf-8").replace("website/scripts/axe-exemptions.json", "website/scripts/exemptions.json"),
            encoding="utf-8",
        )
        result = run(tmp)
        assert result.returncode == 1
        assert "website/scripts/axe-exemptions.json" in result.stderr


def test_upstream_text_in_accessibility_statement_is_rejected() -> None:
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        fixture(tmp)
        statement = tmp / "ACCESSIBILITY.md"
        statement.write_text(
            statement.read_text(encoding="utf-8") + "\nClamUI\n",
            encoding="utf-8",
        )
        result = run(tmp)
        assert result.returncode == 1
        assert "upstream-only text" in result.stderr


def main() -> int:
    tests = [
        test_clean_tree_passes,
        test_missing_style_makes_the_wiring_incomplete,
        test_budget_drift_is_reported,
        test_duplicate_script_budget_is_rejected,
        test_exemption_without_a_reason_is_rejected,
        test_phone_header_clipping_returns,
        test_workflow_step_drift_is_reported,
        test_desktop_flow_step_drift_is_reported,
        test_missing_accessibility_statement_is_rejected,
        test_unlinked_accessibility_statement_is_rejected,
        test_accessibility_statement_claim_drift_is_rejected,
        test_upstream_text_in_accessibility_statement_is_rejected,
    ]
    for test in tests:
        test()
        print(f"ok {test.__name__}")
    print(f"{len(tests)} accessibility wiring tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
