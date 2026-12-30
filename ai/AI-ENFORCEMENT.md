---
name: ai-enforcement
description: Mandatory Linux Defender rules injected into every AI model context. Use before saying "done", for any multi-layer change, audit, parity, dead/stale/sync check, or when a visual bug is reported. It is the canonical single source of truth; all adapters read this file at runtime.
---

# Linux Defender — mandatory rules for every AI model

This is the **canonical** rules file for **both** supported assistants. The
universal path is `AGENTS.md`, the git hooks, and CI; it works identically in
**Claude Code** and **DeepAI Code (DeepSeek Harness)**. Thin tool adapters only
add convenience: the Claude Code `SessionStart`/`UserPromptSubmit`/`Stop`
hooks and the `linux-defender-enforcement` plugin, plus the DeepAI Code
`.deepseek/AGENTS.md` chain and its `.deepseek/skills` link. Do **not**
copy these rules into a plugin or hook — adapters must read this file. The
checks below are wired into hooks and CI; you cannot claim "done" while they
fail.

## Non-negotiable before you reply "done"

1. **Run `bash scripts/check-all.sh`. Fix EVERY failure.** It blocks broken doc
   links, orphaned/dead files, cross-layer drift, version/identity drift,
   dev/build wiring drift (tauri dev -> Vite -> dist, patched vendored glib),
   unused Rust dependencies (cargo machete), all-format packaging drift,
   stale/missing signature databases,
   gettext drift, stale branding, dead frontend modules, unwired website
   components, skill drift, dead external links, stale doc phrases, unwired
   checkers or dangling gate paths, executable-bit drift, and a stale
   documentation map. It is the single source of truth for static checks — do
   not invent a parallel check.
2. **Load the `linux-defender-parity` skill** for any task touching more than
   one layer (core, Tauri runtime, React frontend, translations, docs, packaging,
   CI) or any "audit / parity / dead / stale / sync / verify everything" request.
3. **Cross-layer parity is mandatory.** A feature added to one scanner, runtime,
   or doc layer must be added to ALL layers that consume it. The contracts live
   in `scripts/cross-layer-contracts.json`; add an entry for every new
   cross-cutting feature. `scripts/check-cross-layer.py` derives Tauri commands
   from `generate_handler!`, CLI subcommands from `cli.rs`, and locales from
   `po/LINGUAS`, then asserts each appears everywhere it is consumed.
4. **No dead links, no dead files, no stale docs/skills/site.** New docs must be
   linked from an existing index **and** the generated `docs/DOC-MAP.md`
   (regenerate with `python3 scripts/generate-doc-map.py`); new modules must be
   imported; new skills must be named in `AGENTS.md`, `CLAUDE.md`, and the
   website development guide; new website pages must be in the Starlight
   sidebar. The checkers enforce all of this automatically.
5. **Read the whole request.** Do not reduce a multi-part request to one easy
   part. Re-read it, enumerate every requirement, and satisfy each one. Never
   say "all done" while any named item is unaddressed.
6. **Never rebrand compatibility contracts.** `clamui-*` executable names,
   `~/.config/clamui`, `~/.local/share/clamui`, `clamui.log*`, cron markers, and
   Nautilus fallbacks are upgrade contracts with tests. Keep them.
7. **Exercise the real app and site**, not just unit tests: headless CLI
   (`status --json`, `history`, EICAR `scan`), logs, and a production-preview
   Lighthouse run for site changes. For visual bugs, use the browser harness
   (`desktop/visual-harness.html`) AND focus the real Tauri window and run
   `bash scripts/capture-app-window.sh`, then read the PNG — WebKitGTK is not
   Chromium. Where the assistant cannot take images (or taking one crashes it),
   run `python3 scripts/describe-capture.py <png> --grid` and read the text
   description instead; it reports the size, colour shares and whether the
   window actually painted. `scripts/check-signatures.py` verifies the host database is current
   and detects EICAR; `scripts/check-signature-feeds.py` verifies the
   product-default URLhaus export (Auth-Key redacted). The host engine and
   signature database are NEVER bundled by any package format.
8. **For full verification** run `bash scripts/audit-consistency.sh` (adds
   builds, clippy, tests, git/CI sync, and every external documentation link).
   Pre-commit runs all static checks; pre-push runs the full audit. Do not
   bypass hooks to "save time."
9. **Push one commit at a time.** GitHub only creates `push` workflow runs for
   the tip commit of a push; a batch push leaves earlier commits with zero
   workflow runs. The pre-push guard refuses a `main` update carrying more than
   one new commit. Commit and push each verified change separately, and keep a
   visual change plus its `screenshots/verified.json` content-digest record in
   the same commit — never create a follow-up verification-only commit.

## Automatic enforcement (already installed)

- `scripts/hooks/pre-commit` → all static checks + Rust fmt + TS type-check.
- `scripts/hooks/pre-push` → the full audit.
- `.github/workflows/consistency.yml` → the same checks on every push/PR and
  weekly on `main`; CI runs both `check-all.sh` and `audit-consistency.sh`.
- `.github/workflows/signature-database.yml` → weekly host ClamAV database,
  EICAR, and URLhaus feed health check.
- `.github/workflows/upstream-freshness.yml` → weekly skill drift detection.
- `.github/workflows/doc-links.yml` → weekly external documentation link check.
- Claude Code: `.claude/settings.json` injects this file at `SessionStart`
  through `scripts/hooks/ai-enforcement-context.py`, re-reminds on
  `UserPromptSubmit`, and runs `check-all.sh` on `Stop`. `.claude/commands`,
  `.claude/skills`, and `.claude/plugins/linux-defender-enforcement` are links
  into `ai/`; the plugin adds a pointer skill, `/capture-app`, and a reviewer
  agent and declares **no hooks**, so enforcement still comes only from the
  always-on settings hooks. `claude plugin validate` validates that package.
- DeepAI Code (DeepSeek Harness): `.deepseek/AGENTS.md` is the first file of its
  AGENTS.md chain, with `.deepseek/rules/` and a `.deepseek/skills` link into
  `ai/skills`; it reads this file at runtime through the same pointer rule.
- The thin `ai/skills/linux-defender-enforcement/` skill points here, so both
  assistants discover and load the rules; `.agents/skills` links the same
  directory for any generic AGENTS.md reader. `scripts/sync-ai-adapters.py`
  regenerates the pointer files and `ai/adapters.json`;
  `scripts/check-ai-enforcement-wiring.py` fails when they drift.

If you bypass a hook, you must still run the check it replaced and report the
result. There is no "trust me" path.

The local, client-neutral `linux-defender-assist` MCP server in
`ai/mcp/linux-defender-assist/` is available to any stdio MCP client (Claude
Code/Desktop, Codex/ChatGPT, DeepAI Code, or another host) for read-only
security/safety help: `ld_security_snapshot`, `ld_knowledge_search`, the
`ld_security_review` prompt, and `linux-defender://docs/` resources. See
`ai/mcp/README.md` for setup and boundaries. It never performs privileged,
write, scan, update, quarantine-restore/delete, or external-submission actions.

## Keeping this file honest

`scripts/check-ai-enforcement-wiring.py` verifies in every commit that all
adapters still read this file (no duplicated rules, all hooks/commands/skill
wired). Editing the rules here is enough; do not edit copies elsewhere.

## Always be current

The owner wants the latest state at all times, in every session and for every
request, without having to ask. This is a standing rule, not a per-task one:

1. **Re-read upstream before porting anything.** Never port from a pin you
   remember. Resolve each pinned source's *default* branch with
   `gh api repos/<owner>/<repo> --jq .default_branch` first — `linx-systems/clamui`
   and `dave-theunsub/clamtk` answer `master`, so asking for `commits/main`
   fails with a 422 that looks like an outage. Then compare its head with
   `parity-lock.json` and port every commit after the pin, newest last.
2. **Re-pin and prove it.** After reviewing, advance the pin, the parity matrix
   header and the notes in the same change, and finish only when
   `python3 scripts/check-upstream-freshness.py` reports `"drift": []`.
3. **Report freshness as a fact, never an assumption.** `git fetch` and compare
   `HEAD` with `origin/main` before claiming the tree is current; name the
   commit you checked. A local tree can be clean and still be behind.
4. **Never leave a stale process or artifact.** A dev server, watcher or lock
   file started for a measurement is shut down in the same step that took it;
   anything left listening holds a lock the next `bun run tauri dev` collides
   with. `ss -lptn 'sport = :1420'` names the holder. **Never kill a server the
   owner started** - identify its parent first (`ps -o ppid= -p <pid>`), and if
   it is their `bun run tauri dev`, leave it running and declare it instead:
   `LINUX_DEFENDER_ALLOW_DEV_SERVER=1 git push` and
   `LINUX_DEFENDER_ALLOW_DEV_SERVER=1 bash scripts/check-all.sh`.
5. **Do not wait to be told.** If upstream moved, port it. If the changelog,
   ledger, matrix or docs lag the code, bring them forward. Drift found and
   left is a failure the same way a red gate is.

## Universal activation phrase

Say **"yk the drill"** to run the canonical exhaustive review: `./scripts/deep-audit.sh` (or `/deep-audit` / MCP `ld_deep_audit`). Fix each failure with a fail-closed guard in `scripts/check-all.sh`, update the ledger, and re-run until zero failures.
