#!/usr/bin/env python3
"""Generate the thin adapters for the two supported assistants.

Every assistant reads the canonical rules in ai/AI-ENFORCEMENT.md and the
universal entry point AGENTS.md. Claude Code and DeepAI Code are the only
adapters; each is a pointer (never a copy of the rules) plus the symlinks that
are committed at the paths the tools require. check-ai-enforcement-wiring.py
validates the generated files and the link tree.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ADAPTER_POINTER = "Read `AGENTS.md` and `ai/AI-ENFORCEMENT.md` at the repository root; they are the canonical guidance and rules."

# name -> (path, how the assistant consumes it)
TOOL_ADAPTERS = {
    "Claude Code": (".claude/settings.json",
                    "SessionStart/UserPromptSubmit hooks inject ai/AI-ENFORCEMENT.md; the Stop hook runs check-all.sh; skills, commands and the plugin are symlinked into ai/"),
    "DeepAI Code (DeepSeek Harness)": (".deepseek/AGENTS.md",
                                       "first file of its AGENTS.md chain; .deepseek/rules and .deepseek/skills link into ai/"),
}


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
        "`AGENTS.md`; the canonical rules are `ai/AI-ENFORCEMENT.md`. Read both",
        "before acting and follow them exactly.",
        "",
        "Before replying \"done\":",
        "",
        "1. Run `bash scripts/check-all.sh` and fix every failure.",
        "2. For the exhaustive review (\"yk the drill\"), run `./scripts/deep-audit.sh`.",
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


def build():
    files = {}
    files[".deepseek/AGENTS.md"] = pointer_body(
        "DeepAI Code adapter",
        "This is the first rule file DeepAI Code loads for this repository.",
    )
    files[".deepseek/rules/linux-defender.md"] = pointer_body(
        "DeepAI Code repository rule",
    )
    files["ai/adapters.json"] = json.dumps({
        "canonical": ["AGENTS.md", "CLAUDE.md", "ai/AI-ENFORCEMENT.md", "ai/CONTEXT.md"],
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
