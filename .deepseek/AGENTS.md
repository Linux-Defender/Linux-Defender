# DeepSeek Harness adapter

This file is an optional compatibility adapter for Linux Defender and is
not the source of any rule. The canonical, tool-neutral guidance is
`AGENTS.md`; the canonical rules are `AI-ENFORCEMENT.md`. Read both
before acting and follow them exactly.

Before replying "done":

1. Run `bash scripts/check-all.sh` and fix every failure.
2. For the exhaustive review ("yk the drill"), run ./scripts/deep-audit.sh.
3. Add a ledger row to `docs/revival/CHAT-AND-PROJECT-AUDIT.md` for the change.
4. Never create a `v*` tag or dispatch the Release workflow.

Project skills live in `.agents/skills/` (`linux-defender-parity`,
`linux-defender-integrations`, `linux-defender-gettext`,
`linux-defender-enforcement`, `accessibility`, `rust-best-practices`,
`vercel-react-best-practices`). Use `linux-defender-parity` for audit,
parity, dead-code, or sync questions.

This is the first rule file DeepAI Code loads for this repository.

Read the canonical guidance in `AGENTS.md` and the canonical rules in `AI-ENFORCEMENT.md` at the repository root.
