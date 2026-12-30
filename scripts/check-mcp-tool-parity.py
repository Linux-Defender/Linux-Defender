#!/usr/bin/env python3
"""Fail-closed parity check for the read-only MCP assistant surface.

A previous drift removed a tool from the docs without breaking any gate. This
checker derives the registered tool names, prompt names, and stored resource
prefix from the MCP server source and requires the exact set in every
documented tool/resource/prompt list.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "ai/mcp/linux-defender-assist/src/index.ts"
LOCAL = ROOT / "ai/mcp/linux-defender-assist/src/local.ts"
DOCS = (
    "AGENTS.md",
    "CLAUDE.md",
    "ai/mcp/README.md",
)
PROMPT_DOCS = DOCS + (
    "docs/ai-tooling/README.md",
    "website/src/content/docs/docs/guides/security-audit.md",
)
RESOURCE_DOCS = (
    "ai/mcp/README.md",
    "website/src/content/docs/docs/guides/security-audit.md",
)


def main() -> int:
    failures: list[str] = []
    if not SOURCE.is_file() or not LOCAL.is_file():
        print("MCP server source is missing", file=sys.stderr)
        return 1
    source = SOURCE.read_text(encoding="utf-8")
    resource_source = source + LOCAL.read_text(encoding="utf-8")
    tools = set(re.findall(r'registerTool\(\s*"(ld_[a-z_]+)"', source))
    expected = {
        "ld_repo_status", "ld_support_parity", "ld_helper_probe", "ld_tray_probe",
        "ld_online_preflight", "ld_deep_audit", "ld_desktop_capture",
        "ld_translation_candidates", "ld_translation_suggest",
        "ld_security_snapshot", "ld_knowledge_search",
    }
    if tools != expected:
        failures.append(
            f"MCP tool set drift: missing {sorted(expected - tools)}, extra {sorted(tools - expected)}"
        )
    prompts = set(re.findall(r'registerPrompt\(\s*"(ld_[a-z_]+)"', source))
    expected_prompts = {"ld_security_review"}
    if prompts != expected_prompts:
        failures.append(
            f"MCP prompt set drift: missing {sorted(expected_prompts - prompts)}, extra {sorted(prompts - expected_prompts)}"
        )
    if '"linux-defender://docs/' not in resource_source:
        failures.append("MCP server no longer registers linux-defender://docs/ resources")
    for rel in DOCS:
        path = ROOT / rel
        if not path.is_file():
            failures.append(f"{rel} is missing")
            continue
        text = path.read_text(encoding="utf-8")
        missing = sorted(tool for tool in tools if tool not in text)
        if missing:
            failures.append(f"{rel} omits MCP tools: {', '.join(missing)}")
    for rel in PROMPT_DOCS:
        path = ROOT / rel
        if not path.is_file():
            failures.append(f"{rel} is missing")
        elif not all(prompt in path.read_text(encoding="utf-8") for prompt in prompts):
            failures.append(f"{rel} omits the MCP security review prompt")
    for rel in RESOURCE_DOCS:
        path = ROOT / rel
        if not path.is_file():
            failures.append(f"{rel} is missing")
        elif "linux-defender://docs/" not in path.read_text(encoding="utf-8"):
            failures.append(f"{rel} omits the MCP linux-defender://docs/ resources")
    if failures:
        print("MCP tool parity failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print(
        f"MCP parity OK: {len(tools)} tools, {len(prompts)} prompt and the docs resource prefix "
        f"documented in {len(DOCS)} tool lists, {len(PROMPT_DOCS)} prompt lists and {len(RESOURCE_DOCS)} resource lists"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
