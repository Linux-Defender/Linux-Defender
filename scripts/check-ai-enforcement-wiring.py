#!/usr/bin/env python3
"""Fail when the AI hub stops wiring the two supported assistants.

ai/AI-ENFORCEMENT.md is the single source of truth. This check verifies that
Claude Code and DeepAI Code (DeepSeek Harness) point at it, that the hub
manifest, skills, commands, plugin, and enforcement module are linked into
ai/, and that no extra per-assistant adapter tree has crept back in. It runs in
check-all.sh on every commit.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES_REL = "ai/AI-ENFORCEMENT.md"
RULES = ROOT / RULES_REL
PLUGIN_ROOT = ROOT / "ai/plugins/linux-defender-enforcement"


def read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def check_skill_frontmatter(skills_dir: Path) -> list[str]:
    """Every SKILL.md must parse and declare a safe, unique name."""
    try:
        import yaml
    except ImportError:
        return ["PyYAML is required to validate skill frontmatter"]
    failures: list[str] = []
    if not skills_dir.is_dir():
        return [f"{skills_dir} is missing"]
    seen: dict[str, str] = {}
    for entry in sorted(skills_dir.iterdir()):
        skill = entry / "SKILL.md"
        if not entry.is_dir() or not skill.exists():
            continue
        text = skill.read_text(encoding="utf-8", errors="replace")
        match = re.match(r"^---[ \t]*\r?\n(.*?)\r?\n---", text, re.S)
        if not match:
            failures.append(f"ai/skills/{entry.name}/SKILL.md has no frontmatter")
            continue
        try:
            meta = yaml.safe_load(match.group(1))
        except yaml.YAMLError as exc:
            first = str(exc).splitlines()[0] if str(exc) else "unparseable"
            failures.append(f"ai/skills/{entry.name}/SKILL.md frontmatter is invalid YAML: {first}")
            continue
        if not isinstance(meta, dict):
            failures.append(f"ai/skills/{entry.name}/SKILL.md frontmatter is not a mapping")
            continue
        declared = str(meta.get("name") or "")
        if declared != entry.name:
            failures.append(f"ai/skills/{entry.name}/SKILL.md declares name {declared!r}")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", declared):
            failures.append(f"ai/skills/{entry.name}/SKILL.md name must be lowercase-hyphen")
        if not str(meta.get("description") or "").strip():
            failures.append(f"ai/skills/{entry.name}/SKILL.md has no description")
        if declared in seen:
            failures.append(f"skill name {declared} is declared twice")
        seen[declared] = entry.name
    return failures


def main() -> int:
    failures: list[str] = []

    for canonical in ("AGENTS.md", "CLAUDE.md", RULES_REL, "ai/CONTEXT.md",
                      "ai/claude/settings.json", "ai/deepseek/AGENTS.md",
                      "ai/deepseek/rules/linux-defender.md",
                      "ai/mcp/linux-defender-assist/src/index.ts",
                      "ai/mcp/linux-defender-assist/mcp.json"):
        if not (ROOT / canonical).exists():
            failures.append(f"canonical AI file is missing: {canonical}")
    if (ROOT / "mcp").exists():
        failures.append("mcp/ belongs inside ai/ now; move it to ai/mcp/")
    mcp_root_lines = [line for line in read("ai/mcp/linux-defender-assist/src/index.ts").splitlines()
                      if line.startswith("const ROOT")]
    if not mcp_root_lines or '"../../../.."' not in mcp_root_lines[0]:
        failures.append("ai/mcp/linux-defender-assist must resolve ROOT four levels up")
    for legacy in ("AI-ENFORCEMENT.md", "CONTEXT.md"):
        if (ROOT / legacy).exists():
            failures.append(f"{legacy} belongs inside ai/ now; remove the root copy")

    rules_text = read(RULES_REL)
    if "Non-negotiable before you reply" not in rules_text:
        failures.append("ai/AI-ENFORCEMENT.md lost its non-negotiable rules section")

    for stale in (
        ".aider.conf.yml", "codex.rules.md", "GEMINI.md", "opencode.json",
        ".rules", ".editor-adapters", ".gemini", ".cursor", ".continue",
        ".junie", ".kiro", ".vscode", ".windsurf", ".zed",
        ".github/copilot-instructions.md",
    ):
        if (ROOT / stale).exists():
            failures.append(f"retired per-assistant adapter still exists: {stale}")

    links = {
        ".mcp.json": ROOT / "ai/mcp/linux-defender-assist/mcp.json",
        ".claude/commands": ROOT / "ai/commands",
        ".claude/skills": ROOT / "ai/skills",
        ".claude/settings.json": ROOT / "ai/claude/settings.json",
        ".claude/plugins/linux-defender-enforcement": PLUGIN_ROOT,
        ".agents/skills": ROOT / "ai/skills",
        ".deepseek/AGENTS.md": ROOT / "ai/deepseek/AGENTS.md",
        ".deepseek/rules/linux-defender.md": ROOT / "ai/deepseek/rules/linux-defender.md",
        ".deepseek/skills": ROOT / "ai/skills",
    }
    for rel, target in links.items():
        link = ROOT / rel
        if not link.is_symlink():
            failures.append(f"{rel} must be a symlink into ai/")
        elif not link.resolve().samefile(target):
            failures.append(f"{rel} does not resolve to {target.relative_to(ROOT)}")

    try:
        mcp_config = json.loads(read("ai/mcp/linux-defender-assist/mcp.json"))
    except json.JSONDecodeError as exc:
        failures.append(f"ai/mcp/linux-defender-assist/mcp.json is invalid: {exc}")
        mcp_config = {}
    mcp_server = mcp_config.get("mcpServers", {}).get("linux-defender-assist", {})
    if mcp_server.get("command") != "bun":
        failures.append("mcp.json must start linux-defender-assist with bun")
    if "ai/mcp/linux-defender-assist/src/index.ts" not in mcp_server.get("args", []):
        failures.append("mcp.json must point at ai/mcp/linux-defender-assist/src/index.ts")

    skill_names = sorted(
        entry.name for entry in (ROOT / "ai/skills").iterdir()
        if entry.is_dir() and (entry / "SKILL.md").exists()
    ) if (ROOT / "ai/skills").is_dir() else []
    if len(skill_names) < 8:
        failures.append(f"ai/skills exposes only {len(skill_names)} skill(s); 8 are canonical")
    failures.extend(check_skill_frontmatter(ROOT / "ai/skills"))

    hub_readme = read("ai/README.md")
    if "AI tooling hub" not in hub_readme:
        failures.append("ai/README.md is missing or lost its hub heading")
    for rel in ("ai/skills", "ai/commands", "ai/plugins/linux-defender-enforcement",
                "ai/enforcement/index.ts", RULES_REL, "ai/CONTEXT.md",
                "ai/claude/settings.json", "ai/deepseek/AGENTS.md",
                "ai/deepseek/rules/linux-defender.md", "ai/mcp",
                "ai/mcp/linux-defender-assist/mcp.json"):
        if rel not in hub_readme:
            failures.append(f"ai/README.md does not map {rel}")

    try:
        hub = json.loads(read("ai/adapters.json"))
    except json.JSONDecodeError as exc:
        failures.append(f"ai/adapters.json is invalid: {exc}")
        hub = {}
    canonical = hub.get("canonical", [])
    for rel in ("AGENTS.md", "CLAUDE.md", RULES_REL, "ai/CONTEXT.md"):
        if rel not in canonical:
            failures.append(f"ai/adapters.json does not list canonical file {rel}")
    expected_adapters = {
        "Claude Code": ".claude/settings.json",
        "DeepAI Code (DeepSeek Harness)": ".deepseek/AGENTS.md",
    }
    adapters = hub.get("adapters", {})
    if adapters != expected_adapters:
        failures.append("ai/adapters.json must register exactly Claude Code and DeepAI Code")
    for key in ("skills", "commands", "plugins", "enforcement"):
        if not hub.get(key):
            failures.append(f"ai/adapters.json is missing the {key} path")

    sync_script = ROOT / "scripts/sync-ai-adapters.py"
    if not sync_script.exists():
        failures.append("scripts/sync-ai-adapters.py is missing")
    else:
        result = subprocess.run(
            [sys.executable, str(sync_script), "--check"],
            cwd=ROOT, capture_output=True, text=True,
        )
        if result.returncode != 0:
            failures.append(f"AI adapter drift: {result.stderr.strip()}")

    for rel in (".deepseek/AGENTS.md", ".deepseek/rules/linux-defender.md"):
        text = read(rel)
        if "AGENTS.md" not in text or RULES_REL not in text:
            failures.append(f"{rel} does not point at the canonical files")
        if "Non-negotiable before you reply" in text:
            failures.append(f"{rel} duplicates the rules instead of pointing at them")
        for needle in ("ai/mcp/README.md", "linux-defender-assist", "ld_security_snapshot"):
            if needle not in text:
                failures.append(f"{rel} does not point at the local MCP security assistant ({needle})")

    try:
        settings = json.loads(read(".claude/settings.json"))
    except json.JSONDecodeError as exc:
        failures.append(f".claude/settings.json is invalid: {exc}")
        settings = {}
    hooks = settings.get("hooks", {})
    session = json.dumps(hooks.get("SessionStart", []))
    if "ai-enforcement-context.py" not in session:
        failures.append("Claude Code SessionStart hook does not inject the canonical rules")
    user_prompt = json.dumps(hooks.get("UserPromptSubmit", []))
    if "ai-enforcement-context.py" not in user_prompt:
        failures.append("Claude Code UserPromptSubmit reminder hook is missing")
    stop = json.dumps(hooks.get("Stop", []))
    if "check-all.sh" not in stop:
        failures.append("Claude Code Stop hook no longer runs check-all.sh")

    emitter = read("scripts/hooks/ai-enforcement-context.py")
    if RULES_REL not in emitter or "json.dumps" not in emitter:
        failures.append("ai-enforcement-context.py is not wired to the canonical file")
    for event in ("SessionStart", "UserPromptSubmit"):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/hooks/ai-enforcement-context.py"), event],
            cwd=ROOT, capture_output=True, text=True,
        )
        if result.returncode != 0:
            failures.append(f"ai-enforcement-context.py {event} failed: {result.stderr.strip()}")
            continue
        try:
            payload = json.loads(result.stdout)
            context = payload["hookSpecificOutput"]["additionalContext"]
            if not context or len(context) > 10_000:
                failures.append(f"ai-enforcement-context.py {event} emitted empty/oversized context")
        except (ValueError, KeyError) as exc:
            failures.append(f"ai-enforcement-context.py {event} emitted invalid JSON: {exc}")

    manifest_path = PLUGIN_ROOT / ".claude-plugin/plugin.json"
    if not manifest_path.exists():
        failures.append("Claude Code plugin manifest is missing")
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            failures.append(f"plugin.json is invalid: {exc}")
            manifest = {}
        if manifest.get("name") != "linux-defender-enforcement":
            failures.append("plugin name is not linux-defender-enforcement")
        if "hooks" in manifest or (PLUGIN_ROOT / "hooks/hooks.json").exists():
            failures.append("plugin declares hooks that would duplicate the always-on settings hooks")
        for component in ("skills/linux-defender-enforcement/SKILL.md",
                          "commands/capture-app.md", "agents/enforcement-reviewer.md"):
            if not (PLUGIN_ROOT / component).exists():
                failures.append(f"plugin component missing: {component}")
        plugin_skill = (PLUGIN_ROOT / "skills/linux-defender-enforcement/SKILL.md").read_text(errors="replace") if (PLUGIN_ROOT / "skills/linux-defender-enforcement/SKILL.md").exists() else ""
        if RULES_REL not in plugin_skill or "Non-negotiable before you reply" in plugin_skill:
            failures.append("plugin skill must point to, not copy, the canonical rules")
        plugin_command = (PLUGIN_ROOT / "commands/capture-app.md").read_text(errors="replace") if (PLUGIN_ROOT / "commands/capture-app.md").exists() else ""
        if "capture-app-window.sh" not in plugin_command:
            failures.append("plugin capture command is not wired to the capture script")
        plugin_agent = (PLUGIN_ROOT / "agents/enforcement-reviewer.md").read_text(errors="replace") if (PLUGIN_ROOT / "agents/enforcement-reviewer.md").exists() else ""
        # Claude Code serves a plugin its own components, so these stay real files.
        # Pin them to the canonical files: an edited command that reaches only one
        # assistant is the drift this repository keeps rediscovering.
        def body(text: str) -> str:
            """Drop an optional YAML frontmatter block (plugin commands need one)."""
            if text.startswith("---\n"):
                _, _, rest = text.partition("\n---\n")
                return rest.strip()
            return text.strip()

        for rel in ("commands/deep-audit.md", "commands/capture-app.md"):
            canonical = read(f"ai/{rel}")
            copy = (PLUGIN_ROOT / rel).read_text(errors="replace") if (PLUGIN_ROOT / rel).exists() else ""
            if canonical and body(copy) != body(canonical):
                failures.append(f"plugin {rel} differs from ai/{rel}; edit one file, not two")
        pointer = "ai/skills/linux-defender-enforcement/SKILL.md"
        canonical_skill = read(pointer)
        plugin_skill_text = (PLUGIN_ROOT / "skills/linux-defender-enforcement/SKILL.md").read_text(errors="replace") if (PLUGIN_ROOT / "skills/linux-defender-enforcement/SKILL.md").exists() else ""
        for text, name in ((canonical_skill, pointer), (plugin_skill_text, "plugin enforcement skill")):
            if text.count("ai/AI-ENFORCEMENT.md") == 0:
                failures.append(f"{name} does not point at the canonical rules")
        if "## Activation phrase" not in canonical_skill or "## Activation phrase" not in plugin_skill_text:
            failures.append("the activation phrase must stay documented in both enforcement pointers")
        if RULES_REL not in plugin_agent:
            failures.append("plugin reviewer agent does not point to the canonical rules")

    agents_doc = read("AGENTS.md")
    for needle in ("tool-agnostic", "Universal baseline", RULES_REL,
                   "ai/README.md", ".deepseek/AGENTS.md",
                   "scripts/sync-ai-adapters.py", ".mcp.json",
                   "Claude Code", "DeepAI Code"):
        if needle not in agents_doc:
            failures.append(f"AGENTS.md does not document {needle}")
    for guide in ("CLAUDE.md", "docs/ai-tooling/README.md",
                  "website/src/content/docs/docs/contributing/development.md",
                  "ai/CONTEXT.md"):
        if RULES_REL not in read(guide):
            failures.append(f"{guide} does not reference {RULES_REL}")
    for guide in ("AGENTS.md", "CLAUDE.md", "docs/ai-tooling/README.md"):
        text = read(guide)
        for tool in ("Claude Code", "DeepAI Code"):
            if tool not in text:
                failures.append(f"{guide} does not list supported assistant: {tool}")
        for retired in ("OpenCode", "Aider", "Cursor", "Continue", "Windsurf",
                        "Gemini CLI", "GitHub Copilot", "Junie", "Kiro", "Zed"):
            if retired in text:
                failures.append(f"{guide} still advertises the retired assistant {retired}")
    for guide in (
        "README.md", "ai/CONTEXT.md", "ai/README.md",
        "docs/ai-tooling/CONTEXT.md", "docs/documentation/SCRIPTS.md",
        "docs/clamui-fork/STATUS.md",
        "website/src/content/docs/docs/contributing/development.md",
        "ai/skills/linux-defender-enforcement/SKILL.md",
        "ai/skills/linux-defender-parity/SKILL.md",
        "ai/plugins/linux-defender-enforcement/skills/linux-defender-enforcement/SKILL.md",
    ):
        text = read(guide)
        for retired in ("OpenCode", "Aider", "Cursor", "Continue", "Windsurf",
                        "Gemini CLI", "GitHub Copilot", "Junie", "Kiro", "Zed"):
            if retired in text:
                failures.append(f"{guide} still advertises the retired assistant {retired}")

    if RULES_REL not in read("ai/README.md"):
        failures.append("ai/README.md does not point at the canonical rules")
    if "check-ai-enforcement-wiring.py" not in rules_text:
        failures.append(f"{RULES_REL} does not document its own wiring check")

    if failures:
        print("AI enforcement wiring failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} wiring failure(s)", file=sys.stderr)
        return 1
    print("AI enforcement wiring OK: Claude Code and DeepAI Code read ai/AI-ENFORCEMENT.md; no duplicated rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
