#!/usr/bin/env python3
"""Generate the optional per-assistant adapter pointers.

Every adapter points at the canonical rules (AGENTS.md and AI-ENFORCEMENT.md)
and loads the repository skills from ai/skills. None of them copies rules
text, runs its own hooks, or becomes required for a build, so a contributor
without these tools loses nothing. check-ai-enforcement-wiring.py validates
each file below; keep the names in TOOL_ADAPTERS and the guides in sync.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ADAPTER_POINTER = "Read the canonical guidance in `AGENTS.md` and the canonical rules in `AI-ENFORCEMENT.md` at the repository root."

# name -> (path, how the assistant consumes it)
TOOL_ADAPTERS = {
    "DeepSeek Harness": (".deepseek/AGENTS.md",
                         "first file of the AGENTS.md chain, plus .deepseek rules and skills"),
    "Codex": ("codex.rules.md",
              "read through the AGENTS.md chain for non-interactive runs"),
    "Cursor": (".cursor/rules/linux-defender.mdc",
               "always-apply project rule with globs, plus .cursor/mcp.json"),
    "Continue": (".continue/rules/linux-defender.md",
                 "global rule with an always-apply frontmatter flag"),
    "Zed": (".rules",
            "project rules file, with .zed/settings.json for context servers"),
    "Windsurf": (".windsurf/rules/linux-defender.md",
                 "always-apply workspace rule, plus .windsurf/mcp_config.json"),
    "Gemini CLI": ("GEMINI.md",
                   "context file, pointed at by .gemini/settings.json"),
    "GitHub Copilot": (".github/copilot-instructions.md",
                       "repository instructions, plus .vscode/mcp.json"),
    "Junie": (".junie/guidelines.md",
              "project guidelines file"),
    "Kiro": (".kiro/steering/linux-defender.md",
             "always-included steering document"),
}

MCP_COMMAND = ["bun", "run", "mcp/linux-defender-assist/src/index.ts"]


def write(rel, text):
    path = ROOT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def pointer_body(title, extra=""):
    lines = [
        f"# {title}",
        "",
        "This file is an optional compatibility adapter for Linux Defender and is",
        "not the source of any rule. The canonical, tool-neutral guidance is",
        "`AGENTS.md`; the canonical rules are `AI-ENFORCEMENT.md`. Read both",
        "before acting and follow them exactly.",
        "",
        "Before replying \"done\":",
        "",
        "1. Run `bash scripts/check-all.sh` and fix every failure.",
        "2. For the exhaustive review (\"yk the drill\"), run ./scripts/deep-audit.sh.",
        "3. Add a ledger row to `docs/revival/CHAT-AND-PROJECT-AUDIT.md` for the change.",
        "4. Never create a `v*` tag or dispatch the Release workflow.",
        "",
        "Project skills live in `ai/skills/` (`linux-defender-parity`,",
        "`linux-defender-integrations`, `linux-defender-gettext`,",
        "`linux-defender-enforcement`, `accessibility`, `rust-best-practices`,",
        "`vercel-react-best-practices`). Use `linux-defender-parity` for audit,",
        "parity, dead-code, or sync questions.",
    ]
    if extra:
        lines.extend(["", extra])
    lines.extend(["", ADAPTER_POINTER, ""])
    return "\n".join(lines)


def mcp_json(key, extra=None):
    entry = dict(extra or {})
    entry["command"] = MCP_COMMAND[0]
    entry["args"] = MCP_COMMAND[1:]
    return json.dumps({key: {"linux-defender-assist": entry}}, indent=2) + "\n"

def build():
    files = {}
    files[".deepseek/AGENTS.md"] = pointer_body(
        "DeepSeek Harness adapter",
        "This is the first rule file DeepAI Code loads for this repository.",
    )
    files[".deepseek/rules/linux-defender.md"] = pointer_body(
        "DeepSeek Harness repository rule",
    )
    files[".deepseek/skills/linux-defender/SKILL.md"] = "\n".join([
        "---",
        "name: linux-defender",
        "description: Point DeepSeek Harness at the canonical Linux Defender rules and project skills.",
        "---",
        "",
        "Read `AGENTS.md` and `AI-ENFORCEMENT.md` at the repository root, then use",
        "the project skills in `ai/skills/` (`linux-defender-parity`,",
        "`linux-defender-integrations`, `linux-defender-gettext`,",
        "`linux-defender-enforcement`, `accessibility`, `rust-best-practices`,",
        "`vercel-react-best-practices`). Run `bash scripts/check-all.sh` before",
        "declaring any task done.",
        "",
    ])
    files["codex.rules.md"] = pointer_body("Codex adapter")
    files[".cursor/rules/linux-defender.mdc"] = "\n".join([
        "---",
        "description: Linux Defender canonical rules (pointer)",
        "globs: **/*",
        "alwaysApply: true",
        "---",
        "",
        pointer_body("Cursor adapter"),
    ])
    files[".cursor/mcp.json"] = mcp_json("mcpServers")
    files[".continue/rules/linux-defender.md"] = "\n".join([
        "---",
        "name: Linux Defender canonical rules (pointer)",
        "alwaysApply: true",
        "---",
        "",
        pointer_body("Continue adapter"),
    ])
    files[".rules"] = pointer_body("Zed adapter")
    files[".zed/settings.json"] = json.dumps(
        {"context_servers": {"linux-defender-assist": {
            "command": {"path": MCP_COMMAND[0], "args": MCP_COMMAND[1:]},
            "settings": {},
        }}}, indent=2) + "\n"
    files[".windsurf/rules/linux-defender.md"] = "\n".join([
        "---",
        "trigger: always_on",
        "---",
        "",
        pointer_body("Windsurf adapter"),
    ])
    files[".windsurf/mcp_config.json"] = mcp_json("mcpServers")
    files["GEMINI.md"] = pointer_body("Gemini CLI adapter")
    files[".gemini/settings.json"] = json.dumps({"contextFileName": "GEMINI.md"}, indent=2) + "\n"
    files[".github/copilot-instructions.md"] = pointer_body("GitHub Copilot adapter")
    files[".vscode/mcp.json"] = json.dumps({"servers": {"linux-defender-assist": {
        "type": "stdio", "command": MCP_COMMAND[0], "args": MCP_COMMAND[1:]}}}, indent=2) + "\n"
    files[".junie/guidelines.md"] = pointer_body("Junie adapter")
    files[".kiro/steering/linux-defender.md"] = "\n".join([
        "---",
        "inclusion: always",
        "---",
        "",
        pointer_body("Kiro adapter"),
    ])
    files["ai/adapters.json"] = json.dumps({
        "canonical": ["AGENTS.md", "AI-ENFORCEMENT.md", "CONTEXT.md"],
        "skills": "ai/skills",
        "commands": "ai/commands",
        "plugins": "ai/plugins/linux-defender-enforcement",
        "enforcement": "ai/enforcement/index.ts",
        "adapters": {name: path for name, (path, _how) in TOOL_ADAPTERS.items()},
    }, indent=2, sort_keys=True) + "\n"
    return files


def sync(check):
    files = build()
    stale = []
    for rel, text in files.items():
        path = ROOT / rel
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(rel)
        else:
            write(rel, text)
    if check:
        if stale:
            print("AI adapter files are out of date:", file=sys.stderr)
            for rel in stale:
                print(f"  {rel}", file=sys.stderr)
            print("Run `python3 scripts/sync-ai-adapters.py` to regenerate them.", file=sys.stderr)
            return 1
        print(f"AI adapters OK: {len(files)} adapter files match the generator")
        return 0
    print(f"AI adapters synced: {len(files)} files written")
    return 0


def main():
    return sync("--check" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
