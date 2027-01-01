# Linux Defender contributor guide

Linux Defender is a Linux desktop frontend for **host-installed ClamAV**. Its Rust/Tauri/React source incorporates an MIT-licensed upstream foundation. The Linux Defender product name is the only user-facing brand. Retain original contributor notices and historical upstream references where required, and retain old command, data, helper, and secret-service identifiers only as compatibility contracts until their migration has dedicated tests. The production application is Rust: a headless core, a Tauri 2 native runtime, and a React/TypeScript frontend.

The public desktop, AppStream, and Flatpak identity is `io.github.linux_defender.linux-defender`. Tauri's config schema rejects underscores, so `desktop/src-tauri/tauri.conf.json` carries the Tauri-valid build identifier `io.github.linux-defender.linux-defender`, and `runtime.rs` overrides `config.identifier` with the public id at startup so the GTK/Flatpak application identity matches packaging. `check-repo-consistency.py` enforces the public identity, the Tauri-valid build identifier, and the runtime override. Do not substitute another id in public identity assets.

## Mandatory enforcement (read first)

Every AI model and contributor must follow [`ai/AI-ENFORCEMENT.md`](ai/AI-ENFORCEMENT.md), the canonical rules file with skill-style frontmatter. The hub is `ai/`: all AI rules, skills, commands, plugins, and the enforcement module live there, while `AGENTS.md` and `CLAUDE.md` stay at the repository root because every assistant discovers them there. The supported adapters are **Claude Code** and **DeepAI Code (DeepSeek Harness)**; both are thin links into `ai/`. This repository stays **tool-agnostic** because the universal enforcement path is this `AGENTS.md`, the git hooks, and CI — it works the same for either assistant. Adapters only *add* convenience; they never replace the universal checks. Rules are never copied into a plugin or hook. Before declaring any task done, run **`bash scripts/check-all.sh`** and fix every failure; for full verification run `bash scripts/audit-consistency.sh`. These are not optional: the same checks run in the pre-commit and pre-push hooks and in `Consistency Audit` CI. Cross-cutting features must be declared in `scripts/cross-layer-contracts.json` and wired in every consuming layer; dead links, dead files, stale docs/skills/site, version/identity drift, stale signature databases, and un-wired modules fail the check automatically. `scripts/check-repo-consistency.py` verifies versions and the app id agree across the workspace, Tauri crate, desktop package, AppStream metadata, and Flatpak release notes, and that every workflow and maintenance script is referenced. `scripts/check-signatures.py` verifies the host ClamAV database is current and detects EICAR; `scripts/check-signature-feeds.py` verifies the product-default URLhaus export with the Auth-Key redacted. The host engine and signature database are never bundled by any package format.

## Security first

Security takes precedence over convenience, performance, and package size.

- **Least privilege:** define explicit capabilities in `desktop/src-tauri/capabilities/` for each window or webview and select them in `tauri.conf.json`. Grant only required permissions; do not use broad default permission sets or wildcard grants.
- **CSP and navigation:** keep a restrictive CSP in `desktop/src-tauri/tauri.conf.json`, with `script-src`, `connect-src`, and other directives limited to required sources. Avoid `unsafe-inline` and `unsafe-eval`; reject untrusted webview/window navigation.
- **IPC trust boundary:** treat all frontend arguments as untrusted. Validate every argument in Rust before dispatch or side effects, including operation IDs, paths, URLs, and value bounds; sanitize untrusted text before display or logging. Frontend checks are not authorization.
- **Scoped native access:** scope filesystem, shell, and network plugin permissions narrowly. Custom commands must enforce their own allowlists and operation ownership. Keep native opening, exports, clipboard actions, and external URLs tied to explicit user requests; prefer maintained, scoped Tauri plugins where they fit the existing core and privileged-helper boundaries.
- **Isolation:** prefer Tauri's isolation pattern when frontend dependencies expand the attack surface; it supplements rather than replaces Rust-side validation and capability restrictions.

## Native commands and state

- Expose IPC handlers with `#[tauri::command]` and register them only through `tauri::generate_handler!`. Return `Result<T, E>` with serializable errors; use `thiserror` for structured Rust errors and expose only sanitized frontend details.
- Use `async fn` for I/O-bound handlers; offload blocking core scans, SQLite operations, and process work rather than blocking the UI or async executor. Preserve the headless core boundary.
- Manage shared runtime state through `tauri::State`, with `Arc` and `Mutex`/`RwLock` where needed. Prefer `tokio::sync` primitives for asynchronous contention; never hold blocking lock guards across `.await`.
- Keep implementation details private or `pub(crate)`; export only APIs required across crate boundaries.

## Architecture and boundaries

| Area | Responsibility |
| --- | --- |
| `crates/linux-defender-core/` | Headless domain operations, XDG persistence, ClamAV host integration, scheduling, quarantine, i18n, and the privileged-helper protocol. It has no Tauri or widget dependency. |
| `desktop/src-tauri/` | Tauri commands, event bridge, native dialogs, single-instance handling, lifecycle, safe opening/export helpers, and the Rust SNI/DBusMenu tray. |
| `desktop/src/` | React pages, navigation, rendered translations, notifications, and the typed frontend API. |
| `data/` | Application identity, AppStream metadata, desktop integration, and icons. |
| `debian/`, `rpm/`, `arch/`, `flathub/`, `appimage/`, `snap/`, `arch/aur/`, `nix/` | Distribution-specific packaging for all eight formats; keep the same app identity and host-ClamAV boundary in every format. |
| `website/` | The published Astro/Starlight documentation site. |

The frontend has one request path to the native runtime; the runtime forwards only allowlisted operations to the core. Core events currently use `{ event, data }` on the channel `linux-defender-event` (the old `clamui-event` name is retired). Do not add arbitrary frontend filesystem, shell, process, remote-navigation, or generic IPC access. Keep slow work off the UI thread and scope cancellation to its operation ID.

The Rust core and desktop are the only application implementation. Make behavior changes in their owned source boundaries and preserve the established core-to-runtime-to-frontend contract.

## Upstream parity maintenance

When reviewing or adopting work from ClamTk, Lenspect, or another related scanner, keep the parity matrix in `docs/clamui-fork/PARITY-MATRIX.md` current. Record the upstream repository, reviewed default-branch commit/date, issue or PR identifiers, and whether each behavior is implemented, intentionally deferred, or still open. Review issue reports and PR diffs independently; a merged upstream PR is not proof that the behavior exists here. Port behavior into this single Rust/Tauri/React runtime and add a regression test at the owning boundary. Check privacy, network disclosure, credentials, file and URL limits, cancellation, accessibility, localization, platform compatibility, and license obligations before adoption. Do not copy GPL-licensed Lenspect code into this MIT-licensed project without an explicit licensing decision; behavior can be independently implemented and tested. Re-run the parity review when changing a related integration and before release.

The authoritative fork status — what was ported from upstream ClamUI, what is deliberately deferred (scanner concurrency), and what is superseded (Dashboard/ScanOverview/scanHistory) — lives in [`docs/clamui-fork/STATUS.md`](docs/clamui-fork/STATUS.md). Keep it current when porting. Compatibility identifiers (`clamui-apply-preferences`, `~/.config/clamui`, `clamui.log*`, cron markers, Nautilus fallbacks) are retained with dedicated tests; do not "rebrand" them away.

The generated [documentation map](docs/DOC-MAP.md) links every tracked Markdown/MDX document, and `scripts/generate-doc-map.py --check` enforces it on every commit. Run `python3 scripts/generate-doc-map.py` after adding or removing a doc.

[docs/README.md](docs/README.md) is the map: one folder per *kind* of record, so nothing accumulates where it does not belong. Live projects we forked or follow are in [docs/clamui-fork/](docs/clamui-fork/README.md) and the link-checked [upstream repository inventory](docs/upstream/REPOSITORIES.md); the dead line we came from (ClamTk) is in [docs/revival/](docs/revival/README.md), which `scripts/check-revival-scope.py` holds to exactly that; what is ready to ship is in [docs/release/](docs/release/README.md), and evidence that the work happened is in [docs/ledger/](docs/ledger/README.md). Keep the inventory's URLs current; `scripts/check-upstream-urls.py` verifies them on every commit, and `scripts/check-external-links.py` verifies every external link in all tracked documentation in the full audit and in the weekly `Doc Links` workflow. Reviewed upstream heads for ClamUI and Lenspect are pinned with all ten reviewed upstream sources in `parity-lock.json` and watched by the weekly `Upstream Freshness` workflow.

The [request ledger](docs/ledger/REQUESTS.md) answers "did you actually do it": one row per ask with the file that carries it, the check that proves it, and an Open table for what is unfinished. The dated narrative behind those rows is [HISTORY.md](docs/ledger/HISTORY.md). Add proof to `REQUESTS.md` when a new ask arrives, and never mark a row done without its command.

For a full parity/consistency/dead-code/stale-reference audit, use the `linux-defender-parity` skill and run [`scripts/audit-consistency.sh`](scripts/audit-consistency.sh) (also run weekly in the Consistency Audit CI workflow). For integration work (file-manager actions, tray, host ClamAV, safe open/export/clipboard, online services, scheduling), use the `linux-defender-integrations` skill.

## Consistency, staleness, and dead code

Before declaring any port or refactor done, run `bash scripts/audit-consistency.sh` (or use the `linux-defender-parity` skill). It checks:

- **Cross-file consistency:** verify the Rust core, Tauri runtime, frontend API types, translations, docs, packaging manifests, and CI workflows agree. A new IPC field must exist in `StartupState`, the Rust `StartupState`, and any event payloads; a new UI string must be in the POT and every shipped catalog.
- **Dead code:** a ported module must either be wired to a caller or removed/superseded. Check with `grep -rl "<module>" desktop/src --include=*.ts --include=*.tsx | grep -v "/<module>."` for frontend modules and `cargo clippy -- -D warnings` (which flags unused Rust items) for the core. Document any intentional non-use in `docs/clamui-fork/STATUS.md`.
- **Stale references:** `grep -rniE 'clamui\.com|linx.systems|clamui@|rooki\.xyz|io\.github\.linx'` in live files must return only intentional historical/compat references (docs/revival, CHANGELOG, LICENSE, upstream fork docs). Fix anything else.
- **Generated files:** never hand-edit `po/*.mo`, `desktop/dist/`, `website/public/` generated assets, or `desktop/src-tauri/gen/`. Refresh the POT with `./scripts/update-pot.sh` and merge catalogs with `msgmerge`, then verify with `msgfmt -c` and `msgcmp`.
- **Wiring and modes:** `scripts/check-gate-wiring.py` fails on a checker no gate runs or a gate pointing at a missing script; `scripts/check-file-modes.py` fails when a shebang script or Debian maintainer script loses its executable bit; `scripts/check-source-invariants.py` fails if the URLhaus draft is auto-applied, the retired `clamui-event` channel returns, or the Tauri CSP loosens.
- **CI parity:** before pushing, make sure the full workflow set is green (builds for every package format, Test, Lint, CodeQL, Dependency Audit, Translations, Website). A failure on HEAD is not acceptable even if the code "looks fine" locally. After pushing, `python3 scripts/check-cloud-actions.py` proves it from the cloud side: every workflow that runs on every push to `main` must have a green run for the exact tip commit. Queued, cancelled, skipped, or requestable runs count as not green, so "all green" can never be inferred from a local pass alone.

- **After an interrupted turn** (provider error, cancelled run, truncated reply): do not rebuild state from memory. Run `git status --short && git log --oneline -5`, then `bash scripts/check-all.sh`, then `python3 scripts/check-cloud-actions.py`, then read the Open table in [`docs/ledger/REQUESTS.md`](docs/ledger/REQUESTS.md). Follow the recovery protocol in [`docs/ledger/SESSION-LOSS-LOG.md`](docs/ledger/SESSION-LOSS-LOG.md).

## Build and test entry points

Toolchain manifests are the source of truth. Work on one file or one small function at a time; after every Rust edit run `cargo check`, after every TypeScript/Astro edit run `bun run --cwd desktop check` (or `bun run --cwd desktop build`). Fix any compiler error or warning immediately and re-run until clean before replying to the user. Typical local commands are:

```bash
cargo test --workspace --locked
cargo fmt --check --all
( cd desktop && bun install --frozen-lockfile )
bun run --cwd desktop check
bun run --cwd desktop build
cargo clippy --workspace --all-targets --locked -- -D warnings
bun run --cwd desktop tauri dev
./scripts/local-run.sh --pull
./scripts/local-run.sh --verify
./scripts/local-run.sh --audit
cargo run -p linux-defender-core --bin linux-defender-cli -- help

```

`cargo clippy` compiles the production Tauri crate, whose `generate_context!` embeds `desktop/dist`; run the frozen frontend install and build first.

Rust core tests live under `crates/linux-defender-core/tests/` alongside module-local tests. Add focused consumer-visible, data-compatibility, or security invariants beside the owning module; avoid implementation-text or mock-only tests.

Tests are necessary but not sufficient: also exercise the real app on this host when verifying behavior. Run the headless CLI (`./target/debug/linux-defender-cli status --json`, `history`, and an EICAR `scan`), check the local debug log at `~/.local/share/linux-defender/debug/linux-defender.log` and `~/.local/share/linux-defender/logs/`, and confirm the Tauri build starts (CI covers the full GUI build on the Ubuntu 22.04 baseline). A green unit suite does not prove the host ClamAV bridge, helper, or tray work.

For website changes, do the same: `bun run --cwd website check/build`, run `bun run --cwd website dev` (or `preview`) and load the home page plus at least one docs page in a browser with no console errors, and run a Lighthouse audit on the **production preview** (the dev toolbar adds a "Learn more" link that fails the SEO link-text check and is not part of the site). `scripts/audit-consistency.sh` verifies website build/links/sidebar targets/unused components.

For gettext changes, validate extraction and catalogs with:

```bash
./scripts/update-pot.sh --check
./scripts/check-potfiles.sh
./scripts/check-translations.sh
```


The website is a separate Bun project:

```bash
cd website
bun install --frozen-lockfile
bun run check
bun run build
```

CI builds native artifacts on the Ubuntu 22.04-compatible baseline. A build on a newer host does not establish that compatibility.

## Release builds and dependency hygiene

- Configure release profile settings in the workspace `Cargo.toml` for size (`lto`, reduced `codegen-units`, optimized `opt-level`, `panic = "abort"`, `strip`). Check scan responsiveness and failure handling under the release profile before shipping.
- Keep the system WebKitGTK WebView; do not bundle a browser runtime. Keep Tauri, Rust dependencies, and frontend packages current through the repository's locked dependency workflows. Run `cargo audit`, `bun audit --cwd desktop`, and `bun audit --cwd website` when updating dependencies and address relevant advisories.

## Developer tooling and command inventory

The phrase **"yk the drill"** activates the canonical exhaustive review from any assistant: `./scripts/deep-audit.sh` (`--quick` for static-only, `--fleet` for the 23-domain agent brief); it is also available as the `/deep-audit` Claude Code command and the read-only `ld_deep_audit` MCP tool. One entry point regenerates every checked-in derived artifact and verifies the tree: `./scripts/update-all.sh` (`--check` verifies only, `--full` also refreshes locked Flatpak/Dependabot sources). The single static gate is `bash scripts/check-all.sh`; the full audit adds builds, tests, clippy, git/CI sync and external links via `bash scripts/audit-consistency.sh`. Both are enforced by the git hooks and Consistency Audit CI.

Visual verification has two complementary paths: the browser harness (`bun run --cwd desktop dev` then `http://127.0.0.1:1420/visual-harness.html`) renders the real React components with mocked IPC, while `bun run --cwd desktop tauri dev` plus `bash scripts/capture-app-window.sh` captures the actual WebKitGTK window. `./scripts/capture-all.sh [out-dir] [--verify] [--agent]` combines both with the site preview, optionally runs the same type/static gates first, and records an agent-desktop accessibility snapshot when available (`bun run --cwd website preview`, default `http://127.0.0.1:4321/Linux-Defender/`). `scripts/inspect-blank-window.py` is the read-only local WebKit probe for blank-window reports, and `python3 scripts/describe-capture.py <png> --grid` turns any capture into a text description (size, colours, blank-window verdict, terminal rendering) for assistants that cannot take images. For the close/quit prompt, `./scripts/test-close-dialog.sh [out-dir]` physically drives the real X11 window (launch with `GDK_BACKEND=x11`); it uses window-targeted close events only and skips on Wayland.

The read-only `linux-defender-assist` MCP server is client-neutral: any stdio MCP client (Claude Code, Claude Desktop, Codex/ChatGPT, DeepAI Code, or another MCP host) can start it with `bun run ai/mcp/linux-defender-assist/src/index.ts`. It exposes `ld_security_snapshot`, `ld_knowledge_search`, `ld_repo_status`, `ld_support_parity`, `ld_helper_probe`, `ld_tray_probe`, `ld_desktop_capture`, `ld_translation_candidates`, `ld_translation_suggest`, `ld_online_preflight`, and `ld_deep_audit`, plus the `ld_security_review` prompt and `linux-defender://docs/` resources. It never runs `pkexec`, writes catalogs, or submits data externally. All 39 workflows are badged in README and indexed by `check-badges.py`/`check-watchers.py`; 16 scheduled workflows keep dependencies, skills, signatures, docs and packaging fresh, and `Main Health` turns any failed run on `main` into one tracker issue it refreshes and closes on its own. Scripts are inventoried in `docs/documentation/SCRIPTS.md` (`check-scripts-index.py`); checkers are wired into gates (`check-gate-wiring.py`). Release stays human-only: the input-locked `Sign Release Tag` workflow may sign the exact reviewed commit after a maintainer dispatch, but agents never create an unreviewed `v*` tag or dispatch Release on their own.

## AI hub and coding-agent skills

Everything the coding assistants load lives in `ai/`: the canonical rules
(`ai/AI-ENFORCEMENT.md`), shared vocabulary (`ai/CONTEXT.md`), coding-agent
skills (`ai/skills/`), slash commands (`ai/commands/`), the Claude Code plugin
(`ai/plugins/linux-defender-enforcement/`), the editor enforcement module
(`ai/enforcement/index.ts`), and the generated registry (`ai/adapters.json`).
The map is [`ai/README.md`](ai/README.md). `AGENTS.md` and `CLAUDE.md` stay at
the repository root; every other tool path is a symlink or pointer into `ai/`,
so there is exactly one copy and no assistant can miss a skill or command.

Project-local coding-agent skills are optional development aids, not build or
runtime dependencies. Ten skills live in `ai/skills/`: `accessibility`,
`linux-defender-docs`, `linux-defender-enforcement`,
`linux-defender-gettext`, `linux-defender-integrations`,
`linux-defender-parity`, `linux-defender-release`,
`linux-defender-website`, `rust-best-practices`, and
`vercel-react-best-practices`. The shared paths
`.agents/skills`, `.claude/skills`, and `.deepseek/skills` all resolve to
`ai/skills`.

Three skills (`accessibility`, `rust-best-practices`,
`vercel-react-best-practices`) are imported from upstream and locally adapted
with Linux Defender enforcement rules. `skills-lock.json` records the source,
selected path, reviewed upstream hash (`upstreamHash`), enforced local payload
hash (`computedHash`), and review date - not a commit. Refresh only a
deliberately selected upstream skill: review the diff, update the payload, and
refresh both hashes/date in the same change. The `linux-defender-*` skills are
maintained locally in this repo and are not in the lock file.
`scripts/check-all.sh` verifies imported skills still match their locked hashes
AND that every skill is named in this file, `CLAUDE.md`, or the development
guide (so no skill is forgotten). A skill whose compiled guide upstream
renamed ships both names: `vercel-react-best-practices` keeps the upstream
`AGENTS.md` as `canonicalCompiled` and a byte-identical `REFERENCE.md` twin, so
either pointer resolves; the gate fails when the twins drift
(`scripts/tests/test_skill_twins.py`).

Vocabulary: `ai/CONTEXT.md` fixes one word per concept (flush, save proposal,
durable group, dirty, distribution ownership, parity pin, format). Read it
before naming anything user-facing or writing a ledger row.

**Supported adapters (two, no tool is privileged):**

- **Claude Code:** `.claude/settings.json` (a symlink to
  `ai/claude/settings.json`) injects `ai/AI-ENFORCEMENT.md` at `SessionStart`, re-reminds on `UserPromptSubmit`, and runs `check-all.sh` on
  `Stop`. `.claude/commands` links to `ai/commands`, `.claude/skills` to
  `ai/skills`, and `.claude/plugins/linux-defender-enforcement` to the hub
  plugin package; that plugin adds a pointer skill, the `/capture-app`
  command, and a reviewer agent, and declares **no hooks**. Validate it with
  `claude plugin validate .claude/plugins/linux-defender-enforcement`.
- **DeepAI Code (DeepSeek Harness):** `.deepseek/AGENTS.md` (a symlink to
  `ai/deepseek/AGENTS.md`) is the first file of its AGENTS.md chain,
  `.deepseek/rules/linux-defender.md` links the same way and re-states only the pointer,
  `.deepseek/skills` links `ai/skills`, and the skill rules live in the hub.
  `scripts/sync-ai-adapters.py` regenerates the pointer files and the registry;
  `scripts/check-ai-enforcement-wiring.py` fails when they drift.

**Universal baseline:** install the git hooks with
`./scripts/hooks/install-hooks.sh` so pre-commit and pre-push enforce the same
checks for every contributor and model; CI repeats them for every push/PR.
`AGENTS.md`, `CLAUDE.md`, and `ai/AI-ENFORCEMENT.md` are the tool-neutral
instructions. Retired per-assistant adapter trees are rejected by the wiring
checker.

A local MCP server in `ai/mcp/linux-defender-assist/` exposes read-only/proposal tools for secret-free local security snapshots, shipped-guide search, translation review, desktop capture, tray/helper probing, online-service preflight, and the `ld_security_review` prompt plus `linux-defender://docs/` resources; the tracked root `.mcp.json` symlink registers it for project scope with `bun run ai/mcp/linux-defender-assist/src/index.ts`. It is client-neutral for any MCP host and never invokes `pkexec`, writes catalogs, or submits data externally. See `ai/mcp/README.md` for client setup and safety boundaries.

Tool-independent checks also run automatically: `Upstream Freshness` (`scripts/check-upstream-freshness.py`) opens a review issue when an imported skill drifts; `scripts/check-packaging-consistency.py` verifies all eight formats (DEB, RPM, Arch helper, AppImage, Flatpak, Snap, AUR, Nix) in every commit; `Packaging Sync` (`packaging-sync.yml`) checks the same plus reviewed packaging references in `packaging-lock.json` weekly; dependency auto-refresh is handled by `dependabot-refresh.yml`; `scripts/check-build-wiring.py` verifies the documented `bun run --cwd desktop tauri dev` path end to end (Vite port 1420, frontend dist, frozen lockfile, patched vendored glib); and `cargo machete` catches unused Rust dependencies. None of these depend on which assistant you use.

- Rust changes: use `rust-best-practices`.
- React client changes: use `vercel-react-best-practices`; apply it to `desktop/src/`, not Next.js or server patterns.
- Accessibility work: use `accessibility`, then validate the actual Tauri/WebKitGTK desktop rather than relying only on browser scores.
- Gettext messages, catalogs, plural forms, translator notes, or extraction: use `linux-defender-gettext` and the translation guide it points to.
- Porting/parity, cross-file consistency, dead code, stale branding, or "is everything synced": use `linux-defender-parity` and run `bash scripts/check-all.sh`, then `bash scripts/audit-consistency.sh`.
- Touching the landing page, docs site, blog, theme, screenshots, share or comment widgets, or a site check failed: use `linux-defender-website` and follow it step by step; the install action stays primary and nothing already shipped is removed.
- Cutting or publishing a release, or a tag/draft/AUR pin looks stale: use `linux-defender-release` and follow it step by step; never improvise a version push.
- Adding, moving, renaming, or linking a document, a README, or the doc map, or a doc-index/DOC-MAP/broken-link gate failed: use `linux-defender-docs`. Fact ownership is fixed: external research in `docs/upstream/`, release records in `docs/release/`, work evidence in `docs/ledger/`, ClamUI fork status in `docs/clamui-fork/`, published guides in `website/src/content/docs/`. Never copy a fact between them; link to its owner.
- Integrations (file-manager actions, tray/D-Bus, host ClamAV, privileged helper, safe open/export/clipboard, VirusTotal/urlscan, scheduling): use `linux-defender-integrations`.
- Globally managed IPC and release skills remain optional; contributors do not need them to work on Linux Defender.

## Runtime, data, and security rules

- **Host ClamAV:** every package format uses the host `clamscan` and `freshclam`; daemon scanning additionally needs host `clamd` and `clamdscan`. Flatpak reaches host tools through `flatpak-spawn --host`. Never bundle or substitute the engine or its definition database.
- **Durable data:** retain the existing XDG JSON and SQLite layouts, including settings, profiles, logs, quarantine records/payloads, debug logs, and scheduler-owned system state. Writes must be atomic where the existing contract requires it; preserve unknown settings and existing migration behavior.
- **Privileges:** protected host configuration goes only through `/usr/bin/linux-defender-apply-preferences`, its polkit policy, destination allowlists, and `PKEXEC_UID` checks. A pre-rename `/usr/bin/clamui-apply-preferences` stays accepted under the identical root-owned, immutable-import trust checks until the helper package replaces it. Maintain protocol-v4 compatibility with a trusted installed helper during upgrades. Do not weaken the boundary or bootstrap trust.
- **Secrets and untrusted input:** keep VirusTotal keys out of settings payloads, errors, events, and logs; use the established keyring contract. Sanitize external process text before persistence or presentation. Keep quarantine file operations no-follow, integrity-checked, and rollback-safe.
- **Tauri:** preserve the strict CSP, reject untrusted webview/window navigation, and use native helpers only for explicit user-requested paths, exports, clipboard actions, and approved external URLs.

## User-facing compatibility

Preserve all seven `linux-defender` CLI subcommands, their flags, output schemas, stream destinations, and exit behavior. `linux-defender --help` and every CLI route must stay headless; `linux-defender-scheduled-scan` and `linux-defender-apply-preferences` are native entry points with their established contracts. The pre-rename `clamui*` executable names remain accepted as compatibility aliases, and existing `~/.config/clamui`/`~/.local/share/clamui` data stays readable through its migration path.

Reuse existing gettext message IDs and plural behavior from `po/`/`po/LINGUAS`; `po/en.po` is the source-language catalog and always ships; `po/LINGUAS` lists only the translations (`de`, `es`, `et`, `fr`, `hu`, `it`, `nb`, `pt_BR`, `sv`, `tr`, `vi`, `zh_CN`; a code in `po/DRAFT_LINGUAS` is tracked but does not ship until its catalog is complete), because Weblate's LINGUAS add-on drops the source language. Never add `en` back to it. A new language code also needs its display name in `crates/linux-defender-core/build.rs` and its date format in `crates/linux-defender-core/src/i18n.rs`. All user-facing gettext calls need static literal arguments: choose conditional translated branches outside helpers, then interpolate after translation or plural selection. Use the existing plural API, never new `file(s)`-style pseudo-plurals. Write `—` (prose break), `–` (range), and `…` directly; do not use ASCII ` - ` or `--` as prose separators. For a literal containing a dash, range, quotation, markup, or quoted UI label/command/key/package/file literal, put a `// Translators:` comment immediately above that literal argument—not above a lone call opener. State whether a quoted UI label must match its label translation or whether a protected literal stays unchanged. See the [translation guide](website/src/content/docs/docs/contributing/translating.md) for translator conventions. Do not add a Python runtime requirement to build or load catalogs.

## Packaging and documentation

Keep Flatpak builds for x86_64 and aarch64 on GNOME 51, native x86_64 and aarch64 AppImage builds (no cross-compilation), the classic-confinement Snap for amd64 and arm64, the AUR app and helper recipes for x86_64 and aarch64, the Fedora/RHEL helper RPM for both architectures, the x86_64 Arch Linux helper package in `arch/` (helper plus Polkit policy, built with makepkg), architecture-specific Debian application and privileged-helper packages, and the Nix flake with its NixOS and Home Manager modules (`nix/`). Every format enables `--features host-power-off` and shares one version, app id and host-ClamAV boundary. Native Tauri packages require the system GTK 3 and WebKitGTK 4.1 runtime. Debian application and helper packages must have matching version and architecture. Use checked-in package scripts and manifests rather than copying packaging logic.

Published documentation lives in `website/src/content/docs/docs/`. Start with:

- [Installation](website/src/content/docs/docs/installation.md) for runtime and package requirements.
- [Development](website/src/content/docs/docs/contributing/development.md) for source, validation, and packaging workflows.
- [Architecture](website/src/content/docs/docs/contributing/architecture.md) for IPC, tray, and native-runtime boundaries.
- [Configuration](website/src/content/docs/docs/reference/configuration.md) for persistent data and privileged host settings.
- [Troubleshooting](website/src/content/docs/docs/troubleshooting.md) for user-facing recovery guidance.

The visual identity is documented in [`DESIGN.md`](DESIGN.md): Guardian color
tokens, typography, component rules, and the brand-asset regeneration steps shared by
the app and the website. `DESIGN.md` owns the token values; these are the rules
that keep a change consistent with it.

- **One look per control type.** Every select, text input, number field, button, and
  switch of the same kind shares height, radius, font weight, and spacing. Use the
  tokens in `desktop/src/styles.css` (`--bg`, `--surface`, `--control-bg`,
  `--control-border`, `--accent`, `--focus`, `--radius-control`, `--radius-group`,
  and the rest) and define a new token there rather than hard-coding a color or a
  size in a component.
- **No raw WebKitGTK chrome.** Use `appearance: none` with app-drawn affordances
  (the themed select chevron, `.number-stepper` instead of native spin buttons).
- **Flat surfaces.** Header and content share one surface; separate areas with
  spacing or a hairline that appears only when needed, not with stacked borders
  and contrasting bands.
- **One focus system.** Text inputs and selects show an accent edge on `:focus`;
  buttons and other controls show a ring only on `:focus-visible`. Rings never
  overlap a neighbor or get clipped by a scroll container, and a mouse-opened
  dialog never paints a ring on its first button. Keyboard focus stays visible,
  and `forced-colors` mode is not broken by a fixed color.
- **Follow the system.** Both themes ship and follow `prefers-color-scheme`; the
  system accent comes from `desktop/src/accentColor.ts` and is never assumed.
  An accent is a *pair* of theme values, so it is verified in both schemes by
  `scripts/check-palette-parity.py`, which also holds the app and the site equal.
- **Keep it simple.** Prefer removing redundant chrome over adding more; reuse an
  existing component or pattern before introducing a new one.
- **Show it.** A change to the UI carries before/after screenshots in light and
  dark themes in its pull request, and the reviewed site screenshots are
  regenerated rather than hand-edited.

Use repository-page `/Linux-Defender/docs/.../` links in website content (the site `base` is `/Linux-Defender`). Keep root discoverability files concise, release content sourced from `CHANGELOG.md` and `RELEASE_NOTES.md`, and generated `website/public/` assets untouched.
