# Linux Defender assist MCP server

`linux-defender-assist/` is a local, stdio MCP server that gives an AI client
read-only or proposal-only tools for the checks a human usually performs. It is
**not** part of the application runtime and adds no dependency to the shipped
desktop app.

Claude Code and DeepAI Code can start it on demand; the tracked root
`.mcp.json` is a symlink to this directory's `mcp.json`, which registers the
server at project scope. Any MCP client can run:

```bash
bun run ai/mcp/linux-defender-assist/src/index.ts
```

## Tools

| Tool | What it does | Boundary |
| --- | --- | --- |
| `ld_repo_status` | Reports HEAD, sync, working-tree state, and whether every workflow that runs on every push to `main` is green on the exact tip (`scripts/check-cloud-actions.py`). | Read-only |
| `ld_translation_candidates` | Lists identical-English strings for a locale from `po/TRANSLATION-REVIEW.md`. | Read-only |
| `ld_translation_suggest` | Asks a **local** LM Studio model for a translation proposal; never writes catalogs. | Proposal only; human applies |
| `ld_desktop_capture` | Focuses the desktop app and saves a PNG screenshot. | Writes `/tmp/opencode/*.png` only |
| `ld_tray_probe` | Checks Sway/waybar/grim and app process readiness. | Read-only |
| `ld_helper_probe` | Checks helper path, root ownership, executable bit, and policy presence. | Read-only; never invokes `pkexec` |
| `ld_online_preflight` | Checks whether a service key exists in the OS keyring without revealing it, and shows what a submission would disclose. | No network submission |
| `ld_support_parity` | Runs `scripts/check-support-parity.py` and reports cross-layer invariant status. | Read-only |
| `ld_deep_audit` | Runs `scripts/deep-audit.sh --quick --no-report` and reports all static/parity/image guards plus the agent-fleet brief. | Read-only |

This server deliberately does **not** install packages, start services, invoke
`pkexec`, write catalogs, or submit files/URLs to VirusTotal or urlscan. Those
actions stay with the user or the application, which has the explicit consent
and Rust-side validation.

Build check: `(cd ai/mcp/linux-defender-assist && bun run build)`.
