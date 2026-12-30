# Shared vocabulary for assistants

Use these terms exactly so every assistant and human means the same thing.

## Gates

- **Canonical rules:** `ai/AI-ENFORCEMENT.md`, read through `AGENTS.md`; the Claude Code and DeepAI Code adapters only add convenience.
- **Static gate:** `bash scripts/check-all.sh` — every commit and PR runs it.
- **Full audit:** `bash scripts/audit-consistency.sh` — adds builds, tests, clippy, git/CI sync and external links.
- **Regeneration:** `./scripts/update-all.sh` (`--check` verifies only, `--full` refreshes locked packaging sources).
- **Deep audit:** `./scripts/deep-audit.sh` — the exhaustive review: regenerated-artifact checks, every gate, parity/signature/image guards, CI status, and the 23-domain agent-fleet brief (`--quick` static-only, `--fleet` brief only).
- **Cloud gate:** `python3 scripts/check-cloud-actions.py` — proves every workflow that runs on every push to `main` is green on the tip commit. Local gates only read files, so this is the only check that proves the *pushed* commit is green; it reports "deferred" instead of failing when the API is unreachable or returns a truncated/malformed response, and fails on any queued, cancelled, skipped, or failed run.

## Records: who owns which fact

| Term | Home | Meaning |
| --- | --- | --- |
| **Upstream record** | `docs/upstream/` | What another live project (ClamUI's releases, Lenspect) does, dated and linked. Never a statement about Linux Defender. |
| **Dead ancestry** | `docs/revival/clamtk/` | What the abandoned ClamTk line did and what we took from it; part of the revival record. |
| **Decision record** | `docs/release/` and `docs/ledger/` | Release evidence lives in `docs/release/`; request proof, losses and the source of truth live in `docs/ledger/`. |
| **Fork status** | `docs/clamui-fork/` | Where Linux Defender stands against ClamUI and the related projects: porting status, parity matrix, rebrand audit. |
| **Published docs** | `website/src/content/docs/` | What a user or contributor reads on the site. |
| **Doc index** | each folder's `README.md`, plus `docs/README.md` and the generated `docs/DOC-MAP.md` | Navigation; a document no index names is dead and the gates reject it. |
| **Doc layout skill** | `ai/skills/linux-defender-docs/SKILL.md` | The rule for adding, moving, or renaming a document. |

## Tooling

| Term | Home | Meaning |
| --- | --- | --- |
| **Skill** | `ai/skills/<name>/SKILL.md` | Loaded on demand by an assistant; named in `AGENTS.md` so it is never forgotten. |
| **MCP tool** | `ai/mcp/linux-defender-assist/` | Read-only/proposal tool any MCP client can call (`ld_security_snapshot`, `ld_knowledge_search`, and the existing checks); `scripts/check-mcp-tool-parity.py` keeps the documented tool list, `ld_security_review` prompt, and `linux-defender://docs/` resources exact. |
| **MCP use ledger** | `docs/ledger/REQUESTS.md` | Records which MCP tool was consulted for a claim, so "I used the tooling" is checkable, not asserted. |

## Activation phrase

**"yk the drill"** — run the deep audit (default full mode), read its report, fix
every failure with a fail-closed guard in `check-all.sh`, add its proof row to
`docs/ledger/REQUESTS.md`, then re-run until zero failures and
report the final state. The same phrase also activates the post-interruption
protocol in `docs/ledger/SESSION-LOSS-LOG.md` (git state, `scripts/check-all.sh`,
`scripts/check-cloud-actions.py`, then the Open table in `../ledger/REQUESTS.md`).

The same phrase activates the workflow in Claude Code (`/deep-audit`), DeepAI Code (through `.deepseek/AGENTS.md` and `ai/AI-ENFORCEMENT.md`), and the read-only MCP tool `ld_deep_audit`; any other AGENTS.md reader is covered by the universal baseline. It never creates a tag, dispatches Release, invokes `pkexec`, or submits data externally.

