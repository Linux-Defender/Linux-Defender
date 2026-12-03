# AI tooling hub

One folder for everything the coding assistants load. `AGENTS.md` and
`CLAUDE.md` stay at the repository root because every assistant looks for
them there; those are the only AI entry points outside this directory. All
canonical content lives here and every tool-specific file at its required
path is either a symlink into `ai/` or a generated pointer at the canonical
rules (`AGENTS.md` and `AI-ENFORCEMENT.md`).

| What | Canonical location | Consumed through |
| --- | --- | --- |
| Rules | `AGENTS.md`, `AI-ENFORCEMENT.md`, `CONTEXT.md` (root) | every adapter |
| Skills | `ai/skills/` | `.agents/skills` symlink, `.claude/skills/*` |
| Slash commands | `ai/commands/` | `.claude/commands` symlink |
| Claude Code plugin | `ai/plugins/linux-defender-enforcement/` | `.claude/plugins/linux-defender-enforcement` symlink |
| Editor enforcement plugin | `ai/enforcement/index.ts` | `.editor-adapters/enforcement` symlink, `opencode.json` |
| MCP server | `mcp/linux-defender-assist/` | every assistant MCP config |

## Generated adapters

`scripts/sync-ai-adapters.py` owns every file below and writes
`ai/adapters.json`, the machine-readable map of assistant -> adapter path.
Run it after editing `AI-ENFORCEMENT.md`; `--check` fails on drift.

| Assistant | Adapter path |
| --- | --- |
| DeepSeek Harness | `.deepseek/AGENTS.md`, `.deepseek/rules/linux-defender.md`, `.deepseek/skills/linux-defender/SKILL.md` |
| Codex | `codex.rules.md` |
| Cursor | `.cursor/rules/linux-defender.mdc`, `.cursor/mcp.json` |
| Continue | `.continue/rules/linux-defender.md` |
| Zed | `.rules`, `.zed/settings.json` |
| Windsurf | `.windsurf/rules/linux-defender.md`, `.windsurf/mcp_config.json` |
| Gemini CLI | `GEMINI.md`, `.gemini/settings.json` |
| GitHub Copilot | `.github/copilot-instructions.md`, `.vscode/mcp.json` |
| Junie | `.junie/guidelines.md` |
| Kiro | `.kiro/steering/linux-defender.md` |
| Aider | `.aider.conf.yml` |
| OpenCode | `opencode.json` |

Every adapter is a pointer: it reads the canonical rules at runtime and never
copies them. `scripts/check-ai-enforcement-wiring.py` fails if a pointer
starts duplicating rules, if an adapter path is missing, or if this map and
`ai/adapters.json` drift apart.
