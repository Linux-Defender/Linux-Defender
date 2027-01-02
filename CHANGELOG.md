# Changelog

## [Unreleased]

### Changed

- **Actions red/grey noise root cause fixed: no cancelled PR runs and no skipped package/PR checks (2027-01-02).** The visible cancellations came from PR-scoped concurrency groups with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` in 20 workflows; every superseded push left a cancelled row. Replaced every workflow concurrency group with a unique `github.run_id` group and `cancel-in-progress: false` (including `packages.yml`, `pr-checks.yml`, and all reusable/format workflows), updated comments and `scripts/check-workflows.py` to fail closed on any cancellation setting or missing `github.run_id` PR group, and added mutation tests. Grey skips came from `packages.yml`'s job-level `if` on foreign `labeled` events and `pr-checks.yml`'s event-gated jobs: `packages.yml` now always runs `changes`, reports all-false outputs on foreign labels and exits green instead of skipping the workflow, and `pr-checks.yml`'s title/DCO/dispatch jobs always execute with event-aware messages. Added guards/tests for foreign-label, `changes`-job `if`, and PR-check job `if` regressions; synced `WATCHERS`, `PARITY-MATRIX` #363, readiness, ledger and parity records. Superseded non-success runs were pruned without touching current green runs, and historical references to pruned runs stay as plain run IDs rather than dead links. No app version bump, tag, release, draft, store upload or live privileged/desktop action; published `v0.8.5` remains immutable at 20 assets.

- **Readable Database and advanced configuration UI, plus hardened workflow dispatch/watchdogs (2027-01-02).** Fixed the reported raw camelCase directive wall and inconsistent Database tool forms: advanced Scanner/Database directives now render as responsive bordered cards with human-readable labels (and the raw directive key as a small monospace token when different), full-width switch rows and wide hook/list rows; Database signature search/hash/submission forms use shared insets, aligned `.form-actions`, `.form-span` rows and one `.file-picker` row with a read-only selected path and **Choose file** button. Verified in the real rebuilt Tauri/WebKitGTK window on Database, Preferences → Database → Advanced and On-Access, plus Chromium harness, 241 Bun tests, 56 axe page runs, 83 Playwright flows, layout-fit mutation tests and unchanged reviewed screenshots with refreshed verified digest. Hardened `.github/workflows/dependabot-refresh.yml` to dispatch OSV Scan and poll every dispatched workflow until a run exists at the refreshed head, made `main-health.yml` sweep twice an hour and track failed/timed-out/startup-failed/cancelled main runs, and added `Full consistency audit` to branch protection plus readiness expectations. No version bump, tag, release, draft or store upload; published `v0.8.5` remains immutable.

- **ClamUI parity through `17b492b0` (2027-01-02): merged action pin and website dependency group.** Reviewed upstream PRs #716 (`taiki-e/install-action` 2.91.5 → 2.91.8, merged as `02064a574c`) and #717 (website minor group: `@astrojs/starlight` 0.43.4, `astro` 7.5.3, `@astrojs/markdown-satteri` 0.5.1, `satteri` 0.12.0; merged as `17b492b04c`). Ported #716 to both local `mutants.yml` and `consistency.yml` at `f3a5dec8... # v2.91.8`; ported #717 to `website/package.json` while preserving local exact pins, `@astrojs/sitemap` 3.7.8, scripts and overrides (including `ws` ^8.23.4), and regenerated `website/bun.lock`. Upstream master Actions on `17b492b0` are green; open issues remain 33 / `08c559cc...`, open pulls moved 3 → 1 (`1f7f045e...`) leaving #714 (ksni 0.4.0 breaking) reviewed and unported; release `v0.7.0`, site and skill pins unchanged. Refreshed `parity-lock.json` (commit `17b492b0`, reviewed 2027-01-02) and pin guard, updated parity/status/readiness/ledger records, and confirmed `check-upstream-freshness.py` zero drift/errors plus website check/build/links/axe. No app version bump, tag, release, draft, store upload or live privileged/desktop action; published `v0.8.5` remains immutable at 20 assets.

- **ClamUI parity through `46589b27` (2027-01-01): merged tray/dependency updates, tray guide and tracker refresh.** Reviewed upstream PRs #712 (tray stays hidden on GNOME lock/standby, closing #711), #718 (zbus/ws advisory updates), #713 (cargo uuid 1.30.1 and tokio 1.55.0) and #715 (desktop dev Vite 8.4.6 and `@vitejs/plugin-react` 6.4.0). #712's code was already mirrored in `tray.rs`/`runtime.rs` and now also has the matching lock/standby/start-again guidance in `website/src/content/docs/docs/guides/tray.md`; #718 was already satisfied by local zbus 5.19.3/6.12.0 and ws 8.23.4; #713/#715 were ported with refreshed root/fuzz Cargo locks, desktop Bun/Yarn locks, Flatpak cargo/bun source manifests, `nix/package.nix` lock digest and `dependencies.txt`. Open #714 (ksni 0.4.0 breaking), #716 (install-action) and #717 (website minor) remain reviewed and unported. Refreshed `parity-lock.json` (commit `46589b27`, home/changelog/tray site hashes, issues 33 / pulls 3), updated the pin guard and all parity/status/readiness/ledger records; `check-upstream-freshness.py` reports zero drift/errors and all 33 open issues stay dispositioned in `PARITY-MATRIX.md`. No app version bump, tag, release, store upload or live privileged/desktop action; published `v0.8.5` remains immutable at 20 assets.

- **Follow-up resync: ClamAV boundary tests, corrected site signing copy, all-tool docs and artifact regeneration (2027-01-01).** Hardened `clamav` output-cap tests (exact limits, multibyte truncation, 128/256 KiB constants), simplified the char-boundary loop, extended host install-plan tests to all nine ClamAV tools across all package-manager families (and NixOS no-command checks), and added Components-status all-tool coverage. Corrected live site copy so Flatpak/release bundles are no longer described as unqualified unsigned assets: the published `v0.8.5` bundles are distinguished from the next cut's `.flatpak.asc` signatures and `SHA256SUMS.asc`, with verification commands in the installation guide and MDX mirror. Added a fail-closed stale-signing guard with a negative test, fixed the duplicated release-template verification sentence, added all-nine-tool and on-access coverage to the docs index/installation guide, synced AI integration ownership, and regenerated POT/catalogs/review/doc map (2,296 messages; 13 translations). Actions triage confirmed current main `4e349d8d` has 11/11 push workflows green and PR #81 had 39/39 green checks; visible red/grey entries were superseded runs from closed PR #79 and old PR #81 head `5e2ce1b6`. No version bump, tag, release, store upload, live privileged action, package install, service change, desktop/tray click, external submission or malware sample; `v0.8.5` remains published at 20 assets.

- **Full ClamAV UI coverage: all host tools, opt-in `clamonacc` lifecycle/detection logs, and complete safe config editor (2027-01-01).** Added the `clamav` core module and narrow IPC/runtime grants so every host ClamAV tool has a GUI path: Components lists and installs/controls all nine tools (`clamscan`, `clamdscan`, `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`, `clamdtop`), adds read-only bounded `clamconf` reports and `clamdtop`-equivalent `clamd` socket statistics, and offers explicit authorized `clamd`/`clamonacc` Start/Stop; Database adds read-only `sigtool` inventory/search/hash and an explicit review-and-confirm `clamsubmit` flow using exact native file grants; Logs adds an On-Access tab with bounded detection/log history, live refresh, copy/export/fullscreen. Preferences now renders every safe `clamd.conf` (140 + `ExcludeFile`) and `freshclam.conf` (36 + `LogFile`) directive with typed metadata/bounds/options and mount-path loop prevention, keeping command hooks and privilege identities read-only and unknown/dangerous directives fail-closed. Corrected the previous “`clamonacc` partial” and “not every directive” statements, expanded host-tool scripts/docs/site/MDX/features/contracts/stale-phrase guards, and synced translations (2,296 messages; Japanese draft 1,407). Proof: Rust fmt/clippy/full workspace tests, desktop typecheck/build + 239 Bun tests (46 files/864 expects), 83 Playwright flows, 56 desktop axe runs, 40 website axe runs, website check/build (58 pages), CLI status/history/EICAR scan, translation/POT checks, 14-capture recapture (3 reviewed changes) with refreshed manifest/verified digest and AppStream follow-up pin. No app version bump, tag, release, store upload, live privileged action, package install, service change, desktop/tray click, external submission or real malware sample; published `v0.8.5` remains immutable.

- **Release trust hardening: signed Flatpak bundles, signed checksum manifest, one-command verifier, dry-run, reproducibility and AUR readiness (2027-01-01).** The next release cut now expects **25 assets**: the previous 22 plus detached `linux-defender-x86_64.flatpak.asc`, `linux-defender-aarch64.flatpak.asc` and `SHA256SUMS.asc`. Only the two Flatpak bundles gain signatures; Snap and the SBOM remain checksum-only and Flathub stays the Flatpak distribution path. `build-flatpak.yml`/`build-all.yml`/`release.yml` import the release key, sign and verify both bundles, sign and verify `SHA256SUMS.asc`, enforce the 25-asset set, and support a main-only `dry_run=true` release dispatch that runs the full signed build/verification without creating a tag or draft. Added `scripts/verify-release.sh vX.Y.Z` (pinned fingerprint, exact 25 assets, manifest, checksum, detached signature, optional `dpkg-sig`/`rpm`, SBOM JSON and GitHub provenance attestation verification) with positive/negative tests, documented key lifecycle/rotation/revocation in `docs/release/KEY-LIFECYCLE.md`, documented keyless Sigstore/GitHub provenance verification, added a Debian byte-reproducibility comparison (`scripts/verify-reproducible-build.sh debian`, wired into `build-deb.yml`), and added `scripts/check-aur-submission-readiness.py` with mutation tests while keeping the actual AUR submission a documented human-only step. Enabled admin enforcement on `main` branch protection and extended `release-readiness.py --check-ci` to assert required checks, admin enforcement, no force pushes/deletions and conversation resolution. Updated release/signing docs, website/MDX mirrors, script index and guards/tests from 22 to 25. No app version bump, tag, release dispatch, store upload or live privileged action; published `v0.8.5` remains immutable at 20 assets.

- **Ported ClamUI's missing CI workflows and unified Arch/AUR helper recipes (2027-01-01).** Added `mutants.yml` (informational changed-core cargo-mutants run on pull requests, pinned actions, bounded timeout, explicit incomplete-run reporting) and `pr-checks.yml` (Conventional Commits PR title plus DCO sign-off for outside contributors, maintained/Dependabot exemptions, manual dispatch support), both badged and registered in workflow and consistency guards. Consolidated all AUR source recipes under `arch/aur/` (moved without content loss) so Arch packaging lives in one tree, while preserving both the release-helper and AUR source-recipe build modes. Aligned the Arch release helper and AUR source helper on identical package name, description, license, dependency set and installed paths, added the `libgcc` dependency to the AUR helper recipe, regenerated `.SRCINFO`, and added fail-closed `verify_arch_aur_helper_parity` checks with positive/negative tests. Full v0.7.0 release/changelog and upstream Actions/PR/issue recheck confirmed the pinned `d6e60fbf` tree unchanged; docs, parity matrix, ledgers and changelog synced. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable.

- **ClamUI parity through `d6e60fbf` (2027-01-01): first-party Arch privileged-helper packaging, tray lock/standby fix and v0.7.0 review.** Reviewed upstream merged PRs #706 (Arch helper), #701 (config path allowlist), #707 (v0.7.0 release prep), #708 (zbus 5.19.2 / zvariant 5.15.2), #709 (AppImage launch cwd) and #710 (single social preview) plus open tracker items #711–#717. Ported #706 as first-party `arch/PKGBUILD`, helper build script and README, an Arch privileged-helper backend with staged-package/signature/owner verification and tests, and `build-arch.yml` wired into build-all/packages/release. Linux Defender now defines eight build formats; the next release cut carries 22 assets while published `v0.8.5` remains immutable at 20. Ported open #712 so a tray watcher that merely leaves the bus (GNOME lock or standby) no longer reveals a hidden window, while a failed registration still restores it, with regression tests and tray-guide guidance. #701/#708/#709/#710 were verified already mirrored locally, #707 was bookkeeping, and #713–#717 remain upstream Dependabot PRs. Refreshed `parity-lock.json` to `d6e60fbf`, `v0.7.0`, site hashes and trackers (34 issues / 6 pulls); synced docs, website/MDX mirrors, guards and tests; `check-upstream-freshness.py` reports zero drift/errors. No app version bump, tag, release or store upload; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

- **Upstream parity: ClamUI issue #705 (Arch privileged helper) reviewed; tracker refreshed (2026-12-30).** The post-0.8.5 freshness check reported `clamui-issues` moving 34 → 35 open issues (digest `fe2f3392...` → `923e52f4...`) for issue #705 (`Privileged Helper for Arch Linux`). Linux Defender already ships the version-matched Arch helper recipe `arch/aur/linux-defender-privileged-helper/PKGBUILD`, the main `arch/aur/PKGBUILD` `optdepends` entry and setup guidance (`arch/aur/README.md`, `README.md`, installation guide), guarded by `check-packaging-consistency.py`; the recipes remain unsubmitted to the AUR as the documented external account step, so no upstream code port was needed. Refreshed `parity-lock.json` (count 35, reviewed 2026-12-30), dispositioned #705 in `PARITY-MATRIX.md` and synced status/readiness/ledger records; `check-upstream-freshness.py` zero drift/errors. No app version bump, tag, release or store upload; `v0.8.5` remains immutable.

- **Client-neutral AI security assistant: MCP snapshot, guide search, stored docs resources and review prompt (2026-12-30).** The local `linux-defender-assist` MCP server is no longer only a developer utility: any stdio MCP client (Claude Code, Claude Desktop, Codex/ChatGPT, DeepAI Code, or another host) can start it with Bun. Added `ld_security_snapshot` for a secret-free local posture summary (native/Flatpak locations, safe settings allowlist, profile names/counts, quarantine totals/top threat names, privacy-safe scan history summaries, YARA-X state, host ClamAV version and database freshness, and keyring presence booleans via `secret-tool lookup` exit status with stdout discarded); added `ld_knowledge_search` over the shipped guides plus `SECURITY.md` and `ACCESSIBILITY.md`; registered 11 live `linux-defender://docs/` resources and the `ld_security_review` prompt; added server instructions, sanitizer-stripped outputs, and probe coverage for resources/prompts. Documented per-client JSON/TOML setup, timeouts, ask-examples and the read-only/proposal boundary for Claude/ChatGPT/other MCP hosts, while keeping the two existing repo adapters and root `.mcp.json` unchanged. The DeepAI Code pointer files now also name the `linux-defender-assist` server and point to `ai/mcp/README.md`, guarded by the AI wiring check and its test; existing MCP tools retain their names, schemas and behavior (only `ld_online_preflight` now also discards `secret-tool` stdout through ignored stdio). Extended `scripts/check-mcp-tool-parity.py` to require all 11 tools, the prompt and resource prefix across tooling and published guides, and added the `ai-mcp-assistant` cross-layer contract. Verified with `bun run build`, `bun run test`, the full stdio probe (11 tools answered, 4 empty-argument rejections as expected, 11 resources readable, prompt ready), MCP parity, AI wiring, doc links, cross-layer, and full repository gates. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

- **Dependency security fix: fixed zbus/zvariant releases replace the vendored zbus backport (2026-12-30).** Locked `zbus` 5 to 5.19.2 (via the `zbus5` alias shared by `ksni`, `secret-service` 5 and two Tauri plugins), moved the direct desktop `zbus` dependency to patched 6.10+ (resolved 6.11.0) and resolved `zvariant` 5.15.2, covering `RUSTSEC-2026-0724`, `RUSTSEC-2026-0740` and `RUSTSEC-2026-0741`. Removed the obsolete `vendor/zbus-5.19.0` tree and both workspace/fuzz `[patch.crates-io]` path overrides; `Cargo.lock` and `fuzz/Cargo.lock` now resolve the fixed crates.io releases, and `flathub/cargo-sources.json` was regenerated with the pinned generators with no old zbus/zvariant archives. Removed all vulnerability ignores from `.cargo/audit.toml`, `deny.toml`, `osv-scanner.toml` and `fuzz/osv-scanner.toml`; the OSV policy now filters the reviewed informational notices by exact advisory id instead of package-wide overrides for `chrono`, `zbus_names`, `zvariant`, `zvariant_derive` and `proc-macro-error` (only the patched vendored `glib` keeps a scoped package override), so future advisories in those crates stay visible. `scripts/check-build-wiring.py` now guards minimum fixed versions and crates.io sources in both lockfiles, rejects local zbus paths/stale vendor trees and forbids resolved advisory exceptions; `scripts/tests/test_zbus_policy.py` replaces the old backport test; `crates/linux-defender-core/tests/zbus_security.rs`, `SECURITY.md`, the website security guide, CodeQL comment, parity/status/readiness docs and ledgers are synced. Verification: `cargo audit` root/fuzz exit 0 (0 vulnerabilities), pinned OSV-Scanner 2.7.1 reports `No issues found` with no unused-ignore warnings, `check-advisory-policy.py` passes, `zbus_security` 3/3, `check-build-wiring.py` and `test_zbus_policy.py` pass, full workspace tests pass, and `flathub/cargo-sources.json` verifies. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

- **0.8.6 prep: scan coverage diagnostics parity, database status detail, YARA-X skip visibility and Flathub submission bundle (2026-12-29).** Copy/export in `desktop/src/scanOutput.ts` now includes the excluded-rule breakdown, skipped-symlink count, inaccessible-path count and warnings alongside Results; CLI `scan` text/JSON now reports `skipped_count`, `excluded_count`, `skipped_symlink_count`, optional `skipped_files`, `excluded_rules`, `warning_message` and `nonfatal_warnings` with legacy per-target fallbacks, and saved history detail lines keep redacted coverage counts/warnings without raw target paths. YARA-X adds a non-fatal virtual-skip warning in normal scans and `yara scan` prints `Skipped large files`/`Skipped virtual files` in all active locales. The Database page now uses `databaseStatus.ts` for a concise missing/unreadable state with host probe/fallback diagnostics collapsed under **Technical details** while available databases keep their freshness badge/description. Fixed `scripts/update-pot.sh` to preserve source references from both Rust and TypeScript when message ids coincide (removing `msgcat --use-first`; exposed by `scanOutput.ts`), regenerated POT/catalogs (2,152 messages; Japanese draft 1,408/2,152; two new messages translated in all 12 active catalogs), translation review, live docs/MDX mirrors and UI inventory. Prepared a human-owned Flathub `new-pr` bundle under `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` pinned to published `v0.8.5` with generated release manifest, source manifests, checklist, PR draft and checksums; no PR, upload or account action. Recaptured and reviewed `database_view` after the Database status-detail change (the only shipped capture that changed; intended freshness description/badge layout), refreshed `scripts/screenshot-manifest.json` and `screenshots/verified.json`, and re-pinned AppStream in the follow-up pin commit. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

- **Scan engine/location provenance and URL source/engine details (2026-12-29).** Closed the reporting gap from the LinuxSecurity malware-scanning feature review: local `ScanResult` now carries additive `engines` and aggregate `targets` alongside `backend`, Results shows **Engines** and **Scanned locations** (copy/export include them), CLI text prints `Engines:`/`Target:` and JSON reports `backend`/`engines`/`targets`, while saved history keeps only target count/backend suffix and never raw paths. Website URL result cards now show **Checked URL**, **Source** (VirusTotal multi-engine URL reputation analysis versus a urlscan.io submission receipt that is not an antivirus verdict), and expandable VirusTotal engine result/category details; conservative combined-verdict semantics are unchanged. Reviewed the LinuxSecurity article/LMD advice and SourceForge `c-icap`, `shortcutvirusremover` and `linux-secureguard` projects (HTTP 403 challenge, no archive reviewed; none adopted — proxy infrastructure, legacy Windows USB shortcut repair, and privileged automatic IP blocking respectively) in `docs/upstream/EXTERNAL-SCANNERS-REVIEW.md`. Regenerated POT/catalogs (2,151 messages; Japanese draft 1,409/2,151), translation review and doc map (242 documents). Recaptured and reviewed `results_view` (engine/location provenance panel), refreshed `scripts/screenshot-manifest.json` and `screenshots/verified.json`, and re-pinned AppStream in the follow-up pin commit. No app version bump, tag, release or store upload; `v0.8.5` remains immutable.

- Ported ClamUI through `6a759970` (PR #704): `scripts/check-nix-yarn-hash.sh` now verifies the Nix `fetchYarnDeps` hash against `desktop/yarn.lock` from the pinned nixpkgs, `nix.yml` runs that check, verifies a dispatched `expected_sha`, and covers the script in both path filters, while `dependabot-refresh.yml` dispatches `nix.yml` whenever the lockfile changes. Refreshed `parity-lock.json` and the pin guard to `6a759970`, reviewed the issue #564 Yarn-hash comment and PR #701 merge-head `e5bdd44a` (9 changed-file blobs byte-identical to reviewed `f39a4dd2`), dispositioned all 34 open ClamUI issues and the one open PR, and added fail-closed repo-consistency/workflow guards with mutation tests. A later same-day recheck confirmed upstream head/trackers unchanged and PR #701 Actions all passing except its upstream Tauri desktop build job cancelled during native dependency installation; no new port was needed. No app version bump, tag or release; published `v0.8.5` remains immutable.

### Fixed

- **Quarantine sidecar-lock regression test stabilized and CodeQL cold-runner timeout hardened (2027-01-02, PR #85).** The exact-tip main `Test` run `53229312145` failed only the Debian 12 `quarantine::tests::open_connections_keep_their_shared_memory_lock_and_private_database_modes` assertion (`opening another connection dropped the live shared-memory lock`) while the same tree passed PR and repeated local runs. The test now holds an explicit `BEGIN IMMEDIATE` write transaction on the first connection while opening the second, so SQLite must keep its `-shm` POSIX lock until `COMMIT`; it polls `/proc/locks` briefly, still checks all private modes, commits, and reads the probe row. Mutation proof removing the already-private sidecar skip still failed with the original message. PR #85's first check run also hit CodeQL analyze's 30-minute job cap after cold-runner native dependency setup took 17.5 minutes; raised `.github/workflows/codeql.yml` analyze timeout to 60 minutes and added a fail-closed timeout guard in `scripts/check-workflows.py` with a mutation test in `scripts/tests/test_workflow_triggers.py`. Production `secure_database_files()` behavior is unchanged; no app, packaging, catalog or version change, no tag/release/draft/store upload, and published `v0.8.5` remains immutable at 20 assets.

- **Consistency Audit timeout cancellation fixed (2027-01-02).** The first main-push audit on `f704c8fe` (run `53221840077`) was cancelled at 30m0s by the job timeout after slow cold-runner setup and external-link checks, not by a code failure; the other 14 exact-tip main workflows were green (including Packages' eight formats) and local `audit-consistency.sh` passed `AUDIT OK`. In follow-up PR #84, raised `.github/workflows/consistency.yml`'s full-audit timeout from 30 to 60 minutes and made the explicit gettext verification skip its redundant `apt-get update`/install when the native-dependency step already provided all tools (that repeated apt run took over six minutes). Added a fail-closed timeout lower-bound guard in `scripts/check-workflows.py` with a mutation test in `scripts/tests/test_workflow_triggers.py`. No app, packaging or version change; no release/tag/draft/store upload; published `v0.8.5` remains immutable at 20 assets.

- **Post-push advisory fix: zbus 5.19.3/6.12.0 and ws 8.23.4 (2027-01-01).** The first exact-tip OSV Scan run after the d6e60fbf sync flagged newly published advisories: `RUSTSEC-2026-0752` (zbus service object-tree deadlock) against zbus 5.19.2/6.11.0, and npm `ws` advisories against 8.23.1/8.23.2. Updated workspace/fuzz locks to zbus 5.19.3 (and zbus_macros) and zbus 6.12.0 (with zbus_macros/zbus_utils), raised the declared floors and build-wiring guards/tests to the fixed releases, updated desktop/website locks and the desktop Yarn export to ws 8.23.4, regenerated `flathub/cargo-sources.json`/`bun-sources.json` and `dependencies.txt`, and refreshed the security/policy docs. `cargo audit`, `check-build-wiring.py`, `test_zbus_policy.py`, `check-advisory-policy.py`, `check-dependencies-inventory.py` and workspace tests pass.

- **POT freshness check: deterministic multi-source header merge (2026-12-30).** `scripts/update-pot.sh` now aligns the Rust and TypeScript template `POT-Creation-Date` headers before `msgcat` merges them, so a second-boundary timestamp difference can no longer insert `#-#-#-#-#` conflict lines into the header `msgstr` (the cause of intermittent false "POT is stale" failures during full audits). The check also uses `--no-wrap` for version-independent normalization, prints the normalized diff on a real mismatch, and fails closed on any remaining conflict marker; `scripts/tests/test_update_all.py` guards the ordering, and `scripts/update-pot.sh --check` passes.

- **CodeQL #901: handle-based doc reads in MCP knowledge search (2026-12-30).** `ld_knowledge_search` now opens each candidate document once and performs the size/regular-file check and UTF-8 read on that same handle instead of a separate `stat` then `readFile`, removing the `js/file-system-race` alert while keeping the 512 KiB cap, unreadable-file skip and symlink/path guards. Verified with Bun build/tests plus the full audit and green CI re-run.

- **Post-0.8.5 full verification audit: truthful YARA-X provenance, legacy CLI fallback and record repairs (2026-12-29).** `run_yara_pass()` now returns without starting a pass when there are no files to examine, and claims `yara-x` only after `yara_x::scan_files` actually scanned at least one file (`outcome.scanned > 0`), so empty or unreadable targets no longer list an engine that checked nothing. YARA-X still follows ClamAV on manual and device scans for every ClamAV backend, including daemon, while scheduled scans remain ClamAV-only; the scan-backends reference and MDX mirror now state that boundary instead of claiming daemon scans skip YARA-X. CLI JSON engine extraction moved into `scan_output_engines()`, which preserves current direct engine lists and falls back to ordered unique per-target engines and finally `["clamav"]` for missing, empty or blank legacy lists, matching the text output and desktop provenance helper; a new unit test covers legacy, empty, blank, per-target and modern shapes. Fixed the orphaned `docs/translations/README.md` sentence and refreshed stale `screenshots/verified.json` `ui_commit` metadata without changing the visual-source digest. Extended `scripts/check-yara-boundary.py` and its self-tests to fail closed on the old daemon-skip claim, missing manual-backend wording and early engine claiming, with mutation tests. Added daemon-with-YARA and empty-target provenance integration tests. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

- Ported Lazaret `318b7a09`'s quarantine SQLite sidecar-lock hardening into `quarantine.rs`: `secure_database_files()` now inspects `symlink_metadata` first, refuses symlinks and other non-regular files, skips already-private `0600` sidecars without opening them, opens non-private files with `O_NOFOLLOW`, checks `(dev, ino)` identity and then applies `fchmod(DB_MODE)`, with post-connection re-entry removed. Regression tests `open_connections_keep_their_shared_memory_lock_and_private_database_modes` and `sidecar_permissions_are_tightened_and_symlinks_are_refused_before_open` cover the live `-shm` POSIX lock, private modes, permission tightening and symlink refusal; mutation testing against the old post-open open/close confirmed the lock test catches the WAL/SIGBUS regression. Also pinned the release-less `wvhulle/lazaret` GitHub mirror in `parity-lock.json` at `b3827bedab04940958e36d290a0a17bfb7493191`, guarded the source/commit/release-less state in `check-repo-consistency.py` with two mutation tests, documented Codeberg as source of record and GitHub as mirror in `REPOSITORIES.md`/`FRESHNESS.md`, and dispositioned all 32 `9829dde..b3827bed` commits in `PARITY-MATRIX.md` (Nix ClamAV defaults and package source filtering already covered; no other safe port; Nix/Diesel/zbus/admin-panel changes not adopted). No app version bump, tag, release or store upload; published `v0.8.5` remains immutable.

## [0.8.5] - 2026-12-29

### Changed

- Published `v0.8.5` as the latest GitHub release: `sign-release-tag.yml` run
  `52457020248` signed annotated tag object
  `8160002c5cb723a81d5c0d8bfa929b8c68e14bf0` at commit
  `0647850d6c4b37b94d25a186659c0107fa589967`, and the explicitly dispatched
  `release.yml` run `52457501147` built the 20-asset set and published it at
  `2026-12-29T05:54:22Z`. Verification passed exact asset names/sizes,
  `SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
  helper packages, embedded `_gpgbuilder` clearsignatures plus member
  MD5/SHA-1/size checks and control metadata/payload ELF architectures for all
  four DEBs, Flatpak import/metadata plus matching ELF architectures for both
  bundles, Snap metadata/classic confinement/ELF architecture for both
  architectures, RPM helper payload ELF architecture, AppImage zsync
  SHA-1/length, the x86_64 AppImage `--version` smoke
  (`linux-defender 0.8.5`), the CycloneDX 1.7 SBOM (759 components),
  build-provenance attestations for all 20 assets, and release body equality
  with `RELEASE_NOTES.md` minus the title. AUR recipes were re-pinned in commit
  `e4fc3a93` (`chore(aur): pin 0.8.5 source archive`) to tag commit `0647850d`
  and archive SHA-256
  `bb8cf6f3f793dddd2a59cd7b1a76333adc41b8a805121d703a47e303fa9a06e1`
  (`python3 scripts/check-packaging-consistency.py` OK across seven formats),
  and `deploy-website.yml` run `52462631251` deployed the site (its configured
  IndexNow notification returned HTTP 200) with verified live `v0.8.5` home,
  docs, installation, download, FAQ, signing, release-notes, blog, blog cover
  and RSS surfaces at `2026-12-29T06:16:04Z`. All push workflows on `0647850d`
  and `e4fc3a93` completed green; `v0.8.4` remains immutable at `fa695824`, and
  no Flathub/Snap/AUR store submission, live privileged/Polkit action, real
  package install, service change, desktop pointer/tray click or real malware
  sample was run.
- **0.8.5 release preparation: security hardening, ClamUI parity sync, version truth and docs regeneration.** Bumped every live version surface to 0.8.5 (`Cargo.toml`, `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/tauri.conf.json`, `desktop/package.json`, `ai/mcp/linux-defender-assist/package.json`, `ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`, `website/src/content/latest-release.ts`, `website/src/layouts/Base.astro`, both AUR `PKGBUILD`/`.SRCINFO` recipes, AppStream metainfo, and own workspace entries in `Cargo.lock`/`fuzz/Cargo.lock`, leaving third-party `yoke`/`zopf` 0.8.4 entries untouched). Wrote `docs/release/NOTES-0.8.5.md`, rewrote `RELEASE_NOTES.md` and `flathub/RELEASE_NOTES.md`, added `website/src/assets/blog/linux-defender-0-8-5.svg` and the release post `website/src/content/docs/blog/2026-12-29-linux-defender-0-8-5.md`, listed it first on the release-notes page, added the AppStream 0.8.5 entry, refreshed docs/README/MDX/website release claims, and kept historical 0.8.4/0.8.3 records intact. Added the 0.8.5 stale/release guards, active MCP version read from `package.json` with no hard-coded semver, active harness version guard, and old/new Flatpak cleanup guidance guard across README/Flathub README/installation/FAQ/troubleshooting and MDX mirrors. Boundary unchanged: no tag, release, store upload, live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission or real malware sample was created or run.
- **Post-push ClamUI refresh: PR #703 merged as `c725ffed`, PR #701 rebased at `f39a4dd2`, CodeQL #899/#900 test cleanup, pin/trackers refreshed.** ClamUI `master` advanced `33ee6e02` → `c725ffedf7cca642865894d0cd4249518c193efd` (PR #703, `fix(nix): update the Yarn dependency hash`, one line in `nix/package.nix`); open pulls stayed at 1 but moved digest `035277dd...` → `57adf93da24a26b136dd2698882959614a2da6937606ee0c37aae39bd5823785` because PR #701 was rebased onto `33ee6e02` at head `f39a4dd2a915899a4bac29b6dac71441fdb311ab` (5 commits, 9 files, closes #694); open issues stayed 34 / `f2d4c364...`; release `v0.6.2`, site and skill pins unchanged. Reviewed PR #703: upstream `desktop/yarn.lock` sha256 `816717a7...` differs from local `ade3a047...`, and local `nix/package.nix` hash `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=` was already verified by green Nix workflow runs `52393472272`/`52398238756`; no local hash change. Reviewed rebased PR #701: the same config allowlist/symlink/saved-target/NUL/Flatpak/settings/picker/target-UTF-8 changes are already mirrored locally including `/usr/local/etc/freshclam.conf`; no code change. Fixed CodeQL alerts #899/#900 (`rust/non-https-url` at `virustotal.rs:749/750`) by refactoring only the origin regression test: the plain-HTTP scheme is assembled at runtime and checked through `url_origin`/`prepare` instead of passing a literal HTTP URL to `ReqwestTransport::execute`; foreign HTTPS hosts, custom ports and invalid URLs still exercise `execute`, and production `ensure_origin` guards are unchanged. Refreshed `parity-lock.json` and the pin guard to commit `c725ffed`, pulls count 1 / digest `57adf93d...`, and synced parity/status/readiness/ledger docs. Version remained 0.8.4 at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary unchanged.
- **Post-0.8.4 final ClamUI parity refresh: PR #700, PR #693 and PR #699 merged, final #701 review, transport origin guard, config-location/lossless-target parity, translations ported and tracker/pin refresh.** ClamUI `master` advanced `f00192e7` → `b6970f42` (PR #700, closing #695) → `95945a57` (PR #693 merged) → `33ee6e02` (PR #699 merged, closing #696); open issues moved 36 → 35 (`2c936dec...`) → 34 (`f2d4c364...`) and open pulls 4 → 3 (`933c24e8...`) → 2 (`79fa0579...`) → 1 (`035277dd...`), leaving only PR #701. Reviewed the merged #700 allowlist/canonical-spelling change against Linux Defender's stronger directory-only app-owned/native-selected/startup-YARA `open_path` boundary. Reviewed final PR #699 head `8cb0e2a2` (and verified the merged `33ee6e02` files byte-identical to that head) and ported its fixed-origin transport guard into `ReqwestTransport`: `VT_ORIGIN` is enforced in both `prepare` (before any proxy lookup/quota) and `execute` (before key attachment), with regression tests; the exact HTTPS/upload-path rules and explicit same-origin test constructors remain. Reviewed final PR #701 head `16790c76` (same non-PO patch as `3a56ad36` plus final commit storing a target only when exact UTF-8; local `save` already uses `Path::to_str()` and omits non-UTF-8 targets) and added `/usr/local/etc/freshclam.conf` to the known ClamAV config locations in `host.rs` and the config allowlist test; local retains all symlink/saved-target/NUL/Flatpak/settings guards. Reviewed PR #693 (merged as `95945a57`; all 13 merged PO files verified identical to reviewed head `3aab4405`) and ported 693 matching translation improvements across 13 locale catalogs while preserving local headers (`tr: n > 1`), attribution, complete 2,140-message catalogs and the Japanese draft (now 1,409/2,140); regenerated `po/TRANSLATION-REVIEW.md`; did not import upstream Weblate metadata or failing DCO commits. Refreshed `parity-lock.json` to commit `33ee6e02`, the pin guard, parity matrix, status, readiness, ledger and translation docs. Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary unchanged.

- **Post-0.8.4 upstream follow-up: ClamUI PR #698 and PR #702 merged, PRs #699–#701 reviewed, config core allowlist, upload query and open_path hardening, blog port.** The post-push freshness check saw ClamUI `master` advance `72dd8ab4` → `edbc6b0f` (PR #698 merged, closing #697), open issues move 37 → 36 (final digest `1fe7c384...`) and open pulls 2 → 5 (`b096bb51...`) after PRs #699, #700, #701 and #702; a later same-day check saw `master` advance to `f00192e7` when PR #702 merged (9 files / 340 additions / 22 deletions) and open pulls return to 4 (`a4ddf41e...`) with #693, #699, #700 and #701 open. Reviewed all: PR #698's 4-character mask remains not imported because local `mask_api_key` exposes zero key characters (full bullets); PR #699 (`keep large-file uploads on the VirusTotal origin`) and PR #700 (`only open ClamUI's own folders and files with open_path`) were already covered by local hardening; new PR #701 (`only accept ClamAV config paths ClamUI knows or the user picked`, latest head `f08683db`) was ported into core config actions with a known/configured/session-chosen normalized `.conf` allowlist, symlink-target validation, saved target keys captured at check time so stored symlinks only remain usable where they led when saved (non-UTF-8 targets store null), Flatpak host `readlink -fz --` with NUL-terminated parsing, path-free detect, capped remembered choices from the native dialog, unreadable stored-path responses, target-key settings protection and the `clamavConfig` picker alias with translated config title. PR #702 (`docs(blog): add posts on scan targets and on-access scanning`) was reviewed while open and, after it merged as `f00192e7`, rebranded and ported to Linux Defender: added `2026-12-28-what-to-scan-on-a-linux-desktop.md` and `2026-12-28-real-time-protection-on-linux-clamonacc.md` with new local Guardian SVG covers and local links/behavior verified, added the on-access `--log`/silent/performance correction to the local `2026-12-11-how-clamav-works-on-your-desktop.md` post, and flattened all 12 local blog SVG covers to a flat Guardian background matching upstream's flat-cover direction. Also made the YARA CLI invalid-argument test feature-aware so the standalone core test suite passes with and without the `yara` feature, and added both new posts to the website axe matrix (38 light/dark page runs over the 57-page build). Refreshed deployed-site fingerprints in `parity-lock.json`: `clamui-blog` (`9ad1c7fa...`) and `clamui-docs-sitemap` (`c27a5d57...`) moved when PR #702's two posts appeared; both were checked against the port. Added upload-URL query-string rejection and same-origin test upload path enforcement; normalized `open_path` before metadata/open so a trailing slash cannot follow a final symlink, with a regression test; refreshed `parity-lock.json` and synced parity matrix, status, readiness, architecture docs and ledger. Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary unchanged.
- **Post-0.8.4 security parity: ClamUI issues #694–#697 hardened and PR #698 reviewed.** Upstream trackers moved `clamui-issues` 33 → 37 and `clamui-pulls` 1 → 2 at pinned `72dd8ab4`; `parity-lock.json` records both digests and dispositions. Hardened native boundaries: config path grants are now separate from general native-selection grants (`config.load`/`save`/`apply`/`read_authorized`/`needs_elevation` require a regular `.conf` selected for the `config` purpose or a detected/loaded trusted config path, and cannot be authorized by scan/VT/profile grants; `choose_paths` validates purpose and rejects directory/multiple config selections); `open_path` only opens directories inside app-owned config/data roots, exact native-selected session directories, or the startup on-disk configured YARA rules folder (rejecting files, final symlinks and outside paths); VirusTotal production clients require HTTPS `www.virustotal.com` on the default port with no userinfo/fragment and `/_ah/upload/` path for large uploads, keyed requests require exact `/api/v3/`, and test HTTP uploads require the explicit `with_test_transport*` constructors. Local `mask_api_key` already returns `••••••••` for every configured key with zero characters shown; PR #698's 4-character mask was reviewed and not imported, with an empty-key regression assertion added. Tests: runtime 81, VirusTotal integration 18 and URL-rule unit tests; `check-upstream-freshness.py` zero drift/errors; full clean-tree gates rerun. Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary unchanged.
- **Post-0.8.4 maintenance: ClamUI PR #693 review, issue #76 closure and per-locale plural-header guard.** Reviewed upstream ClamUI PR #693 (`chore(l10n): update translations`, head `4561c51f` at pin `72dd8ab4`) and kept it unimported: its `po/tr.po` diff resets Weblate metadata, changes Turkish `Plural-Forms` from `n > 1` to `n != 1`, and adds zero translated messages. The fork keeps the complete 2,140/2,140 reviewed Turkish catalog with attribution, refreshes `parity-lock.json` to `clamui-pulls` count 1 / digest `8bd6fb9673663a65d5a54337b0c50b5a9779822498ae229b8a04063712f04852`, and reports zero freshness drift or fetch errors. `scripts/check-po-plurals.ts` now enforces each locale's documented plural header (including Turkish `n > 1`) from `scripts/check-translations.sh`, with unit and end-to-end rejection coverage in `scripts/tests/check-translations.test.ts`. Manual Upstream Freshness run `52339740807` on `77226b84` closed issue #76 at `2026-12-28T16:44:14Z` with the clean-run comment; `883cd1f6` recorded the closure.

### Fixed

- **Published release state reconciled and stale-wording guard widened for candidate 0.8.5.** Normalized pre-publication claims now that `v0.8.4` is published (`v0.8.4` tag object `7d42fb34`, commit `fa695824`, 20 assets, AUR re-pin `5615b26c`) across `CHANGELOG.md`, `RELEASING.md`, `docs/release/NOTES-0.8.4.md`, `docs/release/STORES.md`, `docs/release/READINESS.md`, `docs/clamui-fork/{STATUS,PARITY-MATRIX}.md`, and the website development guide; historical dated checkpoints use past-tense snapshot wording instead of present-tense contradictions. Moved the PR #693 ledger section to the newest-first top of `docs/ledger/HISTORY.md`, repaired the dangling closed-records rows in `docs/ledger/REQUESTS.md`, and recorded the plural-header guard in the `parity-lock.json` note. `scripts/check-stale-phrases.py` now normalizes wrapped whitespace across lines and rejects 19 additional stale release-state claims, with unit coverage for wrapped matches and every new pattern. No application, catalog, packaging, version or release-asset change; `v0.8.4` was the latest published release at that checkpoint and no `v0.8.5` tag or release was created then. Boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample was run.

## [0.8.4] - 2026-12-26

### Changed

- Published `v0.8.4` as the latest GitHub release: `sign-release-tag.yml` run
  `52278880800` signed annotated tag object
  `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab` at commit
  `fa6958240f76f908df7d429169a3bbd41659d311`, and the explicitly dispatched
  `release.yml` run `52278991992` built the 20-asset set and published it at
  `2026-12-28T11:19:34Z`. Verification passed exact asset names/sizes,
  `SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
  helper packages, embedded `_gpgbuilder` clearsignatures plus member
  MD5/SHA-1/size checks and control metadata for all four DEBs, Flatpak
  import/metadata plus ELF architecture for both bundles, Snap metadata/ELF
  architecture, AppImage zsync SHA-1/length, the x86_64 AppImage `--version`
  smoke (`linux-defender 0.8.4`), the CycloneDX 1.7 SBOM (759 components),
  build-provenance attestations for all 20 assets, and release body equality
  with `RELEASE_NOTES.md` minus the title. AUR recipes were re-pinned in commit
  `5615b26c` (`chore(aur): pin 0.8.4 source archive`) to tag commit `fa695824`
  and archive SHA-256
  `72c454505f6c716e0934eaef0cd0622ecfc7c4a74f452540e465a6a6b4346c7e`
  (`python3 scripts/check-packaging-consistency.py` OK across seven formats),
  and `deploy-website.yml` run `52286441960` deployed the site with verified
  live `v0.8.4` home, docs, installation, download, FAQ, signing,
  release-notes, blog and RSS surfaces. All push workflows on `fa695824` and
  `5615b26c` completed green. External store channels remain unsubmitted, and
  no live privileged/Polkit action, real package install, service change,
  desktop pointer/tray click, external submission, store upload or real
  malware sample was run.
- **Release blog posts now share one guarded template.** Normalized the 0.7.5 through 0.8.4 release posts to identical Upgrading and Verify blocks and paragraph order, added the missing format-signing guidance and store-status paragraph, refreshed the 0.8.4 post with the zbus advisory backport, explainable chkrootkit findings, Turkish catalog wiring and accessibility statement, and extended `scripts/check-release-blog.py` plus mutation tests to fail on shared-block or verification-order drift.
- **Failed custom signature updates now offer a direct jump to the failing database settings row.** Ported upstream ClamUI #306's failed-feed affordance additively: `crates/linux-defender-core/src/updater.rs` exposes an abort-gated `failed_custom_source` with a safe URL origin (no credentials, paths or query tokens), the SHA-256 fingerprint of the effective source, and an optional matched HTTP status; the localized error names only the origin. `Database.tsx` validates the field and shows a warning with permanent-unavailable (404/410) versus retry guidance and **Open database settings**; `App.tsx` and `Preferences.tsx` route the fingerprint to **Preferences → Database → Custom Signature Databases**; `ConfigPreferences.tsx` resolves FreshClam quoted values, hashes candidates with WebCrypto SHA-256, reveals a failed URLhaus/provider row hidden by **Suggested**, highlights it with `<mark>` and scrolls it into view without exposing the API key. Four new strings are translated in all shipped catalogs (2,140 messages; Japanese draft 1,402/2,140). Hardened after review: dispatch now redacts before localization so the safe origin survives live IPC replies; `freshclamStringValue` mirrors ClamAV optparser inline-comment/trailing-space rules; quoted URLhaus/provider values cannot bypass masking, provider hiding or deduplication; move up/down swaps only visible neighbors; and the failed row receives focus (`tabIndex=-1`, `aria-current`, focus outline) after the jump, retrying until the row is focusable instead of latching a hidden-category attempt. Guarded by round-trip Rust tests, Bun parser/provider/list helper tests, four Playwright flows and fail-closed repo-consistency checks. Shipped in `v0.8.4`; boundary unchanged.
- **ClamUI Turkish translation, dependency and action refresh (2026-12-27, updated 2026-12-28, pin `72dd8ab4`).** Reviewed ClamUI `master` through `72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (`v0.6.2`, 33 open issues, 0 open PRs) and ported the merged work since `20cba0c9`: #686 Turkish translation (`5ca99d9a`) completed as a reviewed 2,140/2,140-message fork catalog (2,136 at the Turkish port plus the four failed-source strings; `po/tr.po`, 0 fuzzy, 0 untranslated) with `tr` wiring in `po/LINGUAS`, the language picker, date format, config/MCP assistant, docs/MDX mirrors, skills, guards and tests; #680 website `es-toolkit` override plus a strengthened TypeScript 7 Dependabot ignore (keeping `domutils` 4.1.2); #676 website `@lhci/cli` 0.18.0 and Playwright 1.66.1; #681 desktop `@babel/parser` 8.1.9 with TypeScript 7.1.2 already current and `flathub/bun-sources.json` refreshed; #677 a11y Playwright 1.66.1 with tracked `desktop/a11y/bun.lock`; #690 zbus advisory ignore superseded by the patched vendored zbus 5.19.0, direct zbus 6.9.0 and aligned `.cargo/audit.toml`; and #691 action pins `taiki-e/install-action` v2.91.5 and `softprops/action-gh-release` v3.1.0 (harden-runner is not used here). PR #689's dependency update (libc 0.2.192 and zip 9.10.0 proposed) was ported ahead of merge as libc 0.2.192 and the resolved newer patch zip 9.10.1 with minimal `Cargo.lock`/`fuzz/Cargo.lock` updates, regenerated `flathub/cargo-sources.json` and refreshed `dependencies.txt`, then merged as `72dd8ab4` after advancing through `8f593800` with matching lockfile/Flatpak source results. #692 closed unmerged (untranslated 0/1,537 Weblate skeleton) and was not imported. A follow-up 2026-12-28 review saw #682 merge as `ff71a83a`; its Dependabot push-triggered refresh workflow was ported and hardened for `main` with one serialized concurrency group fixing the push/manual race noted in upstream review, Dependabot sender/head/eligible-file checks, safe skip for unrelated updates and a publish gate. `parity-lock.json` pins ClamUI at `72dd8ab4`, changelog `395cfe28...`, issues 33 / `36fc827a...` and pulls 0 / `4f53cda1...` (reviewed 2026-12-28); `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`, `docs/release/{READINESS,NOTES-0.8.4}.md`, `docs/ledger/{HISTORY,REQUESTS}.md`, `RELEASE_NOTES.md` and `CHANGELOG.md` are synced. `check-upstream-freshness.py` reports zero drift/errors; translation/POT/cross-layer/nothing-lost/review, dependency-inventory, action/workflow guards and full `check-all.sh` rerun; this work shipped in `v0.8.4`; boundary unchanged.
- **Accessibility statement stays linked and guarded across repo, app docs and website.** Verified ClamUI at the reviewed `20cba0c9aa6c9d0aeea227861daaeff66af808fc` pin: the referenced Actions run `52096300244` is the successful CodeQL check for PR #688, all 8 open PRs (#676/#677/#678/#680/#681/#682/#684/#686), 34 open issues, `v0.6.2` release and default-branch workflows are unchanged and remain dispositioned in `docs/clamui-fork/PARITY-MATRIX.md`; the historical upstream security advisories apply only to old 0.1.x versions and need no port. Root `ACCESSIBILITY.md` (adapted from merged PR #687) is now linked from `CONTRIBUTING.md` and the website development guide in addition to README, docs README and website README. `scripts/check-website-a11y.py` now fails closed when the statement disappears, loses a real command/workflow/exemption/reporting link, gains upstream-only text, or drops from any of those five guide links; `scripts/tests/test_website_a11y.py` covers the new failure modes. No app, catalog, packaging, screenshot or tool pin changed; this verification shipped in `v0.8.4`.
- Prepared the 0.8.4 release across every live version surface, website docs and MDX mirrors, AppStream, changelog, `RELEASE_NOTES.md`, `flathub/RELEASE_NOTES.md`, AUR metadata, `docs/release/NOTES-0.8.4.md`, the release blog post `website/src/content/docs/blog/2026-12-26-linux-defender-0-8-4.md` and local SVG cover. Updated `docs/release/STORES.md` with the current human-owned Flathub `new-pr` procedure, documented the Flatpak sandbox data migration in the release notes and website installation/FAQ guides, closed `[0.8.4] - 2026-12-26` in `CHANGELOG.md` with an empty `[Unreleased]`, and initially kept the AUR source commit/checksum pinned to immutable `v0.8.3` until post-release `scripts/pin-aur-release.py v0.8.4`. The release-prep commit itself created no `v0.8.4` tag and did not publish a release; publication followed separately on 2026-12-28 through the reviewed signed-tag workflow and draft verification.
- **The public application ID is now Flathub-compliant: `io.github.linux_defender.linux-defender`.** Every live identity surface moved from the retired `io.github.linuxdefender.linuxdefender` ID: desktop entries, AppStream metadata, icons, Polkit policy and action ID (`io.github.linux_defender.linux-defender.apply-preferences`), native and sandbox file-manager integrations, Tauri/window identity (the Tauri config carries the Tauri-valid build identifier `io.github.linux-defender.linux-defender` because Tauri rejects underscores, and runtime startup overrides it with the canonical Flathub ID), AppImage/DEB/RPM/Snap/Flatpak/AUR/Nix recipes, MCP assistant paths, scripts, active docs/guides and the website. The new ID maps to the repository under Flathub's GitHub code-hosting rule (`https://github.com/linux-defender/linux-defender`). `clamui` upgrade aliases, the protocol-v4 staging path, helper binary path and native `~/.config/linux-defender` / `~/.local/share/linux-defender` data are unchanged; the old Flatpak sandbox used `~/.var/app/io.github.linuxdefender.linuxdefender`, so after installing the renamed bundle copy its `config/` and `data/` into `~/.var/app/io.github.linux_defender.linux-defender/` before launch (documented in `REBRAND.md`), and the matching host helper upgrade replaces the old policy file. Historical records keep the old ID where it describes prior releases. `scripts/check-repo-consistency.py` now pins the Flathub GitHub mapping, pins the policy action/icon to the app ID, and fails if the retired ID appears in an active file outside the documented historical/migration records; both Flatpak manifests now also install `LICENSE` under `/app/share/licenses/io.github.linux_defender.linux-defender/`, guarded by `check-packaging-license.py`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample was run.
- **AppImage scheduled scans bind to the persistent image path instead of a transient mount.** A live v0.8.3 Preferences -> Scheduled test exposed that `AppRun` overwrote `APPIMAGE` with `/tmp/.mount_*/AppRun`, so the generated systemd unit pointed at a vanished mount. `appimage/build-appimage.sh` now preserves the runtime `APPIMAGE` and falls back to absolute `ARGV0`/`$HERE/AppRun` only when absent; `scheduler.rs` selects a persistent APPIMAGE/ARGV0 launcher and rejects `/tmp`/runtime-dir mounts in both scheduling and rebind. Guarded by scheduler tests (10/10), `scripts/tests/test_fleet2_fixes.py` (5/5), the `appimage-persistent-launcher` support-parity contract and a generated-AppRun shell probe. Published `v0.8.3` stays immutable; the fix is on `main` for the next patch.
- **Live boundary verification (2026-12-26 owner-requested one-off session).** The real AppImage GUI exercised pointer navigation, Audit -> Run rkhunter through a real root `pkexec` session, Scheduled enable/disable systemd user units, and one confirmed Website URL submission to both keyring services (`https://example.com/`: VirusTotal clean `0/93`; urlscan.io private UUID `01a2b506-9d9b-777c-b6d3-7457a90dac13`). An isolated Flatpak user install/run/uninstall of `linux-defender 0.8.3` passed, `scripts/verify-tray-session.sh` passed its live SNI/DBusMenu click probe, EICAR scanned/quarantined/list/restored/deleted cleanly, and aarch64 AppImage/DEB/Snap binaries printed `linux-defender 0.8.3` under `qemu-aarch64-static`. Still human/account-only: real malware samples in an isolated VM, Flathub/Snap/AUR uploads (no accounts/SSH configured), native ARM hardware/binfmt, interactive Polkit prompt cancel/approve, portal/panel-icon pointer clicks and native-speaker translation review. `v0.8.1` remains immutable at `4a78a388...`; `v0.8.3` was latest published at the time of that session.
- Reviewed the post-publish ClamUI freshness drift: `master` advanced `99984e98` → `b0844db8` (merged Dependabot action bumps already pinned at those exact SHAs here) and the open pull tracker refreshed to #676/#677/#678/#680/#681/#682. #680's website `domutils`/`es-toolkit` protections and TypeScript 7 ignore are already covered (`bun audit` zero vulnerabilities), #681 desktop TypeScript 7.1.2 is already resolved, #682 remains open/unmerged so the explicit Dependabot refresh workflow stays deliberate, and #676/#677/#678 dev/toolchain bumps stay on cadence. `parity-lock.json` now pins `b0844db8` and tracker digest `9f4e9fbd...` (reviewed 2026-12-26), with parity matrix/status, signing guide and MDX mirror, readiness and ledgers synced; `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; boundary unchanged.
- Reviewed the pre-release ClamUI tracker refresh from six to seven open PRs at the same `b0844db8` head, `v0.6.2` release and 33 open issues: new PR #683 (`docs: match the notification and audit button labels`) corrects the scan notification wording to click the notification or its **Open** action and fixes **Refresh audit** capitalization. Ported those documentation corrections to the scanning and security-audit website guides plus their MDX mirrors; `parity-lock.json` now records count 7 / digest `841016d1...` (reviewed 2026-12-27), and `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; boundary unchanged.
- Reviewed the pre-release ClamUI tracker refresh at the same `v0.6.2` release: upstream merged PR #683 as `f5d34844` (its notification/audit label corrections were already ported) and PR #684's head advanced to `900c2a76`, leaving seven open PRs. New PR #684 (`chore(l10n): update translations`) adds `tr` to `LINGUAS` and a Weblate-generated `po/tr.po` with 0 of 1,537 messages translated. **Not imported:** this fork has no hosted Weblate and ships only complete reviewed catalogs plus the tracked Japanese draft, so an empty Turkish skeleton would add dead weight with no translated UI; revisit when upstream Turkish has real translations. A later post-push check saw open issue #685 (`Turkish translate`) move the issue tracker 33 → 34 with a `clamui-tr.zip` attachment containing a Poedit `tr.po` (1,537 translated messages), `tr.tbx`, `tr.mo` and `clamui.pot`, inspected safely as text and **not imported** because this fork has no reviewed Turkish catalog and does not merge unreviewed issue attachments. PRs #680/#681/#682 then merged `master` into their branches (heads `2f8006a2`/`6242f818`/`53b6bb38`) with reviewed diffs otherwise unchanged. `parity-lock.json` now pins `f5d34844` and records seven open PRs / digest `352b300a...` and 34 open issues / digest `be55d4f0...` (reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; boundary unchanged.
- Reviewed the next pre-release ClamUI tracker refresh: `clamui-pulls` moved 7 → 9 and `clamui-issues` changed digest at the same count 34, with the `f5d34844` head, `v0.6.2` release and all other pins unchanged. Issue #685 only advanced its `updatedAt` (body/attachment unchanged, no new comments); PR #686 links `Closes #685`. New PR #686 (`feat(i18n): add Turkish translation`, head `af85db99`) adds upstream `po/tr.po` with 1,537 translated messages and `tr` language wiring, but is open/unmerged and `msgmerge` against Linux Defender's then-2,136-message catalog leaves 1,282 translated, 440 fuzzy and 414 untranslated entries; **not imported at that point** (later merged and ported in the 2026-12-27 refresh above). While reviewing, upstream merged PR #687 (`docs: add an accessibility statement`) as `862ede28` (leaving eight open PRs) and PR #684 advanced to `db985420` (still 0/1,537); **ported and adapted** the merged accessibility statement as root `ACCESSIBILITY.md` with Linux Defender's real desktop/website axe commands, CI triggers, exemptions, WebKitGTK/Chromium boundary, local limitations and GitHub reporting, added a website README accessibility section plus README/docs links, and regenerated `docs/DOC-MAP.md` (237 documents). #680/#681/#682 heads unchanged. `parity-lock.json` pins `862ede28` and records eight open PRs / digest `ce084379...` and 34 open issues / digest `61054f33...` (reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; at that pre-release checkpoint no tag or release existed yet.
- Reviewed the post-push ClamUI tracker refresh on `0d68a187`: `clamui-pulls` moved 8 → 9 at the unchanged `862ede28` head, `v0.6.2` release, 34 open issues and unchanged repo/release/site/skill pins. New PR #688 (`feat(ui): group secondary views under More and add a documentation button`, head `34d90012`) moves Logs, Components, Statistics, Audit, Network, Results and Profiles into a collapsed More group that auto-expands for shortcuts/links, adds a ClamUI documentation sidebar button, a `sidebarNavigation` module/test, and axe/getting-started updates; **reviewed, not imported** because it is open/unmerged and tied to ClamUI's eleven-view sidebar and docs URL, whereas Linux Defender has its own tab layout and site and needs a deliberate local design after any upstream merge. `parity-lock.json` keeps the `862ede28` pin and records nine open PRs / digest `79c2af16...` and 34 open issues / digest `61054f33...` (reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; at that pre-release checkpoint no tag or release existed yet.
- Reviewed the next post-push ClamUI refresh on `74bea54e`: ClamUI `master` moved `862ede28` → `20cba0c9` (squash merge of PR #688) and `clamui-pulls` moved 9 → 8 at the `v0.6.2` release, 34 open issues and all other pins unchanged. **Reviewed, not imported** merged #688: Linux Defender already has its own primary/More sidebar layout (nine main destinations plus Results, Profiles, Guide index and Preferences in the More footer) and its own docs URL, and collapsing more entries would hide views this fork deliberately keeps directly reachable; upstream `sidebarNavigation`, axe flow and getting-started wording were not copied. PR #684 advanced to `285888aa`, still a 0/1,537-message skeleton (`msgfmt --statistics`), now adding `po/tr.po` and `tr` in `LINGUAS` after merging master; not imported. `parity-lock.json` pins ClamUI at `20cba0c9` and records eight open PRs / digest `75081967...` and 34 open issues / digest `61054f33...` (reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and zero errors. No application, catalog, packaging, screenshot or tool pin change; at that pre-release checkpoint no tag or release existed yet.

### Fixed

- **Failed custom-source jump hardening and release-state consistency.** Live updater replies now redact before localizing so the failed-source safe origin is not replaced by `[REDACTED_URL]`; `freshclamStringValue` strips unquoted/quoted inline `#` comments and trailing spaces/tabs like ClamAV `optparser.c`; `suggestedUrls` normalizes quoted FreshClam values for URLhaus/provider detection, hiding and deduplication; `ConfigPreferences` displays the normalized URL, moves only visible neighboring rows, and focuses the highlighted failed row with `aria-current`/`tabIndex=-1`; CSS adds its focus ring. Unit tests, four Playwright flows and fail-closed repo-consistency mutation checks cover each contract. Release-facing docs, README/SECURITY/appimage/site/MDX mirrors and contributing guides were synced through publication, record the final reviewed ClamUI pin `72dd8ab4`, current 2,140 catalog and ported #686/#687 outcomes, and drop superseded pin/#686/stale-count claims. No new UI strings; catalogs remain 2,140 messages (Japanese draft 1,402/2,140). Shipped in `v0.8.4`.
- **Failed custom-source tests no longer use secret-bearing values as assertion failure messages.** CodeQL reported three `rust/cleartext-logging` alerts on the new `updater.rs` tests because Rust `assert!` failure output is treated as a log sink. The assertions now keep static messages and assert on the values directly; the serialized failed-source and localized error tests still prove credentials, query tokens, local paths and feed secrets never leave the safe structure. `scripts/check-repo-consistency.py` fails closed if `message`, `masked`, `json` or `parsed_json` interpolation returns to an `updater.rs` assertion, with a new mutation test in `scripts/tests/test_repo_consistency.py`. No production code or behavior changed; shipped in `v0.8.4`.
- **Desktop Accessibility CI lockfile stays compatible with the pinned Bun 1.3.14.** Fresh validation on `30bc93a4` showed `desktop/a11y/bun.lock` carried `lockfileVersion: 2` from a newer local Bun, so the CI `bun install --frozen-lockfile` step rejected it before axe or flow tests could run. The lockfile was regenerated with Bun 1.3.14 (only the version field changed), a frozen install was verified, and `scripts/check-repo-consistency.py` plus four new mutation tests in `scripts/tests/test_repo_consistency.py` now fail if any tracked `bun.lock` (desktop, desktop/a11y, website, MCP assistant) is not `lockfileVersion: 1`. Issue #75 was closed cleanly by the green `Main Health` dispatch on `30bc93a4`; shipped in `v0.8.4`.
- **RUSTSEC-2026-0724 fixed with a vendored zbus 5 backport and zbus 6.9.0.** `zbus` 5.19.0 is still required by `ksni`, `secret-service` 5 and two Tauri plugins, and no patched 5.x release exists; `vendor/zbus-5.19.0` now applies the upstream fix (PR #2251) so unknown D-Bus header field codes and flag bits are ignored instead of stopping the connection. The workspace and fuzz crate patch to that path, the direct zbus chain moved to 6.9.0 (`Cargo.lock` and `fuzz/Cargo.lock` synced), `flathub/cargo-sources.json` was regenerated with the pinned generator, and `deny.toml`/`osv-scanner.toml`/`fuzz/osv-scanner.toml` record the reviewed exception only for the patched version. Guarded by new `crates/linux-defender-core/tests/zbus_security.rs`, `scripts/tests/test_zbus_backport.py`, and the vendored-tree hash/wiring checks in `scripts/check-build-wiring.py`. `cargo audit` and pinned OSV-Scanner 2.7.1 both report no unhandled advisory; shipped in `v0.8.4`.
- **CodeQL now excludes vendored third-party crates.** The vendored `vendor/zbus-5.19.0` security backport is reviewed through pinned tree hashes, patch wiring, advisory policy and Rust regression tests, not as first-party source. Deep audit `check-code-scanning.py` reported 12 alerts inside that copy (one FFI pointer false positive and eleven unused-variable quality findings in upstream source/tests); `.github/codeql/codeql-config.yml` now ignores `vendor/**`, and `scripts/check-repo-consistency.py` plus a new mutation test in `scripts/tests/test_repo_consistency.py` keep that exclusion guarded so future vendoring cannot reopen project CodeQL alerts. No first-party path is excluded; shipped in `v0.8.4`.
- **cargo-audit policy records the patched path-crate exception.** cargo-audit 0.22 scans path dependencies by version, so the patched `vendor/zbus-5.19.0` was still reported for `RUSTSEC-2026-0724` even though no fixed 5.x release exists. `.cargo/audit.toml` now records the reviewed exception for that advisory only (informational unmaintained notices stay visible), and `scripts/check-advisory-policy.py` fails closed if `.cargo/audit.toml`, `deny.toml` or `osv-scanner.toml` drift; `scripts/check-build-wiring.py`, `scripts/tests/test_zbus_backport.py` and new negative tests in `scripts/tests/test_advisory_policy.py` keep the exception tied to the vendored fix.
- **chkrootkit rootkit Findings now list the files that triggered them.** `crates/linux-defender-core/src/audit.rs` adds a bounded `chkrootkit_findings` parser so each `INFECTED:` row keeps the absolute paths chkrootkit printed on following lines (up to 20 findings and 8 paths per finding, sanitized). This explains heuristic warnings such as `INFECTED: Possible Malicious Linux.Xor.DDoS installed`, which chkrootkit emits for any executable under `/tmp`, including AppImage `/tmp/.mount_*` runtime files and temporary build leftovers; the security-audit website guide and MDX mirror now document the check and how to verify the listed paths. Guarded by new Rust tests `chkrootkit_findings_keep_triggering_paths_without_mixing_findings` and `chkrootkit_findings_bound_paths_and_sanitize_output`. No UI string changed; catalogs then remained 2,136 messages before the four failed-source strings. Shipped in `v0.8.4`.

## [0.8.3] - 2026-12-26

### Changed

- Prepared the 0.8.3 hotfix release across every live version surface, website docs/MDX mirrors, AppStream, changelog, release notes, AUR metadata, release blog post and local SVG cover. Closed `[0.8.3] - 2026-12-26` with an empty `[Unreleased]` section, added `docs/release/NOTES-0.8.3.md`, and kept all seven formats explicit, including Nix source builds and CI-built Flatpak/Snap bundles. The release-prep commit creates no `v0.8.3` tag, does not publish a release, and leaves `v0.8.2` as the latest published release.

### Fixed

- **Scan progress stays monotonic across targets and shards, matches between native and Flatpak, and animates smoothly in WebKitGTK.** `crates/linux-defender-core/src/scanner.rs` now caps native directory traversal at ClamAV's default 15-level `--max-dir-recursion` (scanned directories root plus 14 nested levels, files through depth 14, matching real `clamscan` output including empty roots and non-recursive scans), matches Flatpak host `find` and directory counts, preserves target metadata across daemon phases, and rewrites sharded daemon `files_scanned`, `percentage`, `estimate_exceeded`, `infected_count`, `files_scanned_total` and `total_estimate` to target-wide cumulative values before emitting each event. `desktop/src/ScanProgressPanel.tsx` combines target position with the current target's percentage for a bar that never jumps backwards at target boundaries, uses cumulative overall counts, and renders a compositor-driven `.progress-fill`/`.progress-segment` custom progress bar exposed with `role="progressbar"` and `aria-valuenow`; `desktop/src/styles.css` replaces the native `<progress>` snap with a transform transition for determinate progress and a transform-driven indeterminate segment with a reduced-motion static fallback. Guarded by new Rust depth/parity/shard tests, Bun monotonic-progress tests, the updated Playwright flow, and stronger `scripts/check-scan-layout.py` mutation checks. Shipped in `v0.8.3`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample was run.

- Published `v0.8.3` as the latest GitHub release: `sign-release-tag.yml` run
  `52006987967` signed annotated tag object `a3a313206f93c5d6dfd3616954c28473a91d8f5a`
  at commit `3eba17ab98df95d568d04d497a39afdf28e9c62a`, and the explicitly
  dispatched `release.yml` run `52007046580` built the 20-asset set and published
  it at `2026-12-26T21:11:34Z`. Verification passed exact asset names/sizes,
  `SHA256SUMS` all OK, detached GPG signatures for both AppImages and both RPM
  helper packages, embedded DEB signatures and metadata/payloads, Flatpak
  import/metadata for both architectures, Snap metadata and ELF architecture,
  AppImage zsync SHA-1/length, RPM metadata/payloads, the CycloneDX 1.7 SBOM
  (758 components), build-provenance attestations for all 20 assets, and the
  release body against `RELEASE_NOTES.md`. The AUR recipes were re-pinned in
  commit `a7377950` to archive SHA-256
  `09ba15bcb50d7ab34f151ad0e6f6276a49d7e7a649a7edf7d12e720079ed21e3`
  (`python3 scripts/check-packaging-consistency.py` OK across seven formats), and
  `deploy-website.yml` run `52010955819` deployed the site with verified live
  `v0.8.3` home, docs, installation, download, FAQ, signing, release-notes, blog
  and RSS surfaces. All push workflows on `3eba17ab` and `a7377950` completed
  green. External store channels remain unsubmitted, and no live
  privileged/Polkit action, real package install, service change, desktop
  pointer/tray click, external submission, store upload or real malware sample
  was run.

## [0.8.2] - 2026-12-25

### Changed

- **Scan progress is live and truthful, and automatic VirusTotal hash checks are faster with visible progress.** `crates/linux-defender-core/src/scanner.rs` replaces the per-target `overall_files` target with cumulative `files_scanned_before`, so `files_scanned_total` and `total_estimate` continue across every selected target and daemon shard instead of dropping to zero on target 2; `desktop/src/ScanProgressPanel.tsx` keeps a valid approximate estimate as a moving determinate bar with **File estimate is approximate; progress may adjust as scanning continues.** and only uses the animated `.progress-indeterminate` bar with **File estimate is approximate; progress is indeterminate.** when the estimate is missing, exceeded, or the percentage is null, while `desktop/src/styles.css` adds the visible moving gradient and a reduced-motion static fallback. `crates/linux-defender-core/src/virustotal.rs` hashes candidates with a 64 KiB buffer on a producer thread while ordered API lookups stream through the shared limiter, reuses one lookup for identical SHA-256 content within a pass while still logging and listing every checked file, and emits `virustotal-auto-progress`; `desktop/src/virusTotalAuto.ts` and `Scan.tsx` parse and apply live **Checking file hashes with VirusTotal: {checked} of {total}…** progress and the slow-check warning names the default 4-per-minute / 500-per-day limits with the Request Limits path. Guarded by new Rust scanner/VirusTotal tests, Bun tests (216 tests / 730 expects across 43 files), the new Playwright flow (75 total), expanded `check-scan-layout.py` mutations, adaptive checks, synced site/MDX docs, feature cards, UI inventory and catalogs (2,136 messages; Japanese draft 1,402/2,136). Shipped in `v0.8.2`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or real malware sample.

- **The limited local malware audit scan is now available and synchronized across Audit, Overview, and Preferences.** `desktop/src/settingsSync.ts` provides the shared `linux-defender-settings-changed` event (`announceSettingChange`/`onSettingChange`, key and origin validated); `desktop/src/settingsKeys.ts` exports `AUDIT_LIMITED_SCAN_SETTING`; and `desktop/src/pages/Audit.tsx`, `Overview.tsx`, `Preferences.tsx`, and `SettingsPreferences.tsx` all edit the same saved `audit_limited_scan` value, persist through `settings.update`, reconcile the returned value, roll back with a translated failure toast, and update the other mounted views without feedback loops. Audit's opted-in limited scan checks top-level files in `/etc`, `/home`, and `/tmp` without recursing, always passes `shutdown_after: false`, reports `scanned_files`/`infected_count` with a threat-aware toast, stores its normal result through `resultStore` so Overview **Latest scan** and Results update, and emits `linux-defender-scan-result`; an opted-in automatic VirusTotal hash check applies through the normal pipeline. Added `desktop/tests/settingsSync.test.ts` and two Playwright flows covering three-way sync and the limited scan result/no-shutdown path; synced the site guides, configuration/integration references, MDX mirrors, feature cards, UI inventory, cross-layer contracts/adaptive guard tests and POT/catalogs (2,131 messages; Japanese draft 1,399/2,131). Proof: 214 Bun tests (697 expects/43 files), 72 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), translation/POT/MDX guards, 14/14 screenshot recapture with refreshed `screenshots/verified.json` (manifest/AppStream unchanged) and full static/deep audit. Shipped in `v0.8.2`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.

- **Every VirusTotal file or folder result (manual and automatic) and every Website URL result now carries hash evidence, truthful result links, copy/open actions, duration and slow-check warnings, with structured `virustotal`/`urlscan` logs for URL work.** `desktop/src/urlInspection.ts` adds `urlInspectionTimeWarning()` and keeps the conservative combined URL verdict; `desktop/src/pages/Urlscan.tsx` shows the normalized URL SHA-256, duration, **Copy Hash** and open-service buttons on every combined/standalone service card and warns beside the form and confirmation that URL checks can take a while and pending/cancelled is never clean. `desktop/src/virusTotalAuto.ts` adds `autoHashTimeWarning()` for opted-in automatic checks; `desktop/src/pages/Scan.tsx`, `Results.tsx` and the folder/file dialogs show full SHA-256 hashes, durations, **Copy Hash**, **View on VirusTotal** links and warnings for manual file/folder and automatic results, including optional per-file folder hashes. `crates/linux-defender-core/src/common.rs` shares `sha256_hex`, `virustotal.rs` and `urlscan.rs` compute hashes over the validated normalized URL and write structured `virustotal`/`urlscan` log entries with status, details, visibility/UUID, hash, duration and no raw URL, while `logs.rs` retains both identities and only the bare file name for VirusTotal; `cli.rs` accepts `history --type urlscan`. `desktop/src/pages/Logs.tsx` adds the `urlscan.io` filter/label and `URLSCAN LOG` heading, refreshes on `urlscan-complete`, and wraps its filter at narrow widths. Guarded by new Rust unit/integration tests (`url_log_tests`, `urlscan::log_tests`, CLI/urlscan/VirusTotal history tests), Bun warning/hash tests (213 tests/696 expects across 42 files), four manual/automatic Playwright flows (70 total) and the expanded `scripts/check-url-inspection-boundary.py` (15 mutation tests) plus support-parity/cross-layer contracts. Site/MDX guides, `features.ts`, UI inventory, parity matrix, 2,129-message catalogs (Japanese draft 1,399/2,129), screenshot set (`history_view` recaptured for the urlscan filter/labels) and release ledgers are synced. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

- **Overview and Statistics now show the same matching automatic VirusTotal result as Scan and Results, and log exports/details cover every log type.** `desktop/src/useLatestScanAuto.ts` is one shared hook for Overview and Statistics: it recalls the stored `virustotal-auto` summary, listens for `linux-defender-vt-auto-result`, `virustotal-auto-start` and `virustotal-auto-complete`, and returns `autoHashForScan(storedAutoHash, scanId)`, so a stale result from another scan is hidden and a missing legacy scan ID stays compatible. `desktop/src/virusTotalAuto.ts` adds `autoHashForScan` and `autoHashNeedsSetup`; Scan and Results reuse both helpers, and Overview/Statistics Latest scan cards render the same local badge plus truthful VirusTotal badge/summary while keeping **View Results** as their only action. Core dispatch diagnostics now record each instrumented domain's `domain.action` name, duration and failure detail without logging settings/logs recursion; automatic VirusTotal passes record privacy-safe schedule/start/skip/complete/timeout/failure lifecycle counts and warnings without file contents or API keys. `desktop/src/pages/Logs.tsx` adds an **All / Scan / Update / VirusTotal** type filter, type labels, scheduled/file metadata in details, and refreshes on VirusTotal completion events; `crates/linux-defender-core/src/logs.rs` keeps the legacy CSV shape while adding `scheduled`, `file_name`, `sha256`, type-specific UI/text headings and detail metadata. Guarded by new Bun parity/log tests (211 tests/683 expects across 42 files), Rust history/dispatch/VT-log tests (26 history tests), scanner lifecycle assertions, 68 Playwright flows including Overview/Statistics latest-scan parity and Logs filter/detail checks, 56 desktop axe runs and 34 website axe runs; site/MDX guides, UI inventory, cross-layer contracts, 2,113-message catalogs with the Japanese draft at 1,401/2,113, and ledgers are synced. All 14 screenshots were re-captured and reviewed (only `history_view` changed for the new log filter/labels), with the reviewed manifest and verified UI digest refreshed; AppStream is re-pinned in the follow-up pin commit. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

- **The Scan page now waits for opted-in automatic VirusTotal hash checks and presents the result clearly.** `crates/linux-defender-core/src/scanner.rs` waits for the scheduled pass before `scan-complete` on every scan path (not just headless CLI/scheduled), shares the scan job's cancellation flag so Cancel stops the pass, skips shutdown after cancellation, and treats an online detection as a finding that blocks **Shut Down When Done** without relabeling the local verdict. `crates/linux-defender-core/src/virustotal.rs` returns the settled response from `wait_for_auto_hash`, publishes `virustotal-auto-complete` before releasing that waiter, and exposes the detection helper for the shutdown decision. `desktop/src/pages/Scan.tsx` moves **Automatic VirusTotal hash check** to a full-width post-scan card below **Latest scan** and **Details**, directly above the two reference cards, adds a **Wait for the hash check before finishing** description, shows the hash phase in `ScanProgressPanel`, and separates the local scan badge from the automatic badge/summary. `desktop/src/virusTotalAuto.ts` now labels a completed clean pass **No detections** and says `VirusTotal checked N file hash(es): no detections; M skipped.` so a green badge always names the actual result; a missing VirusTotal record shows **Not found on VirusTotal** (neutral alone, warning when mixed with clean files), pending shows **Pending**, unknown/error results show **Completed with errors**, and a malformed detection count can never render clean. `Results.tsx` counts not-found and pending outcomes, the scan result carries the core's authoritative `shutdown_requested` decision so the UI never claims a countdown the core withheld (online detection, cancellation or interruption), and the worker shares `Arc<AtomicBool>` cancellation with the scan job. Playwright flows assert the new card placement and clean-local/online-detection shutdown outcome; Bun tests cover not-found, mixed, pending, unknown and malformed results; `check-scan-layout.py`/mutation tests reject moving the card back above Latest scan; the Rust scanner integration test asserts `virustotal-auto-complete` precedes `scan-complete` and checks both `shutdown_requested` outcomes; desktop/UI/site/MDX docs, 2,109-message catalogs (Japanese draft 1,397/2,109), screenshot provenance and ledgers are synced.

- **Reviewed upstream ClamUI's five open Dependabot PRs and refreshed the tracker snapshot.** All five 2026-12-25 PRs were inspected: #679's CodeQL `v4.39.7`, upload-pages-artifact `v5.0.1` and action-gh-release `v3.0.6` pins were already current here, while `taiki-e/install-action` was advanced from `v2.90.19` to `v2.91.3` in `.github/workflows/consistency.yml`; #675 desktop TypeScript `7.1.2` is already resolved; #678 website TypeScript 7 is intentionally not copied because Astro 7 check requires TypeScript 6; and #676/#677 website/a11y dev patch bumps stay with this repository's Dependabot/toolchain cadence. `parity-lock.json` records the reviewed 5-PR tracker digest `b4794721...` (reviewed 2026-12-25), with parity matrix/status, readiness and ledger records synced. No app, catalog, packaging, screenshot or source-commit pin changed; `check-upstream-freshness.py` reports zero drift/errors.
- **Automatic VirusTotal file hash sweeps are now adaptive across every non-test scan path and easy to find.** `crates/linux-defender-core/src/scanner.rs` selects eligible files with a sorted bounded traversal that honors active profile targets/exclusions, `Recursive`, `MaxRecursion`, `MaxFiles`, `MaxFileSize`, `MaxScanSize`, hidden/symlink settings, deduplication, identity/change checks and per-file/total caps, counts each skip reason, and schedules the check after UI, CLI, scheduled and device scans (self-tests and cancelled scans excluded). `crates/linux-defender-core/src/virustotal.rs` keeps the existing `virustotal_auto_hash_check=false` opt-in default, requires a key, verifies pinned file identity, runs hash-only `check_file_hash` GET lookups and never uploads file contents, deduplicates overlapping scan IDs, emits start/complete events, and makes headless CLI and scheduled-scan processes wait for an enabled pass before exiting so its lookups are not dropped. `desktop/src/Scan.tsx` exposes an easy-to-find toggle and latest-scan summary, `desktop/src/Results.tsx` shows eligible/checked/skipped counts, skipped-reason details, per-file verdicts, copy/open/export and setup guidance, and `desktop/src/virusTotalAuto.ts` plus `resultStore.ts` parse and retain the trimmed summary. Guarded by seven Rust tests, three Bun summary tests, the adaptive Playwright flow, `scripts/tests/test_adaptive_checks.py` and cross-layer/support-parity contracts; site/MDX docs, 2,104-message catalogs (Japanese draft 1,397/2,104), UI inventory, readiness and ledger records are synced.
- **Reviewed the upstream ClamUI #674 follow-up comment and refreshed the tracker snapshot.** The new maintainer comment adds the `sudo clamd -c /etc/clamd.d/scan.conf --foreground` diagnostic for a Fedora `clamd@scan` crash loop and confirms `clamd` is optional with Auto falling back to `clamscan`; no new issue, PR or code appeared. The website troubleshooting guide and MDX mirror now include the foreground command, `parity-lock.json` tracks the reviewed 2026-12-24 33-issue digest (`6b297234...`), and parity/status/readiness/ledger records are synced. No app, catalog, packaging, screenshot or source pin changed.

- **Website URL inspection now adapts to every VirusTotal/urlscan.io API-key combination and warns when a service cannot run.** `desktop/src/pages/Urlscan.tsx` resolves both/urlscan-only/VirusTotal-only/no-key combinations on every submission, keeps the available service running when the other key is missing, locked, or unavailable, and names the real keyring state (instead of calling it merely unconfigured) in the readiness area, confirmation and per-service card; explicit advanced single-service mode names a locked/unavailable keyring too. A failed service shows its error on its own card beside the other service's details/open button and the combined assessment stays **Partial**, a busy run withholds any stale combined assessment and disables URL/visibility/mode/key-refresh controls, and adding a missing key upgrades the next automatic check to both services. `desktop/tests/urlInspection.test.ts` adds a full conservative combination matrix (197 Bun tests/584 expects), `desktop/a11y/flows.mjs` adds 10 combination/error/keyring/busy flows (66 Playwright flows), and `scripts/check-url-inspection-boundary.py` grows to 11 mutation tests plus updated support-parity/cross-layer contracts and synced scanning/settings/FAQ/troubleshooting guides and MDX mirrors, UI inventory, parity matrix, DESIGN, scripts index, readiness and ledgers. No new UI strings were introduced; catalogs remain 2,047 messages (Japanese draft 1,397/2,047).

- **Combined URL inspection now shows a detailed result card for both services.** `desktop/src/pages/Urlscan.tsx` keeps the conservative **Combined assessment** heading and message with a state icon, then renders one card per service inside the result: urlscan.io shows its submission status, visibility and **Open urlscan result**; VirusTotal shows its status, verdict title, engine detection count or error and **Open VirusTotal analysis**; missing keys show inline **Add … API key** guidance and why the result is partial. Rejected service requests now use the shared `errorMessage()` helper so raw `Error:` prefixes stay out of the cards, and `desktop/src/styles.css` lays the cards out as a responsive grid that stacks at narrow widths. Playwright flows cover both cards' details, both open-result calls, detected-plus-error rendering and the 360 px layout; `scripts/check-url-inspection-boundary.py` (9 mutation tests), support-parity/cross-layer contracts, scanning/settings/FAQ/troubleshooting guides plus MDX mirrors, UI inventory, parity/status/readiness/ledger records are synced. No new UI strings were introduced; catalogs remain 2,047 messages (Japanese draft 1,397/2,047).

- **VirusTotal and urlscan.io API key setup now shares one guidance and validation source.** New `desktop/src/providerKeys.ts` owns both providers' format hints, validation errors, placeholders, storage description and masked status wording; `isVirusTotalApiKey` joins `urlValidation.ts`/`api.ts`. `desktop/src/pages/SettingsPreferences.tsx` renders both provider panels through one shared `ProviderApiKeySection` with the same storage/status/format description, **Get an API key**, trimmed save and delete confirmation, and `Urlscan.tsx` plus the `Scan.tsx` upload dialog reuse the same helpers, so the VirusTotal and urlscan.io Preferences panels and inline URL-account setup no longer drift. `desktop/tests/providerKeys.test.ts` and `api.test.ts` cover the shared wording and 64-hex validator; Playwright flows scope Preferences and assert both panels' guidance, trimmed saves, failed-save no-echo and inline guidance; `scripts/check-url-inspection-boundary.py` (7 mutation tests), support-parity, cross-layer and stale-phrase contracts guard the shared source; settings/configuration/security guides, the settings MDX mirror, UI inventory, parity matrix and ledgers are synced; catalogs regenerated to 2,047 messages with all new strings translated in the twelve shipped catalogs plus the Japanese draft (1,397/2,047).
- **Website URL inspection now runs automatically with the best available services.** `desktop/src/pages/Urlscan.tsx` no longer asks the user to choose a provider in the normal flow: one URL and one confirmation run both VirusTotal and urlscan when both keys are configured, or the configured service when one key is missing, and show the result as **Partial** with inline **Add … API key** guidance instead of forcing a switch or rescan. The existing optional provider choice lives in a collapsed **Advanced: choose one service** disclosure; both reports, per-service errors, cancellation of exact job IDs, explicit consent, URL/SSRF guards, key management, and the conservative combined verdict remain. `desktop/src/urlInspection.ts` adds availability-aware mode helpers covered by Bun tests, Playwright flows cover automatic, partial, no-key and advanced paths, and `scripts/check-url-inspection-boundary.py` plus its mutation tests guard the behavior and synced docs.
- **YARA Rules and YARA-X share one Preferences page.** `desktop/src/pages/Preferences.tsx` and `desktop/src/pages/SettingsPreferences.tsx` now render one visible **YARA Rules** category with the local ClamAV rules folder (path, Choose/Open Folder, suggested documentation, and the copyable inert example) and the optional **YARA-X** section (enable switch, Core/Extended/Full package, Rules status/update, and Information/license links) on the same page; legacy `yara_x` deep links resolve to the merged page. The Guide index lists 12 Preferences categories, `scripts/check-guide-index.py`, `scripts/check-yara-boundary.py`, `desktop/a11y/{axe,flows}.mjs` and their mutation tests guard the merge, both feature sets, and the 12-tab layout, and the live docs/MDX mirrors/translations are synced (2,044 messages; Japanese draft 1,387/2,044). Local rules and YARA-X remain separate backends with unchanged settings and scan behavior.
- **YARA-X now leads the single merged YARA Rules card.** `desktop/src/pages/SettingsPreferences.tsx` puts the optional **YARA-X** card first on **Preferences → YARA Rules**, with its **Rules** update group and the **Local ClamAV YARA rules** group inside that same top card (`.yara-rule-group` in `desktop/src/styles.css`) before **Information**; every existing local/YARA-X control, guide link, setting key, default EICAR rule and backend boundary stays. `scripts/check-yara-boundary.py` (11 tests) and `desktop/a11y/flows.mjs` fail closed if the local group leaves the top card, YARA-X stops leading, or a separate local section returns. Live docs/MDX mirrors, the 0.8.0 post note, catalogs and translations (2,045 messages; Japanese draft 1,388/2,045), UI inventory, DESIGN, README and release ledgers are synced; 14/14 recaptured screenshots match pixel-for-pixel with a refreshed `ui_digest`, leaving the manifest/AppStream pins unchanged. The README also exposes the upstream-equivalent YARA guide, Translate, and Contributing documentation links, and the last stale YARA layout wording in the status and guide index is corrected.

### Fixed

- **Stale private daemon-scan list files left by a crash are now cleaned up automatically.** `crates/linux-defender-core/src/scanner.rs` adds `cleanup_stale_private_scan_files`, which runs at scan start and removes only regular files named `.linux-defender-clamdscan-*` older than seven days (`STALE_PRIVATE_SCAN_FILE_AGE`), never following symlinks or touching directories, unrelated files, or fresh files owned by an active scan; removals are logged at info level. This prevents old multi-hundred-megabyte leftovers from accumulating while preserving the existing per-scan cleanup. Guarded by a new unit test covering expired, fresh, unrelated, directory and symlink entries, and synced the troubleshooting guide plus MDX mirror to explain the seven-day auto-cleanup. Shipped in `v0.8.2`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.
- **Audit rootkit scans no longer fail on routine rkhunter warnings, and saved deep-scan results keep both rootkit tools.** `crates/linux-defender-core/src/audit.rs` now ignores rkhunter prerequisite progress lines and its `--propupd` reminder, treats exit-status warnings from `rkhunter --rwo` as completed, reports ordinary rkhunter warnings as acknowledgeable **Warning** rows with a review recommendation, and reserves **Fail** / “potential rootkits detected” for warnings that actually name a rootkit or infection. `crates/linux-defender-core/src/audit/last_report.rs` and `desktop/src/pages/Audit.tsx` merge checks by rootkit tool id (`chkrootkit` / `rkhunter`), so running all deep scans and restarting keeps both tools visible while re-running one replaces only its own Finding rows. Guarded by new Rust unit tests (`rkhunter_benign_warnings_are_reviewable_not_rootkit_failures`, `rkhunter_noise_only_output_passes_and_real_rootkit_text_fails`, `rootkit_tools_keep_their_own_checks_and_replace_only_their_old_findings`), a new Playwright flow, the updated fleet2 guard, synced Audit guide/MDX copy and catalogs at 2,133 messages (Japanese draft 1,399/2,133). Shipped in `v0.8.2`. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.
- **The opt-in automatic VirusTotal hash check is now one consistent setting in Scan and Preferences, with the same wait explanation, slow-check warning and a direct shortcut between them.** `desktop/src/settingsKeys.ts` names `VIRUSTOTAL_AUTO_HASH_CHECK_SETTING`, and `desktop/src/settingsSync.ts` now accepts the `scan` origin for the shared `linux-defender-settings-changed` event. The Scan post-scan card keeps its compact placement below Latest scan, labels its switch **Automatic hash check** (the same saved setting, not a second wait toggle), explains `autoHashWaitNote()` (**When enabled, every scan waits for the hash check before finishing.**), shows `autoHashTimeWarning()`, and adds a **VirusTotal preferences** shortcut that opens Preferences → VirusTotal; the Scan page stays free of extra controls. Preferences → VirusTotal → Behavior uses the same key, wait note, slow-check warning and state, and says **The same option is on the Scan page.** Changes in either place persist through `settings.update`, reconcile the returned value and update the other mounted view without loops. No core setting or scan behavior was duplicated or removed. Guarded by updated `settingsSync`/`virusTotalAuto` Bun tests, a new Playwright flow covering defaults, shared wording, bidirectional sync and the Scan shortcut, `check-scan-layout.py` plus four new mutation tests, adaptive/cross-layer contract checks, UI inventory and live site/MDX docs; catalogs are 2,131 messages (Japanese draft 1,399/2,131). Proof: 214 Bun tests (699 expects/43 files), 73 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), translation/POT checks, 14/14 screenshot recapture (only antialiasing noise on two captures; shipped images and manifest unchanged, `screenshots/verified.json` refreshed), full static/deep audit. Shipped in `v0.8.2`. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

- **Cleared open CodeQL alert #883 (`py/duplicate-key-dict-literal`) in the URL inspection boundary fixture.** `scripts/tests/test_url_inspection_boundary.py` had two `desktop/src/pages/Scan.tsx` entries in the same fixture dictionary, so the first entry's provider-key assertions were silently overwritten; merged the assertions into one entry, preserved every expected token, and added an AST guard test that rejects duplicate string keys in this test file's dict literals. Proof: `python3 scripts/tests/test_url_inspection_boundary.py` (16 tests), `python3 scripts/check-url-inspection-boundary.py`, full static/pre-push audit, and the follow-up `check-code-scanning.py` after the commit's CodeQL run. Shipped in `v0.8.2`. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

### Changed

- Prepared the 0.8.2 release across every live version surface, website docs/MDX mirrors, AppStream, changelog, release notes, AUR metadata, release blog post and local SVG cover. Closed `[0.8.2] - 2026-12-25` with an empty `[Unreleased]` section, added `docs/release/NOTES-0.8.2.md`, and kept all seven formats explicit, including Nix source builds and CI-built Flatpak/Snap bundles. The release-prep commit creates no `v0.8.2` tag, does not publish a release, and leaves `v0.8.1` as the latest published release.

- Published `v0.8.2` as the latest GitHub release: `sign-release-tag.yml` run
  `51905415420` signed annotated tag object `cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c`
  at commit `b204e5efaf78171f9c8b7b649567526f5dd7b177`, and the explicitly
  dispatched `release.yml` run `51905477874` built the 20-asset set and published
  it at `2026-12-26T06:09:27Z`. Verification passed exact asset names/sizes,
  `SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
  helper packages, embedded DEB signatures and metadata, Flatpak import/metadata
  for both architectures, Snap metadata, RPM helper metadata, the CycloneDX 1.7
  SBOM (758 components), build-provenance attestations for all 20 assets, and the
  release body against `RELEASE_NOTES.md`. The AUR recipes were re-pinned in
  commit `a817a952` to archive SHA-256
  `6f701e14e54e328ecba75f2d24dd58b4e6537ff3b6dffd617406aea74ca7d3b9`
  (`python3 scripts/check-packaging-consistency.py` OK across seven formats), and
  `deploy-website.yml` run `51908655788` deployed the site with verified live
  `v0.8.2` home, docs, installation, download, FAQ, signing, release-notes, blog
  and RSS surfaces. External store channels remain unsubmitted, and no live
  privileged/Polkit action, real package install, service change, desktop
  pointer/tray click, external submission, store upload or real malware sample
  was run.

## [0.8.1] - 2026-12-22

### Fixed

- The Logs daemon live-refresh countdown now hides whenever no daemon refresh is scheduled, matching merged ClamUI PR #672 (`99984e98`, PR head `e495050f`); `desktop/tests/logsSelection.test.ts` adds a Bun source-contract regression test for the `daemonLiveAvailable` guard alongside the timer assertions.
- Release notes, the Flatpak notes, the release-blog template, all four release posts and the website install/download/FAQ/troubleshooting guides now state the Flatpak/AppImage privileged-helper behavior and the live-verification boundary explicitly: Flatpak and AppImage release assets do not include a separately packaged helper, Flatpak stays sandboxed and installs only the matching signed host helper package through an explicit Polkit-authorized host action on supported Debian/Fedora hosts, AppImage and classic Snap bundle the matching helper executable for explicit host installation, every other feature works without it, and nothing installs or starts when the app opens or exits. `scripts/check-release-blog.py`, `check-install-guidance.py`, `check-root-release-docs.py` and `check-stale-phrases.py` enforce the copy and reject the old next-release AppImage and 0.7.6-fork/latest claims; `InstallTabs.astro`, `appimage/README.md`, `development.md`, the comparison blog and `SOURCE-CONSOLIDATION.md` were corrected without removing historical records.
- Upstream ClamUI #545 and #546 gaps are closed: audit/deep-scan titles, host database/clamd details, Debug runtime fallbacks and updater freshclam status now reach the catalogs and render localized; historical scan logs relocalize stored summaries, details, counts and threat names after a language change while legacy entries stay readable; Statistics no longer reports Protected after a latest scan found threats; Results updates its banner after every threat is quarantined or excluded; and Components shows the installed `clamd --version`. A new fail-closed `scripts/check-gettext-sources.py` guard (7 tests) prevents raw audit titles or missing `tr!` messages from slipping past extraction, and all 12 shipped catalogs now carry 2,044 translated messages with the Japanese draft at 1,386. Covered by core history/statistics tests, 188 desktop Bun tests, 47 Playwright flows and 58 desktop axe runs.
- Fixed Flatpak **Launch at login** writing an unlaunchable autostart entry: the freedesktop `Exec` line quoted the whole `flatpak run io.github.linuxdefender.linuxdefender` string as one executable instead of quoting each argument separately. `crates/linux-defender-core/src/autostart.rs` now builds an argument vector and quotes each entry, keeps AppImage paths (including spaces and `%`) as one argument, and rejects empty/control-character arguments; ten unit tests pin the Flatpak, AppImage, native, quoting and symlink cases. The existing 0.8.0 Flatpak bundle still carries the old writer, so its already-generated entry must be repaired or regenerated from a build containing this fix.
- Release blog posts now follow one checked template and a release cannot build a draft without one: `docs/release/BLOG-POST-TEMPLATE.md` defines the shared frontmatter, release/notes/download intro links, `What changed` -> `Upgrading` -> `Verify before you install` order, verification copy and `featured: true` pinning. The 0.7.5, 0.7.6 and 0.8.0 posts were aligned to it (0.7.5 gained the verification section, 0.7.6 gained Upgrading and the security/verify wording, and all three are pinned in the blog's Featured posts group). `scripts/check-release-blog.py` fails closed on missing current-version posts, duplicate versions, template drift, cover/tag/link drift and release-notes ordering; it is wired into `scripts/check-all.sh`, `scripts/release-readiness.py` and the Release workflow preflight (checkout plus blocking validation before package builds or the draft), guarded by `scripts/check-workflows.py` and covered by 22 new release-blog tests plus workflow/root-release mutations.
- Restored the missing 0.8.0 release story on the website: added
  `website/src/content/docs/blog/2026-12-22-linux-defender-0-8-0.md` with the
  local SVG cover `website/src/assets/blog/linux-defender-0-8-0.svg`, linked it
  first from the release-notes page, updated the public blog-count wording, and
  pointed website Lighthouse/axe coverage at the newest post.
  The release-post checks first added to `scripts/check-blog-discussions.py`
  now live in `scripts/check-release-blog.py` (expanded above with 22 tests).
  `scripts/check-blog-widgets.py` now excludes numbered blog
  pagination from post checks, with a regression test in
  `scripts/tests/test_ui_guards.py` (17 tests). Proof: website build 50 pages,
  built links, RSS 6 items, blog widgets 6 posts/32 docs clean, `bun run check`,
  website axe 34 runs, and the full static/deep audit. `v0.8.0` remains at
  `997b2625`.
- Fixed the two red push checks on `b1382079` (`Dependency Audit` run
  `51175854191` and `OSV Scan` run `51175854129`): `website/bun.lock` carried
  `domutils@3.2.2` transitively through `astro › svgo@4.1.0 › css-select@6.0.0`,
  which now has six GHSA advisories fixed in `domutils@4.1.0`. The website
  overrides now select `css-select@7.0.0` and `domutils@4.1.2` (with the
  compatible `domhandler@6`/`dom-serializer@3`/`domelementtype@3` chain) and
  `website/bun.lock` was regenerated. `bun audit` reports zero vulnerabilities
  in website, desktop and MCP assist; pinned OSV-Scanner 2.7.1 reports `No
  issues found`; `bun run check`, `bun run build` and built-link validation pass.
  All push workflows on `f9a57d01` passed and `Main Health` run `51183942336`
  closed issue #72 as completed.
- `Sign Release Tag` can now be re-run safely after a release is published:
  when `refs/tags/vX.Y.Z` already exists on `origin`, it confirms the tag peels
  to the requested commit on `main`, verifies the remote annotated tag object
  and signature in a clean clone with the checked-in release key, and skips all
  secret import, signing and push steps. A new tag still goes through the
  original fail-closed creation path. The verification clone now uses the
  resolved `origin` URL instead of treating `origin` as a filesystem path.
  `scripts/check-workflows.py` guards the `tag_exists` branch, secret-step
  conditions and clone URL, and `scripts/tests/test_workflow_triggers.py` has
  36 passing tests including the new mutations. This clears the historical red
  signer run behind [issue #72](https://github.com/Linux-Defender/Linux-Defender/issues/72)
  without moving, deleting or re-signing `v0.8.0`.
- Signed-tag verification now checks the annotated tag object and its peeled
  commit separately in `.github/workflows/sign-release-tag.yml` after the first
  successful `v0.8.0` signer run pushed a valid tag but exited red comparing the
  tag object SHA with the commit SHA. `scripts/check-workflows.py` rejects the
  mixed comparison and `scripts/tests/test_workflow_triggers.py` covers the
  annotated-tag mutation.
- The cloud Actions gate now treats a truncated or malformed GitHub API response (`IncompleteRead`/`JSONDecodeError`) as a loud deferral instead of crashing a local `deep-audit.sh` run; `scripts/tests/test_cloud_actions.py` pins both cases.
- Reviewed upstream ClamUI issue #674 (`How to fix Scanner Daemon (clamd) on Fedora?`) and added Fedora daemon troubleshooting: the docs now cover the host `clamd@scan` unit and `/etc/clamd.d/scan.conf`, `start-limit-hit` recovery with `systemctl reset-failed`/journal inspection, socket mode/group and SELinux denial checks, and that **Auto** falls back to `clamscan` while scheduled scans still run. `parity-lock.json` records 33 open issues (`9cfacc77...`, reviewed 2026-12-23); no upstream code fix or PR existed and no app, catalog, packaging, screenshot or pin change was needed.
- Responsive layout now stays intact under the wider DejaVu Sans fallback used on minimal Linux and CI systems: four-column Scan action labels wrap inside equal-height buttons instead of clipping, the 360px compact header keeps its icon-only folder button, short **Quick Scan** label, About/Menu and window controls on one non-wrapping row, and the native-titlebar folder label collapses through 880px so the widest page titles stay whole. Preference field controls keep an 18rem flex basis so the theme select and longer translations stay unclipped at 740px, and the compact Preferences Back/title/Save header shares the ≤600px header grid row with 32px controls at 360px. `desktop/a11y/flows.mjs` adds a fallback-font regression flow and checks every visible Preferences select across all categories at every width (48 flows), `scripts/check-layout-fit.py` and `scripts/tests/test_layout_fit.py` (44 tests) guard the wrapping, equal row height, non-wrapping compact header, 880px collapse, preference basis and compact Preferences header, and the reviewed `config_view` capture/manifest was refreshed with `screenshots/verified.json` (the AppStream pin follows in a separate commit). The CI recovery keeps the 0.8.1 release boundary unchanged.
- `tauri dev` now shuts down cleanly through `scripts/tauri-graceful.sh` (wired
  in `desktop/package.json`), and `cargo check`/`tauri dev` emit zero vendored
  `glib` warnings: the wrapper isolates the dev session so Ctrl+C/SIGTERM/SIGHUP
  becomes one SIGINT and exits 0 instead of Bun's `script "dev" exited with
  code 143` or Tauri's non-zero `beforeDevCommand`, while real failures stay
  non-zero (a second Ctrl+C escalates to SIGTERM, a third to SIGKILL); targeted
  crate-root lint allows in `vendor/glib-0.18.5/src/lib.rs` replace the 34
  warnings without touching the soundness patch. `scripts/check-build-wiring.py`
  now guards the wrapper markers, package-script wiring, glib tree hash and both
  lint attributes, and `scripts/tests/test_dev_shutdown.py` covers signal
  forwarding, zero/non-zero exits and pass-through commands.

### Changed

- Prepared the 0.8.1 patch release across every live version surface, website
  docs/MDX mirrors, AppStream, changelog, release notes, AUR metadata, release
  blog post and local SVG cover. Release guards now require the current
  `docs/release/NOTES-<version>.md` draft and the 20-asset record in every
  release draft, scan all draft notes for self-version reference drift, and
  keep the release-notes page ordered with the current post first. The release
  notes keep all seven formats explicit, including Nix source builds and
  CI-built Flatpak/Snap bundles. External documentation link checking now skips
  only the current workspace version's unpublished GitHub release tag so the
  required release blog post can be prepared before the signed tag exists;
  older dead release tags still fail, with regression tests. The release-prep
  commit creates no tag and does not publish or modify `v0.8.0`.

- Published `v0.8.1` as the latest GitHub release: `sign-release-tag.yml` run
  `51436477783` signed annotated tag object `c08dbcf9a645b1e50590c3999616b210d347c20b`
  at commit `4a78a388efd872336adc3f7595d2200785bfd3d3`, and `release.yml` run
  `51436579750` built the 20-asset set and published it at
  `2026-12-23T21:18:27Z`. Verification passed exact asset names/sizes,
  `SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
  helper packages, embedded DEB signatures and metadata, the CycloneDX SBOM,
  build-provenance attestations for all 20 assets, and the release body against
  `RELEASE_NOTES.md`. The AUR recipes were re-pinned in commit `19cbca3e` to
  archive SHA-256 `707435fcad7fae22cfa4d7d911007c1365b7745869b9d3bd2fc9265abc139f15`
  (`python3 scripts/check-packaging-consistency.py` OK across seven formats),
  and `deploy-website.yml` run `51442341736` deployed the site with verified
  live `v0.8.1` pages, blog post, release link and RSS feed. `RELEASING.md` now
  uses the working `python3 scripts/check-packaging-consistency.py` command and
  valid `gh release view` fields (guarded by `scripts/check-root-release-docs.py`).
  External store channels remain unsubmitted, and no live privileged/Polkit
  action, real package install, service change, desktop pointer/tray click,
  external submission, store upload or real malware sample was run.

- The README Release badge now uses `?event=workflow_dispatch`, so it reports
  the latest successful manual release dispatch (`v0.8.1`) instead of the
  retired `main`-push failure; `scripts/check-root-release-docs.py` and a new
  mutation test guard the query from reverting.

## [0.8.0] - 2026-12-22

### Added

- Logs live daemon refresh now shows a localized one-second **Refresh in N s**
  countdown beside the daemon status (ported additively from open ClamUI PR
  #672) with countdown unit tests and Playwright coverage. Scan results now
  report skipped excluded paths, the matched exclusion rules, and skipped
  symlinks when no follow option is enabled; Quarantine's **Clear Old Items**
  loads a backend preview of all removable entries before confirmation and
  keeps earlier configured quarantine roots manageable through v2 directory
  identity. The landing site gained shared Report issue links (desktop, mobile,
  hero and docs headers), an explicit docs Home link, local SVG covers on all
  every blog post, three upstream-parity feature cards, and a blinking
  reduced-motion-safe terminal caret.
- The first-run window is restored to the original comfortable **900×700**
  (minimum 360×480) in `desktop/src-tauri/src/window_state.rs`, state revision
  3: older saved windows no larger than the largest former default (1120×760)
  migrate once to 900×700 while keeping their maximized state, and larger custom
  sizes or current-revision resizes are preserved. `desktop/a11y/flows.mjs` now
  runs every flow at the real 900×700 default viewport, drives either On this
  page chips or the compact selector, keeps the Preferences category tabs open
  at every width, and checks Overview at the default (hero and Scan
  Statistics above the fold) plus full fit at 1084×700. Synced design, UI
  inventory, release notes/readiness, scripting docs, website guides, status and
  ledgers; `scripts/check-layout-fit.py` now fails closed on the default window,
  revision, migration bound and maximized-flag preservation (34 guard tests), and
  the shipped 900×700 captures already match the restored default.
- ClamUI parity review advanced to `30dadbfd` (#673): Preferences no longer
  shows the clamd connection error when Auto falls back to clamscan or clamscan
  was explicitly chosen. This repository already shipped the `scannerSummaryText`
  behavior in `desktop/src/scannerSummary.ts` with six
  `desktop/tests/scannerSummary.test.ts` cases and the translated strings; a new
  Playwright Preferences flow pins both the Auto fallback summary and the
  explicit daemon error (43 flows total), and `parity-lock.json`, the parity
  matrix, status, signing guide/MDX mirror, UI inventory, settings guide/MDX
  mirror and release/ledger records are synced.
- **On this page** now lists only sections that actually exist on the current
  page: `desktop/src/SectionIndex.tsx` watches the mounted page with a
  `MutationObserver`, hides conditional chips such as **Latest scan**, Results and
  Acknowledged until their content renders, and re-measures the one-row lane when
  chips appear; `App.tsx` marks a missing target with a visible notice and
  focuses the fallback, while the About dialog lists `Escape` and tab-strip arrow
  keys. `desktop/src/pages/Logs.tsx` keeps both tab panels mounted and switches
  tabs for section jumps, `Scan.tsx` keeps Website URL selected for the shared
  overview and switches to Files & Folders for panel sections, and
  `Preferences.tsx` gives the selected category a focus target; focused tabindex
  targets show a visible outline. The Database page explains an already-current
  service update, and Preferences summarizes Auto falling back to clamscan
  through `desktop/src/scannerSummary.ts` instead of showing the daemon
  connection error as a failure. The 13 UI captures were recaptured after the
  bar became truthful (5 visibly changed, all reviewed), website-public copies,
  the reviewed manifest and provenance were refreshed, and AppStream is re-pinned
  in the follow-up pin commit.
- The built-in **EICAR self-test** is isolated from real scan results. The core
  `scanner.rs` marks its result `self_test`, skips history persistence, tray
  shutdown and `scan-complete` events, and `Scan.tsx`/`Results.tsx` label it
  **EICAR self-test** with no quarantine or exclude actions. `resultStore.ts`
  gains a memory-only `rememberTransient` slot so the lazily mounted Results page
  receives the self-test in the current session without persisting it; the
  self-test is also never counted as a YARA rule match.

- Added an additive book-style **Guide index** to the sidebar footer directly
  above Preferences, with search across views, sections, all 13 Preferences
  categories and every website guide/reference page in docs sidebar order, plus
  four Start here cards, a balanced three-fact summary card, and direct section jumps. Every data view now shows a compact
  **On this page** bar below its header with one-row section chips that fit
  naturally or collapse to a compact **On this page** selector, plus a **Guide index** route; `App.tsx` scrolls to and focuses the requested section
  after the page mounts. Preferences adds a **Guide index** route and selects a
  matching resolving **Learn more** guide for every category. Existing sidebar
  positions, page headers, card order and look remain unchanged. Added a
  published `guides/guide-index.md` page, updated the website preview/sidebar,
  UI inventory, design notes and release records. `scripts/check-guide-index.py`
  plus `scripts/tests/test_guide_index.py` guard sidebar order, docs
  groups/paths/titles/anchors, section anchors, Preferences guide URLs and all
  wired routes; new Playwright flows cover search, section jump/focus,
  Preferences deep links and compact bars. Updated unit/in-page screenshot
  captures and provenance. `scripts/check-screenshot-branding.py` accepts a
  reviewed refresh commit only while its stale AppStream pin is a strict
  ancestor awaiting the follow-up pin commit, so full-history CI stays green on
  the first push without weakening unreviewed-image or non-ancestor checks.
- Release publishing now has one canonical operator guide at the repository root:
  `RELEASING.md` documents the exact version bump surfaces, the signed-tag
  workflow, the `GITHUB_TOKEN` rule that requires explicit Release dispatch
  when the tag push starts no run, the 20-asset matrix (4 DEB, 4 RPM plus 4
  detached `.asc`, 6 AppImage = x86_64/aarch64 x `.AppImage`/`.sig`/`.zsync`,
  2 Flatpak, 2 classic Snap, SBOM, `SHA256SUMS`), draft asset and provenance
  verification, publishing, AUR re-pinning, live human verification boundaries,
  and stop conditions. The visual design guide moved to root `DESIGN.md`, the
  release skill is a thin pointer to `RELEASING.md`, and `README.md` links both
  guides. The release workflow now validates the workspace version and every
  expected asset filename, requires exactly 19 staged files before `SHA256SUMS`
  and 20 after, and publishes GitHub build-provenance attestations for all
  release assets (including exact versioned Snap architecture names);
  `scripts/check-repo-consistency.py` checks all eleven version surfaces
  (Tauri config, desktop/MCP/enforcement packages, AppStream, Flatpak, AUR,
  website) with mutation coverage, and `scripts/check-workflows.py`,
  `scripts/tests/test_repo_consistency.py` and
  `scripts/check-root-release-docs.py` (seven negative tests) guard the
  validation, attestation, version surfaces, links, boundary rows and stale
  17-asset count. The attestation action is pinned to the reviewed v4.2.2
  commit `4d101475d8b20a2381f78447822ac1eab6504dd8` after the online pin guard
  rejected a nonexistent SHA, and the Audit guide/MDX mirror use the direct
  rkhunter source URL so external link checks stay green.
  Stale ClamTk/Sway caveats, parity status rows, the ledger Open table and the
  0.8.0 notes were reconciled with the documented boundaries; closed ledger
  rows are preserved in an additive Closed table. Regenerated the doc map.
- Audit's hierarchy was refined again after the top-level review: **Deep scans**
  now sits directly below the status card, followed by **Essentials**, compact
  **Hardening checks** categories, and the **Acknowledged** archive. The
  misleading **Optional hardening** heading became **Hardening checks** with a
  clear note that these are recommended checks beyond Essentials, not
  optional-to-ignore requirements, and never change Protected status. Category
  names are stable and specific — **Firewall Details**, **Access Control**,
  **Automatic Updates**, **ClamAV Updates & Schedules**, **Intrusion Detection**,
  **SSH Security**, **Application Firewalls** — and every collapsed category
  keeps its scope description, readable status label, check count, and compact
  **Learn more** link visible instead of hiding guidance until expanded.
  Deep-result summaries now show readable per-tool status labels and the open
  results panel is bounded with internal scroll so long rootkit findings never
  bury checks again. Essentials now spells out the four checks that decide
  Protected status (ClamAV installation, virus database, ClamAV daemon, active
  firewall manager). Synced the guide/MDX mirror, UI inventory, design notes,
  website preview/showcase/features, release notes, fork status, catalogs,
  screenshot/manifest/provenance, and AppStream pin; the Playwright organization
  flow asserts the new order, stable labels, always-visible category
  descriptions/status/counts/guide links, keyboard toggling, collapsed child
  rows, and folded deep results. Added stale-phrase guards against the old
  bottom Deep scans order and hidden category descriptions.
- Audit's information hierarchy (`desktop/src/pages/Audit.tsx`) is reorganized for quick review: **Essentials**
  now comes directly below the status card, followed by compact attention-first
  **Optional hardening** cards, the **Deep scans** card, and the folded
  **Acknowledged** archive. Every optional category starts collapsed with its
  title left and status badge/chevron right, hiding its scope description and
  one compact **Learn more** link until opened; warning and unknown child rows
  also start folded while actionable Install/Start/Stop/Open/Authorize rows stay
  ready, and expanded categories persist across refresh or service actions.
  Completed deep results now sit in a `.audit-deep-results` **Latest deep scan results** disclosure
  that starts collapsed with per-tool status badges, opens after a fresh deep
  scan, and folds repeated **Finding** rows with their repeated title suppressed
  so saved rootkit output cannot bury the checks. Repeated single-check titles
  stay suppressed and collapsed bodies remain in the DOM for `aria-controls`.
  **Essentials** keeps its **Learn more** link and the Optional hardening wrapper
  points at `#optional-hardening`. The visual harness and accessibility mock
  mirror the essential active-firewall row and saved deep report, the Audit
  guide and MDX mirror, UI inventory, design notes, landing preview, showcase
  captions and feature copy were synced, and the Audit organization Playwright
  flow covers ordering, collapsed-by-default categories, keyboard toggling,
  collapsed child details, folded deep results, title suppression, one guide
  link per open category and the hide-missing filter. Catalogs were regenerated
  and screenshots, manifest, provenance and the AppStream pin were refreshed.
- Every desktop view now shares the Audit/Components visual language. Scan,
  Database, Logs, Components, Quarantine, Network and Profiles open with a
  compact `.summary-card` (heading, context line and three `.summary-fact`
  tiles), while Overview, Audit, Statistics and Results share one status-card
  style with labeled counters and state tint. Audit leads with **Essentials**,
  then compact attention-first **Optional hardening** checks (with their own
  **Learn more** link), then the **Deep scans** card with folded results above
  the bottom **Acknowledged** archive, and leaves no bottom-only primary
  actions. The landing page's illustrative preview
  mirrors the current Audit + Components layout, its showcase carries four
  reviewed captures including Components, and the Audit/Settings guides, feature
  copy, UI inventory, design notes and MDX mirrors were synced. Added two
  Playwright organization/parity flows (27 total, 171 Bun tests), refreshed all
  13 captures (10 changed) with reviewed manifest/provenance, and regenerated
  catalogs to 1,877 messages (Japanese draft 1,389).
- Audit and Components received a second clarity pass. Audit now leads with one
  `.audit-status` card carrying labeled **Issues / Warnings / Passed / Unknown**
  metrics, moves **Learn more** into the opt-in controls row, nests completed
  deep-scan results inside the **Deep scans** card, flattens **Essentials**,
  and groups informational tiers under **Optional hardening**; background audit
  refreshes no longer fire a duplicate summary toast. Components adds a **Host
  environment** card that names the detected host family, package format
  (Flatpak, AppImage, Snap, DEB, RPM, AUR, Nix or native/source) and whether
  automatic installation is available, and disables automatic actions with a
  manual-command explanation when the host has no installer or supported
  ClamAV service manager. ClamAV daemon control now supports systemd, OpenRC
  and runit through fixed commands, and installation-format detection names
  Snap, Nix and Arch packages as well as AppImage. Desktop page-header action
  buttons now stay on one right-aligned row until the narrow breakpoint.
  Added `componentsView` unit tests for every distro family plus NixOS manual
  and Alpine-in-Flatpak UI flows (25 total), expanded host/format Rust tests,
  refreshed the 13 screenshots and updated catalogs to 1,860 messages (Japanese
  draft 1,391).
- Reviewed ClamUI's next translation-only commit `da7d8854` (upstream #667), which refines Estonian Weblate translations. Synced its 26 refreshed entries into `po/et.po` (including corrected singular/plural database-age strings and the updated Contributors, Paths, Debug, Phishing and General labels), advanced the `parity-lock.json` pin to `da7d8854700c129a6b0f60008cac7c5491c80139` (reviewed 2026-12-19), and refreshed the current-pin references in the parity matrix, fork status, signing guide and release notes; `check-upstream-freshness.py` reports zero drift.
- Upstream Freshness now watches more than repository heads: every reviewed
  source pins its latest release tag plus a digest of the release notes and
  assets, the ClamUI site/docs pages and sitemap and the ClamAV project site are
  pinned as readable-text fingerprints, and the host ClamAV engine release has
  its own pin. One issue is opened on drift, the report is uploaded, and a clean
  run closes the issue automatically.
- Japanese is tracked as a gettext draft: `po/ja.po` carries 1,391 of 1,860
  messages imported from ClamUI, adapted to this product's names, and updated
  with upstream's YARA-X translations. It stays out of the language picker and
  every package until complete, but its display name and date format are
  already wired; the cross-layer guard now keeps draft catalogs out of the
  shipped-locale lists.
- Audit now exposes explicit **Start**/**Stop** controls for installed fail2ban and CrowdSec services. Choosing one asks for graphical administrator authorization and invokes trusted root-owned `pkexec` and `systemctl` paths directly with a fixed service/action allowlist (`fail2ban`/`crowdsec`, `start`/`stop`) and no shell; cancellation changes nothing, success reports and refreshes the audit, and the controls never run when the app opens, refreshes, minimizes, or exits. The new `audit.service_action` IPC operation is allowlisted, mocked, flow-tested, documented in the Security Audit guide, and guarded by a cross-layer contract.
- Audit and the other main views now guide users in place. Every Audit section carries a description and a **Learn more** link to its guide anchor, the page header leads with **Run all security scans** and **Refresh audit**, and a Deep scans card with individual **Run {tool}** buttons keeps completed results folded in a **Latest deep scan results** disclosure. A shared `HelpLink` component powers **Learn more** actions across Audit, Components (including per-component ClamAV manual links, with no Audit cross-link), and every top-level view including Preferences, which also offers section-level links for Appearance, Language, YARA Rules, YARA-X and System Information. Refreshing the standard audit keeps completed deep-scan results, one failed deep tool no longer hides the others, and trusted root-only executables such as Arch's `0700 root:root` rkhunter are accepted while deep tools never come from `PATH`.
- Audit and Components now let you set up missing security tools without leaving the app. Missing ClamAV components, the ClamAV daemon, fail2ban and the optional deep-scan tools show an **Install {name}** button that asks for administrator authorization and runs the allowlisted package-manager plan from `crates/linux-defender-core/src/audit/packages.rs` through trusted `pkexec` (no shell, 900-second bound); Fedora Atomic reports that a reboot is required and the row refreshes afterward. Installed ClamAV daemon rows can be started or stopped with **Start clamd**/**Stop clamd** through the expanded `audit.service_action` allowlist (`fail2ban`, `crowdsec`, `clamd`), and a newly installed deep-scan tool runs right after installation. Components no longer shows a copy-only warning or an **Open Security Audit** cross-link; copyable commands remain as a manual fallback. The ClamAV daemon status resolves the installed unit (`clamav-daemon`, `clamd@scan`, or `clamd`) instead of assuming Debian's name. Audit's launcher and action rows are spaced and wrap on narrow windows so the layout stays readable. The new `audit.install_target` IPC operation is allowlisted, mocked, flow-tested, documented and guarded by a cross-layer contract.
- Statistics dates and counts follow the selected language, so Japanese and
  Chinese read `2026/02/03` instead of a locale-guessed order.
- Optional YARA-X second engine: `crates/linux-defender-core/src/yara.rs`
  (Cargo feature `yara`, enabled by the desktop app and left out of the
  `linux-defender-scheduled-scan` package build) adds downloadable YARA Forge
  rule packages (`core`, `extended`, or `full`). It is off by default; turning
  it on in **Preferences → YARA-X** or running `linux-defender yara update`
  downloads a package only after the published SHA-256 checksum verifies it,
  updates it weekly, stores rules and compiled data owner-only, and skips
  individual rules YARA-X cannot compile. Enabled scans run it after ClamAV on
  the same files and exclusions; scheduled scans explicitly stay ClamAV-only.
  Matches appear as `YARA.<rule>` **Rule match (YARA)** indicators, are never
  auto-quarantined (device scans, scheduled scans, CLI `--quarantine`, and
  **Quarantine All** leave them in place), and stay available for individual
  review. `linux-defender yara status|update|scan` covers the CLI, the settings
  and CLI output are translated in every shipped catalog from upstream's
  translations, and the new YARA guide is linked from the site guides,
  settings, scanning, quarantine, FAQ, troubleshooting, CLI and configuration
  references. No YARA rules are bundled. See
  [Scan with YARA rules](https://linux-defender.github.io/Linux-Defender/docs/guides/yara/).
- `scripts/merge-catalogs.py` now decodes PO escapes correctly (so a new
  leading-newline fallback is a real newline instead of a literal `\n`), keeps
  draft catalogs genuinely partial instead of filling their old gaps with
  English, and the catalog header duplicated translation lines are removed.
- CI now tests the core crate on **Debian 12 and Fedora 41** as well as Ubuntu. The
  test workflow builds each in its own container (`distro` job, matrix, `fail-fast:
  false`), so a glibc, OpenSSL or compiler difference between the distros the
  formats target is caught before a tag rather than after it. The desktop WebKit
  build keeps its pinned `ubuntu-22.04` job. The first run caught its own
  environment assumptions: the suite runs as a desktop user and the image gets
  a `/etc/machine-id`, because root reads "unreadable" fixtures and sealed
  credentials need that id.
- The shipped screenshots are checked against the live UI, so they cannot go stale again. `scripts/check-screenshot-freshness.py` re-captures every view through the harness and fails when a committed image differs by more than antialiasing noise (0.2% of pixels); it starts the dev server itself, reuses one already on 1420, and stops only the one it started. The automated gates run its history mode, which fails when the visual surface moved without a re-capture, proving both ancestry and timestamp against `screenshots/verified.json`, a small record of the UI commit each capture was checked against, so a rewritten history cannot slip through and a pixel-identical UI change still needs an explicit re-verification - pixels are machine-specific, because CI's Chromium laid text out differently and made every image differ by 3-37%. Eleven negative tests cover a swapped image, a resized window, a missing capture, and a stale history.
- The Discussions tab belongs to the maintainer again. Every blog thread was deleted on 2026-12-12 except the welcome thread #36, and that decision now lives in `discussions-policy.json`, which `--sync` reads: it reports each post as `pending` with the reason instead of seeding, so a maintenance run cannot quietly refill the tab. `--apply` remains the explicit override.
- A ClamAV desktop-app comparison, written for this project rather than copied. It lists Linux Defender honestly, including the rows where ClamUI or another app is the better choice, and its figures were read from the repositories (release assets, catalog counts, audit modules) rather than from upstream's page.
- The thread body now reads for an article as well as a release, so a thread under an article no longer talks about "the release", and the site says plainly why there is no Discord or chat room to mirror: an unread, unsearchable room is worse than a documented channel.
- Removal is documented for every format, and the local uninstaller is named. `uninstall.sh` existed and worked - it keeps every byte of user data - but no published page mentioned it, so a reader who installed by hand had no documented way back. The guide now covers DEB, RPM, Flatpak, Snap, and the script, and `check-install-guidance.py` fails when that section disappears.
- The release notes and the release posts link each other. The notes page lists every release post and the blog, and both release posts link back to the notes, so a reader arrives at the written record from whichever end they started. A test fails when a release post and the notes page stop naming each other.
- The blog explains the subject the app sits on: *Do you actually need antivirus on Linux?* answers where a desktop scanner earns its place, and *How ClamAV actually works on your desktop* covers `freshclam`, `clamscan`, `clamd`, `clamdscan`, where the database lives, who owns its updates, and why access-based scanning needs a daemon. Every claim in them is checked against this code, and both pages build and pass the link gates.
- `AGENTS.md` now carries the visual-design rules that keep a UI change consistent with `DESIGN.md`: one look per control type, tokens instead of hard-coded values, no raw WebKitGTK chrome, one focus system, both themes plus the system accent as an accent *pair* held equal by the palette gate, and before/after screenshots.
- Documentation indexes now carry a breadcrumb back to the project root, and the parity matrix names the reviewed ClamUI pin. The matrix still ended at a 2026-12-08 row while `parity-lock.json` recorded a 2026-12-10 review, so the review is written up and `scripts/check-parity-matrix.py` fails when the lock outruns the document.
- Absolute links back to the project site are now checked. The dead-link gate only follows relative paths, so a README or doc pointing at a page that has since been renamed stayed broken and green; `scripts/check-site-links.py` follows those links, skips template placeholders, and fails on a 404 or 410.
- Blog discussions now share one documented body. The first two release threads had drifted (one said "still belong", the other "belong"), so both are rewritten from a single template in BLOG-COMMENTS.md, and `scripts/check-blog-discussions.py` verifies every post's giscus term offline and, with `--sync`, against the same endpoint the browser uses.
- A cross-format payload gate now checks that all six GUI formats install the same desktop entry, scalable and raster icons, AppStream metadata, file-manager actions, and license, and that the helper-only RPM still ships only its helper, policy, and license. It resolves each manifest's own app-id variable, so `data/$_id.desktop` and `data/$APP_ID.desktop` are recognised rather than reported as missing.
- A new gate audits the app's controls the way a person clicks them: every page id must be reachable from the navigation (and every navigation entry must have a page), no two destinations may share a shortcut, every operation the UI calls must be on the runtime allowlist, and the shortcuts the documentation promises must be the ones the app binds. All four hold today; the gate keeps them holding.
- A regression test proves the saved-Fedora-`freshclam.conf` case: an unreadable distro config on disk must never become the answer, and the default database directories still decide. Upstream clamui fixed the equivalent bug in #550 today; this code already handled it through `directive()` returning `None` on a read error, and the pin is advanced to record the review. Screenshot-only upstream commits carry no code review obligation.
- `local-run.sh --verify` runs the parity guards that previously only ran inside `deep-audit.sh` (`check-gate-wiring`, `check-scripts-index`, `check-file-modes`, `check-signature-feeds`, plus the two cloud gates). Redundancy at the point a person decides to push, so no guard depends on a single entry point surviving a refactor.
- Fail-closed guards were extended for this pass: `check-changelog-coverage.py` rejects duplicate `[Unreleased]` headings, `check-release-copy.py` scans `SECURITY.md`, `CHANGELOG.md`, `RELEASE_NOTES.md` and the 0.8.0 notes draft, `check-format-coverage.py` requires FAQ/signing/desktop-integration parity and rejects the app-path overcount, and `check-stale-phrases.py` denies each corrected claim.

### Changed

- Host tool resolution now includes NixOS `/run/current-system/sw/bin` and
  `/run/wrappers/bin` fallbacks for trusted host stat/readlink/pkexec, firewall
  probes, database updates and helper client tools; `nix/README.md` and the
  installation guide describe the paths and the Nix package/VM test contract is
  unchanged.
- The responsive shell and scan flow were tightened without removing or reordering
  existing destinations: the **On this page** bar stays one thin three-column row
  at every width (label, fitting chips or a compact section selector, and
  **Guide index**), so chips no longer clip or wrap into a thicker second row; narrow windows use
  one horizontally scrollable sidebar rail that scrolls its active view into view
  and hide the duplicate shell title. The default first-run window is 1084×700
  with a one-time migration for legacy saved windows that did not exceed it, and
  Overview's compact spacing fits its hero, statistics, protection checks and
  Quick Actions at that size. **Scan overview** now sits directly below **On this
  page** and above the **Files & Folders** / **Website URL** tabs, while a
  finished scan (including header Quick Scan from another view) switches to Files
  & Folders, scrolls **Latest scan** into view, and focuses it while keeping it in
  its accepted place above the shutdown and Full System Check cards. The
  Guide index toolbar sits above a balanced Start here grid that steps to four
  columns only at 1100px. `scripts/check-guide-index.py`,
  `scripts/check-scan-layout.py`, `scripts/check-layout-fit.py` and their
  mutation tests guard these rules, and Playwright flows cover Quick Scan focus,
  Overview fit at 1084×700, narrow alignment/rail behavior, and overflow at
  1084×700 through 360×480; docs, site guides, UI inventory and design notes
  match. Recorded the earlier `docs/DESIGN.md` → `DESIGN.md` root move in
  `docs/ledger/REMOVALS.md` so the removal registry passes locally as well as in
  shallow CI checkouts.
- The 0.8.0 release-notes draft and readiness handoff now match the shipped app:
  they describe the **Install {name}** setup actions, **Start**/**Stop clamd**
  controls, the Deep scans card with folded results and the removed Components
  Audit cross-link, and `check-stale-phrases.py` rejects the removed **Open
  Security Audit** claims, old bottom-launcher wording and hard-coded UI-flow
  count. The package workflow route comments and regenerated POT/catalog
  source-line references are recorded as well.
- The local MCP assist helper is hardened too: `sanitizeToolText` strips complete CSI/OSC escape sequences and credential-shaped values or bearer tokens before truncation, timed-out subprocesses are killed with `SIGKILL`, `ld_online_preflight` checks key presence only from `secret-tool lookup` exit statuses without retaining or returning the secret, and `ld_helper_probe` verifies the installed and packaged Polkit action, every `auth_admin` session gate, regular-file type and non-group/world-writable mode. Its sanitizer test runs in `check-all.sh`.
- The privileged updater paths are hardened too: elevated `freshclam` restart and forced update resolve `pkexec`, `systemctl`, `freshclam`, and the transaction `sh` only from trusted root-owned system locations instead of `PATH`, with tests pinning the trusted lookups and the forced-update shell resolution.
- Refreshed the remaining compatible dependencies: 18 Cargo crates, the site's
  `@astrojs/sitemap` 3.7.8, the assist server's
  `@modelcontextprotocol/server` 2.6.0, and TypeScript 7.1.2 in the desktop and
  assist workspaces, with both Bun locks, the Flatpak Cargo sources and the
  dependency inventory regenerated. Tauri API 2.13 (GTK/GLib) and site
  TypeScript 7 remain explicitly held.
- Dependabot discovery is staggered across the week (Cargo Monday, desktop
  Tuesday, site Wednesday, assist Thursday, Actions Friday) with a 14-day
  cooldown, so one sweep cannot queue five PRs and the whole matrix at once and
  each release matures before a PR opens. Dependabot has no `biweekly`
  interval; the checker rejects that value, a shorter cooldown, a non-`auto`
  rebase strategy and malformed schedule combinations, with six negative tests.
  It also accepts `interval: cron` with a five-field `cronjob` as an unused
  alternative; the shipped schedule deliberately stays on the readable weekly
  `day:` form.
- Removed the stale Dependabot `@tauri-apps/cli >= 2.13.0` ignore (2.13.1 ships
  and builds everywhere). The duplicate dynamic CodeQL entry cannot be deleted
  or disabled through the API (`422 Unable to disable this workflow`) and its
  default setup is not configured; it stays dormant, the checked-in
  `.github/workflows/codeql.yml` is the only analysis that runs, and the
  limitation is recorded in the history rather than claimed fixed.
- Refreshed the reviewed dependencies: `icu_casemap` 2.4, `rusqlite` 0.44
  (bundled), Vite 8.4.4, Tauri CLI 2.13.1, Astro 7.5.2, Playwright 1.66,
  Starlight 0.43.3, markdown-satteri 0.5 and LHCI 0.17, with both JavaScript
  lockfiles, the Flatpak vendored sources and the dependency inventory
  regenerated.
- The Quit confirmation now matches its documentation: if a cancelled scan does
  not stop within five seconds the window stays open, rather than closing with
  the scan's fate unknown.
- A captured window can be checked as text. `scripts/describe-capture.py` reports a screenshot's PNG signature, size and aspect, dominant colours, a blank or unpainted verdict, and an optional terminal rendering, so a layout can be reviewed without putting an image into an assistant's context; the gate covers it and `AI-ENFORCEMENT.md` names it as the fallback.
- A site page can no longer go missing from the navigation. Starlight publishes a page whether or not the sidebar lists it, so a page dropped from the sidebar stays live but unreachable, and an entry pointing at a removed page failed the build only when that group was first opened; `scripts/check-site-navigation.py` now compares the content folder with `website/astro.config.mjs` in both directions, records the two root pages that are published without a slot, reports an exception that the sidebar now lists or whose page vanished, and is wired into the gate with its negative tests.
- A shared setting key can no longer drift. Every constant exported from `desktop/src/settingsKeys.ts` is checked against the core's named settings defaults, so a switch cannot save into a key that does not exist.
- The shut-down preference is reachable from the Scan screen and documented where it can be found. The Scan page shows one **Shut Down When Done** card that saves `shutdown_after_scan` and `shutdown_after_manual_scan` together and says what each outcome did, beside a Full System Check card; the configuration editor groups the same two keys and no longer claims to save them immediately.
- Host configuration approvals have one page to point at. [Polkit approvals](/Linux-Defender/docs/reference/polkit/) names the shipped policy action and its defaults, the agent each desktop needs, the `pkaction` and helper checks that show whether an approval can be prompted for, and what Linux Defender will not do; the guide and the cross-layer feature matrix reference it.
- Custom themes are documented down to the variables. The configuration reference now states which theme wins when the desktop changes scheme, lists the real CSS variables grouped by what they control, and states the folder, reload, symlink, and 256 KiB rules.
- The comment count no longer disagrees between the box and the discussion. giscus answers two numbers for one thread - `totalCommentCount` for the whole thread and one page of `comments` - and reading only the page slice makes a busy thread look empty. The checker compared the wrong one. One thread now serves both doors, a comment is never mirrored into a second place, deleting is a separate confirmed verb because every deletion has to be restored by hand, and `BLOG-COMMENTS.md` states the contract the tests now enforce.
- The comment box no longer creates a second thread when the first reader comments. giscus binds by the page's `<title>`, which was `How ClamAV actually works on your desktop | Linux Defender Documentation`, never the term the widget computed - so giscus found nothing and made discussion #53 beside the seeded #52. Blog pages now publish the thread's own term as their title (`Head.astro`), every post was rebuilt and re-checked by the endpoint the browser calls, #52 is closed as superseded with a pointer to #53, and the reader's comment stays where they wrote it. `--sync` now fails on two open threads sharing a title, compares the binding by node id, and the four posts are rebuilt, bound, and verified.
- The website version gate no longer reads a blog link as a version claim. Linking a dated post is the same record as the archive the gate already exempts, addressed instead of embedded, so `/blog/` lines are skipped while every actual current-version claim is still checked - proven by planting a stale claim and watching it fail.
- The Pages deploy can no longer be aborted by a third-party apt repository. `packages.microsoft.com` answered 403 on the `ubuntu-latest` image, `apt-get` failed, and Playwright aborted before installing a single package; the Chromium install now retries, falls back to the browser alone, and proves the browser launches before the build depends on it, because Mermaid renders in a real browser. `scripts/check-workflows.py` fails if that hardening is removed.
- The React best-practices skill keeps both compiled names again. Upstream renamed its generated guide to `REFERENCE.md` and deleted `AGENTS.md`; the upstream file is back as the canonical `AGENTS.md`, `REFERENCE.md` stays as a byte-identical twin, `SKILL.md` and the README point at both, and the gate plus `scripts/tests/test_skill_twins.py` fail if they drift.
- The launcher no longer lets an unwritable stderr change its exit code. Every diagnostic used `eprintln!`, which panics when stderr is full or closed, so a deliberate 2 for a non-Unicode argument or 1 for a failed startup became 101. Found while reviewing upstream clamui #558, which changes the same six call sites; `desktop/src-tauri/tests/launcher.rs` fails if an `eprintln!` returns.
- The vendored React best-practices skill pointed at a file upstream renamed. claude-skills moved its compiled guide from `AGENTS.md` to `REFERENCE.md` and deleted the old path, so the pinned pointer was dead; the skill, its README, the documentation map and both locks now follow the rename, and the reviewed pin is `1b7bffcd` (2026-12-11).
- Signature updates stay the distribution's job, and the docs now say so where a user looks for it. Debian, Ubuntu, Fedora, and openSUSE already enable FreshClam through a service or timer, so the app ships no automatic updater, never replaces the engine, and never schedules a competing one; it offers an update on request from the Database page. `scripts/check-clamav-upgrade-guidance.py` fails if that guarantee or its documentation drifts.
- A database update the app cannot perform now says so before it starts. When another `freshclam` already runs and the app would therefore have to launch its own copy, the request is answered immediately with the reason and the command that clears it, instead of starting a process that only refuses. The stop hint is chosen for the actual host: the unit name where the unit exists, the signal itself on a Snap or a systemd-free distribution, and never a Snap instruction for a host daemon.
- Save & Apply no longer answers a click with nothing. Three silences were found: the handler returned early while the configuration files were still loading, a newly picked file was not counted among the pending proposals so a page that looked dirty reported "no changes", and an invalid draft was discarded without a word when the section lost focus. Each now names its reason, a file picked but not confirmed is explained instead of ignored, and Detect opens a configuration file it found but cannot yet read rather than calling it missing. The header Save button carries the reason it is dark. A new blocking gate, `scripts/check-app-control-feedback.py`, proves every button in the app is wired and gives feedback, with negative tests that recreate each bug.
- The catalog merge helper can no longer overwrite a translation. It filled every empty `msgstr`, including reviewed entries that `msgmerge` had just reverted, and rewrote whole catalogs through a block parser that mangled a wrapped `msgstr` into an invalid file. It now fills only messages the template did not have before, edits nothing but that one line, keeps every `msgstr[n]` plural form, and running it twice changes nothing. Seven tests pin those guarantees, and the translation review report is regenerated in the same step.
- The homepage's interface preview now matches the desktop app it depicts. It listed eight destinations, omitted Components and Statistics, and put Preferences in the primary list although the app keeps it in a separate "More views" group. The card now mirrors all nine primary destinations plus Results, Profiles, and Preferences, and a new gate compares the two so the illustration cannot drift again.
- The upstream URL gate no longer downgrades to a deferral when GitHub's API rate-limits the egress probe. Both anonymous transports share one address and see the same 403, so a busy hour read as "egress unproven" and the whole 23-link inventory was skipped; it now confirms reachability through the authenticated client and verifies every link again (23/23). The rescue is scoped to `api.github.com`, so a genuinely unreachable host still defers.
- The upstream freshness gate no longer reports a GitHub rate limit as a broken skill source. Its `default_branch` lookup was the one anonymous API call without the authenticated-client fallback that the parity pins already used, so a throttled address looked like a fetch error three times over. It now asks `gh` and only raises when both fail.

### Fixed

- Closing the 0.8.0 release can again leave an empty `[Unreleased]` section:
  `scripts/check-changelog-coverage.py` accepts the release commit's empty
  section as the next-cycle placeholder, while a non-empty section with no
  `###` headings or bullets still fails; two negative tests cover both shapes.
- Preferences now keeps all thirteen wrapped category tabs open at every
  supported width, including the restored 900×700 default window, instead of
  replacing them with a compact category dropdown. Removed the category select
  from `Preferences.tsx` and its 900px/720px hiding rules from `styles.css`;
  `scripts/check-layout-fit.py` and its mutation tests (36 total) fail closed if
  any select returns inside the category navigation, a dropdown class returns,
  or category groups are hidden, and the Playwright responsive sweep asserts all
  13 tabs stay visible across every window size.
  Screenshots remain pixel-identical and `screenshots/verified.json` records the
  new UI digest.
- Fixed the NixOS audit/firewall and forced-update path gap tracked by upstream
  #561/#564 by resolving fixed host tools from the current NixOS generation and
  wrapper directories while keeping owner, mode and executable trust checks.
- Every manageable window size now keeps the interface inside its bounds.
  `desktop/src/SectionIndex.tsx` measures the natural-width chip track and
  switches the **On this page** lane to an accessible compact `<select>` whenever
  the visible section chips do not fit completely, so the bar stays one thin row
  with a fixed label and **Guide index** button instead of clipping chips; the
  Guide index button collapses to its icon at 440px and narrower.
  `desktop/src/styles.css` wraps Scan Profile fields, preference rows, result
  threat rows, and config/integration paths by content width so selects and
  actions never crush descriptions; Preferences keeps all thirteen wrapped
  category tabs open at every width instead of a compact category select; Scan
  actions stay single-column except 600–720px and
  ≥740px (four columns at ≥1280px); Overview's Latest scan threats render as one
  vertical wrapped list; and the ≤600px header keeps every action reachable with
  an icon-only folder button, a short **Quick Scan** label, and 30px window
  controls. The native system-titlebar header now ellipsizes its page title
  instead of painting it under the actions and collapses the folder action to
  its icon at 721–820px where the header shares its row with the full sidebar.
  Five Playwright responsive flows replace the old overflow-only checks, sweep
  all 13 destinations across fifteen widths from 360×480 to 1440×900 for
  overflow, overlap, clipped chips, collapsed selects and unreachable controls,
  and verify the native-titlebar header title/actions and Preferences header
  stay clear at intermediate widths (46 flows total). `scripts/check-layout-fit.py` (36
  mutation tests) and `scripts/check-guide-index.py` (18 mutation tests) guard
  the chooser, wrapping rows, always-open Preferences category tabs, compact
  header, and Overview list fail-closed. Docs, DESIGN, UI inventory, release notes, website guides and
  screenshots were synced; five of fourteen 900×700 captures changed and were
  reviewed, with the manifest/provenance refreshed in `84ed9f00` and AppStream
  pinned to that screenshot commit in the follow-up pin commit.
- Scan checks for a missing ClamAV scanner before starting. When the host lacks
  the required `clamscan` or `clamdscan`, `desktop/src/scannerTool.ts` selects
  that component's install hint and `Scan.tsx` shows a warning banner with a
  **Components** link, disabling **Start Scan** and **Run EICAR Test** instead
  of failing with `No such file or directory (os error 2)`. Quick scans and
  shortcuts check first too, Run EICAR Test checks status before creating its
  test file, and a failed component lookup refuses to start; added unit tests
  and three Playwright flows. The website scanning guide and UI inventory match;
  all 14 shipped captures were recaptured with no pixel changes and
  `screenshots/verified.json` was refreshed in the same commit. (Upstream
  ClamUI #671, pin `5d45dd29`.)
- The weekly Doc Links workflow now closes its **Dead external documentation
  links** issue once every link passes, matching Upstream Freshness; the
  removed Maxsecure-Antivirus-2026 URL is kept as historical text without a
  dead link, and `scripts/check-workflows.py` plus a mutation test guard the
  clean-run close step.
- Quarantine deletion no longer trusts a copied directory marker. A v2 marker in
  `quarantine.rs` binds the random id to the quarantine directory's device and
  inode (`DirectoryIdentity`), so a replacement or unmounted root, a copied
  marker, or a legacy plain-UUID marker keeps the entry instead of treating a
  missing payload as proof it was deleted; `tests/quarantine.rs` covers the
  copied-marker and legacy-marker cases.
- A freshclam service update now distinguishes a confirmed replacement, an
  already-current database and an unconfirmed request. `updater.rs` adds
  `service_database_current` and `ServiceUpdateOutcome` so a current database
  (three days old or newer) stays protected and the Database page says protection
  stayed up to date instead of warning, while a stale or unknown database keeps
  the conservative warning or prior status; `host.rs` reports a future database
  timestamp as unknown age (`database_age_days`), and `desktop/src-tauri/src/tray.rs`
  restores its settled status when an unconfirmed request proves nothing.
- Debian helper installation works with modern GnuPG. `privileged.rs` exports the
  pinned key `F0325E26C3FD0BD872B623D7507AED3D98148CD6` into the temporary
  keyring instead of copying `pubring.gpg`, checks for a root-owned executable
  `/usr/bin/dpkg-sig`, and reports clear `dpkg-sig`/GnuPG errors; the DEB declares
  `dpkg-sig` and `gnupg` in `debian/DEBIAN/control`, and installation docs explain
  the host prerequisites for non-DEB formats. `check-packaging-consistency.py`
  rejects the old keyring assumption and unpinned bootstrap shapes.

- The two cancelled-scan CLI tests no longer race process startup. Their fake
  scanner now writes an isolated marker file and `wait_for_scanner_start` in
  `crates/linux-defender-core/tests/cli.rs` waits for it before sending SIGINT,
  so a loaded CI runner cannot deliver SIGINT before the CLI installs its signal
  handler and kills the child without exit code 130. Both tests still assert the
  cancelled JSON/text output and never an all-clear.
- Every commit can now be its own workflow-triggering push. GitHub only creates `push` runs for the tip commit, so the pre-push guard (`scripts/check-push-ref.py`) now refuses a `main` update carrying more than one new commit; `scripts/tests/test_check_push_ref.py` covers the allowed single commit, the multi-commit refusal, and an unverifiable range. To keep a visual change and its verification in one commit, `scripts/check-screenshot-freshness.py` now records `ui_digest`, the `visual_sources_digest` SHA-256 over the exact visual-source paths and bytes, in `screenshots/verified.json` instead of requiring a follow-up commit that names its own SHA; legacy records without `ui_digest` keep the ancestry and timestamp checks. `scripts/tests/test_screenshot_freshness.py` proves same-commit verification passes and digest drift fails, and the live `--capture --serve` run still matched all 13 shipped captures pixel-for-pixel.
- The reported 0.7.6 Flatpak symptom was investigated live without claiming an exact reproduction: the installed 0.7.6 system Flatpak (`c745b232`, built from `ae87804a`) was driven through all 12 pages and every Preferences tab under X11 with WebKit's inspector and produced no console/JS errors, and its journal and debug log contained no app failure or matching wording. A concrete intermittent frontend failure was found in current `main`: `desktop/src/pages/useActivityRefresh.ts` called ES2024 `Promise.withResolvers`, which fails as `Promise.withResolvers is not a function` on older WebKitGTK 4.1 builds such as Ubuntu 22.04's. It now uses a local deferred Promise; `desktop/tests/activityRefresh.test.tsx` runs the hook with `Promise.withResolvers` removed and covers coalescing, serialization and hidden-tab dirty refreshes, and `scripts/check-frontend-guards.py` rejects post-ES2022 runtime built-ins with a negative test in `scripts/tests/test_frontend_guards.py`.
- The current AppImage GUI failed to start and is fixed. The launch-directory fix (`2f7064cd`) restored the caller's cwd for relative CLI paths, but the bundled WebKitGTK resolves its helper processes through `././/lib/<triplet>/webkit2gtk-4.1` relative to `$APPDIR/usr`; the window aborted with "Unable to spawn a new child process ... WebKitNetworkProcess". `common.rs` now exposes `appimage_gui_cwd` and `restore_appimage_gui_cwd`, and `desktop/src-tauri/src/runtime.rs` calls it after `builder.build(...)` (so the single-instance plugin has already seen the caller's directory) and before `app.run(...)` (where setup creates the webview and starts WebKit). A core unit test covers the validation boundary and `scripts/check-source-invariants.py` guards the call order; the fix was verified live in the AppImage AppDir layout with a clean environment and relative GUI/CLI arguments.
- The brief startup error flash reported on 0.7.6 now has a concrete cause and fix. `tauri-plugin-notification`'s injected init script calls `plugin:notification|is_permission_granted` at page start; `desktop/src-tauri/capabilities/main.json` did not grant it, so every launch raised an unhandled rejection before React mounted. That queued `boot-diagnostics.js`'s pre-React failure placeholder, which was shown at `DOMContentLoaded` and removed only when React mounted; the exact wording the user remembered could not be matched, but the failure shape is real and reproduced. New diagnostics in the rebuilt binary recorded the exact reason, `Command plugin:notification|is_permission_granted not allowed by ACL`, while the old 0.7.6 Flatpak commit `ae87804a` has the same missing grant and recorded `+3ms unhandled promise rejection`. The read-only `notification:allow-is-permission-granted` capability is now granted (not `notify` or `request_permission`), `boot-diagnostics.js` records the rejection reason in its event trail, `desktop/tests/bootDiagnostics.test.ts` pins that trail, `scripts/check-source-invariants.py` guards the grant, and a clean live launch now records only boot script + DOM ready with no rejection. The installed system Flatpak is left unchanged.
- The recorded hardening deferrals are closed. `config.rs` now validates only changed values and cross-key constraints, `config.save` reports `privileged_write_failed` and the helper-trust dialog re-checks `privileged.status` to detect a missing, untrusted or version-mismatched helper with a translated **Update Helper** action; staging opens every source directory and leaf through `openat`/`O_NOFOLLOW`; `urlscan` has a cancellable job and public-resolution guard; host/audit commands drain bounded pipes without waiting on descendants; non-UTF-8 crontabs are refused; openSUSE `os-update.timer` and both reboot-needed markers are audited; `atomic_write` creates parents without following symlinks; registered secrets are redacted as bare text; tray profile labels are sanitized; and `release.yml` verifies tags before signed builds. Unit, integration, desktop, translation and workflow tests cover every path.
- CodeQL no longer scans generated dependency output. The Rust extractor in
  `build-mode: none` walked the workspace after the workflow built YARA-X, so
  774 `rust/unused-variable` alerts were recorded against generated
  `target/debug/build/cranelift-codegen/.../out/isle_*.rs` files. Both CodeQL
  init steps now load `.github/codeql/codeql-config.yml`, which ignores
  `target/` and the other untracked build trees, and
  `scripts/check-repo-consistency.py` fails if the config-file reference or the
  `target/**` exclusion disappears.
- The `--fresh` screenshot check now honors its output directory: `scripts/check-screenshot-freshness.py` passes `SCREENSHOT_OUT` to `scripts/capture-screenshots.mjs`, so a non-default comparison directory is actually populated instead of the harness always writing `/tmp/screenshot-check` and reporting every image missing. `test_screenshot_freshness.py` pins the handoff.
- Every package and site workflow now rebuilds when a file it actually reads changes. The packaging path filters list `AUTHORS`, `LICENSE`, `signing-key.asc` (all embedded by the core crate) and the restored `rust-toolchain.toml`, now a real toolchain file pinned to 1.100.1 with `clippy`/`rustfmt`, matching every workflow's Rust toolchain setup and the distro test container. The Nix filter covers `vendor/**` and `assets/**`, the website filter covers `screenshots/**`, `icons/**`, `CHANGELOG.md` and `RELEASE_NOTES.md`, the SBOM filter covers `Cargo.toml` and `desktop/package.json`, and Workflow Audit filters on `.github/actions/**` and `.github/zizmor.yml`, both backed by real files (`.github/actions/README.md` and `.github/zizmor.yml`). `scripts/check-workflows.py` fails when a filter names a missing path or missing glob prefix, when a required build input is omitted, when zizmor loses either restored path entry, when a packaging filter loses `rust-toolchain.toml`, when Flatpak or Snap loses its standalone `tags: ['v*']` trigger, or when the blocking online action-pin step is absent; `scripts/tests/test_workflow_triggers.py` covers every one of those regressions.
- VirusTotal's file action now checks its target first through `virustotal.can_scan`: only one regular file enables it, while an empty selection, a folder, a symlink, a missing path or several targets keep it off with an adjacent `aria-describedby` hint explaining why. `desktop/src/virusTotalTarget.ts`, `desktop/src/pages/Scan.tsx`, `desktop/tests/virusTotalTarget.test.ts`, the `desktop/src-tauri/src/runtime.rs` allowlist and a core test cover the states; the three hints are translated in every catalog and the obsolete disabled notice is gone. The separate folder-upload action is unchanged, its hint now spans the action grid below the four buttons, and the reviewed Scan screenshot, manifest digest, verification record and AppStream pin are refreshed to match.
- The AUR recipe installs only complete catalogs. Its locale loop read `po/LINGUAS` directly and packaged the Japanese draft named in `po/DRAFT_LINGUAS`, which the picker and every other package hide; it now subtracts the draft list, and `check-packaging-consistency.py` rejects a recipe that drops that exclusion.
- Remaining format and release-status copy was reconciled across the README, site, blog, signing, troubleshooting, FAQ, history, desktop-integration, and contributing docs: Snap is an attached release asset from the current workflow onward (not a local preview or store package), Flatpak is the sandboxed format, Nix and the helper-only RPM are named wherever app paths and history stores are listed, Dependabot wording matches `rebase-strategy: auto`, and the 0.8.0 draft notes describe the scan layout and the latest hardening.
- Closed CodeQL note #102 in the screenshot-freshness test by using one import
  form, and added `scripts/check-python-imports.py` to `check-all.sh` so mixed
  `import x` / `from x import y` cannot reach `main` again without a local
  failure.
- The app no longer adopts a custom desktop accent by default. Its built-in
  System, Light and Dark themes use the Guardian green, matching the site; a
  pink or other custom KDE accent was replacing the product palette because the
  XDG portal value was applied unconditionally. `appearance_system_accent` is
  now an opt-in setting (default `false`) with a visible **Match desktop accent
  color** checkbox under **Preferences → Behavior → Appearance**; checking it
  applies the remembered desktop accent immediately and restores the previous
  behaviour, while High Contrast, Sepia and custom stylesheets keep their own
  accent. It is disabled while High Contrast, Sepia or a custom stylesheet is
  selected, so it never promises a change that the theme deliberately ignores.
- The theme picker's System option now reads **Automatic (system theme)** and
  the language picker reads **Automatic (system language)**, so neither hides
  what it follows. The accent opt-in reads **Match desktop accent color**. The
  three messages are translated in every catalog, and the restart hint wraps
  instead of running into its button.
- Pull-request merge commits no longer fail the repository-freshness gate as
  "unpushed" work. The gate accepts a `pull_request` event as a commit in
  flight, so Dependabot PRs can be green; being behind `main` still fails, and
  the test baseline clears the CI environment.
- Dependabot keeps PRs rebased (`rebase-strategy: auto`) and merged branches are
  deleted, so an update cannot leave a duplicate branch or a stale synthetic
  merge commit behind. The workflow pin for `actions/upload-pages-artifact` was
  advanced to the moved `v5` tag after reviewing its six commits.
- Restored `.github/workflows/.gitkeep` (upstream has it) beside the audit fixes,
  and put the local `/home/kiras/Linux-Defender` commands back next to the
  portable forms in the skills, capture script, host guide and tests.
- Added the safekeep registry: `docs/ledger/REMOVALS.md` records every deletion
  since `v0.7.6` with a disposition, and `scripts/check-removals.py` fails an
  unrecorded one or a missing must-keep path. The original needle matching is
  back for ordinary files, with the strict rule kept only for module-like names.
- Deep release and packaging audit: `check-release-copy.py` rejects positive
  store-listing claims and release notes referencing their own version;
  `check-format-payloads.py` covers Nix (six GUI formats plus the helper);
  `check-packaging-consistency.py` maps Nix to `nix.yml` and checks the AUR pin
  against `v$pkgver`; `check-repo-consistency.py` inventories all 36 workflows;
  `check-dependencies-inventory.py` verifies read-only by default (`--write`
  regenerates); `check-upstream-freshness.py` exits nonzero on drift/errors
  while the workflow captures the report first; `build-snap.yml` has path
  filters; `release.yml` and the release skill describe the asset set
  accurately. Stale counts, the old accent label, `po/LINGUAS` model docs, and
  ledger paths/collapsed rows were corrected.
- `desktop/package.json` has a `test` script, so `bun run test` runs the frontend test suite instead of silently exiting 0 and looking green.
- `sys` (a 5.4 MB personal screenshot from the 0.7.6 preparation) was restored at
  the maintainer's request and then reduced to a 562-byte sanitized PostScript
  notice, so the path survives with no personal data; it is in the Keep registry,
  and `check-dead-files.py` no longer accepts a bare `import sys` as proof that a
  file named `sys` is alive.
- Release status is described honestly across every surface: `v0.7.6` has the
  15 verified assets and no Snap asset, while `v0.8.0` ships the full 20-asset
  set including both AppImage architectures and both classic Snap packages (no
  Snap Store publication), and `SECURITY.md` no longer denies the published
  release or shipped packages. The
  generated blog author page is linked, `DOC-MAP.md` groups release and ledger
  records by owner, stale revival/giscus claims are corrected, and
  `check-stale-phrases.py` guards them.
- The two remaining CodeQL `hard-coded-cryptographic-value` findings are fixed
  at source: the HKDF output buffers are default-initialised instead of written
  as zero-array literals, so no alert is left dismissed. Behaviour is unchanged.
- Store publication is written down instead of implied. `docs/release/STORES.md`
  gives the exact AUR, Flathub and Snap steps and what is waiting on a maintainer
  account, so a green CI build is never mistaken for a store listing.
- The native window can be captured without a display: `capture-app-window.sh --xvfb`
  re-execs inside `xvfb-run` with software GL, and fails before writing a file if the
  runner is missing. The real Tauri/WebKitGTK window is now reachable on headless CI.
- The distro CI jobs retry their Docker pulls with backoff, so a Docker Hub 429
  throttles a retry instead of failing Debian/Fedora.
- The credential seal moved to `aes-gcm` 0.11 and `walkdir` 3. The wire format
  is unchanged: a value sealed by the 0.10 crate still opens, proven by a
  fixture in `secrets.rs`, so no stored credential is lost by the upgrade.
- The AppImage build retries a transient tool download. `run_tauri_bundle`
  retries only 5xx/timeout/connection failures up to three times, so a dropped
  linuxdeploy download no longer fails an architecture while a real compile or
  packaging error still fails on the first attempt.
- Quarantine records survive an unmounted volume: each payload records the
  identity of the folder that holds it, and a delete only drops the database entry
  when that same folder is present; an empty directory left at the mount point - or
  a row from before the marker existed - keeps the entry and its only record of the
  threat (`directory_id`).
- Scan and quarantine fixes from upstream. An infected target that also carries an
  error message is now reported instead of vanishing from the text output, and
  quarantine cleanup compares detection dates in local time: legacy rows written
  without an offset age correctly, and a timestamp a DST gap or fold makes
  unplaceable is never deleted. Upstream pin advanced to `7cfda890`.
- Release records have their own folder. The readiness report and the 0.8.0 notes
  draft moved from `docs/revival/` to `docs/release/`, so the revival folder is
  only the dead ClamTk line again. The ownership mesh now covers eight folders
  (56 routes) and both gates, their fixtures and the docs skill were updated.
- The distro CI job is fully digest-pinned, which also clears the CodeQL
  Pinned-Dependencies alert it raised. `debian:12`, `fedora:41` and the Rust
  toolchain image are named by sha256, and the toolchain is copied from the Rust
  image instead of installing rustup through an unpinned `curl | sh`; both distros
  compile with the same pinned compiler, so the comparison is about the libc.
- The cancellation tests no longer need procps either. They sent SIGINT by spawning
  `/bin/kill`, which a minimal image lacks; they now call `kill(2)` directly, so the
  Debian 12 job tests cancellation instead of failing with ENOENT.
- ClamAV daemon detection no longer depends on `procps`. A running `clamd` and the
  `freshclam` pid are now read from `/proc`, with the old `pgrep`/`pidof` call kept
  as the fallback for a system whose `/proc` is not readable; on a minimal image
  those programs are absent, and the app reported a running daemon as stopped.
- Cancelling an update kills its process group on a system without `procps`. The
  termination helper spawned `kill`, which exists as a shell builtin but not as a
  program in a minimal image, so the spawn failed silently and a stubborn child
  kept running (and wrote its marker). It now calls `kill(2)` through libc, which
  needs nothing installed. Found by the new Debian 12 CI job, not by reading.
- The docs header no longer clips its title on a phone. Starlight gives `.title-wrapper` `overflow: clip`, so at 390px the header read "Linux Defender Documentatio" with no ellipsis to show anything was missing. Below 30rem the title now wraps to two lines (0.95rem, `line-height: 1.15`) and the wrapper stops clipping; `check-website-a11y.py` fails if that rule loses any of its declarations, with a negative test.
- Native-window capture can no longer photograph the desktop, or the wrong window. A stale window id left by a dead process made `import` fail, and the script then fell through to a whole-screen tool - on this session it captured an unrelated application. It now finds the window by title among *live* windows, refuses a file whose size is not that window's geometry, and keeps grim/root-window/ffmpeg behind `--allow-screen` (`--active-window` for a native-Wayland client). `--launch` opens an existing debug build, waits for the window, captures it and stops only that process group; `capture-all.sh --launch` uses it, and `test_capture_app_window.py` fails if a failed run leaves a file or if a screen tool runs before the opt-in.
- The Network page's review capture shows connections instead of an error. The visual harness returned a `network.snapshot` without `scope`, which the page's validator rejects, so every review pass photographed "Could not load network connections" for a page that works; the mock now carries `scope` and four realistic sockets, and `check-capture-coverage.py` fails when the mock loses a field the page tests.
- Every owning folder index names every other one. The upstream, translations and revival indexes did not point at each other where a reader needed a reason, so a reader could not tell "nothing there for you" from a link somebody forgot, and removing one failed nothing. Each now says why it is not the place to work, and `check-doc-ownership.py` requires the full mesh (eight folders, 56 routes) with the guard's fixture mirroring it.
- Host-tool guidance covers NixOS, Snap, Alpine, Gentoo and Void. Both places stopped at the five families the gate already knew, so those systems showed no setup command at all - and the gate could not see it, because it required the same five. The app and the website reference page now list all ten, and the gate requires all ten.
- Alpine, Gentoo and Void are detected from `/etc/os-release`, so the audit names their real package manager (`apk`, `emerge`, `xbps-install`) instead of showing nothing, and a derivative with a known `ID_LIKE` (Arch, Debian, Fedora) now resolves to its base family. Rolling derivatives such as openSUSE MicroOS deliberately still do not, because their updates are not a package install.
- A newly added page can no longer ship uncaptured. Three capture paths each kept their own page list and nothing related them to `desktop/src/pageId.ts`: the existing test named the twelve known views, so it could only confirm what it already knew. `check-capture-coverage.py` reads the enum and fails when a page is missing from either browser path, when a list names a page that does not exist, or when a declared shot has no file - closing the direction that let a page nobody looked at ship.
- The Scan buttons no longer clip their own labels. The action row stepped to four columns at a 900px *window*, but the sidebar leaves only ~640px of content there, so each button got 172px and the longest label was cut to "Scan with Vir...". The steps are keyed to the content column now - two columns until four genuinely fit at 1280px - measured at four widths.
- The shipped screenshots show the app that ships. Eight of thirteen AppStream captures still showed the old icon-only Scan row and the old audit banner while every gate stayed green, because the reviewed-hash manifest can only prove that a pixel did not change, never that the UI moved and nobody re-captured. The set is regenerated from the current UI and the AppStream pins are re-pointed at it.
- NixOS hosts are supported natively. The app finds ClamAV in the current system generation, refuses `install-privileged-helper` because the configuration module already ships the helper and its Polkit policy, accepts the ClamAV configuration directories when they are links into the store (proving the directory and every path above it stay root-owned), and shows the configuration as managed rather than staging a write the next build would undo.
- The weekly Upstream Freshness run can report drift again. A stray `fi` left in the issue-writing step opened the review issue and then aborted with a shell syntax error, so the workflow failed for the wrong reason; the step is repaired, and `scripts/check-workflows.py` now parses every `run:` block with `bash -n`, with a regression test that re-adds the stray `fi` and expects the gate to reject it.
- The desktop accessibility run examines every page again. Its mocked native bridge answered `settings.get` with `{}`, and the real Settings / Behavior page maps over the exclusion list, so the app showed "Cannot read properties of undefined (reading 'map')" behind its startup error and the sweep never reached a page. The bridge now answers with the core's `default_settings()` shape and the theme and URLhaus operations the pages request; the full page sweep passes locally in both themes, and `scripts/check-app-controls.py` keeps that table equal to `settings.rs` so the next setting cannot blank it again.
- A failed request reads the same wherever it is shown. `request()` rejects with an `Error` whose message is the core's own text, but 65 places across the pages, dialogs and the app shell wrapped it in `String(error)`, which prefixed an untranslated "Error: " to what the user saw while a few pages already used the shared helper. They all go through `errorMessage()` now, which keeps an error's own message, a plain string as it is, and anything else readable; the type check and the desktop suite cover the change.
- A scan keeps its outcome when the cancel answer arrives late. If clamscan exited while `scanner.cancel` was in flight, the finished scan stored its result and then the late reply replaced it with "Cancelling scan…" or "Unable to cancel scan" for good. The answer is only shown while the same scan is still running, so neither branch can overwrite a finished result (upstream #528); `cancelReplyStillApplies` carries that rule with four cases.
- Every on/off preference looks like the switch it is. Preferences rendered plain checkboxes beside the switch pills the Scan screen and the configuration pages use for the same kind of choice; both preference pages now render a checkbox-only row as a switch, the shut-down switches sit together in the configuration editor, and that note says the value applies with the rest of the configuration while the Scan switch saves immediately.
- The upstream URL gate remembers what actually answered, so a rate limit cannot make its verdict depend on timing. `gitlab.com` answered HTTP 429 with `Retry-After: 604` and `github.com` throttled this IP; a link throttled that way is now credited only from a success recorded in the last 7 days, only while it is still in the inventory, and never above the same half-inventory threshold. A dead link still fails immediately, a transport failure is never credited, and every credit is printed. The record lives in `$XDG_CACHE_HOME/linux-defender/upstream-urls.json`, outside the tree, because a file naming upstream URLs would otherwise be read as source by the stale-brand and dead-link gates.
- `reuse.yml` and `consistency.yml` check out full history. `check-reuse-compliance.py` verifies commit-scoped gitleaks allowlist SHAs and skipped that verification on a depth-1 clone, so the job proved less on CI than it did locally while reporting success either way. Full history costs seconds here, and the one commit-scoped entry resolves.
- The upstream link gate no longer calls a rate limit an outage. Measured on 2026-12-10: 24 back-to-back passes over the 23 inventory URLs made github.com answer HTTP 429 while the egress probe still answered 200, and the gate merged that with transport failures, printed every skip as "SKIP (offline?)", and failed. A 429 now carries its own status and its own deferral message, a run that verified nothing defers instead of claiming every upstream link is dead, and a dead link still fails on its own. The negative tests that asserted the old behaviour now mock the real `transient`/`throttled` statuses instead of an invented "skip" value that only reached the right branch by accident.

### Documentation

- Updated `docs/clamui-fork/PARITY-MATRIX.md` with a dated disposition for
  every one of the 32 open ClamUI issues and PR #672 (plus the saved
  671-issue/410-PR history), and updated `docs/clamui-fork/STATUS.md`,
  `docs/UI-INVENTORY.md`, `docs/upstream/FRESHNESS.md`,
  `docs/documentation/WATCHERS.md`, `CHANGELOG.md`, release notes/readiness and
  both ledgers to match the 2026-12-22 review.
- Website scanning, getting-started, guide-index and keyboard-shortcuts docs now
  match the app: EICAR is a temporary self-test that stays out of history and
  offers no quarantine/exclude actions, the Scan page's labels are **Shut Down
  When Done** and **Full System Check**, and the On this page/Guide index/About
  keyboard behavior is described accurately. The RSS feed reader page appears at
  `/blog/feed/` (with `/blog/feed/` canonical and **Read the post** links), the
  AppImage install summary matches the x86_64/aarch64 native builds, and
  `po/linux-defender.pot` plus all 12 catalogs were regenerated to 2,006
  messages (Japanese draft 1,385).

- The installation guide and its non-built MDX mirror no longer claim that
  **Components** only copies commands and "never installs or starts anything";
  the first-run checklist now names the explicit administrator-authorized
  **Install {name}** and **Start/Stop clamd** actions with the copyable
  per-distribution command as the fallback, matching the Security Audit and
  Settings guides. `check-host-tool-guidance.py` checks both files for that
  wording, and the stale-phrase guard rejects the old claim.
- The translation catalogs, generated `po/TRANSLATION-REVIEW.md`, `docs/translations/README.md`, release readiness, 0.8.0 notes, changelog, parity matrix and `docs/clamui-fork/STATUS.md` are synchronized at 1,849 messages per shipped catalog (Japanese remains a 1,395/1,849 draft), 36 workflows and the closing-pass dispositions; the parity matrix and status now record every closed deferral separately from deliberate non-ports and manual/account boundaries.
- Every documentation index can now reach every other one it should: the ledger was a dead end that could only find the revival, and nothing linked the assistant hub at all. A label that pointed at nothing was fixed, and `check-doc-ownership.py` fails when a route disappears.
- The upstream link check no longer reports a burst of connection failures as dead links: when nearly every unverified URL fails in transit while the network probes answer, it defers instead of claiming a fact nobody established. A genuinely dead link still fails.
- `docs/revival/` now holds only the dead ClamTk line. The 352K ledger of request proof moved to `docs/ledger/`, release records live in `docs/release/`, and `scripts/check-revival-scope.py` rejects any record or folder that does not belong there, so it cannot fill up again.
- Selecting more than one file is documented, and kept documented. The file-manager reference now says that the Scan action receives every selected path in one run, that a folder is scanned recursively, and why VirusTotal keeps only the first selected file; `scripts/check-multiselect-docs.py` fails when the actions (`Selection=`, `%F`, the Nautilus argument loop) stop matching that promise. Separately, the elevated freshclam restart is pinned by a test that reads `restart_service` and requires `pkexec`, `--no-block` in the elevated argument list, the resolved unit, and no claimed success.
- The README shows what the app looks like: a gallery of the reviewed screenshots, a plain-language list of what it does, and Discussions and blog links in the header and a support section. The site footer links Discussions and the blog. `docs/documentation/BLOG-COMMENTS.md` records how giscus binds a post to a GitHub Discussion, including the seeding mutation and the lookup that proves a binding.
- `scripts/local-run.sh --verify` also runs `check-cloud-actions.py` and `check-code-scanning.py`, duplicating `deep-audit.sh` on purpose: a full local verify is the last place a person looks before pushing, and both checks defer loudly when the API is unreachable, so a network failure never fails the verify.
- The release-readiness handoff is ordered newest-first with one screenshot entry, its relative ledger paths are correct, and the 0.8.0 draft notes now cover the appearance labels, the second dependency refresh, Dependabot policy, CodeQL/import hardening, the capture output-directory fix, and the latest release/packaging audit.
- Reviewed ClamUI's two new commits after `94b0014e` and advanced `parity-lock.json` to `f5d25729d1d110cbbcffc2bf3bfa9c0dbdae1a4f` (reviewed 2026-12-21): upstream #670 moves its cargo-mutants CI job to Ubuntu 24.04 (contributor-only CI policy, not ported) and upstream #668 keeps the tray Protected after an unconfirmed freshclam service request on a current database. That behavior was already implemented here through `service_database_current`, `ServiceUpdateOutcome`, future-age detection in `host.rs` and the tray `settled_status`; added the upstream serialization-contract test `update_status_serializes_as_snake_case_for_the_tray` and synced the parity matrix, status, signing guide/MDX mirror, release notes and ledger. `check-upstream-freshness.py` reports zero drift.


### Packaging

- Snap builds no longer pipe remote installer scripts: `snap/snapcraft.yaml`
  downloads pinned Rustup 1.29.4 and Bun 1.3.14 archives for amd64/arm64,
  verifies each with SHA-256, installs the `rust-toolchain.toml` channel, and
  uses trap-cleaned temporary directories (`unzip` is already in
  `build-packages`). `check-packaging-consistency.py` and its tests reject
  installer pipes, floating URLs, missing checksums and missing Debian bootstrap
  dependencies.

- The CI package artifacts from run `50429187808` (`004fc098`) were inspected beyond the build logs: the Flatpak bundle was installed user-scoped, launched live through all pages and Preferences tabs, quick-scanned two Downloads files clean, registered its tray StatusNotifierItem and was uninstalled; the DEB was extracted and its CLI `--help`/`status --json` run; the RPM helper was extracted (helper, Polkit policy and license; unprivileged invocation correctly refuses `PKEXEC_UID validation failed`); the Snap squashfs metadata, desktop entry, AppStream metadata, integrations and launcher were inspected (no snapd/core22 runtime on this host, so it was not launched); and `appimage/build-appimage.sh`'s AppImage yielded the GUI cwd failure fixed above. The host lacks `dpkg`/`rpm`/`snapcraft`, and real installers, live accounts and malware were not exercised.
- The upstream `packages.yml` gating workflow is ported. It runs on pull requests and pushes to `main`, compares the changed files (or the PR base/head), fails closed on API errors, truncated lists, force-pushes or empty/diverged comparisons, and calls only the affected reusable format workflows unless the `build-packages` label is present. The five build workflows keep `workflow_call`, `workflow_dispatch` and the Flatpak/Snap `v*` tag triggers; `check-workflows.py`, its regression tests, the README badge and the watcher docs are updated for all 36 workflows.
- The AppImage workflow builds native x86_64 and aarch64 images in one matrix, verifies the runner architecture, pins the type 2 runtime, and extracts each output before importing the signing key. `v0.7.6` published x86_64; `v0.8.0` ships both architectures.
- The AppImage build script selects the host architecture, rejects unsupported ones, and accepts a pinned `APPIMAGE_RUNTIME`; release downloads merge both per-architecture artifacts.
- The shared AppStream metadata lists the 0.7.5 notes under 0.7.5 instead of repeating them as a second 0.7.6 release, so software centers show one entry per version.
- The site and README describe what the release ships: Flatpak is installed from the checksummed GitHub bundle because no Flathub listing exists, the install chips no longer duplicate an unpublished channel, and the integration manager is described as available in every packaged build rather than Flatpak only.
- The Snap build ships amd64 and arm64 bundles as release assets; `v0.8.0` attaches both. It retries once after an Ubuntu mirror fault and resets snapcraft's provider between attempts, because a failed apt install left the base marked "not setup" and the second attempt died in seconds instead of reinstalling.
- The download page and the install tabs count the release as six app packages plus a Fedora/RHEL helper package, and the illustrative home-page preview shows the same navigation the desktop app has.

### Guards

- The signed-tag signer no longer rejects the local tag it just created: the
  first 0.8.0 signer dispatch signed and verified `v0.8.0` in the runner, then
  failed at a duplicate local-tag check before pushing, so no remote tag
  existed. The local and remote absence checks now run before `git tag -s`,
  and `scripts/check-workflows.py` plus a regression test in
  `scripts/tests/test_workflow_triggers.py` fail if the self-check moves back
  after signing.
- `scripts/check-upstream-freshness.py` now watches ClamUI open issues and
  pull requests (including PR head commits) and the upstream blog surface, with
  26 tests covering issue/PR endpoint separation, head changes, malformed tracer
  data and missing pins; `scripts/tests/test_ui_guards.py` gained four fail-closed
  website parity tests (shared Report issue links, blog covers, blinking caret
  and upstream feature cards), 16 tests total.
- Guards were tightened for the new boundaries: `check-rss-feed.py` checks the
  feed reader `blog/feed/index.html` canonical link, `check-built-links.py` checks
  the **Read the post** CTA, `check-screenshot-branding.py` accepts the AppStream
  pin exemption only for the exact one-push reviewed screenshot-refresh sequence
  and rejects stale pins after any unrelated follow-up, `check-stale-phrases.py`
  denies the retired EICAR/full-check labels, `check-guide-index.py` guards
  conditional chips, Logs/Scan/Preferences navigation, About shortcuts and
  EICAR's rule-match count, and `check-cross-layer.py` enforces the new
  `eicar-self-test` contract. `website/scripts/axe.mjs` now covers the blog
  index, feed reader and a published post, with a justified `giscus-widget`
  loading-placeholder contrast exemption.

- Audit's top-level order and visible category guidance now have a fast
  static guard, `scripts/check-audit-hierarchy.py` (with nine mutation tests in
  `scripts/tests/test_audit_hierarchy.py`, wired into `check-all.sh`): it fails
  if status, Deep scans, Essentials, Hardening checks or Acknowledged move, if a
  stable category label or the recommended-not-optional wording disappears, or
  if a collapsed category's description, check count, readable status or compact
  Learn more link leaves the header or becomes conditional on expansion.
- Reviewed ClamUI's test-only commit `94b0014e` (upstream #669), which anchors
  the draft-catalog "Up to date" plural tests to the real database-age entry and
  proves wrong placeholders pass only for fuzzy entries; adapted the helper and
  three tests to this repository's Swedish draft fixtures, advanced the
  `parity-lock.json` pin (reviewed 2026-12-20), and synced the parity matrix,
  fork status, signing guide/MDX mirror, release notes and readiness; zero drift.
- Frontend compatibility is guarded against APIs the Ubuntu 22.04 packaging baseline cannot rely on: `scripts/check-frontend-guards.py` rejects `Promise.withResolvers`, `Object.groupBy`, `Map.groupBy`, `Array.fromAsync` and the ES2023 array/toWellFormed methods, ignoring comments, and `scripts/tests/test_frontend_guards.py` adds a failing fixture for `Promise.withResolvers`.
- The AppImage GUI working-directory fix is guarded in `scripts/check-source-invariants.py`: `common.rs` must keep `appimage_gui_cwd` and `restore_appimage_gui_cwd`, and `runtime.rs` must call `restore_appimage_gui_cwd()` after `builder.build(tauri_context)` and before `app.run(...)`; the `crates/linux-defender-core/src/common.rs` test `appimage_gui_returns_to_the_bundled_usr_directory` covers bundled versus unrelated executables.
- The notification plugin's startup permission probe is guarded in `scripts/check-source-invariants.py`: `capabilities/main.json` must retain `notification:allow-is-permission-granted` while `runtime.rs` registers `tauri_plugin_notification::init()`, and `desktop/tests/bootDiagnostics.test.ts` requires the rejection reason in the boot event trail so a future startup rejection cannot go back to an opaque headline.
- The desktop Playwright UI flow suite runs in CI. `desktop/a11y/flows.mjs` drives scan success/failure/cancel/late-cancel, quarantine restore/failure, database update/failure, preferences direct/authorized/partial saves, VirusTotal key handling and URL inspection submit/cancel/missing-key through the mocked bridge, fails on unmocked IPC or page errors, and runs alongside axe in `a11y-desktop.yml`; `check-website-a11y.py` and its negative tests guard the step and harness wiring.
- `check-app-control-feedback.py` accepts the ownerless auto-flush early return only when its `!includeSeeded` guard is present, while an explicit Save & Apply still has to report why there are no changes; a regression test pins both sides.
- A checkout that is behind, dirty or holding a dead dev server is now a failing gate instead of a surprise. `scripts/check-repo-freshness.py` fails when `HEAD` is not `origin/main`, when uncommitted work is lying around, when a previous dev run left a lock, or when a process still listens on :1420 and holds Vite's command lock - the state that made `bun run tauri dev` exit with a lock error that reads like a broken project. It names the holding PID and command rather than killing it. Six negative tests run it against throwaway clones, so it never touches a running app.
- A fix recorded only in the revival ledger can no longer ship silently. `scripts/check-changelog-coverage.py` reads every round of `docs/ledger/HISTORY.md` and fails unless this file names one of the files, functions or commands that round is about, exempting a round only when its own heading says nothing user-facing changed. It found two 2026-12-12 fixes that had never been written up here; the watchdog one is now the entry above. Seven negative tests pin it, and disabling the comparison makes three of them fail.
- A newly shipped translation can no longer hide behind a word: the catalog set is derived from `po/LINGUAS`, and `check-cross-layer.py` fails unless every shipped code appears in each hand-written locale list (the contributor guide, the parity skill, the public docs and the packaging record), while the MCP translation tools build their locale schema from the same file. Swedish had shipped in `09c499f6` while seven lists still enumerated the older set and the MCP server rejected `sv`. Catalog counts in prose are also rejected by the stale-phrase guard, so the wording is "every shipped catalog".
- The tray menu and its status mapping now have behaviour tests instead of a single icon-encoding test: idle and busy menus, Show, Quit, Full Scan, Update Database, Quick Scan with and without a profile, the custom-profile submenu, every scan and update verdict including the `service_signal` refusal, unrelated events, and status/icon selection.
- The tray is verified on a live desktop, not only in unit tests: `scripts/verify-tray-session.sh` registers a `ksni` item with the session's StatusNotifierWatcher, opens its menu over DBusMenu, clicks an entry, and requires the click to reach Rust. It skips (exit 77) where there is no desktop session, and `ld_tray_probe` reports whether that live check is runnable here.
- Every MCP tool is now exercised over the real protocol by `ai/mcp/linux-defender-assist/scripts/probe.ts`, which needs no extra dependency and fails if a tool that should answer does not. The README documents it in place of the hand-written probe that did not run.
- The Flathub submission manifest can no longer drift from the manifest CI actually builds: the packaging guard fails when their build directives differ, while their comments stay free to differ.
- The AI hub can no longer count itself wrongly: `AGENTS.md` and the readiness report said "nine skills" while `ai/skills` held ten, so the skill gate now derives the expected count from the tree and fails on any whole-set sentence that disagrees.
- The Claude Code plugin can no longer ship stale copies of the enforcement skill and both commands: they match `ai/` (the plugin keeps only the YAML frontmatter it needs), and `check-ai-enforcement-wiring.py` compares them.
- A workflow can no longer reason about a trigger it does not declare. `dependabot-refresh.yml` kept a dead `pull_request_target` comparison, an always-true `if:`, and an always-empty event-payload variable after its trigger was removed; they are gone, and `check-repo-consistency.py` now fails on that whole class (a `|| inputs.…` fallback stays allowed).
- The Security tab is now gated. `scripts/check-code-scanning.py` fails when CodeQL has an open alert at the current tip, because every other check reads files while CodeQL reads code; an alert from an older analysis is reported as awaiting re-analysis instead of being assumed fixed.
- The new code-scanning test assumed a parent commit exists; CI clones at depth 1, so it failed there while passing locally. It now reads history defensively and is verified in a real shallow clone.
- CodeQL can no longer go quietly blind: the language matrix must cover every language the tree ships, and the job name must name them all (it said "Rust and TypeScript" while also scanning actions and Python).
- Dependabot is pull-requests-only: updates are grouped per ecosystem (majors included), capped by `open-pull-requests-limit`, kept rebased with `rebase-strategy: auto`, and nothing auto-merges. GitHub's approval setting covers fork pull requests only, so the merge click stays the human gate; `dependabot-refresh.yml` regenerates the Flatpak sources on demand, and the repo-state guard accepts exactly the `dependabot/**` namespace in CI so a refreshed branch can pass the full audit.
- Main Health sweeps every other workflow every two hours instead of reacting to each completion, so one push no longer fans out into dozens of duplicate runs, and every API call and issue write retries before the job can go red on a transient error.
- The upstream URL egress probe now requires both independent hosts through urllib or curl before enforcing the half-inventory threshold. A partial or total egress outage defers explicitly; a proven dead link still fails.
- `scripts/check-cloud-actions.py` proves the pushed state: every workflow that runs on every push to `main` must have a green run for the exact tip commit, and queued, cancelled, skipped, or requestable runs count as not green. It defers loudly when the GitHub API is unreachable and runs inside `deep-audit.sh`, so "all green" can no longer be inferred from a local pass.
- Documentation is now owned by folder and checked: external research lives in `docs/upstream/`; the fork relationship, parity matrix and rebrand audit in `docs/clamui-fork/`; release records and the 0.8.0 notes draft in `docs/release/`; the dead ClamTk line in `docs/revival/`; per-request proof and dated history in `docs/ledger/`; host setup and script indexes in `docs/documentation/`. `scripts/check-doc-ownership.py` (with its own tests) fails when a folder, its owner declaration, the `docs/README.md` table, or the new `linux-defender-docs` skill drifts, and `scripts/check-doc-indexes.py` covers every `docs/` sub-folder.
- Documents now live in the folder that owns their fact, not the one they were written in: the parity matrix and rebrand audit moved to `docs/clamui-fork/`, the CachyOS host setup to `docs/documentation/`, release records to `docs/release/`, and per-request proof, dated history, session losses and the source of truth to `docs/ledger/`; `docs/revival/` kept only the dead ClamTk line.
- Reading the crontab can no longer be mistaken for an empty one: only the two well-known "no crontab" messages count, a BusyBox spool message is trusted only for the invoking account, and every write is read back and verified.
- Exporting debug logs now pins the log directory by descriptor, refuses symlinks, and caps the export at 32 MB and 1024 files, so a planted link or a runaway log cannot turn a diagnostics export into a read of arbitrary files.
- Configuration values that contain a CR, LF or NUL are rejected before anything is written, closing off smuggling an extra directive into `clamd.conf`.
- CI audits `fuzz/Cargo.lock` as well as the root lockfile, and the reviewed upstream pin stays recorded in `parity-lock.json` and the parity matrix.
- The Upstream Freshness report no longer calls a moved parity pin a drifted skill: skills and parity pins are counted, named and worded separately, and the issue title follows whichever kind actually moved.
- The Rust toolchain action is pinned to the `v1`/`master` commit and installs toolchain 1.100.1 with `clippy` and `rustfmt`, matching `rust-toolchain.toml` and the distro test container; the old pin sat on the force-pushed `stable` branch, so it became unreachable and made the Workflow Audit red without any change here.
- The website lockfile no longer pulls `css-what` 7.0.0, which picked up three medium advisories fixed only in 8.1.0; the dependency is pinned through the existing override block and the built site, its link check and the JS checks all pass.
- The online action-pin check is a blocking step in the Workflow Audit job rather than an advisory line in a local audit, and the upstream inventory URL check is blocking in Doc Links; the local audit labels them as advisory and "see the blocking job" instead, while `check-gate-wiring.py` no longer counts a `|| echo ADVISORY` or `--comments-only` reference as a blocking gate. Flatpak and Snap retain their standalone `v*` tag triggers alongside the Release workflow, and the path filter guard rejects a missing path or glob prefix without forbidding tag triggers.
- The workflow audit's push and pull-request filters list `.github/actions/**` and `.github/zizmor.yml` again, with `.github/actions/README.md` and `.github/zizmor.yml` added so neither path is dead. `scripts/check-workflows.py` checks the literal directory prefix of every glob in every path filter, so a glob whose root does not exist is rejected; `test_workflow_triggers.py` has a negative case for `missing-dir/**`, a missing-file case for `missing-toolchain.toml`, and a fixture that creates the real glob prefixes. The action-pin checker's note about moving refs now names the actual `# v1`/`# v4` refs.
- `scripts/check-site-links.py` collects absolute self-links from the site's `.mdx` pages as well as `.md`, because the changelog and release-notes pages are generated MDX and were outside the probe; a test pins both files and MDX extraction.
- The cloud gate now counts every workflow that runs on a push to `main`, including the ones that list `main` and a `v*` tag together: Build Snap, Build AUR and Build Flatpak were silently skipped before, and a failing build on `main` would have read as green.
- After an interrupted turn (provider error, cancelled run, truncated reply) the recovery protocol in `docs/ledger/SESSION-LOSS-LOG.md` re-establishes state from git, the static gate, the cloud gate, and the request ledger instead of from memory.

### Upstream parity

- Reviewed ClamUI `30dadbfd` and every open tracker item on 2026-12-22:
  excluded/skipped scan diagnostics (#541/#605), quarantine cleanup preview and
  trusted directory identity (#535/#542/#649), EICAR isolation (#543), YARA-X
  (#655), database fallback (#606), missing-scanner guidance, and the open PR
  #672 refresh countdown are covered or ported; deliberate/upstream-only items
  (#11/#207/#233/#252/#416/#600/#652/#277 COSMIC/auto-upgrade scope) are recorded
  with reasons in the parity matrix.
- Reviewed ClamUI from `c30cff73` through `2825b071` (2026-12-18): Dependabot action bumps (`6d2b8200`), language-list docs (`f7a2c7d7`), the VirusTotal single-file guard (`614330a9`) and the optional YARA-X second engine (`2825b071`). Ported the VirusTotal guard through `virustotal.can_scan` with the `desktop/src/virusTotalTarget.ts` state helper, Scan page hints, mocks, tests and translated strings. Ported YARA-X as an opt-in `yara` feature across the core, Tauri allowlist, Preferences (**YARA-X**), scan progress, results review, CLI, packaging tests and the [YARA guide](https://linux-defender.github.io/Linux-Defender/docs/guides/yara/), with 35 upstream-translated strings carried into the shipped catalogs and Japanese draft, and an Estonian completion for the new entries because upstream's Estonian catalog is still a draft. Kept this product's language state (Japanese is a 1,395/1,849 draft and Estonian ships), so upstream's language-list docs are not adopted. Reviewed the six changed upstream site pages and refreshed their fingerprints in `parity-lock.json`; `check-upstream-freshness.py` reports zero drift.
- Reviewed ClamUI's three new CI-only commits after `4be06d1c` and advanced `parity-lock.json` to `c30cff73` (2026-12-18); no app, catalog, packaging or website code changed upstream. Upstream's unfiltered `zizmor.yml` pull_request trigger was reviewed but not adopted: this repository keeps its explicit workflow/actions/dependabot/zizmor path filter, with every listed path backed by a real file and guarded by `check-workflows.py`. Upstream's CODEOWNERS, harden-runner egress audit, cargo-mutants and PR title/DCO gates are CI policy specific to its contributor flow and are recorded in `PARITY-MATRIX.md` rather than copied. `check-upstream-freshness.py` reports zero drift.
- Starting minimised no longer reports a page that never mounted. The main window is hidden before the page mounts, WebKitGTK may not run scripts in an unmapped window, and the ten-second watchdog therefore warned on every tray start - a warning that is always wrong trains people to ignore the one that matters. It waits for the window to be on screen (re-armed by `show_window`, one at a time), writes an INFO line with the milestone timeline if it stays hidden, and warns only about a page that stayed blank while visible; `hidden_start_explains` covers the hidden-on-purpose case.
- A cancelled scan no longer reports "No threats found." in text output. Only part of the targets had been covered, so the last line a person reads was an all-clear; `scan` now prints "Scan cancelled by user" and suppresses it, matching the `cancelled` status `--json` already carried (upstream #631). The test cancels a live scan through a blocking fake `clamscan` and fails with the old output when the condition is restored.
- A wireless mouse no longer makes a laptop look unplugged. Peripherals export `type=Battery` with `scope=Device` and start out discharging, so a desktop with no battery of its own was read as running on battery and skipped every scheduled scan; device-scoped supplies are ignored, as UPower does.
- Deleting a quarantine entry whose folder is missing no longer succeeds. Opening the page recreated the folder, so a renamed or unmounted volume looked present and empty and the delete concluded the payload was gone, dropping the only record of a quarantined threat. Only quarantining creates the folder now, and a delete may discard an entry only when the folder is there and the payload really is not.
- A folder name exclusion no longer skips the whole scan. The default `build` rule also matched the parents of the scan target, so scanning `~/build/project` excluded everything; name rules anchor to the target, wildcards never cross a `/`, and a rule of only `*` never matches the target itself.
- A schedule survives an AppImage update. The new install left the timer pointing at a launcher the update deleted, so it failed silently at its next run; a unit we can prove we wrote is rebound to the running launcher at startup, never to a launcher inside `/tmp`, `/var/tmp` or `XDG_RUNTIME_DIR`, and the old unit is restored if the reload fails. A missing launcher is reported instead of reading healthy.
- A manual database update restarts freshclam instead of signalling its PID. freshclam can exit when `SIGUSR1` arrives during a download, leaving the machine with no update service, and the PID could be stale by then; the update requests `systemctl --no-block restart` on the resolved unit, retries elevated through `pkexec` when authorization is needed, and still confirms a database file changed.
- Quitting from the tray while a scan runs asks first. It exited immediately and killed the scan, while the window close and the in-app quit both confirm; tray Quit now asks through the same confirmation and really quits on a confirmed answer instead of minimising.
- A host that cannot install the privileged helper is told so. Its every install button led nowhere; the app now shows a dismissible notice naming the settings that need the helper and links to the installation guide, and keeps the dialog only where it can succeed.
- The quarantine page says "Quarantined" once instead of on every row, and below 720 px the page header no longer leaves a page of blank space under each title: the stacked title block keeps its natural height, measured at 390 px as 224 px of header space reduced to 44 px.

### Accessibility

- The layout now fits the window it is given. A Preferences category was wider than its own strip and clipped, the scan actions left one long button alone under three short ones, the two reference cards did not share a height, and Audit's checkbox labels were 19px tall to click. On the site, markdown, pagination and packaging links are 24px targets instead of 17px. `scripts/check-layout-fit.py` fails when any of it comes back.
- The Scan tab now reads top to bottom: the actions that start a scan, then the result they produce, then the reference cards that used to sit above it. Before this, the outcome of a scan rendered below two settings cards and four buttons that showed only a glyph, so the buttons were 32px wide and unnamed. Every action now carries its name. `scripts/check-scan-layout.py` fails when that order, or those labels, regress.
- Red buttons show a focus ring you can see. The outline was drawn over the button's own fill, where blue-on-red is about 1.1:1; primary, danger and destructive buttons now add an inner ring in their own foreground colour, only on `:focus-visible` and never on the soft-tinted navigation, taking the accent ring to 5.08:1 and the danger ring to 6.47:1 against a 3:1 target.

## [0.7.6] - 2026-12-06

### Network

- The Network page describes each socket's reachability (reachable from the network, this computer only, or an outgoing/connected flow) and names well-known ports such as `HTTPS · 443`. A connection reports the port that names its service rather than a meaningless ephemeral local port, uncommon ports stay unlabelled, and search matches the reachability, service, and port.
- Interface-bound wildcards (`*%eth0`), scoped peers, and IPv4-mapped loopback addresses are classified exactly as `ss` prints them, and the snapshot carries the numeric address, scope, service, and identifying port so other clients do not have to re-parse. The snapshot also names the session it was read in (`scope: user`, with `privileged` reserved for an escalated read the app never takes). The three reachability strings are translated in all ten catalogs, now 1,678 messages each.

### Signing

- The tag-signer workflow proves the release key decrypts and signs (`gpg-preset-passphrase` plus a loopback detach-sign of `RELEASE_NOTES.md`) before it creates a tag, pushes the signed tag through both the checkout's `origin` and the explicit token URL, and compares the remote object with the local one. An agent that cannot cache the passphrase logs that instead of failing the run.

### Website

- Added five reviewed 1200×400 local SVG blog covers and wired them through
  `LatestPosts.astro`; added `links.ts` shared Report issue URLs to desktop,
  mobile, hero and docs headers, a docs Home link, and the blinking terminal
  caret with reduced-motion handling. `website/src/content/features.ts` now
  carries the upstream-parity scan profiles, history/statistics and host-aware
  preferences cards; website check/build/a11y/axe verification passes.
- The blog is reachable from the primary navigation and an RSS shortcut, the home page lists the latest posts, the documentation landing page links the archive and the feed, and every documentation page advertises the RSS feed for browsers and feed readers.

### Guards

- The documentation link gate resolves the blog feeds the Starlight build generates through the site configuration instead of a checked-in build artifact, and the upstream URL gate probes two independent hosts and requires a rounded-up half of the inventory before it may defer.

## [0.7.5] - 2026-12-06

### Interface

- The tray icon now animates while a scan or database update is running and its menu and tooltip identify the busy state instead of showing a static shield.
- The Network page can group sockets by program as well as list individual sockets; unknown owners stay labelled instead of disappearing.
- An optional in-window title bar draws minimize, maximize/restore, and close controls when the system title bar is turned off in Settings → Window Appearance. The setting applies on restart and the system title bar stays the default.

### Scanner

- A daemon file that clamd cannot `fstat` (`fd[N]: Not a regular file`) is retried as a stream only after that exact reply. The stream limit is read from the same `clamd.conf` load as the scan, quoted and octal sizes are parsed like ClamAV, a file that grows past the limit is reported as skipped instead of clean, and a scan where every file was skipped becomes an error. Flatpak daemon scans of files with line breaks or long paths get the same fallback.

### Translations

- Regenerated the catalog source to 2,018 messages and completed all 14 new
  strings (including the daemon refresh countdown) in the 12 shipped locales;
  Japanese remains the reviewed draft at 1,385 of 2,018; all catalogs pass
  `msgfmt -c` and `scripts/check-translations.sh`.
- Added Swedish (`sv`) with 1,675 translated messages and synced every catalog to the regenerated template, including the tray, Network and window controls strings.

## [0.7.4] - 2026-12-06

### VirusTotal

- A file that VirusTotal has never seen is no longer uploaded just because a lookup was requested. The scan dialog asks for a second, explicit decision, explains that uploaded files may be shared with premium customers, and sends the reviewed SHA-256 with the request. The core re-hashes the file immediately before the network call and refuses the upload if it changed; folder scans remain lookup-only.
- Every VirusTotal lookup, folder preview, URL scan and upload is cancellable. A scan registry with deferred cancellations, a bounded 60-second memory and a single finish/cancel winner prevents a cancelled scan from later emitting a completion event or leaving a stuck dialog.
- VirusTotal history keeps a non-identifying file name and SHA-256, never the directory; completion notifications show the file and the actual verdict, and engine totals count only engines that scanned the file.
- Request limits are configurable for keys above the free tier, and the daily count now survives restarts in an owner-only, file-locked quota record. A value of `0` disables a local limit; Settings → Request Limits documents both keys.

### Network and privacy

- VirusTotal and urlscan lookups now honor `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`, then the desktop proxy (GNOME settings or the Flatpak proxy portal). SOCKS-only settings are refused with guidance instead of silently connecting directly; redirects remain disabled and TLS still verifies against bundled roots.

### Database updates

- A freshclam service request is no longer reported as a completed update on faith. The updater signals the service's current MainPID and then watches the database files for up to 15 seconds; a changed file sets `service_confirmed`, while a stale database produces a warning with the service-log hint instead of success.
- FreshClam proxy diagnostics are scrubbed for `user:password@` before they reach logs, the database page or notifications, without hiding the proxy host.

### Scan diagnostics

- An unreadable ClamAV database is reported as a database problem, not as an infected or skipped file: both `cl_load` spellings, `cli_load` and `cli_loaddbdir` diagnostics are recognized, and the message explains the read-permission/`clamav` group and daemon-backend options.

### Accessibility and translations

- Modal dialogs return focus to the control that opened them and keep keyboard-visible focus rings.
- English is the gettext source language and is no longer listed in `LINGUAS`; the build injects it and rejects duplicate or source-language entries. The template and all nine translated catalogs were regenerated to 1,661 messages with the new updater, consent, database and proxy strings translated.

### Upstream parity

- Reviewed the upstream ClamUI history from v0.6.1 through master (`a513852`) plus open PR #493 (`3a7571a`) and adopted the applicable VirusTotal consent/cancel/history/limits, proxy, database diagnostic, FreshClam verification and translation-source changes; urlscan shares the proxy behavior for provider consistency. Remaining upstream changes were either already present in this tree or are recorded with technical reasons in `docs/ledger/HISTORY.md`.

## [0.7.3] - 2026-12-06

### Fixes

- The file-manager integration manager now lists Nemo, Nautilus, Dolphin and Thunar in every packaged build. Previously it returned an empty list outside Flatpak, so AppImage users saw a dialog with only a Close button. Native/AppImage builds install the `linux-defender` launchers; an AppImage rewrites them to the exact running image so context-menu actions work without a system-wide `linux-defender` command. An unrelated AppImage in `APPIMAGE` is never used as a launcher.

### Release preparation

- Raised every gated version surface, the AppStream release entry, both AUR recipes, and all ten gettext catalogs to 0.7.3. The AUR source pin and checksum advance to the final reviewed tree in a follow-up commit.

## [0.7.2] - 2026-12-05

### Security hardening

- Closed the renderer path-authorization gap: the generic Tauri `request` command now accepts only the closed set of operations the frontend actually uses, and `config.load`, `config.read_authorized`, `config.needs_elevation`, `config.save`, `config.apply`, and `profiles.import` require exact paths selected through a native dialog, drop, or successful config detection. `config.detect` no longer accepts a caller-supplied path, the generic settings patch rejects configuration-path keys so detection cannot be redirected, and `profiles.export` returns content only; the native save dialog chooses the destination. Added negative regression tests for `/etc/passwd` reads, profile-export overwrites, unwrapped directory writes, and unknown operations.
- VirusTotal file and folder uploads now require the same exact native-selection grant as configuration writes, so a compromised renderer cannot upload arbitrary readable files; the scan page's file/folder pickers and drops already provide the grant. Quarantine likewise accepts only a native-selected path or a file the scanner just reported as a detected threat.
- Closed two `freshclam` privilege-escalation paths found by the final adversarial review. The configuration editor now uses reviewed per-kind directive allowlists, rejects freshclam `OnErrorExecute`/`OnOutdatedExecute`/`OnUpdateExecute` hooks, rejects a root `DatabaseOwner` or `User`, and refuses to add or rewrite unreviewed directives while continuing to preserve unchanged future keys. Custom freshclam paths are no longer persisted as the updater's selected configuration, and upgraded profiles are filtered again at the privileged-update boundary. Log, PID, socket, temporary, database, and `NotifyClamd` path directives may only be changed inside fixed standard ClamAV locations, so the editor cannot become an arbitrary root file-write or signal primitive.
- Privileged database updates and service signalling now resolve `pkexec` and `freshclam` only from fixed root-owned system paths instead of `PATH`, and the helper refuses to run without effective uid 0 so a packaging regression cannot silently turn it into a user-writable privileged primitive. Root identity checks also resolve `/etc/passwd` aliases, and debug-log/settings reads and append locks refuse symlinks instead of following same-user redirections.
- Removed the unnecessary `http://tauri.localhost` production navigation allowance and made reload recovery use the scanner operation ID instead of an internal job label, so a recovered scan can actually be cancelled.
- Cleared the website's `glob` advisory by overriding `chrome-launcher` to 1.2.3, removing the old `rimraf`/`glob` chain; `bun audit` now reports no vulnerabilities while Lighthouse CI, axe, and the built-site checks still pass.

### History and statistics

- Scan history now persists a non-identifying target count, keeps it when history is read back through the privacy sanitizer, and shows it on the latest-scan card after a restart instead of claiming that no target was recorded. The Logs and Statistics notes, the history guide, and the user docs now distinguish the shared per-user store used by native DEB/RPM/AUR, AppImage, and Snap from the sandboxed Flatpak copy, and no longer imply that target paths are retained. Added regression coverage for scan and non-scan entries.

### Packaging and upstream parity

- Reviewed ClamUI v0.6.2 (45 commits, 16 recorded dispositions) and ported its WebKitGTK blank-window fontconfig workaround into both Flatpak manifests, with a fail-closed guard and a test so a manifest regression cannot silently drop it.
- Added the CC-BY-4.0 license text with REUSE overrides for both Contributor Covenant derivatives, so every tracked document has a declared license.

### Website and documentation

- Kept MDX as a second, non-built representation of the product docs after reverting the Starlight migration, and staged the fresh `2026-12e` set of thirteen 900x700 UI captures with AppStream and the website pinned to the reviewed blobs.

### Release preparation

- Raised the workspace, Tauri crate and bundle, desktop package, AppStream release, Flatpak release description, both AUR recipes, the AI MCP server and plugin, the visual harness, and all ten gettext catalogs to 0.7.2. The AUR source pin and checksum advance to the final reviewed 0.7.2 tree in a follow-up commit.

## [0.7.1] - 2026-12-04

### Flatpak fixes

- Quick, Home Folder, and Full scans now inspect and enumerate host targets through `flatpak-spawn`, so host-only paths such as `~/Downloads` work instead of failing a sandbox-local existence check. daemon scans receive host paths and keep FUSE files in the stream phase.
- Flatpak bundles grant home access so quarantine, restore, and other file-backed actions work on detected home files. Scanning and helper operations outside home remain host-side; extra directories still need a narrow `flatpak override --filesystem=...`.
- A trusted host helper on a distribution without a supported package manager (including Arch) is reported as installed instead of unsupported, and missing-helper guidance points to the source recipe.
- The CLI resolves host-only scan paths under Flatpak instead of rejecting them during sandbox-local canonicalization.
- Host-side file enumeration now applies the same exclusion matching as native scans, including nested basename patterns, and retains FUSE files for the stream phase.

## [0.7.0] - 2026-12-04

### Current UI captures

- Refreshed all thirteen 900x700 UI captures as the `2026-12e` set from the current visual harness, including the corrected per-user history note in Logs and Statistics, and completed the two-commit AppStream/manifest pin transition so the website and metadata show the reviewed new blobs.

### Release preparation

- Published the signed `v0.7.0` GitHub release with DEB app/helper, RPM helper, AppImage, both Flatpak bundles, the CycloneDX SBOM, and `SHA256SUMS`; `v0.7.0` was the latest release at that point.
- Raised the workspace, Tauri crate and bundle, desktop package, AppStream release, Flatpak release description, both AUR recipes, the AI MCP server and plugin, the visual harness, and all ten gettext catalogs to 0.7.0. The AUR source pin and checksum are advanced to the final reviewed 0.7.0 tree by a follow-up commit.
- Reworked the README, release notes, website installation/download/FAQ/getting-started/troubleshooting/development/signing/security pages, flathub notes, and source-consolidation status so they distinguish the then-published `v0.6.0` release from the prepared `v0.7.0` release instead of denying that a release exists.
- Refreshed all thirteen 900x700 UI captures from the 0.7.0 harness as the `2026-12d` set and completed the two-commit AppStream/manifest pin transition, so the website and metadata show the reviewed current screenshots and the branding guard verifies every pinned blob.
- Corrected the historical 0.6.0 AppStream entry, which still described the published release as a development snapshot with no signed packages, and extended the stale-claim guard to AppStream metadata.

### Statistics totals

- Statistics now opens on All Time, matching Overview's all-time scan and file totals. Overview labels that scope explicitly, and the metric-layout guard prevents the default filters from drifting apart.

### Pull request consistency checks

- The release-safe repository-state check accepts GitHub's detached pull-request checkout only when its base is `main`, while retaining the strict single-`main` rule for local release work.
- Historical annotated version tags that point into the current history no longer block follow-up fixes; malformed, lightweight, unreachable, or duplicate-at-HEAD tags still fail closed.

### Release artifacts

- AppImage signing now creates a detached `.sig` after appimagetool embeds the image signature, then verifies the detached signature against the final AppImage with the pinned release key. This fixes the release job's false expectation that appimagetool creates a detached sidecar itself.
- The release workflow now waits for both Flatpak architectures, attaches their bundles with the DEB/RPM/AppImage files, and generates a `SHA256SUMS` manifest. At that snapshot Snap remained a CI preview artifact rather than a published store package.

### Largest fine-comb review (2026-11-30)

- Fixed an IPC-reachable panic, numeric-IP external-URL bypass, CLI terminal injection, close/quit flag and flush regressions, unbounded host/scanner limits, restart and scan-complete races, packaging/version drift and website a11y/content drift.
- Hardened fail-closed workflow and guard wiring; advanced the upstream pin to `9792a045` and recorded the merged #404 disposition.

### Design and asset accounting (2026-11-30)

- `DESIGN.md` now documents the current screenshot set, themed number/select controls and shared focus ring.
- Social-card source, generated `og-image.png` and both SVG sources are manifest-pinned; the branding checker verifies every manifest entry, not only `screenshots/*.png`.

### AI handoff (2026-11-30)

- Added a canonical handoff map in `docs/revival/RELEASE-READINESS.md` and a guard so future assistants and contributors can find every feature record, parity decision, checker, reviewed asset and run command without guessing.

### Final reconciliation (2026-11-30)

- Corrected stale ledger evidence, historical pins, fuzz-workflow disposition and the `PIPESTATUS` record; added in-format fuzz seeds for the adapted harness.
- Fixed remaining Arch-biased and stale identity/verification text in the installation, getting-started and tray guides, with guards against recurrence.

### Universal install guidance (2026-11-30)

- The landing page now presents one cross-distribution command and links per-distro prerequisites and all six package formats instead of assuming CachyOS/Arch.
- Corrected the stale identity/migration status text and added a fail-closed guard for the landing page, README and download page.

### Release-readiness package (2026-11-29)

- Added the reviewed `osv-scanner.toml` advisory exceptions and a regenerable `dependencies.txt` inventory with a fail-closed checker.
- Ported the optional cargo-fuzz harness (three targets and seeds) behind a core `fuzzing` feature; it is test-only and never shipped.
- Expanded the installation guide to every format and distribution family, with helper pairing, verification commands, Flatpak/Snap/AppImage paths and a privileged-helper table.
- Adopted the remaining upstream MDX guidance: real-time FAQ, distro baseline, failed-save recovery, provenance and per-format verification, About dialog, numeric entry, diagnostics, restart recovery and CLI history filters.
- Added the extra ClamAV GUI projects to the link-checked inventory as behavior-only references; no GPL or non-commercial code was copied.
- Added `docs/revival/RELEASE-READINESS.md` and `scripts/backup-workspace.sh` for a complete, repeatable release-readiness record.
- Explicit boundary preserved: no `pkexec` or real VirusTotal/urlscan submission in any automated verification.

### Post-port polish and visual refresh (2026-11-29)

- Restart Now maps native errors to translated text, flushes pending privileged edits first, refuses all active jobs, and no longer races the exit watchdog.
- Config number fields commit only valid blurred values; website focus tokens, search-label handling and brand borders aligned with the app.
- All app screenshots regenerated from the current UI and repointed in AppStream/website; docs and AUR pin refreshed.

### Upstream 94af0ab port (2026-11-29)

- Added a dedicated About button, device auto-scan skip diagnostics, themed number stepper/select controls with tests, and refined focus rings with Guardian tokens.
- Added an in-app **Restart Now** action with a scan-active guard and translated errors; advanced the reviewed upstream pin and recorded every open upstream PR/issue disposition.

### Second full audit sweep (2026-11-29)

- Fail-closed gates: vacuous-pass checks, contract neutering, self-satisfying workflow refs, crash paths, drift reporters and digest-pinned Flatpak container.
- Exit/close: all exit paths now set the `exiting` guard; tray Quit and close-error fallback can no longer re-enter the prompt; frontend close is deduplicated with repeat-key filtering.
- Core correctness: sanitized scanner errors and skip paths, precise updater classification, reliable secret handling, conflict-safe legacy merge and history ids, one-time threat quarantine, strict CSP/focus guidance.
- Frontend/site: no mount-time external navigation, bounded live regions, accessible menus/labels/sections, canonical local command, focus rings, and resolved parity deferral records.

### Fine-comb hardening (2026-11-29)

- Security/data integrity: fail-closed plaintext-secret purge, symlink-safe legacy merge and export, terminal-escape sanitizer fix, literal `file:` path preservation, reserved log ids, Flatpak-only integration removal, tray shutdown lock scope, strict production CSP.
- Behavior/a11y: modal-owned shortcuts, skip-link focus, update-listener failure recovery, accessible status badges/copy buttons/profile actions, truthful Audit hero/badges, safe Statistics payloads, grouped Results metrics, trimmed profile patterns and translated JSON errors.
- Tooling/packaging/workflows: checker crash guards, MCP tool-parity checker, release helper DEB glob, AppImage dual-runtime verification, Flatpak least privilege, Snap `build-for`, absolute Claude hook path, signature gate ClamAV install, website asset pruning and documented rescan/acknowledge flows.

### Upstream CLI and docs parity (2026-11-29)

- Ported ClamUI #393: a bare path that spells a subcommand still opens in the GUI, but extra arguments select the headless command; added `--open` as an explicit GUI-path marker, absolute Nautilus fallback paths, the full host-environment cleanup test, and a CLI reference page.
- Advanced the reviewed ClamUI pin and recorded the upstream sweep; refreshed docs, sidebar and catalogs.

### Close prompt interaction fix (2026-11-29)

- Fixed the close prompt freezing: the overlay dialog was inside `.app-shell`, which the modal made inert, so Cancel, Minimize to tray, Quit, Escape and the X button could not receive clicks. Inert is now applied only to siblings on the dialog's ancestor chain; a source invariant guards the regression.

### Console-clean Audit view (2026-11-29)

- Fixed duplicate React keys in the Audit Open Ports table when several sockets share protocol/address/port; the live Tauri console is now clean.

### Upstream layout parity and fresh captures (2026-11-29)

- Preferences now keeps the full navigation sidebar visible, with the brand in the sidebar and an always-visible **Save** button at the header right, matching ClamUI. All twelve Linux Defender categories and the batched flush behavior remain.
- Regenerated the reviewed screenshot set from the current UI for the app, AppStream metadata and website.

### Preferences flush behavior (2026-11-29)

- Adopted ClamUI's Preferences flush behavior additively: leaving Preferences or quitting while it is open now batches all pending privileged edits into one save, and the header **Save** button is always visible but disabled while clean. Direct non-privileged edits still save on section exit, and the explicit Save category remains.
- Refreshed the POT and all ten catalogs after source-line drift so `update-all.sh --check` and the deep audit pass again.

### Legacy data migration and runtime (2026-11-29)

- Startup no longer fails once all five historical `clamui.migrated*` aside names are occupied. The aside search is now unbounded, and a failed aside rename only logs a warning because the legacy contents have already been merged into the current tree. Added a regression test for a recreated legacy tree after five migrations.
- Corrected the close/quit description below: the final fix makes `app_close` async with off-thread settings I/O and queues window hide/exit on the main loop after the IPC promise resolves.

### Runtime, Preferences and UI parity (2026-11-29)

- Fixed close/quit hangs: the close handler allows Tauri's own exit, dialogs use an inert-background overlay instead of a native modal loop, and `app_close` returns before the window is hidden or the process exits.
- Preferences mirrors ClamUI behavior additively: wrapped pill tabs, non-privileged auto-save on section exit, one batched privileged Save & Apply, drag/button reorder, and provider external-link indicators.
- Audit gained a protected/action overview, acknowledge/revoke, Open Ports detail and hide-optional; Statistics and Overview gained latest-scan cards; the website publishes reviewed captures and report-issue links.

### URL inspection and drill hardening (2026-11-28)

- Website URL inspection now defaults to a combined **Both services** mode with one confirmation, a conservative merged verdict, per-service receipts and errors, and buttons linking directly to the matching API-key Preferences page.
- Hardened host-boundary guards: no YARA-only scan without a readable ClamAV database, local-hostname URL rejection for both online services, redaction of key-bearing freshclam progress lines, and fail-closed signature/upstream/link/gate checks.
- Fixed leading-global-flag CLI parsing recursion that crashed both headless and GUI binaries, and added subprocess regression tests.
- Hardened the scanner boundary: non-UTF-8 targets, non-recursive daemon scans, YARA normalization, live auto-backend probes and cancelled exit codes; added targeted regression tests.
- Tightened static gates: AppStream screenshot pins, upstream/link/signature verification, gate wiring, workflow branch filters, release asset completeness, and the MCP tool boundary.

### Protection and diagnosability (2026-11-27)

- Added rkhunter as a third explicit system deep scan; one "Run all security scans" action runs Lynis, chkrootkit, and rkhunter in sequence.
- FUSE-mounted files are now classified via `statfs` and scanned through a separate clamd `--stream` phase instead of failing as "Not a regular file".
- Startup diagnosis records bounded native milestones and reports whether setup, the main thread, or page mounting is stuck.
- Failed custom signature database updates now name the provider host and file; the key-bearing URL path is never shown.
- Added rkhunter/alt-security documentation and many more human translations from upstream MIT catalogs.

### Security and parity hardening (2026-11-27)

- Hardened the privileged-helper and Tauri trust boundaries: pinned `pkexec` to an absolute host path, rejected local/internal hostnames in external URLs, bounded staged pair/byte counts, and kept least-privilege capabilities.
- Hardened credential and online-service handling: the VirusTotal key is never sent to third-party upload hosts or across redirects, urlscan/URLhaus tokens are validated and masked safely, and plaintext fallbacks are purged when disabled.
- Hardened quarantine and scheduler: canonical path confinement, no-follow/atomic operations, a `0700` restore directory, fail-closed SQLite sidecars, and dual-backend cleanup that cannot leave two schedules active.
- Hardened host ClamAV URL validation and untrusted text sanitization across scan results, update output, notifications, and native menus.
- AppArmor/SELinux audit now uses authoritative LSM detection (`/sys/kernel/security/lsm`, securityfs interface, `getenforce` exit codes, `/sys/fs/selinux/enforce` fallback) and avoids contradictory recommendations.
- Ported upstream ClamUI openSUSE detection/zypper guidance, pathless clamd error attribution, a bounded in-memory result store, and PR #374 LSM refinements; refreshed the reviewed pin to `6bfc4d5`.
- Custom Signature Databases: provider feeds are added once (no duplicates or repeated toast), hidden by default, and Suggested only reveals/hides rows; long URLs wrap without squeezing Remove buttons.

### Added

- Security Audit now reports the three official ClamAV base databases (`main`, `daily`, `bytecode`) separately from custom signature files. The updater status payload exposes the same split, so a missing base database is visible instead of being folded into a generic freshness result.
- Quarantine entries can be re-scanned against the current signatures. Each payload is integrity-checked first, then classified as still detected, no longer detected (a probable false positive that can be restored), integrity failure, or scan error. Scanning happens in place; no payload is copied out of the vault.
- Restored the URLhaus provider for custom signature feeds. abuse.ch retired the anonymous `https://urlhaus.abuse.ch/downloads/urlhaus.ndb` endpoint (HTTP 410), and the URLhaus ClamAV signature page now requires a free abuse.ch Auth-Key. Linux Defender ships a product-default key (`URLHAUS_DEFAULT_AUTH_KEY`), so the feed is enabled for every install without user setup: `urlhaus.key_status` reports the default as configured, and the feed is added to the freshclam draft automatically when a configuration loads. Save & Apply remains the explicit write step for the draft. Preferences shows URLhaus as a provider row with no key entry or Delete control. A key saved through `urlhaus.key_save` replaces the default, and `urlhaus.key_delete` disables it until a new key is saved. The added feed is `https://urlhaus-api.abuse.ch/v2/files/exports/<auth-key>/urlhaus_clamav.ndb`, and the key is stored in freshclam.conf as part of the feed URL. All six provider feeds (RFXN, InterServer, URLhaus) are pre-added to the freshclam draft automatically; Suggested only shows or hides those rows. Regression coverage: `crates/linux-defender-core/tests/config.rs` — `urlhaus_feed_url_round_trips_as_a_custom_signature_url`; `urlhaus::tests` (feed URL shape and validation, the product default being used when nothing is saved, and `urlhaus.key_delete` disabling it).
- Suggested custom feeds show or hide the RFXN and InterServer rows over HTTPS; all six provider feeds (including URLhaus) are pre-added to the freshclam draft automatically.
- Updated the repository and contribution guidance for the `Linux-Defender/Linux-Defender` organization, corrected CI branch filters to `main`, and aligned public website/release links with the renamed repository.
- Branded AppImage artifacts as Linux Defender and routed their signed zsync update metadata to this repository. The release workflow now attaches the AppImage and zsync sidecar; this work preceded the first signed AppImage release, and it does not add a universal in-app updater.
- Ported the upstream post-v0.6.0 updater fix for long-running FreshClam updates. Manual/forced updates now stop only after a configurable period without output (10-minute default; 1–1,440 minutes), rather than a fixed total runtime limit. Added settings UI, docs, regression tests, and translation catalog entries. Vietnamese strings are translated; other catalogs use English fallback pending human review.
- Adopted upstream PR #298 website dependency updates. Deferred PR #299 TypeScript 7.0.2 because Astro 7.4.5's checker rejects TypeScript 7.
- Added an Overview dashboard as the default view: protection posture, all-time totals, engine and definition checks, the quarantine count, and quick actions, with `Ctrl+0` as its shortcut. The existing `Ctrl+1`…`Ctrl+8` shortcuts are unchanged.
- Added urlscan.io API key management to Preferences alongside VirusTotal, including keyring-backed storage, status, replacement, and deletion.
- urlscan.io Preferences now offer the same “When API key is missing” behavior as VirusTotal, and both providers honor the saved choice when an online inspection starts without a key.

### Changed

- Replaced the inherited visual identity with the Guardian design system: ink and paper surfaces, one safety-green accent for both themes, a shield brand mark, and tonal destructive actions. `DESIGN.md` documents the tokens, component rules, and asset regeneration.
- Renamed internal workspace names that have no installed contract: the headless crate is now `crates/linux-defender-core` (package `linux-defender-core`, library `linux_defender_core`), the gettext template is `po/linux-defender.pot`, the Flatpak module is `linux-defender`, the RPM version macro is `%{linux_defender_version}`, and the gettext contributor skill is `linux-defender-gettext`.
- Completed the application-identity migration to `linux-defender`: the GUI/CLI command, `linux-defender-cli`, `linux-defender-scheduled-scan`, and `/usr/bin/linux-defender-apply-preferences` are now canonical, along with the `linux-defender-event` channel, `linux-defender` keyring service, `linux-defender.mo` catalog domain, systemd units, debug logs, and scheduler cache paths. Pre-rename executables, systemd units, cron lines, keyring entries, and `~/.config/clamui`/`~/.local/share/clamui` data remain readable as compatibility aliases so upgrades do not lose settings, schedules, or secrets.

### Fixed

- The app no longer refuses to start when both the legacy `~/.config/clamui` and the new `~/.config/linux-defender` data directories contain files. The legacy directory is merged into the new tree (the new tree wins on conflicts) and moved aside to `~/.config/clamui.migrated` instead of failing; nothing is deleted or overwritten. This fixes the startup failure at the owning boundary with regression tests in `crates/linux-defender-core/src/common.rs`.
- The dependency audit runs without advisory exceptions again after GHSA-fc5q-39xc-vjpf was withdrawn; `bun audit` reports no frontend vulnerabilities.
- Statistics no longer reports invalid data for a profile with no scans. Zero is a valid total, so a fresh install shows zeros and "No scans performed yet" instead of an error, with the parsing covered by a regression test.
- Fixed the vendored `glib 0.18.5` `PtrSlice::truncate` sequence that GitHub code scanning reported as `rust/access-invalid-pointer`. Each slot is now cleared with its null terminator before the moved value is dropped, matching `pop`/`remove`, with a regression test in the vendored crate.
- Audit command timeouts now terminate the whole process group, so `pkexec` or scanner descendants cannot keep output pipes open and stall the audit.
- The desktop shows a visible error and a Retry action if the React tree fails to render, instead of leaving a blank window.
- Infected scans whose threat details exceed the retained output limit keep at least the summary infection count; the UI no longer reports an infected result with zero threats.
- The release workflow now attaches the Debian and RPM filenames the build scripts actually produce (`linux-defender_*` and `linux-defender-privileged-helper_*`) instead of nonexistent `clamui_*` patterns.


## [0.6.0] - 2026-11-11

### Added

- Vietnamese translation: Vietnamese (`vi`) joins the active desktop and CLI catalogs.
- Added VirusTotal URL analysis and urlscan as explicit, consent-based online checks alongside local scanning.
- Added upload/analysis progress and bounded, confirmed VirusTotal folder uploads; remote reputation results remain separate from local ClamAV detections.
- Added a visible inventory of compatible ClamAV database/signature files and combined local YARA rules with the configured host ClamAV database for standalone scans.
- Added recognition of CachyOS's `clamav-freshclam-once.timer` in the Security Audit.

### Changed

- Reduced historical-log loading to the requested entries using a validated, recoverable metadata index, retaining legacy JSON history, privacy migration, corruption recovery, external-file changes, and stable ordering; statistics now reuse parsed timestamps and aggregate trend buckets in one pass.
- Inactive log, quarantine, and statistics views now defer completion-triggered refreshes until shown, keeping retained page state and coalescing pending refreshes without losing invalidations received during an in-flight request.
- Coalesced ordinary desktop scan-progress snapshots at the native bridge while preserving every threat delta, the latest pending snapshot, terminal events, and operation-scoped cleanup; core and CLI progress remain unchanged.
- Standalone ClamAV scans now count files without retaining unused file-path lists; daemon scan inputs, pre-counted totals, and progress estimates are unchanged.
- Desktop quarantine browsing now retrieves bounded date/ID cursor pages with locale-aware literal Unicode search, stable insertion anchors, and stale-response guards; storage totals remain global and the headless CLI retains its complete legacy list.
(Historical dependency snapshot; current versions are in `Cargo.lock` and `desktop/package.json`.) - Updated Rust dependencies: `glib` to 0.22.10, bundled `rusqlite` to 0.41.1, `base64` to 0.23.1, `rfd` to 0.17.2, and the locked `tauri` resolution to 2.12.5. The `rfd` update removes its `ashpd` portal chain (`async-fs`, `async-net`, and `urlencoding`) without altering existing `zbus` consumers, Flatpak permissions, or the native GTK 3/WebKitGTK 4.1 dependency boundary.
(Historical dependency snapshot; current versions are in `Cargo.lock` and `desktop/package.json`.) - Updated desktop tooling: `@tauri-apps/cli` to 2.12.4 and TypeScript to 7.0.2. Gettext extraction now uses the locked Babel parser because TypeScript 7 does not provide its former compiler API, and the desktop configuration declares Vite client types so stylesheet side-effect imports remain type-checkable.
(Historical dependency snapshot; current versions are in `Cargo.lock` and `desktop/package.json`.) - Updated Rust dependencies: `signal-hook` to 0.4.6, `globset` to 0.4.21, `icu_locale_core` to 2.4.0, `ksni` to 0.3.7, `log` to 0.4.35, `open` to 5.4.5, `tauri-plugin-notification` to 2.8.0, `tauri-plugin-single-instance` to 2.5.5, `uuid` to 1.29.1, and `zip` to 9.4.1.
(Historical dependency snapshot; current versions are in `Cargo.lock` and `desktop/package.json`.) - Updated desktop tooling: `@babel/parser` to 8.1.0, `@vitejs/plugin-react` to 6.2.1, and Vite to 8.3.5; refreshed the Bun, Yarn, and Flatpak dependency sources.

### Fixed

- Fixed trusted native privileged helpers being marked unavailable when automatic installation or installed-package metadata is unavailable; accepted conventional numeric-leading Debian revisions after the exact application upstream version while retaining strict Flatpak package checks and signed-download and trusted-helper verification. (#278)
- Fixed Flatpak scans being blocked by a false missing-virus-database warning when definitions are present on the host; scan preflight now inspects host-side database files while preserving configured directories and metadata. (#279)
- Fixed Flatpak helper installation to support trusted system-tool symlinks, such as Ubuntu's uutils `sha256sum` wrapper, while retaining resolved-target regular-file, root-ownership, safe-write-permission, and execute checks. (#280)
- Fixed Flatpak Wayland startup compatibility by disabling WebKitGTK's DMA-BUF renderer path by default while preserving explicit environment overrides. (#282)
- Fixed large scans losing threats, skipped files, warnings, and summary counts after the 64 MiB output limit; final results and history now retain complete scan evidence for both ClamAV backends while keeping displayed output bounded, preserving exact filename identities, and preventing the CLI from reporting an infected scan as clean. (#285)
- Fixed daemon scans splitting long file-list paths or reporting spurious errors by routing paths of 1,023 bytes or more through the existing protected stdin transport; preserved shorter-path batching, exact filenames, exclusions, progress, and cancellation. (#286)
- Rejected VirusTotal uploads when the original pathname is substituted after lookup, retaining no-follow descriptor identity checks.
- Fixed CodeQL Rust analysis configuration to use no manual build mode.
- Regenerated the stale gettext template used by translation validation.
- Restored Clippy by using a Clippy-compatible chunking form and building the frozen Bun frontend before linting so production `generate_context!` can embed `desktop/dist`.
- Preserved native tray pixel ordering while updating its zero-copy chunk iteration for Rust 1.99 Clippy.
- Fixed ordinary AppImage CI builds passing empty update metadata to `linuxdeploy`; release update information and `.zsync` sidecars remain intact.

### Maintenance

- Switched Debian, RPM, and AppImage CI builds to authenticated HTTPS Ubuntu Jammy mirrors and made repository update errors fatal while retaining the Ubuntu 22.04 baseline, dependencies, and package signing.
- Updated GitHub Actions artifact upload to 7.0.2 and artifact download to 8.0.2.
- Added concise GitHub bug report, feature request, and pull request templates.
- Switched Dependabot's JavaScript projects to Bun, grouped weekly minor and patch updates, and automated the related Bun/Yarn and Flatpak dependency source refresh.
- Enabled verbose Tauri AppImage logs to keep `linuxdeploy` failures actionable.
- Made the escaped-writer deadline regression fixture wait for process readiness, eliminating a CI startup race without relaxing the deadline.

[Unreleased]: https://github.com/Linux-Defender/Linux-Defender/compare/main...HEAD
[0.7.1]: https://github.com/Linux-Defender/Linux-Defender/compare/v0.7.0...v0.7.1
[Upstream history archive](https://github.com/Linux-Defender/Linux-Defender/blob/main/docs/upstream/CHANGELOG.md) preserves the source project's earlier release notes for provenance; they are not Linux Defender releases.
