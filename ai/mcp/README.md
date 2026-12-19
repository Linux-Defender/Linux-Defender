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

## Client timeouts

`ld_repo_status` waits for the network-bound cloud gate (about 25 s), and
`ld_deep_audit` runs the whole static audit (minutes). Several MCP clients
default to a 30-second request timeout and will report `-32001: Request
timed out` for those two even though the tool is working; raise the client's
timeout (for example `requestTimeout` in a Claude Code MCP entry, or the
SDK's `callTool` timeout) instead of treating the error as a failure.

Tools never hang indefinitely: every subprocess carries its own timeout, so a
client that waits returns a real answer.

## Tools

| Tool | What it does | Boundary |
| --- | --- | --- |
| `ld_repo_status` | Reports HEAD, sync, working-tree state, and whether every workflow that runs on every push to `main` is green on the exact tip (`scripts/check-cloud-actions.py`). | Read-only |
| `ld_translation_candidates` | Lists identical-English strings for a locale from `po/TRANSLATION-REVIEW.md`. The accepted locales are read from `po/LINGUAS`, so a newly shipped catalog is reviewable at once. | Read-only |
| `ld_translation_suggest` | Asks a **local** LM Studio model for a translation proposal; never writes catalogs. | Proposal only; human applies |
| `ld_desktop_capture` | Saves a PNG of the running app with `scripts/capture-app-window.sh`. Needs a graphical session (`DISPLAY` or `WAYLAND_DISPLAY`); without one it reports that no screenshot tool is available instead of pretending it captured. | Writes one `.png` under `/tmp/opencode/` |
| `ld_tray_probe` | Checks Sway/waybar/grim and app process readiness. | Read-only |
| `ld_helper_probe` | Checks helper path, root ownership, executable bit, policy presence, and that the packaged policy declares the shipped action id with an `auth_admin` gate for every session class. | Read-only; never invokes `pkexec` |
| `ld_online_preflight` | Checks whether a service key exists in the OS keyring without revealing it, and shows what a submission would disclose. | No network submission |
| `ld_support_parity` | Runs `scripts/check-support-parity.py` and reports cross-layer invariant status. | Read-only |
| `ld_deep_audit` | Runs `scripts/deep-audit.sh --quick --no-report` and reports all static/parity/image guards plus the agent-fleet brief. | Read-only |

This server deliberately does **not** install packages, start services, invoke
`pkexec`, write catalogs, or submit files/URLs to VirusTotal or urlscan. Those
actions stay with the user or the application, which has the explicit consent
and Rust-side validation.

Build and sanitizer check: `(cd ai/mcp/linux-defender-assist && bun run build && bun run test)`. Tool output is stripped of terminal control sequences and credential-shaped key/value or bearer tokens before truncation; timed-out subprocesses are killed with `SIGKILL`, the online preflight uses only `secret-tool lookup` status without ever storing or returning the secret, and `ld_helper_probe` verifies the installed and packaged policy action plus `auth_admin` gates, regular-file type, and non-group/world-writable mode.

## Verifying the server itself

`scripts/probe.ts` speaks MCP over stdio to this server with no extra
dependency: it initializes, lists the tools, calls each one with `{}`, and
prints a line per tool.

```bash
(cd ai/mcp/linux-defender-assist && bun run scripts/probe.ts)
```

`ld_translation_candidates`, `ld_translation_suggest`, and
`ld_online_preflight` require arguments, so their `{}` call must be rejected
with a validation error; every other tool must answer, and the probe exits
non-zero if one does not. It takes about a minute because `ld_repo_status`
waits for the network-bound cloud gate and `ld_deep_audit` runs the static
audit.
