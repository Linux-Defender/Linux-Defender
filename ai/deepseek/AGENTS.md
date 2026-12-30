# DeepAI Code adapter

This file is an optional compatibility adapter for Linux Defender and is
not the source of any rule. The canonical, tool-neutral guidance is
`AGENTS.md`; the canonical rules are `ai/AI-ENFORCEMENT.md`. Read both
before acting and follow them exactly.

Before replying "done":

1. Run `bash scripts/check-all.sh` and fix every failure.
2. For the exhaustive review ("yk the drill"), run `./scripts/deep-audit.sh`.
3. Add a proof row to `docs/ledger/REQUESTS.md` for the change.
4. Never create a `v*` tag or dispatch the Release workflow.

Project skills live in `ai/skills/` (`linux-defender-parity`,
`linux-defender-integrations`, `linux-defender-gettext`,
`linux-defender-enforcement`, `accessibility`, `rust-best-practices`,
`vercel-react-best-practices`). Use `linux-defender-parity` for audit,
parity, dead-code, or sync questions.

Local MCP: `.mcp.json` registers the read-only `linux-defender-assist`
server; start it with `bun run ai/mcp/linux-defender-assist/src/index.ts`.
For security and safety help use `ld_security_snapshot`,
`ld_knowledge_search`, the `ld_security_review` prompt and
`linux-defender://docs/` resources; see `ai/mcp/README.md` for client
setup and the read-only/proposal boundary.

This is the first rule file DeepAI Code loads for this repository.

Read `AGENTS.md` and `ai/AI-ENFORCEMENT.md` at the repository root; they are the canonical guidance and rules.
