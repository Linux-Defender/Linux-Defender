#!/usr/bin/env python3
"""Fail-closed parity check for the read-only MCP assistant tool list.

A previous drift removed a tool from the docs without breaking any gate. This
checker derives the registered tool names from the MCP server source and
requires the exact set in every documented tool list.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "ai/mcp/linux-defender-assist/src/index.ts"
DOCS = (
    "AGENTS.md",
    "CLAUDE.md",
    "ai/mcp/README.md",
)


def main() -> int:
    failures: list[str] = []
    if not SOURCE.is_file():
        print("MCP server source is missing", file=sys.stderr)
        return 1
    source = SOURCE.read_text(encoding="utf-8")
    tools = set(re.findall(r'registerTool\(\s*"(ld_[a-z_]+)"', source))
    expected = {
        "ld_repo_status", "ld_support_parity", "ld_helper_probe", "ld_tray_probe",
        "ld_online_preflight", "ld_deep_audit", "ld_desktop_capture",
        "ld_translation_candidates", "ld_translation_suggest",
    }
    if tools != expected:
        failures.append(
            f"MCP tool set drift: missing {sorted(expected - tools)}, extra {sorted(tools - expected)}"
        )
    for rel in DOCS:
        path = ROOT / rel
        if not path.is_file():
            failures.append(f"{rel} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        missing = sorted(tool for tool in tools if tool not in text)
        if missing:
            failures.append(f"{rel} omits MCP tools: {', '.join(missing)}")
    if failures:
        print("MCP tool parity failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(f"MCP tool parity OK: {len(tools)} tools documented in {len(DOCS)} places")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
