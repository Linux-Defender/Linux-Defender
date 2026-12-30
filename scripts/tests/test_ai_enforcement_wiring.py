#!/usr/bin/env python3
"""Guard the two-adapter AI hub contract (Claude Code + DeepAI Code)."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


class AiEnforcementWiringTests(unittest.TestCase):
    def test_canonical_files_and_single_copy(self) -> None:
        for rel in ("AGENTS.md", "CLAUDE.md", "ai/AI-ENFORCEMENT.md", "ai/CONTEXT.md",
                    "ai/README.md", "ai/adapters.json",
                    "ai/claude/settings.json", "ai/deepseek/AGENTS.md",
                    "ai/deepseek/rules/linux-defender.md",
                    "ai/mcp/linux-defender-assist/src/index.ts"):
            self.assertTrue((ROOT / rel).exists(), rel)
        self.assertFalse((ROOT / "mcp").exists(), "mcp/ must live under ai/")
        for retired in ("AI-ENFORCEMENT.md", "CONTEXT.md", ".rules", ".aider.conf.yml",
                        "codex.rules.md", "GEMINI.md", "opencode.json",
                        ".github/copilot-instructions.md",
                        ".gemini", ".cursor", ".continue", ".junie", ".kiro",
                        ".vscode", ".windsurf", ".zed", ".editor-adapters"):
            self.assertFalse((ROOT / retired).exists(), f"retired adapter tree: {retired}")

    def test_tool_symlinks_resolve_into_the_hub(self) -> None:
        links = {
            ".mcp.json": "ai/mcp/linux-defender-assist/mcp.json",
            ".claude/commands": "ai/commands",
            ".claude/skills": "ai/skills",
            ".claude/settings.json": "ai/claude/settings.json",
            ".claude/plugins/linux-defender-enforcement": "ai/plugins/linux-defender-enforcement",
            ".agents/skills": "ai/skills",
            ".deepseek/AGENTS.md": "ai/deepseek/AGENTS.md",
            ".deepseek/rules/linux-defender.md": "ai/deepseek/rules/linux-defender.md",
            ".deepseek/skills": "ai/skills",
        }
        for link, target in links.items():
            path = ROOT / link
            self.assertTrue(path.is_symlink(), f"{link} must be a symlink")
            self.assertEqual(path.resolve(), (ROOT / target).resolve(), link)
        self.assertTrue((ROOT / "ai/skills/linux-defender-parity/SKILL.md").exists())

    def test_registry_registers_exactly_two_adapters(self) -> None:
        registry = json.loads(read("ai/adapters.json"))
        self.assertEqual(sorted(registry["adapters"]),
                         ["Claude Code", "DeepAI Code (DeepSeek Harness)"])
        self.assertEqual(registry["skills"], "ai/skills")
        self.assertEqual(registry["commands"], "ai/commands")
        self.assertIn("ai/AI-ENFORCEMENT.md", registry["canonical"])
        self.assertEqual(registry["adapters"]["Claude Code"], ".claude/settings.json")
        self.assertEqual(registry["adapters"]["DeepAI Code (DeepSeek Harness)"],
                         ".deepseek/AGENTS.md")

    def test_pointers_read_the_canonical_file(self) -> None:
        for rel in (".deepseek/AGENTS.md", ".deepseek/rules/linux-defender.md"):
            text = read(rel)
            self.assertIn("ai/AI-ENFORCEMENT.md", text, rel)
            self.assertIn("AGENTS.md", text, rel)
            self.assertIn("ai/mcp/README.md", text, rel)
            self.assertIn("linux-defender-assist", text, rel)
            self.assertIn("ld_security_snapshot", text, rel)
            self.assertNotIn("Non-negotiable before you reply", text, rel)
        plugin_skill = read("ai/plugins/linux-defender-enforcement/skills/linux-defender-enforcement/SKILL.md")
        self.assertIn("ai/AI-ENFORCEMENT.md", plugin_skill)
        self.assertIn("pointer, not a copy", plugin_skill)

    def test_live_ai_docs_do_not_advertise_retired_assistants(self) -> None:
        for guide in ("README.md", "ai/CONTEXT.md", "ai/README.md",
                      "docs/ai-tooling/CONTEXT.md", "docs/documentation/SCRIPTS.md",
                      "docs/clamui-fork/STATUS.md",
                      "website/src/content/docs/docs/contributing/development.md",
                      "ai/skills/linux-defender-enforcement/SKILL.md",
                      "ai/skills/linux-defender-parity/SKILL.md",
                      "ai/plugins/linux-defender-enforcement/skills/linux-defender-enforcement/SKILL.md"):
            text = read(guide)
            for retired in ("OpenCode", "Aider", "Cursor", "Continue", "Windsurf",
                            "Gemini CLI", "GitHub Copilot", "Junie", "Kiro", "Zed"):
                self.assertNotIn(retired, text, f"{guide} advertises {retired}")

    def test_regenerator_detects_pointer_drift(self) -> None:
        target = ROOT / ".deepseek/AGENTS.md"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(original + "\nstray line\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/sync-ai-adapters.py"), "--check"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ai/deepseek/AGENTS.md", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_regenerator_detects_missing_pointer(self) -> None:
        target = ROOT / ".deepseek/rules/linux-defender.md"
        original_link = target.readlink()
        target.unlink()
        try:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/sync-ai-adapters.py"), "--check"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(".deepseek/rules/linux-defender.md", result.stderr)
        finally:
            target.symlink_to(original_link)

    def test_mcp_client_config_points_at_the_hub_server(self) -> None:
        config = json.loads(read("ai/mcp/linux-defender-assist/mcp.json"))
        server = config["mcpServers"]["linux-defender-assist"]
        self.assertEqual(server["command"], "bun")
        self.assertIn("ai/mcp/linux-defender-assist/src/index.ts", server["args"])
        self.assertEqual((ROOT / ".mcp.json").resolve(),
                         (ROOT / "ai/mcp/linux-defender-assist/mcp.json").resolve())

    def test_regenerator_detects_missing_mcp_link(self) -> None:
        target = ROOT / ".mcp.json"
        original_link = target.readlink()
        target.unlink()
        try:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/sync-ai-adapters.py"), "--check"],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(".mcp.json", result.stderr)
        finally:
            target.symlink_to(original_link)

    def test_retired_assistant_in_live_doc_fails_closed(self) -> None:
        target = ROOT / "ai/CONTEXT.md"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(original + "\nCursor\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/check-ai-enforcement-wiring.py")],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ai/CONTEXT.md", result.stderr)
            self.assertIn("Cursor", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_checked_hook_emits_the_canonical_rules(self) -> None:
        results = {}
        for event in ("SessionStart", "UserPromptSubmit"):
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/hooks/ai-enforcement-context.py"), event],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], event)
            results[event] = payload["hookSpecificOutput"]["additionalContext"]
            self.assertIn("ai/AI-ENFORCEMENT.md", results[event])
        self.assertIn("Non-negotiable before you reply", results["SessionStart"])
        self.assertIn("yk the drill", results["UserPromptSubmit"])


if __name__ == "__main__":
    unittest.main()
