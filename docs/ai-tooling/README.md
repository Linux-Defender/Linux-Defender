# AI tooling

**Where this sits:** [docs](../README.md) › ai-tooling · [project README](../../README.md)

Linux Defender is **tool-agnostic**, but it ships adapters for only two
assistants: **Claude Code** and **DeepAI Code (DeepSeek Harness)**. All AI
content lives in one hub, `ai/`; the root keeps only `AGENTS.md` and
`CLAUDE.md` because every assistant auto-discovers them there.

## One hub, no copies

`ai/adapters.json` is the generated registry. Canonical content lives in the
hub: rules (`ai/AI-ENFORCEMENT.md`), shared vocabulary (`ai/CONTEXT.md`),
skills (`ai/skills/`), commands (`ai/commands/`), the Claude Code plugin
(`ai/plugins/linux-defender-enforcement/`), and the editor enforcement module
(`ai/enforcement/index.ts`). `AGENTS.md`, `CLAUDE.md`, and every tool path
outside `ai/` are links or pointer files; the plugin package has no hooks and
no rule copy. `scripts/sync-ai-adapters.py` regenerates the pointer files and
the registry; `scripts/check-ai-enforcement-wiring.py` fails when anything
drifts or when a retired per-assistant adapter tree reappears.

## Canonical files

- `AGENTS.md` — universal contributor guide and the tool-neutral entry point.
- `CLAUDE.md` — Claude Code stub; it points at `AGENTS.md` and never copies it.
- `ai/AI-ENFORCEMENT.md` — canonical rules file with skill-style frontmatter.
  Every adapter reads it; no rules are duplicated.
- `ai/CONTEXT.md` — shared vocabulary and canonical records for assistants.
- `ai/claude/settings.json` — canonical Claude Code hook config;
  `.claude/settings.json` is a symlink to it.
- `ai/deepseek/` — canonical DeepAI Code pointer files;
  `.deepseek/AGENTS.md` and `.deepseek/rules/linux-defender.md` are symlinks to it.
- `ai/mcp/linux-defender-assist/mcp.json` — canonical MCP client config;
  the root `.mcp.json` is a symlink to it so MCP clients start the local
  read-only/proposal server.

## Adapters

| Assistant | Paths | What they add |
| --- | --- | --- |
| Claude Code | `.claude/settings.json`, `.claude/commands`, `.claude/skills`, `.claude/plugins/linux-defender-enforcement` | `SessionStart`/`UserPromptSubmit`/`Stop` hooks, `/capture-app`, `/deep-audit`, the shared skills, and a plugin with a pointer skill and reviewer agent. No rules are copied; the plugin declares no hooks. |
| DeepAI Code (DeepSeek Harness) | `.deepseek/AGENTS.md`, `.deepseek/rules/linux-defender.md`, `.deepseek/skills` | First-file AGENTS.md chain, a rules pointer, and a link to the shared skills; the files are symlinks into `ai/deepseek/` and `ai/skills/`. Both DeepAI Code pointer files also name the local `linux-defender-assist` MCP server and link to `ai/mcp/README.md` so the same security snapshot, guide search, resources, and review prompt are discoverable there. |

Both assistants are equal: `AGENTS.md`, the git hooks, and CI enforce the same
checks for both, and no adapter is required for a build. The phrase
**"yk the drill"** activates the full deep audit (`./scripts/deep-audit.sh`,
`/deep-audit`, or MCP `ld_deep_audit`) everywhere.

## MCP

The read-only `linux-defender-assist` MCP server lives in
`ai/mcp/linux-defender-assist/`; start it with
`bun run ai/mcp/linux-defender-assist/src/index.ts`. It never runs `pkexec`,
writes catalogs, or submits data externally.

The server is **client-neutral**: Claude Code, Claude Desktop, Codex/ChatGPT,
DeepAI Code, and any other stdio MCP client can start it. The two registered
repo adapters stay Claude Code and DeepAI Code; other clients add the server in
their own MCP config using `bun` and the absolute path to
`ai/mcp/linux-defender-assist/src/index.ts` (see `ai/mcp/README.md` for JSON and
TOML examples).

For user-facing security and safety help, any client can call
`ld_security_snapshot` (secret-free local posture summary) and
`ld_knowledge_search` (shipped guides and security policy), read the live
`linux-defender://docs/` resources, or retrieve the `ld_security_review` prompt.
The published setup and ask-examples guide is in
[`website/src/content/docs/docs/guides/security-audit.md`](../../website/src/content/docs/docs/guides/security-audit.md#ask-an-ai-assistant-about-security-and-safety).

## Making the skills and the MCP server visible in an app session

An assistant only sees what is on the roots it scans. The app reads project
skills from the session workspace (`.agents/skills`, `.agent/skills`,
`.gemini/skills`) and user skills from `~/.agents/skills` and the harness
home `$DSH_HOME/skills`. A thread whose workspace is a scratch directory
never sees the repository's `.agents/skills`, so the skills tab and the
`skill` tool stay empty even though the repository is correct.

Link the shared skills into the user roots once per machine:

```bash
bash scripts/link-user-agent-skills.sh          # create the links
bash scripts/link-user-agent-skills.sh --check  # verify them
```

`scripts/check-all.sh` requires the repository side to be intact, including
that every `ai/skills/*/SKILL.md` parses as YAML with a safe, unique name. An
unquoted `: ` in a description used to hide a skill from every assistant;
the wiring check now fails instead.

The MCP server is registered separately for each app: a client keeps its
server list in its own settings. Project-scoped clients can read the tracked
`.mcp.json`; user/global clients should add `linux-defender-assist` with the
command `bun` and the absolute path
`/path/to/Linux-Defender/ai/mcp/linux-defender-assist/src/index.ts` so the
client's working directory does not matter. Restart the client after saving
its server config and ask it to list MCP tools/resources.

## Making the tooling actually get used

Registering a tool is not the same as using it. Three layers keep the skills,
the MCP server, and the documentation layout in play:

1. **Discovery** — `AGENTS.md` names every skill, and `scripts/check-all.sh`
   fails when a skill is not named there, so a new skill cannot go unread.
   Every MCP tool is documented in `AGENTS.md`, `CLAUDE.md`, and
   `ai/mcp/README.md`; `scripts/check-mcp-tool-parity.py` fails on any drift.
2. **Reach** — the `skill` tool and the MCP client only see roots in the
   session workspace and the user roots. `bash scripts/link-user-agent-skills.sh`
   links the skills into `~/.agents/skills` and the MCP entry into the app's
   own server list so a thread started outside the repository still finds them.
3. **Proof** — a claim about parity, repository state, translations, or the
   helper's trust state is answered *with* the matching read-only tool
   (`ld_support_parity`, `ld_repo_status`, `ld_translation_candidates`,
   `ld_helper_probe`, `ld_deep_audit`) and the result is recorded as a row in
   `docs/ledger/REQUESTS.md`. Re-running an angry-sounding
   claim from memory is exactly the failure mode this ledger prevents.

## Where each record lives

Assistant tooling is documented in this folder, but the facts it talks about
have one owner each: upstream research in [`../upstream/`](../upstream/README.md),
release records in [`../release/`](../release/README.md), the dead line in
[`../revival/`](../revival/README.md), fork status in
[`../clamui-fork/`](../clamui-fork/README.md), proof and what is still open in
[`../ledger/`](../ledger/README.md), how to build here in
[`../documentation/`](../documentation/README.md), the catalog workflow in
[`../translations/`](../translations/README.md), and published guides in
[`../../website/src/content/docs/`](../../website/src/content/docs/). Move or
rename a document with [the docs skill](../../ai/skills/linux-defender-docs/SKILL.md),
never by hand.

## Verification

Run `python3 scripts/sync-ai-adapters.py --check` after editing
`ai/AI-ENFORCEMENT.md`, and `bash scripts/check-all.sh` before saying "done".

Release records live in [`../release/`](../release/README.md).
