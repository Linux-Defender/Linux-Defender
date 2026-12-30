# AI tooling hub

**Where this sits:** [project README](../README.md) › ai

`ai/` is the single home for everything the supported assistants read. The
root keeps only `AGENTS.md` and `CLAUDE.md` because every assistant discovers
them there; every other AI path is a link or pointer into this directory.

## Map

| Path | Purpose | Read by |
| --- | --- | --- |
| `AGENTS.md`, `CLAUDE.md` (root) | Tool-neutral contributor guide and the Claude Code stub — the only AI files outside the hub | both assistants |
| `ai/AI-ENFORCEMENT.md` | Canonical rules with skill-style frontmatter; the single source of truth | both assistants, hooks, plugin |
| `ai/CONTEXT.md` | Shared vocabulary and canonical records | both assistants |
| `ai/claude/settings.json` | Claude Code hook config; `.claude/settings.json` is a symlink to it | Claude Code |
| `ai/deepseek/` | DeepAI Code pointer files; `.deepseek/AGENTS.md` and `.deepseek/rules/linux-defender.md` are symlinks to it | DeepAI Code |
| `ai/mcp/linux-defender-assist/` | Client-neutral read-only/proposal MCP server: secret-free security snapshot, guide search, stored docs resources, `ld_security_review` prompt, translation review, capture, probing, and preflight | any stdio MCP client |
| `ai/mcp/linux-defender-assist/mcp.json` | MCP client config; the root `.mcp.json` is a symlink to it | MCP clients |
| `ai/skills/` | Project skills: `accessibility`, `linux-defender-docs`, `linux-defender-enforcement`, `linux-defender-gettext`, `linux-defender-integrations`, `linux-defender-parity`, `linux-defender-release`, `linux-defender-website`, `rust-best-practices`, `vercel-react-best-practices` | both assistants via `.agents/skills`, `.claude/skills`, `.deepseek/skills` |
| `ai/commands/` | Slash commands, including `/capture-app` and `/deep-audit` | Claude Code via `.claude/commands` |
| `ai/plugins/linux-defender-enforcement/` | Claude Code plugin: pointer skill, `/capture-app`, reviewer agent, **no hooks** | Claude Code via `.claude/plugins/linux-defender-enforcement` |
| `ai/enforcement/index.ts` | Editor enforcement module (read-only context, no duplicated rules) | editors that load it |
| `ai/adapters.json` | Machine-readable registry generated from the hub | `scripts/check-ai-enforcement-wiring.py` |
| `docs/upstream/`, `docs/revival/`, `docs/clamui-fork/` | The facts assistants must quote from: external research, our decisions and evidence, and ClamUI fork status. The rule for adding or moving them is `ai/skills/linux-defender-docs/SKILL.md` | both assistants, enforced by `scripts/check-doc-ownership.py` |

The MCP server is not limited to the two coding-assistant adapters: any
stdio MCP host (Claude Desktop/Code, Codex/ChatGPT, DeepAI Code, or another
client) can launch it with `bun` and the absolute path to
`ai/mcp/linux-defender-assist/src/index.ts`. See `ai/mcp/README.md` for client
config examples, timeouts, and the read-only safety boundary.

## Generated adapters

`scripts/sync-ai-adapters.py` owns every file below and writes
`ai/adapters.json`, the machine-readable map of assistant -> adapter path.
Run it after editing `ai/AI-ENFORCEMENT.md`; `--check` fails on drift.

| Assistant | Adapter paths |
| --- | --- |
| Claude Code | `.claude/settings.json -> ai/claude/settings.json` (hooks), `.claude/commands -> ai/commands`, `.claude/skills -> ai/skills`, `.claude/plugins/linux-defender-enforcement -> ai/plugins/linux-defender-enforcement` |
| DeepAI Code (DeepSeek Harness) | `.deepseek/AGENTS.md -> ai/deepseek/AGENTS.md`, `.deepseek/rules/linux-defender.md -> ai/deepseek/rules/linux-defender.md`, `.deepseek/skills -> ai/skills` |
| MCP clients | `.mcp.json -> ai/mcp/linux-defender-assist/mcp.json` (client-neutral stdio server, read-only/proposal tools, resources, and prompt) |

Every adapter is a pointer: tool discovery paths are symlinks into `ai/`, and
each reads the canonical rules at runtime and never copies them. `scripts/check-ai-enforcement-wiring.py` fails if an adapter
starts duplicating rules, if an adapter path is missing, if the retired
per-assistant trees return, or if this map and `ai/adapters.json` drift apart.

## Skills

Skills are optional development aids, not build or runtime dependencies. Three
(`accessibility`, `rust-best-practices`, `vercel-react-best-practices`) are
imported from upstream and locally adapted; `skills-lock.json` records their
source and enforced payload hashes. The `linux-defender-*` skills are
maintained locally. `bash scripts/check-all.sh` verifies the hashes and that
every skill is documented.
