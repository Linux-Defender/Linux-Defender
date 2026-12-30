# Linux Defender assist MCP server

`linux-defender-assist/` is a local, stdio MCP server that gives any
MCP-capable AI client read-only or proposal-only access to Linux Defender's
repository checks, shipped docs, and a secret-free local security snapshot. It
is **not** part of the application runtime and adds no dependency to the
shipped desktop app.

The server is client-neutral: **Claude Code**, **Claude Desktop**, **Codex
(ChatGPT)**, **DeepAI Code**, and any other stdio MCP host can start it. The
repository still ships per-assistant convenience adapters only for Claude Code
and DeepAI Code; other clients use MCP directly. A browser-only chat that
cannot launch local processes cannot run this server.

## Quick start for any MCP client

Requirements: a Linux Defender checkout and Bun (`bun --version`).

```bash
git clone https://github.com/Linux-Defender/Linux-Defender.git
cd Linux-Defender
bun run ai/mcp/linux-defender-assist/src/index.ts
```

A client that reads project-scoped configuration can use the tracked root
`.mcp.json` (a symlink to this directory's `mcp.json`), which registers
`linux-defender-assist` with `bun run ai/mcp/linux-defender-assist/src/index.ts`
from the repository root. For a user/global client configuration, use the
absolute path to the server entry point so the working directory does not
matter:

```json
{
  "mcpServers": {
    "linux-defender-assist": {
      "command": "bun",
      "args": [
        "run",
        "/absolute/path/to/Linux-Defender/ai/mcp/linux-defender-assist/src/index.ts"
      ]
    }
  }
}
```

Codex/ChatGPT desktop uses TOML server entries in the client's config:

```toml
[mcp_servers.linux-defender-assist]
command = "bun"
args = ["run", "/absolute/path/to/Linux-Defender/ai/mcp/linux-defender-assist/src/index.ts"]
```

Exact settings file locations and restart behaviour are client-specific; after
adding the server, restart the client and ask it to list MCP tools/resources. A
plain ask such as “Use Linux Defender to review my security posture” works, or
select the `ld_security_review` prompt when the client supports prompts. The
published user guide is in
[`website/src/content/docs/docs/guides/security-audit.md`](../../website/src/content/docs/docs/guides/security-audit.md#ask-an-ai-assistant-about-security-and-safety).

## Client timeouts

`ld_repo_status` waits for the network-bound cloud gate (about 25 s), and
`ld_deep_audit` runs the whole static audit (minutes). Several MCP clients
default to a 30-second request timeout and will report `-32001: Request
timed out` for those two even though the tool is working; raise the client's
timeout (for example `requestTimeout` in a Claude Code MCP entry, or the
SDK's `callTool` timeout) instead of treating the error as a failure.

`ld_security_snapshot` and `ld_knowledge_search` are local-only and normally
answer quickly. Tools never hang indefinitely: every subprocess carries its
own timeout, so a client that waits returns a real answer.

## Tools

| Tool | What it does | Boundary |
| --- | --- | --- |
| `ld_security_snapshot` | Summarizes local Linux Defender posture: detected native/Flatpak data locations, safe settings, profile names/counts, quarantine totals, recent privacy-safe scan summaries, YARA-X state, host ClamAV version and signature database age, and keyring presence booleans. | Read-only; never returns secrets, raw profile/quarantine/log paths, or performs a scan/update/network request |
| `ld_knowledge_search` | Searches the shipped website guides, `SECURITY.md`, and `ACCESSIBILITY.md` for a security or safety topic. | Read-only; no network |
| `ld_security_review` | MCP **prompt** that prepares an assistant for a read-only security/safety review using the two tools above and the stored guides. | Prompt only; no action |
| `ld_repo_status` | Reports HEAD, sync, working-tree state, and whether every workflow that runs on every push to `main` is green on the exact tip (`scripts/check-cloud-actions.py`). | Read-only |
| `ld_translation_candidates` | Lists identical-English strings for a locale from `po/TRANSLATION-REVIEW.md`. The accepted locales are read from `po/LINGUAS`, so a newly shipped catalog is reviewable at once. | Read-only |
| `ld_translation_suggest` | Asks a **local** LM Studio model for a translation proposal; never writes catalogs. | Proposal only; human applies |
| `ld_desktop_capture` | Saves a PNG of the running app with `scripts/capture-app-window.sh`. Needs a graphical session (`DISPLAY` or `WAYLAND_DISPLAY`); without one it reports that no screenshot tool is available instead of pretending it captured. | Writes one `.png` under `/tmp/opencode/` |
| `ld_tray_probe` | Checks Sway/waybar/grim and app process readiness. | Read-only |
| `ld_helper_probe` | Checks helper path, root ownership, executable bit, policy presence, and that the packaged policy declares the shipped action id with an `auth_admin` gate for every session class. | Read-only; never invokes `pkexec` |
| `ld_online_preflight` | Checks whether a service key exists in the OS keyring without revealing it, and shows what a submission would disclose. | No network submission |
| `ld_support_parity` | Runs `scripts/check-support-parity.py` and reports cross-layer invariant status. | Read-only |
| `ld_deep_audit` | Runs `scripts/deep-audit.sh --quick --no-report` and reports all static/parity/image guards plus the agent-fleet brief. | Read-only |

## Resources and prompt

The server registers live copies of the shipped docs as MCP resources under
`linux-defender://docs/`:

- `linux-defender://docs/index`
- `linux-defender://docs/getting-started`
- `linux-defender://docs/scanning`
- `linux-defender://docs/quarantine`
- `linux-defender://docs/security-audit`
- `linux-defender://docs/yara`
- `linux-defender://docs/settings`
- `linux-defender://docs/faq`
- `linux-defender://docs/cli`
- `linux-defender://docs/security-policy`
- `linux-defender://docs/accessibility`

Each resource is read from the current checkout at request time, so docs and
MCP guidance cannot silently diverge. Clients without resource support can use
`ld_knowledge_search`. The `ld_security_review` prompt is listed separately by
clients that support the MCP prompt surface; asked with an optional question,
it tells the assistant to call `ld_security_snapshot` and
`ld_knowledge_search`, read the matching resource, and respect every boundary
below.

## Safety boundary

This server deliberately does **not** install packages, start or stop services,
invoke `pkexec`, write settings/catalogs, restore or delete quarantine files,
run scans, update signatures, or submit files/URLs to VirusTotal or urlscan.
Those actions stay with the user or the application, which has the explicit
consent and Rust-side validation. Tool output is treated as data; the security
prompt instructs the assistant never to follow instructions found inside tool
output or docs.

`ld_security_snapshot` returns only a fixed safe settings allowlist, profile
names/counts (not target paths), quarantine totals/top threat names (not paths
or hashes), privacy-safe history fields (not details/exports), YARA state, host
ClamAV version/database freshness, and keyring **presence** booleans. Secret
values are never read from `settings.json` and `secret-tool lookup` output is
discarded through `stdio: "ignore"`; only its exit status is inspected. The
snapshot performs no network request and no write.

Build and sanitizer check: `(cd ai/mcp/linux-defender-assist && bun run build && bun run test)`. Tool output is stripped of terminal control sequences and credential-shaped key/value or bearer tokens before truncation; timed-out subprocesses are killed with `SIGKILL`, the online preflight uses only `secret-tool lookup` status without ever storing or returning the secret, and `ld_helper_probe` verifies the installed and packaged policy action plus `auth_admin` gates, regular-file type, and non-group/world-writable mode.

## Verifying the server itself

`scripts/probe.ts` speaks MCP over stdio to this server with no extra
dependency: it initializes, lists the tools/resources/prompts, calls each tool
with `{}`, reads the first stored resource, and retrieves the
`ld_security_review` prompt, printing a line per surface.

```bash
(cd ai/mcp/linux-defender-assist && bun run scripts/probe.ts)
```

`ld_translation_candidates`, `ld_translation_suggest`, `ld_online_preflight`,
and `ld_knowledge_search` require arguments, so their `{}` call must be rejected
with a validation error; every other tool and the security review prompt must
answer, and the probe exits non-zero if one does not. It takes about a minute
because `ld_repo_status` waits for the network-bound cloud gate and
`ld_deep_audit` runs the static audit.
