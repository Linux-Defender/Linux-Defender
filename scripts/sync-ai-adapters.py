#!/usr/bin/env python3
"""Generate the thin adapters for the two supported assistants.

Every byte of AI content lives under ai/. The paths the tools discover are
thin symlinks into the hub; the generator creates and verifies them and the
DeepAI Code pointer files. check-ai-enforcement-wiring.py validates the
generated files, the link tree, and the canonical rules.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ADAPTER_POINTER = "Read `AGENTS.md` and `ai/AI-ENFORCEMENT.md` at the repository root; they are the canonical guidance and rules."

# name -> (tool path, how the assistant consumes it)
TOOL_ADAPTERS = {
    "Claude Code": (".claude/settings.json",
                    "SessionStart/UserPromptSubmit hooks inject ai/AI-ENFORCEMENT.md; the Stop hook runs check-all.sh; the settings file, skills, commands and plugin are symlinks into ai/"),
    "DeepAI Code (DeepSeek Harness)": (".deepseek/AGENTS.md",
                                       "first file of its AGENTS.md chain; .deepseek/AGENTS.md, .deepseek/rules and .deepseek/skills link into ai/"),
}

# Tool discovery path -> canonical file inside ai/.
ADAPTER_LINKS = {
    ".mcp.json": "ai/mcp/linux-defender-assist/mcp.json",
    ".claude/settings.json": "ai/claude/settings.json",
    ".deepseek/AGENTS.md": "ai/deepseek/AGENTS.md",
    ".deepseek/rules/linux-defender.md": "ai/deepseek/rules/linux-defender.md",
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
        'Before replying "done":',
        "",
        "1. Run `bash scripts/check-all.sh` and fix every failure.",
        '2. For the exhaustive review ("yk the drill"), run `./scripts/deep-audit.sh`.',
        "3. Add a proof row to `docs/ledger/REQUESTS.md` for the change.",
        "4. Never create a `v*` tag or dispatch the Release workflow.",
        "",
        "Project skills live in `ai/skills/` (`linux-defender-parity`,",
        "`linux-defender-integrations`, `linux-defender-gettext`,",
        "`linux-defender-enforcement`, `accessibility`, `rust-best-practices`,",
        "`vercel-react-best-practices`). Use `linux-defender-parity` for audit,",
        "parity, dead-code, or sync questions.",
        "",
        "Local MCP: `.mcp.json` registers the read-only `linux-defender-assist`",
        "server; start it with `bun run ai/mcp/linux-defender-assist/src/index.ts`.",
        "For security and safety help use `ld_security_snapshot`,",
        "`ld_knowledge_search`, the `ld_security_review` prompt and",
        "`linux-defender://docs/` resources; see `ai/mcp/README.md` for client",
        "setup and the read-only/proposal boundary.",
    ]
    if extra:
        lines.extend(["", extra])
    lines.extend(["", ADAPTER_POINTER, ""])
    return "\n".join(lines)


def build():
    files = {}
    files["ai/deepseek/AGENTS.md"] = pointer_body(
        "DeepAI Code adapter",
        "This is the first rule file DeepAI Code loads for this repository.",
    )
    files["ai/deepseek/rules/linux-defender.md"] = pointer_body(
        "DeepAI Code repository rule",
    )
    files["ai/adapters.json"] = json.dumps({
        "canonical": ["AGENTS.md", "CLAUDE.md", "ai/AI-ENFORCEMENT.md", "ai/CONTEXT.md",
                      "ai/claude/settings.json", "ai/deepseek/AGENTS.md",
                      "ai/deepseek/rules/linux-defender.md",
                      "ai/mcp/linux-defender-assist", "ai/mcp/linux-defender-assist/mcp.json"],
        "skills": "ai/skills",
        "commands": "ai/commands",
        "plugins": "ai/plugins/linux-defender-enforcement",
        "enforcement": "ai/enforcement/index.ts",
        "adapters": {name: path for name, (path, _how) in TOOL_ADAPTERS.items()},
    }, indent=2, sort_keys=True) + "\n"
    return files


def ensure_links(check):
    stale = []
    for rel, canonical in ADAPTER_LINKS.items():
        link = ROOT / rel
        target = ROOT / canonical
        want = os.path.relpath(target, link.parent)
        if check:
            if not link.is_symlink() or os.readlink(link) != want:
                stale.append(rel)
            continue
        if link.is_symlink() and os.readlink(link) == want:
            continue
        if link.is_symlink() or link.exists():
            link.unlink()
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(want)
    return stale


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
    stale.extend(ensure_links(check))
    if check:
        if stale:
            print("AI adapter files are out of date:", file=sys.stderr)
            for rel in stale:
                print(f"  {rel}", file=sys.stderr)
            print("Run `python3 scripts/sync-ai-adapters.py` to regenerate them.", file=sys.stderr)
            return 1
        print(f"AI adapters OK: {len(files)} pointer file(s) and {len(ADAPTER_LINKS)} symlink(s) match the generator")
        return 0
    print(f"AI adapters synced: {len(files)} pointer file(s) and {len(ADAPTER_LINKS)} symlink(s) written")
    return 0


def main():
    return sync("--check" in sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())