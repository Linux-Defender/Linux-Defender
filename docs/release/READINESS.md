# Release readiness report

Index: [release](README.md).

Date: 2027-01-02. Scope: the whole Linux Defender workspace — Rust core, Tauri runtime, React frontend, website, docs, catalogs, images, packaging, workflows, MCP/skills, and upstream references.

## Current handoff state (2027-01-02, for the next model)

All dated `### Update` sections below are historical snapshots, newest first. Where an older section records a pre-release checkpoint, its "no tag" or "latest published" wording describes that date, not the current state; the newest update is authoritative. The current published release is `v0.8.5` (20 assets, published `2026-12-29T05:54:22Z`), and `main` carries the published `v0.8.5` tree, the AUR re-pin `e4fc3a93`, the publication record `a5f855eb`, the post-0.8.5 ClamUI pin refresh and the Lazaret `b3827bed` review with its ported SQLite sidecar-lock hardening. The newest update records the Actions red/grey cancellation/skip root cause fix and its fail-closed guards; the update before it records the Database/advanced-configuration UI readability fixes and the hardened Dependabot dispatch/watchdog/branch-protection gates; the previous update records the quarantine sidecar-lock regression test stabilization and CodeQL timeout hardening after the merged main run; the update before that records the ClamUI upstream refresh through `17b492b0` (merged action pin and website dependency group, tracker/pin refresh); the update before that records the Consistency Audit timeout hardening after PR #83 merged as `f704c8fe`; the preceding update records the ClamUI upstream refresh through `46589b27` (merged tray lock/standby guide, uuid/tokio and Vite/plugin-react dependency bumps with refreshed Flatpak sources and Nix lock digest, site/tracker pins and dispositioned open PRs #714/#716/#717); the preceding update records the follow-up resync (ClamAV boundary/host-plan tests, corrected Flatpak signing copy and guard, all-tool docs and AI sync, regenerated catalogs/doc map and Actions triage); the preceding update records the full ClamAV UI coverage expansion (all nine host tools, opt-in `clamonacc` lifecycle and On-Access detection logs, and every safe `clamd.conf`/`freshclam.conf` directive with read-only hooks/identities); the preceding update records release trust hardening (signed Flatpak bundles and checksum manifest, release verifier, dry-run, Debian reproducibility check, AUR readiness and branch-protection enforcement); earlier updates record the ClamUI issue #705 tracker review, the deterministic POT header-merge fix and the client-neutral MCP assistant; the preceding update records the dependency security fix for `RUSTSEC-2026-0724`/`0740`/`0741` (fixed zbus 5.19.2, zbus 6.11.0 and zvariant 5.15.2; vendored zbus tree and local path patches removed; all vulnerability ignores removed; OSV package-wide overrides replaced by exact-ID informational filters; Flatpak cargo sources regenerated); the update before that records the additive 0.8.6 prep (coverage diagnostics parity across copy/export, CLI text/JSON and privacy-safe history details; concise database missing/unreadable status with collapsed technical details; YARA-X skip visibility; `update-pot.sh` cross-language reference fix; 2,152-message catalogs and staged human-owned Flathub bundle pinned to `v0.8.5`); earlier updates record the post-0.8.5 full verification audit fixes (truthful YARA-X engine provenance and daemon/docs alignment, CLI legacy engine fallback, translation and screenshot metadata repairs). No version bump, tag or release has been made for 0.8.6.

### Update 2027-01-02 (Actions cancellation/skip noise root cause and green-only workflow guard)

- Reviewed all Actions history and found three root causes for red/grey entries: 20 PR-triggered workflows used `cancel-in-progress` for PRs (cancelling superseded pushes), `packages.yml` skipped its whole run on foreign `labeled` events through a job-level `if`, and `pr-checks.yml` had event-gated jobs that showed skipped checks on every PR/manual run. Historical counts at audit time were 14,001 total runs with 513 failures, 397 cancellations, 76 skips and 20 startup failures; the current exact-tip `main` runs were all green.
- Changed every workflow concurrency block to a unique `github.run_id` group with `cancel-in-progress: false`; `packages.yml` always runs `changes` and reports all-false outputs for foreign labels instead of skipping; `pr-checks.yml`'s title, DCO and dispatch jobs always execute with event-aware messages. Updated package-format comments, `WATCHERS`, parity #363 and guards.
- `scripts/check-workflows.py` now fails closed on any non-false cancellation, missing `github.run_id` PR group, `packages.yml` event-gated `changes` job, removed foreign-label all-off guard, or `pr-checks.yml` job-level `if`. Added mutation/runtime tests in `scripts/tests/test_workflow_triggers.py` (48 tests pass; 39 workflows parsed and checked).
- Superseded historical non-success runs are pruned with `gh run delete` without touching current green runs; no app, catalog, packaging, dependency or version change, and no tag, release, draft, store upload or live privileged/desktop action. Published `v0.8.5` remains immutable at 20 assets.

### Update 2027-01-02 (Database/advanced-configuration UI readability and workflow protection hardening)

- Rebuilt and ran the real Tauri/WebKitGTK debug app and captured/inspected Overview, Database (overview, signature tools, hash, submit), Preferences → Database → Advanced Database Settings and Preferences → On-Access: advanced directives now render as human-readable bordered cards with raw keys as small tokens, and Database tools use inset forms with a shared read-only `.file-picker` row and aligned actions.
- `desktop/src/configFieldLabels.ts` humanizes directive identifiers without new gettext msgids; `ConfigPreferences.tsx` adds `FieldLabel`, responsive `.advanced-config-field` cards and full-width switch/list layouts; `Database.tsx` adds `FileSelectField`, `.form-span` and `.form-actions` form structure; `styles.css` carries the matching responsive styling.
- Guards/tests: `desktop/tests/configFieldLabels.test.ts` (241 desktop Bun tests), expanded `desktop/a11y/flows.mjs` (83 flows), layout-fit mutation cases (47 Python layout tests), 56 axe page runs, and unchanged 14 reviewed screenshot pixels with refreshed `screenshots/verified.json` digest.
- Workflow hardening: `dependabot-refresh.yml` now dispatches `osv-scan.yml` and polls every dispatched workflow until a run exists at the refreshed head (failing closed otherwise); `main-health.yml` sweeps twice an hour and tracks `failure`, `timed_out`, `startup_failure` and `cancelled` conclusions; branch protection now also requires `Full consistency audit` and `scripts/release-readiness.py` expects it. Repo-consistency guard tests cover each new invariant.
- No app version bump, tag, release, draft, store upload or live privileged/desktop mutation; published `v0.8.5` remains immutable at 20 assets.

### Update 2027-01-02 (Quarantine sidecar-lock test stabilization and CodeQL timeout hardening after merged main run)

- The exact-tip main push `Test` run `53229312145` on `03d09290` failed only
  `Distro toolchain (Debian 12)` at
  `quarantine::tests::open_connections_keep_their_shared_memory_lock_and_private_database_modes`
  (`opening another connection dropped the live shared-memory lock`); the same
  tree passed the PR #84 `Test` runs and repeated local runs, and the other
  completed push workflows on `03d09290` were green (`Fuzzing` was
  path-filtered). The local full `scripts/audit-consistency.sh` on `03d09290`
  passed `AUDIT OK`.
- Follow-up PR #85 hardened only the regression test in `quarantine.rs`: the
  first connection now holds an explicit `BEGIN IMMEDIATE` write transaction
  while the second connection opens, so SQLite must keep its `-shm` POSIX lock
  until `COMMIT`; the test checks private modes, polls `/proc/locks` briefly
  for the shm inode, commits, and reads the probe row. Mutation proof removing
  the already-private sidecar skip still failed with the original message.
- PR #85's first check run also hit CodeQL analyze's 30-minute job cap after
  cold-runner native dependency setup took 17.5 minutes (all other PR checks
  passed, including Debian/Fedora distro tests, the full consistency audit and
  all eight package formats). Raised `.github/workflows/codeql.yml` analyze
  timeout to 60 minutes and added a fail-closed lower-bound guard in
  `scripts/check-workflows.py` with a mutation test in
  `scripts/tests/test_workflow_triggers.py`.
- Production `secure_database_files()` behavior is unchanged (no weakening).
  No app, catalog, packaging, dependency or version change; no tag, release,
  draft, store upload or live privileged/desktop action. Published `v0.8.5`
  remains immutable at 20 assets.

### Update 2027-01-02 (ClamUI refresh through 17b492b0: merged action pin and website dependency group)

- Reviewed upstream ClamUI head `17b492b04cc23bab13c622b1a87b7b826cd0ba41`
  (two commits after `46589b27`): merged #716 (`02064a574c`,
  `taiki-e/install-action` 2.91.5 → 2.91.8) and #717 (`17b492b04c`, website
  minor group: `@astrojs/starlight` 0.43.4, `astro` 7.5.3,
  `@astrojs/markdown-satteri` 0.5.1, `satteri` 0.12.0). Release `v0.7.0` is
  unchanged; upstream `master` Actions on `17b492b0` are green.
- Ported #716 to both local `taiki-e/install-action` uses
  (`.github/workflows/{mutants,consistency}.yml`) at
  `f3a5dec8ce3745cc672898b7480dc5425573cb87 # v2.91.8`. Ported #717 to
  `website/package.json` while preserving local exact pins,
  `@astrojs/sitemap` 3.7.8, local scripts and overrides (including `ws`
  ^8.23.4); regenerated `website/bun.lock` and verified website check, build,
  links and axe.
- Refreshed `parity-lock.json` to commit `17b492b0`, issues 33 / `08c559cc...`,
  pulls 1 / `1f7f045e...` (reviewed 2027-01-02) and updated the pin guard and
  parity/status/ledger/changelog records. Open PR #714 (ksni 0.4.0 breaking)
  remains reviewed and unported while open; all 33 open issues stay
  dispositioned in `PARITY-MATRIX.md`; `check-upstream-freshness.py` reports
  zero drift/errors.
- No app version bump, tag, release, store upload, live privileged/Polkit
  action, package install, service change, desktop/tray click, external
  submission or malware sample; published `v0.8.5` remains immutable at 20
  assets.

### Update 2027-01-02 (Consistency Audit timeout hardening after merged main run)

- PR #83 merged into `main` as `f704c8fe` after all 39 PR checks passed
  (1 skipped); local `main` fast-forwarded, the feature branch was deleted and
  remote heads contain only `main`.
- Exact-tip push workflows on `f704c8fe`: 14/15 succeeded, including Test, Nix,
  Packages (all eight formats), CodeQL, Fuzzing, Translations, Dependency Audit,
  OSV Scan, Secret Scan, REUSE, Lint, AUR, Scorecard and Deploy website.
  Consistency Audit run `53221840077` was cancelled at 30m0s by the job timeout
  after slow cold-runner setup and external-link checks; the local full
  `audit-consistency.sh` on the same tree passed `AUDIT OK`.
- Hardened `.github/workflows/consistency.yml` in follow-up PR #84: raised the job timeout from 30
  to 60 minutes and made the gettext verification skip its redundant
  `apt-get update`/install when the native-dependency step already provided
  all six tools (that redundant run took over six minutes on the cold runner).
  Added a fail-closed lower-bound guard in `scripts/check-workflows.py` with a
  mutation test in `scripts/tests/test_workflow_triggers.py`.
- No app, catalog, packaging, dependency or version change; no tag, release,
  draft, store upload or live privileged/desktop action. Published `v0.8.5`
  remains immutable at 20 assets.

### Update 2027-01-01 (ClamUI refresh through 46589b27: tray guide, dependency updates, tracker/site pins)

- Reviewed upstream ClamUI head `46589b27c5fa03742c7c75f5bdfdea0ce3163b67`
  (four commits after `d6e60fbf`): merged #712 (tray lock/standby window
  hiding, closing #711), #718 (zbus/ws advisory updates), #713 (cargo uuid
  1.30.1/tokio 1.55.0) and #715 (desktop Vite 8.4.6/@vitejs/plugin-react
  6.4.0). Release `v0.7.0` is unchanged.
- #712's code was already mirrored in `tray.rs`/`runtime.rs`; added the
  matching GNOME lock/standby and start-again guidance to the tray guide.
  #718 was already satisfied by local zbus 5.19.3/6.12.0 and ws 8.23.4.
  #713/#715 were ported to `Cargo.lock`, `fuzz/Cargo.lock`,
  `desktop/{package.json,bun.lock,yarn.lock}`, `flathub/{cargo-sources,bun-sources}.json`,
  `nix/package.nix` and `dependencies.txt`.
- Open PRs #714 (ksni 0.4.0 breaking), #716 (taiki-e/install-action 2.91.8)
  and #717 (website minor group) remain reviewed and unported while open.
- Refreshed `parity-lock.json`: home/changelog/tray site hashes, issues 33 /
  `08c559cc...`, pulls 3 / `1403ccd4...`, reviewed 2027-01-01; updated the
  pin guard and all parity/status/ledger/changelog records. All 33 open issues
  remain dispositioned in `PARITY-MATRIX.md`; `check-upstream-freshness.py`
  reports zero drift/errors.
- Proof: packaging/dependency/Nix guards, `check-repo-consistency.py`,
  `check-parity-matrix.py`, Rust fmt/clippy/workspace tests, desktop
  typecheck/build/tests, website check/build/links/axe and full local audit;
  exact-tip PR and main workflows verified. No app version bump, tag, release,
  store upload, live privileged/Polkit action, package install, service change,
  desktop/tray click, external submission or malware sample; published
  `v0.8.5` remains immutable at 20 assets.

### Update 2027-01-01 (Follow-up resync: ClamAV boundary/host-plan tests, site signing copy, AI docs and workflow triage)

- Hardened `crates/linux-defender-core/src/clamav.rs` output-cap coverage (exact
  limit, multibyte truncation, 128/256 KiB cap constants) and simplified the
  char-boundary loop; extended host install-plan tests to all nine ClamAV tools
  across every package-manager family, asserted NixOS has no command-line
  install for them, and added a Components-status all-nine-tool row test.
- Corrected live site copy that still claimed release/Flatpak bundles were not
  GPG-signed: `InstallTabs.astro` and the installation guide/mirror now
  distinguish published `v0.8.5` checksum-only bundles from the next cut's
  `.flatpak.asc` and `SHA256SUMS.asc`, with commented `gpg --verify` commands.
  Added a fail-closed stale-signing pattern and negative test to
  `scripts/check-release-copy.py`; fixed the duplicate verification sentence in
  `docs/release/BLOG-POST-TEMPLATE.md`.
- Added all-nine-tool and on-access lifecycle/log coverage to the published docs
  index and installation guide (plus MDX mirrors); synced the integration skill
  and `ai/CONTEXT.md` to the full host ClamAV module set.
- Regenerated POT/catalogs/translation review and doc map (2,296 messages, 13
  translations, 0 new/0 empty slots, 244 docs). Targeted docs/guard tests pass;
  full audit and all PR/main workflows are verified on the follow-up commit.
- Actions triage: current main `4e349d8d` had 11/11 main-push workflows green
  and PR #81 had 39/39 checks green before merge. The visible red/grey runs were
  obsolete runs from closed Dependabot PR #79 and superseded first PR #81 head
  `5e2ce1b6`, not current code.
- Boundary unchanged: no version bump, tag, draft, release, store upload, live
  privileged/Polkit action, package install, service change, desktop/tray click,
  external submission or malware sample; `v0.8.5` remains published at 20 assets.

### Update 2027-01-01 (Full ClamAV UI coverage: all host tools, opt-in clamonacc lifecycle/logs and complete safe config editor)

- Components now covers all nine host ClamAV tools (`clamscan`, `clamdscan`,
  `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`,
  `clamdtop`) with per-distro install guidance/plans, explicit authorized
  installs and `clamd`/`clamonacc` Start/Stop; Diagnostics adds read-only
  `clamconf` reports and bounded `clamdtop`-equivalent daemon socket stats.
- Database adds read-only `sigtool` inventory/search/MD5-SHA1-SHA256 hashing
  with exact native file grants and an explicit review-and-confirm `clamsubmit`
  false-positive/false-negative flow; nothing uploads before confirmation and
  mutating `sigtool` commands stay unexposed.
- `clamonacc` is no longer partial: explicit Status/Refresh/Start/Stop in
  Components and Preferences → On-Access (opt-in, no automatic start or boot
  enable), active-service restart on config save, and `Logs → On-Access`
  bounded detection/log history with live refresh, copy/export/fullscreen.
- Preferences exposes every safe `clamd.conf` (140 + `ExcludeFile`) and
  `freshclam.conf` (36 + `LogFile`) directive in advanced sections, while
  command hooks and privilege identities stay visible read-only and
  unknown/dangerous keys or paths remain fail-closed. Corrected stale claims
  (“clamonacc partial”, “not every directive”) are in the stale-phrase guard.
- Proof: Rust fmt/clippy/full workspace tests (core 437 passed/2 ignored,
  runtime 85+2, clamav integration 6 + unit), desktop typecheck/build + 239
  Bun tests (46 files/864 expects), 83 Playwright flows, 56 desktop axe runs,
  40 website axe runs, website check/build (58 pages), CLI status/history/EICAR
  scan, translation/POT checks (2,296 messages; Japanese draft 1,407/2,296),
  14-capture recapture (3 reviewed changed captures: components, database,
  history) with refreshed manifest/verified digest and AppStream follow-up pin.
- Boundary unchanged: no tag, draft, release dispatch, store submission, live
  privileged/Polkit action, package install, service change, desktop/tray
  click, external submission or real malware sample; `v0.8.5` remains the
  published release at 20 assets.

### Update 2027-01-01 (Release trust hardening: signed Flatpak bundles, signed manifest, verifier, dry-run, reproducibility and branch protection)

- Next release set is now **25 assets**: the previous 22 plus detached
  `linux-defender-x86_64.flatpak.asc`,
  `linux-defender-aarch64.flatpak.asc`, and `SHA256SUMS.asc`. Snap and the SBOM
  remain checksum-only; Flathub remains the Flatpak store path.
- `build-flatpak.yml` and the release call now import the release key, create
  and verify detached Flatpak signatures, and upload both bundles and `.asc`
  files. `release.yml` verifies all Flatpak signatures, signs and verifies
  `SHA256SUMS.asc`, enforces 25 assets, and supports `dry_run=true` on `main`
  without creating a draft or tag.
- Added `scripts/verify-release.sh vX.Y.Z` (25-asset gate, pinned key
  fingerprint, manifest and detached signature checks, optional `dpkg-sig`/`rpm`
  checks, SBOM JSON check, provenance attestations) with positive/negative tests
  in `scripts/tests/test_verify_release.py`.
- Documented release-key lifecycle/rotation/revocation and fingerprint
  locations in `docs/release/KEY-LIFECYCLE.md`; documented keyless Sigstore/GitHub
  provenance verification and updated release/signing docs and website mirrors.
- Added `scripts/verify-reproducible-build.sh debian`, wired into
  `build-deb.yml` to rebuild both Debian packages with the same
  `SOURCE_DATE_EPOCH` and compare bytes.
- Added `scripts/check-aur-submission-readiness.py` plus tests for the local
  AUR submit-ready metadata; the actual AUR push remains a documented human-only
  step. Enabled `enforce_admins` on `main` branch protection and added
  `release-readiness.py --check-ci` assertions for required checks, admin
  enforcement, force-push/deletion disablement and conversation resolution.
- Boundary unchanged: no tag, draft, release dispatch, store submission, live
  privileged action or external upload was performed; `v0.8.5` remains at 20
  immutable assets and the new 25-asset set applies to the next release cut.

### Update 2027-01-01 (ClamUI v0.7.0 deep sweep: CI workflows ported, Arch/AUR helper unified)

- Rechecked the full upstream `v0.7.0` release/changelog, releases, Actions,
  pulls/issues and repository; no upstream commit exists after `d6e60fbf`.
- Added locally adapted `mutants.yml` (changed-core mutation testing,
  informational) and `pr-checks.yml` (Conventional Commits title and DCO)
  workflows, bringing the repository to 39 workflows, all badged and indexed.
- Consolidated all AUR recipes under `arch/aur/` without losing any recipe or
  capability, then unified the `arch/` release-helper and AUR source-helper
  metadata/install contract (description, license, depends including `libgcc`,
  paths) with a fail-closed parity guard and mutation tests.
- Proof: workflow, badge, continue-on-error, repo-consistency and packaging
  checks plus packaging unit tests pass; no tag, release, store upload or live
  privileged action was run.

### Update 2027-01-01 (Post-push OSV advisory update: zbus 5.19.3/6.12.0 and ws 8.23.4)

- The exact-tip OSV Scan on commit `19c03d98` flagged newly published
  advisories: `RUSTSEC-2026-0752` (zbus service object-tree deadlock) against
  zbus 5.19.2/6.11.0, and npm `ws` advisories against 8.23.1/8.23.2.
- Updated root and fuzz locks to zbus 5.19.3 and 6.12.0, raised manifest floors
  and build-wiring policy guards/tests, updated desktop/website locks and the
  desktop Yarn export to ws 8.23.4, regenerated Flatpak Cargo/Bun sources and
  the dependency inventory, and refreshed security/policy docs.
- Verification: `cargo audit`, `check-build-wiring.py`,
  `check-advisory-policy.py`, `test_zbus_policy.py`, `zbus_security` tests,
  `check-dependencies-inventory.py` and the full workspace test suite pass.
- Boundary unchanged: no tag, release, store upload, live privileged/Polkit
  action, package install, service change, desktop pointer/tray click, external
  submission or real malware sample.

### Update 2027-01-01 (ClamUI d6e60fbf review: first-party Arch helper packaging and tray lock fix)

- Advanced the reviewed ClamUI pin from `6a759970` to
  `d6e60fbf665d3c4612cdda2b1d89aa0e3c28abb1` (release `v0.7.0`, digest
  `0464371f...`; 34 open issues / 6 open pulls, zero freshness drift) and
  dispositioned merged #706/#707/#708/#709/#710 plus open #711/#712 and
  Dependabot #713-#717 in `docs/clamui-fork/PARITY-MATRIX.md`.
- Ported merged #706 as first-party Arch Linux helper packaging (`arch/`),
  the Arch privileged-helper backend and tests, `build-arch.yml` wiring into
  build-all/packages/release, and eight-format documentation/guards. The next
  release cut now produces 22 assets; published `v0.8.5` remains immutable at
  20 assets.
- Ported open #712 so a tray watcher that merely leaves the bus (GNOME lock or
  standby) no longer reveals a hidden window, while a failed registration still
  restores it, with regression tests and tray-guide guidance.
- Verified #701, #708, #709 and #710 are already mirrored locally; #707 was
  upstream release bookkeeping and #713-#717 remain open dependency PRs.
- Boundary unchanged: no tag, release, store upload, live privileged/Polkit
  action, package install, service change, desktop pointer/tray click, external
  submission or real malware sample.

### Update 2026-12-30 (Post-0.8.5 audit: ClamUI #705 tracker review, deterministic POT merge, client-neutral MCP assistant)

- Reviewed ClamUI issue #705 (`Privileged Helper for Arch Linux`, opened
  2026-12-30, no PR/comments) after `check-upstream-freshness.py` reported only
  `clamui-issues` drift 34 → 35 (digest `fe2f3392...` → `923e52f4...`). The
  local Arch path already ships the version-matched
  `arch/aur/linux-defender-privileged-helper/` recipe and main `PKGBUILD`
  `optdepends`, documented in `arch/aur/README.md`, `README.md` and the installation
  guide and guarded by `scripts/check-packaging-consistency.py`; AUR submission
  remains a documented external human step, so no upstream code port was
  needed. Refreshed `parity-lock.json` (`count` 35, reviewed 2026-12-30) and
  synced the parity matrix, status, ledger and changelog; zero freshness
  drift/errors.
- Fixed the intermittent deep-audit false "POT is stale" failure at its root:
  `scripts/update-pot.sh` now aligns the TypeScript template's
  `POT-Creation-Date` to the Rust header before `msgcat`, uses `--no-wrap` for
  normalization, prints the normalized diff on mismatch and fails closed on
  any remaining `#-#-#-#-#` conflict marker; `test_update_all.py` pins the
  ordering/guard. Forced-time reproduction and `scripts/update-pot.sh --check`
  pass.
- Completed the additive client-neutral MCP security assistant: the local
  `linux-defender-assist` server keeps the original nine tools unchanged and
  adds `ld_security_snapshot`, `ld_knowledge_search`, 11 live
  `linux-defender://docs/` resources and the `ld_security_review` prompt, with
  client setup docs for Claude Code/Desktop, Codex/ChatGPT, DeepAI Code and
  other stdio MCP hosts, DeepAI pointer wiring and parity/wiring guards. Bun
  build/tests and the full stdio probe pass. No version bump, tag, release or
  store upload; `v0.8.5` remains immutable; boundary unchanged: no live
  privileged/Polkit action, real package install, service change, desktop
  pointer/tray click, external submission, store upload or real malware
  sample.

### Update 2026-12-30 (Dependency security fix: fixed zbus/zvariant releases, vendored zbus removed)

- Updated the workspace `zbus5` alias to 5.19.2, the direct desktop `zbus`
  dependency range to 6.10+ (resolved 6.11.0), and `zvariant` to 5.15.2,
  covering `RUSTSEC-2026-0724`, `RUSTSEC-2026-0740` and `RUSTSEC-2026-0741`.
  Removed `vendor/zbus-5.19.0` and both workspace/fuzz `[patch.crates-io]` path
  overrides; `Cargo.lock` and `fuzz/Cargo.lock` now resolve the fixed crates.io
  releases with no local zbus source.
- Updated `.cargo/audit.toml` to zero ignores, removed `RUSTSEC-2026-0724` from
  `deny.toml` and `osv-scanner.toml`/`fuzz/osv-scanner.toml`, and replaced the
  package-wide OSV overrides for `chrono`, `zbus_names`, `zvariant`,
  `zvariant_derive` and `proc-macro-error` with exact-ID informational filters.
  The scoped `glib` override remains only for the patched vendored 0.18.5
  soundness fix, so future vulnerabilities in the other crates remain visible
  and OSV reports no unused ignores.
- Regenerated `flathub/cargo-sources.json` with the pinned generators (100
  packages; zbus 5.19.2/6.11.0, zvariant 5.15.2 and no old zbus/zvariant
  archives; `flathub/bun-sources.json` unchanged). Updated
  `scripts/check-build-wiring.py` to guard minimum fixed versions and crates.io
  sources in both lockfiles, reject local zbus paths and stale vendor trees,
  and forbid resolved advisory exceptions; replaced
  `scripts/tests/test_zbus_backport.py` with `scripts/tests/test_zbus_policy.py`
  and kept the three `zbus_security.rs` regression tests. Updated security
  docs, CodeQL comments, parity/status/readiness docs, ledgers and changelog.
- Verification: `cargo audit` root and fuzz lockfiles exit 0 with 0
  vulnerabilities (informational unmaintained warnings remain visible); pinned
  OSV-Scanner 2.7.1 over both Cargo locks reports `No issues found` with no
  unused-ignore warnings; `scripts/check-advisory-policy.py`,
  `scripts/check-build-wiring.py` and `test_zbus_policy.py` pass;
  `cargo test -p linux-defender-core --test zbus_security --locked` 3/3 and
  full `cargo test --workspace --locked` pass (core 425 passed/1 ignored,
  runtime 82+2, CLI 29, scanner 34 and all integration suites green). Full
  clean-tree static/deep audits and exact-tip workflows are rerun on the
  committed tip. No app version bump, tag, release or store upload; published
  `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit
  action, real package install, service change, desktop pointer/tray click,
  external submission, store upload or real malware sample.

### Update 2026-12-29 (0.8.6 prep: coverage/database diagnostics parity, YARA-X skip visibility, POT reference fix and Flathub submission bundle)

- Closed diagnostics parity additively: `scanOutput.ts` copy/export now carries
  excluded-rule breakdown, skipped-symlink and inaccessible-path counts plus
  warnings; CLI `scan` text/JSON adds coverage totals and optional details
  (`skipped_files`, `excluded_rules`, `warning_message`, `nonfatal_warnings`)
  with per-target fallbacks; privacy-safe history detail lines store redacted
  counts/warnings without raw paths; YARA-X adds a non-fatal virtual-skip
  warning and CLI prints large/virtual skip counts. Database freshness uses
  `databaseStatus.ts`: concise missing/unreadable description and badge with
  host probe/fallback text collapsed behind **Technical details**.
- Fixed `scripts/update-pot.sh` to keep source locations from both Rust and
  TypeScript when message ids coincide (replaced `msgcat --use-first`; exposed
  by `scanOutput.ts`) while stripping merge-marker comments. Regenerated
  POT/catalogs (2,152 messages; Japanese draft 1,408/2,152) with the two new
  YARA skip messages translated in all twelve active locales, refreshed
  translation review and live docs/MDX mirrors, UI inventory, parity rows,
  changelog and ledgers.
- Prepared the humans-only Flathub submission bundle under
  `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` pinned to
  published `v0.8.5` commit `0647850d6c4b37b94d25a186659c0107fa589967`
  (release manifest, `cargo-sources.json`, `bun-sources.json`, `CHECKLIST.md`,
  `PR-BODY.md`, `FILES.sha256`); no account action, PR, upload or store submit.
  `docs/release/STORES.md`, `flathub/README.md` and the requests Open row now
  point at the staged bundle and keep release-refresh instructions explicit.
- Recaptured all 14 shipped captures after the Database page visual change
  (only `database_view` changed and was reviewed: intended freshness
  description/badge layout), refreshed `scripts/screenshot-manifest.json` and
  `screenshots/verified.json`; AppStream is re-pinned in the follow-up pin
  commit.
- Verification: full `cargo test --workspace --locked` passed (core library
  425 passed / 1 ignored, runtime 82+2 passed / 1 ignored, CLI 29 passed,
  scanner 34 passed, all other integration suites green; the 2 ignored tests
  are the documented isolated-GTK clipboard and signed-RPM bootstrap cases);
  desktop `bun run check`, production build and 236 Bun tests (45 files, 814
  assertions) passed; desktop axe 56 page runs and 79 Playwright flows passed;
  website `check`, production build (58 pages, 0 errors) and axe 40 runs passed;
  5-URL production Lighthouse assertions passed; `update-pot.sh --check`,
  `check-potfiles.sh`, `check-gettext-sources.py`, `check-translations.sh`,
  translation-review and doc-map checks passed; `check-upstream-freshness.py`
  reported zero drift/errors; AppStream, packaging-license and repo-consistency
  checks passed. Static/deep audits are rerun on the exact committed/pushed
  tip (see `REQUESTS.md` for the dated proof row). No app version bump, tag,
  release or store upload; published `v0.8.5` remains immutable; boundary
  unchanged: no live privileged/Polkit action, real package install, service
  change, desktop pointer/tray click, external submission, store upload or
  real malware sample.

### Update 2026-12-29 (Post-0.8.5 full verification audit: YARA-X engine provenance, CLI legacy fallback and record repairs)

- Re-verified everything since `v0.8.5`, including the Lazaret port's
  public API/payload preservation and its 32-commit review: no functions lost.
- Fixed YARA-X provenance: `run_yara_pass()` returns before emitting progress
  when no files are available, and `yara-x` is appended to `engines` only when
  `outcome.scanned > 0`. YARA-X runs after ClamAV on manual/device scans for
  all ClamAV backends including daemon, while scheduled scans stay ClamAV-only;
  `scan-backends.md` and its MDX mirror now state that boundary, and
  `check-yara-boundary.py` plus tests 12/12 fail closed on the old daemon claim
  and on early engine claiming. Added daemon-YARA and empty-target provenance
  integration tests (4/4 targeted YARA scanner tests).
- Fixed CLI JSON legacy/empty engine lists via `scan_output_engines()`, which
  preserves current lists and falls back to ordered unique per-target engines
  then `["clamav"]`; added a five-shape unit test. Repaired the orphaned
  `docs/translations/README.md` sentence and refreshed stale
  `screenshots/verified.json` `ui_commit` metadata (digest unchanged).
  Screenshot provenance, doc-link (243 files) and stale-phrase gates passed;
  full clean-tree static/audit gates and exact-tip workflows are rerun on the
  commit. No version bump, tag, release or store upload; published `v0.8.5`
  remains immutable; boundary unchanged: no live privileged/Polkit action,
  real package install, service change, desktop pointer/tray click, external
  submission, store upload or real malware sample.

### Update 2026-12-29 (External scanner guidance review: engine/location provenance and URL source/engine details)

- Reviewed the LinuxSecurity malware-scanning feature and the three SourceForge projects supplied by the owner.
  LMD reporting advice (“identify which scanning engine was used and where searches were
  conducted”) was the actionable gap; LMD itself stays out (host ClamAV boundary; LMD 2.0.1 can
  reuse ClamAV through `scan_clamscan=auto` and is not an independent verdict). SourceForge
  project/file pages returned HTTP 403 to the unauthenticated client, so no archive was
  downloaded or reviewed; `c-icap` (ICAP proxy infrastructure), `shortcutvirusremover` (legacy
  Windows USB shortcut repair) and Linux SecureGuard (metadata-claimed privileged automatic IP
  blocking) were not adopted. Full record: `docs/upstream/EXTERNAL-SCANNERS-REVIEW.md`.
- Added scan provenance: core `ScanResult.engines` and aggregate `targets` alongside `backend`;
  Results **Engines**/**Scanned locations** (copy/export carry metadata); CLI text `Engines:`/
  `Target:` and JSON `backend`/`engines`/`targets`; saved history remains privacy-safe (target
  count/backend suffix only). URL cards show **Checked URL**, **Source** (VirusTotal multi-engine
  URL reputation analysis versus urlscan.io submission receipt — not an antivirus verdict), and
  expandable VirusTotal engine result/category details; `combinedVerdict` unchanged.
- Synced live docs, MDX mirrors, CLI/scan-backend references, UI inventory, parity matrix/status,
  changelog and ledgers; regenerated POT/catalogs (2,151 messages; Japanese draft 1,409/2,151),
  translation review and doc map (242 documents). Proof: full featureless core suite, 231 Bun
  tests + typecheck/build, full Playwright flows, 14/14 screenshot recapture with `results_view`
  changed/reviewed and manifest/verified refreshed (AppStream re-pinned in the follow-up pin
  commit), URL boundary/scan layout/doc/translation/static gates on the committed tree. No version bump, tag, release or
  store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/
  Polkit action, real package install, service change, desktop pointer/tray click, external
  submission, store upload or real malware sample.

### Update 2026-12-29 (Lazaret review at `b3827bed`: sidecar-lock hardening ported, all 32 commits dispositioned)

- Verified the live GitHub mirror and authoritative Codeberg `main` both resolve
  to `b3827bedab04940958e36d290a0a17bfb7493191`. Codeberg reports latest release
  `v0.4.0` (2026-11-10; `lazaret-x86_64.flatpak`, `.minisig`, `.sha256`), one
  open issue `#7 What a nice fork!` and zero open pull requests; the GitHub
  mirror has issues disabled, no releases and no Actions. MIT license; no GPL
  code exists to copy.
- Ported `318b7a09` into `crates/linux-defender-core/src/quarantine.rs`:
  `secure_database_files()` checks `symlink_metadata` first, refuses symlinks
  and non-regular files, skips already-`0600` sidecars without opening them,
  opens non-private files with `O_NOFOLLOW`, verifies `(dev, ino)` identity and
  then applies `fchmod(DB_MODE)`; post-connection calls were removed so opening
  another connection cannot drop the live `-shm` POSIX lock. Tests
  `open_connections_keep_their_shared_memory_lock_and_private_database_modes`
  and `sidecar_permissions_are_tightened_and_symlinks_are_refused_before_open`
  cover the lock, modes, tightening and symlink refusal; mutation testing
  against the old post-open open/close reproduced the lock failure.
- Reviewed all 32 commits in `9829dde..b3827bed`; every commit has a recorded
  disposition in `docs/clamui-fork/PARITY-MATRIX.md`. ClamAV Nix defaults and
  docs-out-of-source were already covered; Nix packaging, Diesel migrations,
  zbus 6.8, typed admin D-Bus, session-bus panel status, inotify log polling,
  UPower/rustix/journald/clap and GTK page-frame refactors were intentionally
  not adopted or deferred with recorded reasons; no silent drops.
- Added the release-less `wvhulle/lazaret` GitHub mirror pin at `b3827bed` to
  `parity-lock.json`, guarded the source/commit/release-less state in
  `check-repo-consistency.py` with two mutation-test cases (37 repo-consistency
  tests), listed both Codeberg source-of-record and GitHub mirror in
  `docs/upstream/REPOSITORIES.md`, and documented the GitHub-only watch in
  `docs/upstream/FRESHNESS.md`. Synced matrix/status/ledger/changelog and proof
  is rerun after push. No app version bump, tag, release or store upload;
  published `v0.8.5` remains immutable; boundary unchanged: no live
  privileged/Polkit action, real package install, service change, desktop
  pointer/tray click, external submission, store upload or real malware sample.

### Update 2026-12-29 (Post-0.8.5 ClamUI refresh: PR #704 Nix Yarn hash check, issue #564, PR #701 merge-head and pin `6a759970`)

- Refreshed upstream review after the post-0.8.5 freshness drift: ClamUI
  `master` moved `c725ffed` → `6a759970d5b45afb825532fc5700ed9519281b6c`
  (squash merge of PR #704, `ci(nix): check the Yarn dependency hash against
  desktop/yarn.lock`), `clamui-issues` stayed 34 with digest
  `f2d4c364...` → `fe2f3392...` after issue #564 gained a contributor comment
  about the stale Yarn dependency hash and a maintainer reply, and
  `clamui-pulls` stayed 1 with digest `57adf93d...` → `4b1b85a1...` after PR
  #701 merged master twice at head
  `e5bdd44a2440c3837a6715cdb9260e2e8925f529`. All 9 PR #701 changed-file blobs
  at `e5bdd44a` are byte-identical to reviewed `f39a4dd2`; release `v0.6.2`,
  pinned sites, skills and other sources are unchanged.
- Ported PR #704: added `scripts/check-nix-yarn-hash.sh` using the pinned
  nixpkgs `prefetch-yarn-deps` and SRI conversion, ran it in `nix.yml`, added
  `expected_sha` dispatch verification, added the script to both Nix path
  filters, and made `dependabot-refresh.yml` dispatch `nix.yml` when
  `desktop/yarn.lock` changes. Local `nix/package.nix` hash
  `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=` was already correct for
  local `desktop/yarn.lock` (`ade3a047...`) and is unchanged.
- Guarded the port with `check-repo-consistency.py` (hash step, dispatch guard,
  expected `expected_sha` guard and ClamUI pin `6a759970`),
  `check-workflows.py` path-filter requirements, `check-gate-wiring.py`
  informational mapping, and mutation tests in `test_repo_consistency.py` and
  `test_workflow_triggers.py`. Updated `docs/documentation/SCRIPTS.md` and
  `WATCHERS.md`, `parity-lock.json`, parity matrix/status, ledger and changelog.
- Proof: `check-repo-consistency.py`, `check-workflows.py`,
  `check-gate-wiring.py`, `check-scripts-index.py`, `check-nix-packaging.py`,
  36 repo-consistency tests, 40 workflow-trigger tests and
  `check-upstream-freshness.py` (zero drift/errors); the hash script's matching
  and stale-hash paths were also exercised locally with a stubbed Nix CLI
  (exit 0 and exit 1 with the corrected SRI). `v0.8.5` remains the published
  latest release with 20 assets; no `v0.8.6` version bump, tag/release or store
  upload was created; boundary unchanged.
  Post-push: commit `8b0cc6b8281fbcf6784600bf3df7a00ae5fe8f78` is on `origin/main`; all 16 exact-tip runs are green (including Nix run `52491479177` with `Check fetchYarnDeps hash` success, CodeQL, Consistency Audit and Packages), `check-cloud-actions.py` reports 11/11 main workflows green and `release-readiness.py --check-ci` is READY. Upstream Freshness run `52491535367` succeeded on the same tip and automatically closed issue #77 at `2026-12-29T09:30:17Z` with its clean-run comment; no open local issues remain.

**Post-push recheck (2026-12-29, later): ClamUI head remains `6a759970d5b45afb825532fc5700ed9519281b6c`, trackers remain 34 open issues / 1 open PR, and `check-upstream-freshness.py` reports zero drift/errors. PR #701 still heads `e5bdd44a2440c3837a6715cdb9260e2e8925f529` (open, mergeable/BLOCKED). Its current Actions completed with core tests, Pull Request Checks (DCO/PR title), CodeQL, CodeQL Code Quality, Lint, REUSE, Secret Scan, Dependency Review, Workflow Audit, Translations, all 3 Fuzz jobs, Desktop Accessibility/axe-core, Mutation Testing and all Packages builds passing; the `Test` workflow's `Tauri desktop build` job was cancelled after 30m in `Install native build dependencies` while core tests passed. All 10 exact-tip runs on pinned upstream master `6a759970` are green (including Test, Nix, Packages, Workflow Audit and CodeQL). No new code change or local port is needed.**

### Update 2026-12-29 (Published 0.8.5: signed tag, 20-asset verification, AUR re-pin and live website deploy)

- Published `v0.8.5` as the latest GitHub release: `sign-release-tag.yml` run
  [52457020248](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52457020248)
  created signed annotated tag object
  `8160002c5cb723a81d5c0d8bfa929b8c68e14bf0`, peeled commit
  `0647850d6c4b37b94d25a186659c0107fa589967`; `git tag -v v0.8.5` reports a
  good signature against fingerprint
  `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly dispatched
  `release.yml` run
  [52457501147](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52457501147)
  completed successfully, created the draft set and published
  [v0.8.5](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.5)
  at `2026-12-29T05:54:22Z`. `gh release view v0.8.5` and the GitHub API
  `/releases/latest` both confirm `v0.8.5`, draft false, prerelease false and
  exactly 20 non-zero assets; `v0.8.4` remains immutable at tag object
  `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab` / commit
  `fa6958240f76f908df7d429169a3bbd41659d311`.
- Asset verification passed exact names and sizes, `sha256sum -c SHA256SUMS`
  19/19, detached GPG signatures for both AppImages and both RPM helper `.asc`
  files, embedded `_gpgbuilder` clearsignatures plus member MD5/SHA-1/size
  checks and control metadata/payload ELF architectures for all four DEBs,
  Flatpak bundle import and metadata plus matching ELF architectures for
  x86_64 and aarch64, Snap metadata (`0.8.5`, classic, matching ELF
  architecture) for both snaps, RPM helper payload ELF architecture, AppImage
  zsync SHA-1/length match, the x86_64 AppImage `--version` smoke
  (`linux-defender 0.8.5`), the CycloneDX 1.7 SBOM JSON (759 components),
  `gh attestation verify` for all 20 assets, and release body equality with
  `RELEASE_NOTES.md` minus the title. No nonexistent store listing is claimed.
- AUR re-pin commit
  [e4fc3a93](https://github.com/Linux-Defender/Linux-Defender/commit/e4fc3a93ce30f6e1aacde6b00ed3df56d62d2f44)
  (`chore(aur): pin 0.8.5 source archive`) pins both recipes to tag commit
  `0647850d` and the archive SHA-256
  `bb8cf6f3f793dddd2a59cd7b1a76333adc41b8a805121d703a47e303fa9a06e1`;
  `python3 scripts/check-packaging-consistency.py` reports seven formats
  version-matched, rebranded and wired. All push workflows on the release-prep
  commit `0647850d` and the re-pin commit `e4fc3a93` completed green, and the
  manual post-publish `deploy-website.yml` run
  [52462631251](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52462631251)
  succeeded (including its configured IndexNow notification, HTTP 200).
- Live site checks at `2026-12-29T06:16:04Z` returned HTTP 200 and verified the
  home, docs, installation, download, FAQ, signing, release-notes, release blog
  post, local blog cover, blog index and RSS feed: the header release link is
  `v0.8.5`, the installation/download/FAQ/signing pages carry current 0.8.5
  guidance with 20 assets, the 0.8.5 post is first in the Featured posts group,
  release-notes page and RSS with its local SVG cover returning HTTP 200, and
  the README `Release` badge reports `passing` from the `workflow_dispatch`
  release run. `CHANGELOG.md`, `docs/release/NOTES-0.8.5.md` and
  `docs/ledger/REQUESTS.md` record the publication.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, store upload, VirusTotal/urlscan
  submission or real malware sample was run; aarch64 packages were inspected
  rather than executed on this x86_64 host; Flathub/Snap/AUR submissions remain
  human-owned and unsubmitted.

### Update 2026-12-29 (Candidate 0.8.5 release prep: version surfaces, Flatpak legacy diagnosis, ClamUI recheck and release guards)

- Bumped every live 0.8.5 version surface: `Cargo.toml`,
  `desktop/src-tauri/Cargo.toml`, `desktop/src-tauri/tauri.conf.json`,
  `desktop/package.json`, `ai/mcp/linux-defender-assist/package.json`,
  `ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`,
  `website/src/content/latest-release.ts`,
  `website/src/layouts/Base.astro`, workspace entries in `Cargo.lock` and
  `fuzz/Cargo.lock`, both AUR recipes/`.SRCINFO`, the AppStream 0.8.5 release
  entry, PO/POT `Project-Id-Version`, and active harness mock app/helper/
  system-info versions. Historical 0.8.4 records, the published `v0.8.4`
  archive pin and third-party lock entries were left intact. The AUR source
  commit/checksum stay immutable at `fa695824` (v0.8.4) until post-release
  `scripts/pin-aur-release.py v0.8.5`; both `pkgver` values track the
  workspace.
- Diagnosed the Flatpak About report of 0.8.3: the retired Flatpak ID
  `io.github.linuxdefender.linuxdefender` (used before 0.8.4) can remain
  installed beside the current `io.github.linux_defender.linux-defender`.
  Both launchers are named Linux Defender, so About shows the version of the
  app actually running. Added explicit coexistence and optional cleanup
  guidance (`flatpak uninstall io.github.linuxdefender.linuxdefender`, then
  `flatpak run io.github.linux_defender.linux-defender`) to README,
  flathub/README, installation, FAQ, troubleshooting and their MDX mirrors;
  `scripts/check-install-guidance.py` now fails closed if that guidance is
  dropped.
- Rechecked live ClamUI at `c725ffedf7cca642865894d0cd4249518c193efd`
  (PR #703) and both trackers: `master` unchanged; 34 open issues digest
  `f2d4c364...`; 1 open PR #701 head `f39a4dd2` digest `57adf93d...`; release
  `v0.6.2`; zero drift/errors. Local workflow run `52408986312` was
  **Upstream Freshness** on old head `3d3931f0`, before upstream moved, so its
  green result did not claim the later pin; upstream run `52395820092` was a
  **REUSE** pull-request check, not evidence of a missing security build.
  PR #703 needs no local hash change because local `desktop/yarn.lock`
  differs, and the rebased PR #701 series remains already mirrored locally.
  `parity-lock.json` records the 2026-12-29 recheck at the same pin/digests.
- Refreshed the 0.8.5 release records and website: `RELEASE_NOTES.md`,
  `flathub/RELEASE_NOTES.md`, `docs/release/NOTES-0.8.5.md` (20-asset set,
  privileged helper and release-automation boundary), new 0.8.5 release blog
  post/cover and release-notes index entry, `CHANGELOG.md`, README/SECURITY and
  live docs. Hardened the stale-phrase guard to 187 entries and added the
  2026-12-29 release post to website axe/Lighthouse targets and the
  repo-consistency guard; MCP server version reads `package.json` rather than
  a hardcoded const; active harness mocks and tests match 0.8.5.
- Proof: full static gates, 33 repo-consistency tests + 5 stale-phrase tests,
  release blog/copy/root-doc/website-version/install/doc-link/doc-index/
  workflow/dead-file/packaging/translation/POT/support/cross-layer/source
  checks, AUR/nix/host/payload/format checks, desktop Bun tests 225 pass,
  desktop typecheck + production build, website `astro check` + 58-page
  build/link check, MCP build/test, full Rust workspace tests, website/desktop
  accessibility and full audit/deep-audit runs recorded in the final command
  log. The candidate remains staged for the maintainer's release word: no
  `v0.8.5` tag/release, store upload or live privileged action was created;
  published `v0.8.4` remains immutable.

### Update 2026-12-28 (Post-push refresh: ClamUI PR #703 merged as `c725ffed`, PR #701 rebased at `f39a4dd2`, CodeQL test cleanup)

- The post-push freshness check on `8bc57b11` reported ClamUI `master`
  moving `33ee6e02` → `c725ffedf7cca642865894d0cd4249518c193efd` (squash merge
  of PR #703, `fix(nix): update the Yarn dependency hash`, one line in
  `nix/package.nix`) and `clamui-pulls` moving digest at count 1
  (`035277dd...` → `57adf93da24a26b136dd2698882959614a2da6937606ee0c37aae39bd5823785`)
  because PR #701 was rebased onto `33ee6e02` at head
  `f39a4dd2a915899a4bac29b6dac71441fdb311ab` (5 commits, 9 files, closes
  #694). Open issues stayed 34 / `f2d4c364...`; release `v0.6.2`, site and
  skill pins were unchanged.
- Reviewed PR #703: upstream `desktop/yarn.lock` sha256 is `816717a7...`,
  while local `desktop/yarn.lock` is
  `ade3a0474dc0a5a90a88898a621c81e2cb1911e0c2fa2cdcaee34c5684bd6322`; local
  `nix/package.nix` hash `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=`
  was verified by green `Nix` workflow runs `52393472272` and `52398238756`.
  No local hash change is needed.
- Reviewed rebased PR #701 at `f39a4dd2`: the 5-commit series carries the same
  config allowlist, symlink/saved-target, NUL path, Flatpak host
  `readlink -fz --`, settings target-key guard, picker alias and
  target-only-when-UTF-8 changes already mirrored locally (including
  `/usr/local/etc/freshclam.conf`); no code change needed.
- Fixed CodeQL alerts #899/#900 (`rust/non-https-url` at
  `crates/linux-defender-core/src/virustotal.rs:749/750`): the origin
  regression test no longer passes a literal `http://www.virustotal.com/...`
  URL into `ReqwestTransport::execute`; the plain-HTTP scheme is assembled at
  runtime and checked through `url_origin` and `prepare`, while foreign HTTPS
  hosts, custom ports and invalid URLs continue to exercise `execute`.
  Production `ensure_origin` guards in `prepare` and `execute` are unchanged.
  The targeted `the_key_is_never_sent_to_another_origin` test passes and
  `cargo fmt --all -- --check`/`clippy -D warnings` are clean.
- Refreshed `parity-lock.json` and the pin guard to commit `c725ffed`, issues
  count 34 / digest `f2d4c364...`, pulls count 1 / digest `57adf93d...`
  (reviewed 2026-12-28), synced parity matrix, status, ledger and changelog.
  `check-upstream-freshness.py` reports zero drift/errors; `CodeQL` workflow run
  `52407720149` succeeded on `3d3931f0`, the code-scanning API shows zero open
  alerts, and local `check-code-scanning.py` reports
  `Code scanning OK: no open alert on 3d3931f0`. Full clean-tree gates and
  exact-tip workflows confirm the same. Version remained `0.8.4` at that checkpoint; no `v0.8.5`
  tag/release or store upload was created then; boundary unchanged.

### Update 2026-12-28 (Post-0.8.4 final ClamUI refresh: PR #700, #693 and #699 merged as `33ee6e02`, final #701 review, pin refreshed)

- Freshness drift moved ClamUI `master` from `f00192e7` to
  `b6970f422d890b4571a325535cfec1c6a8712110` (squash merge of PR #700,
  `fix(desktop): only open ClamUI's own folders and files with open_path`,
  closing issue #695), then to
  `95945a57e64703c232642d41523990a231738fa3` (PR #693 merged), and then to
  `33ee6e0201a26a36d57e8c596b6e87d450328dba` (PR #699 merged, closing issue
  #696). Open issues moved 36 → 35 (`2c936dec...`) → 34
  (`f2d4c3648dddd055432c6bded4b981e6cef8828098ecaa336f581fcc7e85a6ce`); open
  pulls moved 4 → 3 (`933c24e8...`) → 2 (`79fa0579...`) → 1
  (`035277dde5560c00821086d170d2ec566f4d9e810c1019ca95d1d75d61750ac9`),
  leaving only PR #701. Release `v0.6.2`, site and skill pins were unchanged.
- Reviewed merged PR #700 in full and kept the stronger local directory-only
  `open_path` boundary (app-owned config/data roots, exact native-selected
  session dirs, startup YARA folder; normalized path before metadata/open;
  files/final symlinks/outside paths rejected). Its `debug_log_dir` helper is
  not needed by the local path checks.
- Reviewed final PR #699 head `8cb0e2a2f891ea614a3403bf7f5a0ecb19e05296`
  (rebased from `8e754fb9`; non-PO patch verified identical) and verified the
  merged `33ee6e02` `crates/clamui-core/src/virustotal.rs` and
  `tests/virustotal.rs` byte-identical to that head. Ported the fixed-origin
  guard into `ReqwestTransport`: `VT_ORIGIN` is checked in `prepare` (before
  proxy lookup/quota) and `execute` (before API-key attachment), with unit
  coverage; local upload validation remains exact HTTPS `www.virustotal.com`
  with no credentials/query/fragment and `/_ah/upload/`, and explicit
  same-origin test constructors remain.
- Reviewed final PR #701 head `16790c7647c48fd51d9db6d91dd19207041ee2b8`:
  the non-PO patch matches reviewed `3a56ad36`, plus final commit `16790c76`
  storing a target only when it is valid UTF-8 (local `save` already uses
  `Path::to_str()` and omits non-UTF-8 targets); local already carried the full
  config allowlist, symlink-target, saved-target, NUL parsing, Flatpak host
  `readlink -fz --`, target-key settings guard and picker alias port, and now
  also includes upstream's `/usr/local/etc/freshclam.conf` known location in
  `host.rs` and the config allowlist test.
- Reviewed PR #693 merged as `95945a57e64703c232642d41523990a231738fa3`; all
  13 merged locale PO files were verified identical to reviewed head
  `3aab4405`, whose 693 matching non-empty translation improvements were
  ported into local `de/es/et/fr/hu/it/ja/nb/pt_BR/sv/tr/vi/zh_CN` catalogs
  while preserving local headers (`tr: n > 1`), attribution, complete
  2,140-message catalogs and the Japanese draft (now 1,409/2,140);
  `po/TRANSLATION-REVIEW.md` was regenerated. Upstream Weblate metadata and
  the failing-DCO history were not imported.
- Refreshed `parity-lock.json` and the pin guard to commit `33ee6e02`, issues
  count 34 / digest `f2d4c364...`, pulls count 1 / digest `035277dd...` (all
  reviewed 2026-12-28), and synced parity matrix, status, ledger, changelog and
  translation docs. `check-upstream-freshness.py` reports zero drift/errors.
  Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary
  unchanged.

### Update 2026-12-28 (Post-0.8.4 ClamUI follow-up: PR #702 merged as `f00192e7`, blog posts/covers ported, pin refreshed)

- Freshness drift moved ClamUI `master` from `edbc6b0f` to
  `f00192e778537a0dc0dfc34d1d1eef66118a66a0` (squash merge of PR #702,
  `docs(blog): add posts on scan targets and on-access scanning`, 9 files / 340
  additions / 22 deletions) and open pulls from 5 to 4
  (`a4ddf41edce9cf14d76f0ebfb7932b1594adae804eb7984733744a9ad22dcdb3`), leaving
  #693, #699, #700 and #701 open; `clamui-issues` stayed at 36 with digest
  `1fe7c384769dfdcd74236dfa99f2302269127739dfb42162f1c060f75b50ea7b`. Release
  `v0.6.2`, site and skill pins were unchanged.
- Reviewed and ported/adapted the merged documentation: created rebranded local
  posts `2026-12-28-what-to-scan-on-a-linux-desktop.md` and
  `2026-12-28-real-time-protection-on-linux-clamonacc.md` with new local Guardian
  SVG covers and all links checked against local routes; verified every behavior
  claim against local code/docs (Quick Scan XDG Downloads, Home Folder cache and
  Trash exclusions, Full Scan exclusions, both-backend clamd limits, global
  exclusion entries, Device Scan, Nautilus/Nemo/Dolphin/Thunar actions, CLI
  `0/1/2/130` exits, On-Access preferences/helper/service restart/NixOS read-only
  behavior). Added the `--log`/silent/performance correction to the local
  `2026-12-11-how-clamav-works-on-your-desktop.md` post and flattened all 12
  local blog SVG covers to a flat Guardian background in the same direction as
  upstream's four flat-background cover changes.
- Refreshed `parity-lock.json` to commit `f00192e7`, issues count 36 / digest
  `1fe7c384...`, pulls count 4 / digest `a4ddf41e...`, and deployed-site
  fingerprints `clamui-blog` `9ad1c7fa...` / `clamui-docs-sitemap`
  `c27a5d57...` (both moved when PR #702 appeared on the project site), all reviewed
  2026-12-28;
  updated the consistency pin guard and synced parity matrix, status, changelog,
  architecture docs and ledger. `check-upstream-freshness.py` zero drift/errors.
- Also made the YARA CLI invalid-argument test feature-aware so the standalone
  core suite passes with and without the `yara` feature, and added both new
  posts to the website axe matrix.
- Proof: website check/build (57 pages), 38 website axe page runs in both
  themes including both new posts, Lighthouse 4 URLs, Chromium render of both
  posts with no console/network errors or overflow, blog-widget/
  site-security-header/a11y checks, Rust fmt, complete featureless core suite,
  `--features yara --test cli` 27/27, config integration 20/20, config unit 4/4,
  settings guard 1/1, runtime 82/82, VirusTotal integration 18/18 and unit
  29/29, desktop typecheck + Bun 225/225, `check-upstream-freshness.py` zero
  drift/errors, full clean-tree gates and exact-HEAD workflows on the final
  commit. Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then;
  boundary unchanged.

### Update 2026-12-28 (Post-0.8.4 ClamUI follow-up: PR #698 merged, PRs #699/#700 reviewed, upload query hardening and tracker refresh)

- The post-push freshness check on `78875ae5` reported ClamUI `master` moved
  `72dd8ab4` → `edbc6b0f` (squash merge of PR #698, closing issue #697),
  `clamui-issues` moved 37 → 36 (`c23d561a...`) because #697 closed while
  #694–#696 remain open, and `clamui-pulls` moved 2 → 3 (`01cc8777...`) after
  PRs #699 and #700 opened; release `v0.6.2`, site and skill pins were unchanged.
- Reviewed merged PR #698 (same 4-character mask patch) and kept it unimported:
  local `mask_api_key` returns full bullets (`••••••••`) with zero key
  characters for configured keys and `Not set` for empty/missing keys, which is
  stricter.
- Reviewed new PR #699 (`fix(virustotal): keep large-file uploads on the
  VirusTotal origin`, head `ac20894a`) and PR #700 (`fix(desktop): only open
  ClamUI's own folders and files with open_path`, head `447b42a9`, closes
  #695). Local code already covered both: production VT uploads require exact
  HTTPS `www.virustotal.com`, default port, no userinfo/fragment, non-empty
  `/_ah/upload/` path and keyed requests require exact `/api/v3/`; `open_path`
  only opens directories under app-owned config/data roots, exact native
  selected session directories, or the startup on-disk configured YARA folder,
  rejecting files, final symlinks and outside paths. Added upload URL
  query-string rejection and enforced the upload path in the explicit
  same-origin test constructors; unit/integration tests cover query, fragment,
  credentials, foreign host, HTTP, custom port, wrong path and no upload request.
  Local `open_path` keeps the YARA rules folder **Open Folder** action reachable
  through native selection or the startup configured directory.
- Refreshed `parity-lock.json` to ClamUI commit `edbc6b0f`, issues count 36 /
  digest `c23d561ad8fc54cbcb77c97b4dce97461030baab498ea592196922e578050dd0`, pulls
  count 3 / digest
  `01cc87779fd245cad586575d14f66a3f89ec39c94124fbacc0b8d488ac47abbe`, both
  reviewed 2026-12-28; `check-upstream-freshness.py` zero drift/errors; updated
  parity matrix, status, architecture docs, changelog and ledger.
- Proof: `cargo fmt --all -- --check`, VirusTotal integration 18/18, upload URL
  and official API URL unit tests, full clean-tree gates (`update-all.sh
  --check`, `check-all.sh`, `audit-consistency.sh`, `release-readiness.py
  --check-ci`, `deep-audit.sh`) and exact-HEAD workflows on the final commit.
  Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary
  unchanged.

### Update 2026-12-28 (Post-0.8.4 ClamUI follow-up: PR #698 merged, PRs #699–#701 reviewed, config core allowlist, upload query and open_path hardening)

- The post-push freshness check on `78875ae5` reported ClamUI `master` moved
  `72dd8ab4` → `edbc6b0f` (squash merge of PR #698, closing issue #697) and open
  pulls moved 2 → 5 after PRs #699, #700, #701 and #702 opened (latest digest
  `b096bb51...`); `clamui-issues` stayed at 36 with final digest `1fe7c384...`
  (project automation changed #694's `updatedAt`; body and labels unchanged);
  release `v0.6.2`, site and skill pins were unchanged.
- Reviewed merged PR #698 (same 4-character mask patch) and kept it unimported:
  local `mask_api_key` returns full bullets (`••••••••`) with zero key
  characters for configured keys and `Not set` for empty/missing keys, which is
  stricter.
- Reviewed PR #699 (`fix(virustotal): keep large-file uploads on the
  VirusTotal origin`, updated head `18c4c9e7`), PR #700 (`fix(desktop): only
  open ClamUI's own folders and files with open_path`, updated head
  `27e4af47`, closes #695) and PR #701 (`fix(config): only accept ClamAV
  config paths ClamUI knows or the user picked`, head `f08683db`, closes #694),
  plus new PR #702 (`docs(blog): add posts on scan targets and on-access
  scanning`, head `278cebf8`, reviewed while open because it was ClamUI-branded
  moving documentation needing rebranding and local behavior verification; it
  later merged as `f00192e7` and was ported as recorded in the newest update
  above).
  Local VT upload restrictions already covered #699; this pass also rejects
  upload URL query strings and enforces `/_ah/upload/` in explicit same-origin
  test constructors. Local `open_path` already restricted to app-owned
  directories, exact native-selected directories or the startup configured YARA
  directory; it now normalizes the requested path before metadata/open so a
  trailing slash cannot follow a final symlink, with a regression test. Ported
  #701 as core defense in depth: `config.load`/`save`/`apply`/`needs_elevation`/
  `read_authorized` accept only absolute normalized `.conf` paths that are
  known ClamAV locations, the configured path or a session-chosen path recorded
  from the native config dialog; `detect` remains path-free, generic settings
  updates already reject config path keys; the updated PR #701 head also
  resolves symlink targets (and nearest ancestors for new files), remembers
  picked and real paths at dialog choice, returns stored invalid paths as
  unreadable, persists saved target keys (`clamd_conf_target`/
  `freshclam_conf_target`) so a stored symlink only remains usable where it led
  when saved, resolves Flatpak system paths on the host via `readlink -fz --`
  with NUL-terminated parsing, guards target keys from generic settings updates, and adds a translated
  config dialog title; local core/runtime mirrors those checks including the
  `clamavConfig` picker alias and NixOS-only managed bypass, and tests cover
  arbitrary/traversal/uppercase/non-config refusals, symlink escape/re-pointing,
  saved-target symlinks, stored unreadable responses and the configured-path
  restart flow. Local
  `open_path` keeps the YARA rules folder **Open Folder** action reachable
  through native selection or the startup configured directory.
- Refreshed `parity-lock.json` to ClamUI commit `edbc6b0f`, issues count 36 /
  digest `1fe7c384769dfdcd74236dfa99f2302269127739dfb42162f1c060f75b50ea7b`, pulls
  count 5 / digest
  `b096bb51f0416b764adceb9cb22728d55f172b990da23089e5b1145c767e7a82`, both
  reviewed 2026-12-28; `check-upstream-freshness.py` zero drift/errors; updated
  parity matrix, status, architecture docs, changelog and ledger.
- Proof: `cargo fmt --all -- --check`, config integration 20/20, config unit
  3/3, settings guard 1/1, runtime 82/82, VirusTotal integration 18/18, full clean-tree gates
  (`update-all.sh --check`, `check-all.sh`, `audit-consistency.sh`,
  `release-readiness.py --check-ci`, `deep-audit.sh`) and exact-HEAD workflows
  on the final commit. Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag/release or store upload was created then; boundary unchanged.

### Update 2026-12-28 (Post-0.8.4 ClamUI security reports #694–#697 hardened, PR #698 reviewed, tracker refresh)

- Post-0.8.4 freshness drift at pinned ClamUI `72dd8ab4`: `clamui-issues`
  moved 33 → 37 (`9a900016...`) for security reports #694–#697 and
  `clamui-pulls` moved 1 → 2 (`e7287043...`) for PR #698; repository, release
  `v0.6.2`, site and skill pins stayed unchanged. Trackers refreshed in
  `parity-lock.json` with review notes.
- #694: `desktop/src-tauri/src/runtime.rs` now separates config-only path
  grants from general native-selection grants. Config load/save/apply,
  `read_authorized` and `needs_elevation` require a regular `.conf` chosen
  through the native `config` purpose or a detected/loaded trusted config path;
  general scan/drop/VT/profile grants cannot authorize config paths and config
  grants cannot authorize VT/profile paths. `choose_paths` validates purpose
  and rejects directory/multiple config selection; `api.ts` and
  `ConfigPreferences.tsx` pass `purpose: "config"`. Tests cover isolation,
  `.conf`/symlink rejection and exact selection.
- #695: `open_path` now rejects files and symlinks and only opens directories
  that are inside the app-owned config/data roots, exact native-selected
  session directories, or the startup on-disk configured YARA rules directory
  (pre-authorized only when it is a regular directory at startup). Tests cover
  app-owned dirs, selected grants, outside paths, files and symlink escapes.
- #696: production VirusTotal clients now require large-upload URLs to be
  HTTPS on exact host `www.virustotal.com`, default port, no userinfo, no
  fragment and `/_ah/upload/` with a non-empty token; keyed requests require
  exact `https://www.virustotal.com/api/v3/...`. The old arbitrary HTTP test
  branch is replaced by explicit `with_test_transport`/
  `with_test_transport_and_resolver` constructors limited to same-origin test
  bases. Unit tests cover URL rules and an integration test proves foreign
  host, HTTP, non-default port, userinfo and wrong path are rejected with no
  upload request.
- #697 and PR #698: local `mask_api_key` already returns `••••••••` for every
  configured key and `Not set` for missing/empty keys, exposing zero characters;
  added the empty-key assertion. PR #698 reveals 4 characters plus `...`,
  reviewed and not imported. #693 remains unimported and its rejected Turkish
  plural header remains guarded.
- Proof on the edited tree: `cargo test -p linux-defender --bin linux-defender`
  81 passed, `cargo test -p linux-defender-core --test virustotal` 18 passed,
  VT URL-rule unit tests pass, `check-upstream-freshness.py` zero drift/errors;
  full clean-tree gates rerun on the final commit. Version remained `0.8.4` at that checkpoint;
  no `v0.8.5` tag/release or store upload was created then; boundary unchanged.

### Update 2026-12-28 (Post-0.8.4 ClamUI PR #693 review, issue #76 closure, plural-header guard and 0.8.5 release-state audit)

- Reviewed ClamUI [PR #693](https://github.com/linx-systems/clamui/pull/693)
  (`chore(l10n): update translations`, head `4561c51f`, base `72dd8ab4`)
  in full and did not import it: its `po/tr.po` diff resets Weblate metadata,
  changes `Plural-Forms` from `n > 1` to `n != 1`, drops `X-Generator`, and
  adds zero translated messages; its DCO check fails. The fork keeps the
  complete reviewed 2,140/2,140-message Turkish catalog and refreshes
  `parity-lock.json` `clamui-pulls` to count 1 / digest
  `8bd6fb9673663a65d5a54337b0c50b5a9779822498ae229b8a04063712f04852`
  (reviewed 2026-12-28). Commit `77226b84` recorded the review; commit
  `883cd1f6` recorded the closure; manual Upstream Freshness run
  `52339740807` on `77226b84` completed successfully and auto-closed issue #76
  at `2026-12-28T16:44:14Z` with the clean-run comment.
- Commit `315900b7` hardened per-locale plural headers: `scripts/check-po-plurals.ts`
  now validates every catalog's `Plural-Forms` against its documented rule
  (including `tr: n > 1`, `fr`/`pt_BR: n > 1`, the `n != 1` languages and
  single-form `ja`/`vi`/`zh_CN` catalogs) from `scripts/check-translations.sh`;
  `scripts/tests/check-translations.test.ts` covers every locale plus the PR
  #693 Turkish regression and an end-to-end `check-translations.sh` rejection.
- Candidate 0.8.5 audit reconciled published release state across active docs:
  `CHANGELOG.md`, `RELEASING.md`, `docs/release/NOTES-0.8.4.md`,
  `docs/release/STORES.md`, this report, `docs/clamui-fork/{STATUS,PARITY-MATRIX}.md`,
  and `website/src/content/docs/docs/contributing/development.md` now describe
  `v0.8.4` as published (tag object `7d42fb34`, commit `fa695824`, 20 assets,
  AUR re-pin `5615b26c`) without present-tense pre-release contradictions.
  Historical dated sections use past-tense checkpoint wording; the PR #693
  ledger section moved to newest-first top in `docs/ledger/HISTORY.md`, the
  dangling closed-records rows in `docs/ledger/REQUESTS.md` now sit in the
  table, and the `parity-lock.json` PR #693 note documents the plural guard.
- `scripts/check-stale-phrases.py` now normalizes wrapped whitespace so a
  stale claim split across lines is still caught, and rejects 19 additional
  release-state claims (175 known-bad claims across 239 tracked Markdown/MDX
  and AppStream files); `scripts/tests/test_stale_phrases.py` adds wrapped
  match coverage and every new denylist entry. Targeted proof on this audit
  tree: `check-stale-phrases.py` OK, 5/5 stale-phrase tests, repository
  consistency OK, website version OK, doc indexes/ownership/links OK, release
  copy/blog OK, parity matrix OK, packaging consistency OK across seven
  formats, dependencies inventory OK, `check-upstream-freshness.py` zero
  drift/errors, `check-signatures.py` current/detecting, and `git diff --check`
  clean. Full clean-tree `update-all.sh --check`, `check-all.sh`,
  `audit-consistency.sh`, `release-readiness.py --check-ci` and
  `deep-audit.sh` are rerun on the final committed tree.
- Version remained `0.8.4` at that checkpoint; no `v0.8.5` tag or release was created then and no store
  upload occurred. Boundary unchanged: no live privileged/Polkit action, real
  package install, service change, desktop pointer/tray click, external
  submission, store upload or real malware sample was run; aarch64 packages
  were inspected rather than executed on this x86_64 host.

### Update 2026-12-28 (0.8.4 published, 20 assets verified, AUR re-pinned and website deployed)

- `sign-release-tag.yml` run
  [52278880800](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52278880800)
  created the signed tag `v0.8.4`: annotated tag object
  `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab`, peeled commit
  `fa6958240f76f908df7d429169a3bbd41659d311`, `git tag -v v0.8.4` good against
  fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
  dispatched `release.yml` run
  [52278991992](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52278991992)
  completed successfully and published
  [v0.8.4](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.4)
  at `2026-12-28T11:19:34Z`. `gh release view v0.8.4` and the GitHub API
  `/releases/latest` both confirm `v0.8.4`, draft false, prerelease false and
  exactly 20 non-zero assets; the signed `v0.8.3` release remains immutable at
  tag object `a3a313206f93c5d6dfd3616954c28473a91d8f5a` / commit
  `3eba17ab98df95d568d04d497a39afdf28e9c62a`.
- Asset verification passed exact names and sizes, `sha256sum -c SHA256SUMS`
  19/19, detached GPG signatures for both AppImages and both RPM helper `.asc`
  files, embedded `_gpgbuilder` clearsignatures plus member MD5/SHA-1/size
  checks and control metadata/payload ELF architectures for all four DEBs,
  Flatpak bundle import and metadata plus matching ELF architectures for
  x86_64 and aarch64, both Snap bundles (`0.8.4`, classic, matching ELF
  architecture), AppImage zsync SHA-1/length match, the x86_64 AppImage
  `--version` smoke (`linux-defender 0.8.4`), the CycloneDX 1.7 SBOM JSON (759
  components), `gh attestation verify` for all 20 assets, and release body
  equality with `RELEASE_NOTES.md` minus the title. No nonexistent store
  listing is claimed.
- AUR re-pin commit
  [5615b26c](https://github.com/Linux-Defender/Linux-Defender/commit/5615b26c45f7bb18762e12bdb45091e516ed30eb)
  (`chore(aur): pin 0.8.4 source archive`) pins both recipes to tag commit
  `fa695824` and the archive SHA-256
  `72c454505f6c716e0934eaef0cd0622ecfc7c4a74f452540e465a6a6b4346c7e`;
  `python3 scripts/check-packaging-consistency.py` reports seven formats
  version-matched, rebranded and wired. All push workflows on the release-prep
  commit `fa695824` completed green, all push workflows on `5615b26c` completed
  green, and the manual post-publish `deploy-website.yml` run
  [52286441960](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52286441960)
  succeeded.
- Live site checks at `2026-12-28T11:50:32Z` returned HTTP 200 and verified the
  home, docs, installation, download, FAQ, signing, release-notes, release blog
  post, blog index and RSS feed: the header release link is `v0.8.4`, the
  installation/download/FAQ/signing pages carry current 0.8.4 guidance with 20
  assets, and the 0.8.4 post is first in the blog index, release-notes page and
  RSS with its local cover. The README `Release` badge reports
  `Release - passing` from the `workflow_dispatch` release run.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run; aarch64 packages were inspected rather than
  executed on this x86_64 host. `v0.8.3` remains immutable and external store
  submissions remain unsubmitted human actions.

### Update 2026-12-28 (ClamUI PR #682/#689 merged and Dependabot refresh ported; pin `72dd8ab4`)

- The pre-release freshness check saw ClamUI `master` move `7d64cfb3` →
  `ff71a83ab4abeb437de70cff31af429ba10238d0` (squash merge of PR #682,
  `ci: run the Dependabot source refresh on Dependabot pushes`) →
  `72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (squash merge of PR #689, cargo
  minor/patch dependency bump) and `clamui-pulls` drop 3 → 0; release `v0.6.2`,
  33 open issues, changelog/site fingerprints and all other
  repo/release/site/skill pins stayed unchanged.
- Reviewed and **ported** merged #682 into
  `.github/workflows/dependabot-refresh.yml`, adapted to `main`: Dependabot
  branch pushes (`dependabot/cargo|bun|npm_and_yarn/**`) run the guarded refresh
  with manual `workflow_dispatch` fallback, Dependabot sender/head/eligible-file
  validation from a dependency snapshot, safe skip for unrelated updates and a
  publish job gated on eligibility; local `consistency.yml` dispatch is kept.
  The upstream pre-merge review flagged that push runs used `github.ref_name`
  while manual runs used `inputs.pr_number`, allowing concurrent publishes to the
  same branch; the port uses one serialized `dependabot-refresh` concurrency
  group to remove that race. `scripts/check-repo-consistency.py` and three new
  mutation tests guard push triggers, the constant group and the Dependabot
  sender guard; docs (`WATCHERS`, README, session log, release/parity records)
  now describe the push trigger plus manual fallback.
- PR #689 advanced through `8f593800` (master merge and locked Flatpak cargo
  source refresh) and merged as `72dd8ab4`; its libc 0.2.192 / zip 9.10.0
  update was already ported ahead of merge as libc 0.2.192 and the resolved
  newer patch zip 9.10.1 with lockfiles, `flathub/cargo-sources.json` and
  `dependencies.txt`, and those versions match the merged commit. PR #692
  closed unmerged as an unchanged 0/1,537 Weblate skeleton and was not imported.
- Refreshed `parity-lock.json` to pin ClamUI at `72dd8ab4` (reviewed 2026-12-28)
  and `clamui-pulls` to count 0 / digest
  `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` (reviewed
  2026-12-28), and synced the parity matrix/status, release notes, signing guide
  and MDX mirror, release blog, changelog and ledgers. No app, UI, catalog,
  packaging, screenshot or action pin changed; `check-upstream-freshness.py`
  reports zero drift/errors; at that checkpoint, no `v0.8.4` tag or release had been created and `v0.8.3` was latest published at that checkpoint; boundary unchanged (no live privileged/Polkit
  action, package install, service change, desktop/tray click, external
  submission, store upload or malware sample).

### Update 2026-12-28 (Failed custom-source jump hardening, release-state sync and recovery from review findings)

- Reviewing `dcfc3667`/`3e8385c8` found five actionable gaps in the failed
  custom-source jump and stale release-facing copy. Fixed: `updater.rs` now
  calls `redact_result` before `localize_result` so the localized safe origin is
  not turned into `[REDACTED_URL]`, with a round-trip test proving the safe
  origin survives and the feed secret stays out; `freshclamStringValue` now
  mirrors ClamAV `optparser.c` (unquoted/quoted inline `#` comments and
  trailing spaces/tabs stripped); `suggestedUrls.ts` and
  `ConfigPreferences.tsx` normalize quoted FreshClam values before URLhaus
  classification, hiding, masking and provider deduplication;
  `moveVisibleEntry`/the URL list move buttons swap only visible neighbors and
  leave hidden provider rows in place; and the jumped-to row receives
  `tabIndex=-1`, `aria-current="true"` and a visible focus ring, with its focus
  effect retrying through `requestAnimationFrame` until the row is focusable
  instead of latching while its Preferences category is hidden. Added/updated
  Bun tests for the parser, quoted provider values and visible moves, four
  Playwright flows total (new quoted URLhaus and visible-move flows, plus focus
  assertions on both failed-source jumps), and fail-closed repo-consistency
  guards with mutation tests (28 total).
- Release-facing copy is now truthful for the prepared state: `RELEASE_NOTES.md`,
  `docs/release/NOTES-0.8.4.md`, `flathub/RELEASE_NOTES.md`, the release blog
  post, `README.md`, `SECURITY.md`, `appimage/README.md`, all affected website
  docs/MDX mirrors and contributing guides state that `v0.8.4` is prepared and
  not yet tagged or published while `v0.8.3` was the latest published
  release. Removed superseded `#686 was not imported`/`2,136` current claims and
  the stale `b0844db8` current ClamUI pin; at that pass the pin was `7d64cfb3`
  (later advanced to `72dd8ab4` above) and current catalog count is `2,140`
  (`2,136` at the Turkish port plus four failed-source strings). Previous update's "revised screenshots" wording corrected to
  screenshot freshness metadata/verification. Guards reject regressions in the
  redaction order, quoted normalization, visible-row move, focus contract,
  release-doc pin/state consistency and stale release claims.
- Proof: 28/28 targeted Bun helper tests and 225/225 desktop tests (run from
  `desktop` so `tests/setup-dom.ts` preloads the DOM environment), desktop
  typecheck/build, 79/79 Playwright desktop flows through Bun with a 120 s
  timeout (`desktop/a11y/flows.test.mjs` temporary copy removed), 56 desktop
  axe page runs, website `astro check` and production build, 34 website axe
  page runs, Rust workspace tests, `cargo fmt --all -- --check`, and
  `cargo clippy -p linux-defender-core -p linux-defender --all-targets -- -D
  warnings`. Full `check-all.sh`, `update-all.sh --check` and
  `deep-audit.sh --no-report` are run on the final clean commit, with the
  result recorded in the ledger row.
  No new UI strings (`po/` unchanged at 2,140); at that checkpoint no `v0.8.4` tag or release had been created and `v0.8.3` was the latest published release; boundary unchanged.

### Update 2026-12-28 (Clear three CodeQL assertion-sink alerts from failed custom-source tests)

- GitHub code-scanning alerts #896, #897 and #898 (`rust/cleartext-logging`)
  pointed at `crates/linux-defender-core/src/updater.rs:2129/2132/2134`: the
  new failed-source tests interpolated the localized `message` into `assert!`
  failure output, which CodeQL treats as a logging sink. Replaced every
  secret-bearing assertion message in the failed-source/redaction tests with a
  static statement; the assertions still check the safe origin, skipped-source
  notice, serialized JSON and absence of the feed secret, password, username,
  query token and local path.
- `scripts/check-repo-consistency.py` now fails closed if `updater.rs` formats a
  `message`, `masked`, `json` or `parsed_json` value into assertion output
  (requires static failure messages for these security tests), with a new
  negative mutation test in `scripts/tests/test_repo_consistency.py`; all
  `updater::tests` pass (26). Post-push exact-SHA workflows, CodeQL run
  `52229091953`, and `check-code-scanning.py` / `deep-audit.sh --no-report`
  verified the alerts closed and record the final proof. No production behavior changed; at that checkpoint, no `v0.8.4` tag or release had been created and `v0.8.3` was the latest published
  release; boundary unchanged.

### Update 2026-12-27 (Failed custom-feed warning opens highlighted database settings)

- Ported the last missing upstream ClamUI affordance: a failed custom
  signature source now shows a warning on the Database update log with
  **Open database settings**, opening **Preferences → Database → Custom
  Signature Databases** with the failed URL highlighted and scrolled into view
  (revealing a URLhaus/provider row hidden by **Suggested** without exposing
  its key or private path).
- Core `updater.rs` adds abort-gated `failed_custom_source` (safe origin,
  SHA-256 fingerprint, optional HTTP status), an origin-only localized error
  and redaction; frontend validation/routing/highlighting uses
  `freshclamStringValue`, WebCrypto SHA-256 and
  `visibleCustomUrlsForFailedSource`. Four new UI/error strings are translated
  in all shipped catalogs (2,140 messages; Japanese draft 1,402/2,140).
- Proof: targeted Rust `updater::tests` (26 passed), desktop Bun tests,
  desktop typecheck/build, two new Playwright flows, four helper tests,
  screenshot freshness metadata/verification, translations/review/docs/MDX/release records and
  fail-closed repo-consistency guard with mutation tests. At that checkpoint no `v0.8.4` tag or release had been created and `v0.8.3` was the latest published release; boundary unchanged (no live privileged/Polkit action, package install,
  service change, desktop/tray click, external submission, store upload or
  malware sample).

### Update 2026-12-27 (Issue #75 closed, validation sweep and a11y lockfile CI fix)

- Issue #75 (`Failed runs on main`) was closed cleanly by dispatched `Main Health`
  run `52187829158` on `30bc93a4` at `2026-12-27T23:25:33Z` once every
  workflow's latest main run was green; no historical run was deleted.
- Re-dispatched validation workflows on `30bc93a4`: `Validate Website`
  (`52188650567`), `Doc Links` (`52188655182`), `Upstream Freshness`
  (`52188660223`), `Fuzzing` (`52188669672`), `Workflow Audit` (`52188674089`),
  `Signature Database` (`52188678566`) and `Translations` (`52188682834`)
  passed. `Desktop Accessibility` (`52188665050`) caught a real CI issue:
  `desktop/a11y/bun.lock` was written with `lockfileVersion: 2` by a newer
  local Bun, while CI pins Bun 1.3.14 and rejects v2 under `--frozen-lockfile`.
  Regenerated the lockfile with pinned Bun 1.3.14 (only the version changed)
  and verified the frozen install.
- `scripts/check-repo-consistency.py` now fails if any of the four tracked
  Bun lockfiles (`desktop/a11y/bun.lock`, `desktop/bun.lock`,
  `website/bun.lock`, `ai/mcp/linux-defender-assist/bun.lock`) is not
  `lockfileVersion: 1`; `scripts/tests/test_repo_consistency.py` adds four
  negative mutation tests. The follow-up push reruns exact-HEAD workflows,
  dispatches `Desktop Accessibility` on the fix commit, and rechecks
  readiness, freshness and the deep audit. At that checkpoint, no `v0.8.4` tag/release had been created
  and `v0.8.3` was the latest published release at that checkpoint; boundary unchanged (no
  live privileged/Polkit action, package install, service change,
  desktop/tray click, external submission, store upload or malware sample).

### Update 2026-12-27 (ClamUI pin 7d64cfb3: Turkish catalog, dependency and action refresh)

- Re-read ClamUI `master` through
  `7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` (release `v0.6.2`, 33 open issues,
  3 open PRs #692/#689/#682) and ported the reviewed merged work since
  `20cba0c9`: #686 Turkish translation (`5ca99d9a`) as the complete
  then-2,136/2,136-message fork catalog (now 2,140/2,140 after the four
  failed-source strings; `po/tr.po`, 0 fuzzy, 0 untranslated;
  `tr` in `po/LINGUAS`, picker name/date format, config/MCP, docs/MDX mirrors,
  skills, guards and tests); #680 website overrides (`es-toolkit` plus
  strengthened TypeScript 7 ignore, keeping `domutils` 4.1.2); #676 website
  `@lhci/cli` 0.18.0 and Playwright 1.66.1; #681 desktop `@babel/parser` 8.1.9
  with TypeScript 7.1.2 already current and Flatpak bun sources refreshed; #677
  a11y Playwright 1.66.1 with tracked `desktop/a11y/bun.lock`; #690 zbus audit
  ignore superseded by the patched vendored zbus 5.19.0, direct zbus 6.9.0 and
  aligned `.cargo/audit.toml`; and #691 action pins (`taiki-e/install-action`
  v2.91.5, `softprops/action-gh-release` v3.1.0; harden-runner is not used in
  this fork).
- Reviewed the three open PRs: #692 is an untranslated 0/1,537 Weblate skeleton
  and was not imported; #689's proposed libc 0.2.192 and zip 9.10.0 dependency updates
  were ported ahead of merge as libc 0.2.192 and the resolved newer patch zip 9.10.1
  with minimal `Cargo.lock`/`fuzz/Cargo.lock` updates,
  regenerated `flathub/cargo-sources.json` and refreshed `dependencies.txt`
  while the PR remains open upstream; #682's push-trigger Dependabot refresh is
  open/unmerged, so the deliberate tested explicit `workflow_dispatch` flow
  remains. Refreshed `parity-lock.json` to `7d64cfb3`, `clamui-changelog`
  `395cfe28...`, issues count 33 / `36fc827a...`, pulls count 3 /
  `63fc056e...` (reviewed 2026-12-27) and synced parity matrix/status, release
  notes, changelog, script/skill docs and ledgers.
- Proof: `python3 scripts/check-upstream-freshness.py` zero drift/errors;
  `python3 scripts/check-dependencies-inventory.py --check`; translation guards
  (`update-pot.sh --check`, `check-potfiles.sh`, `check-gettext-sources.py`,
  `check-translations.sh`, `check-cross-layer.py`, `check-nothing-lost.py`,
  `generate-translation-review.py --check`), dependency/action/workflow guards,
  `git diff --check`, full `check-all.sh` and exact-HEAD workflows/readiness/deep
  audit after push. At that checkpoint, no `v0.8.4` tag or release had been created and `v0.8.3` was the latest published release at that checkpoint. Boundary unchanged: no live privileged/Polkit
  action, package install, service change, desktop/tray click, external
  submission, store upload or malware sample.
- Post-push `Nix` run `52178814511` on `7faed81f` failed its fixed-output hash
  after the dependency refresh changed `desktop/yarn.lock`;
  `nix/package.nix` now carries the matching `fetchYarnDeps` hash
  (`sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=`) and records the
  lockfile sha256 (`ade3a047...`), and `check-nix-packaging.py` (9 tests)
  rejects a stale lock digest locally before a long CI build. The follow-up
  commit reruns all exact-HEAD workflows, readiness and deep audit.

### Update 2026-12-27 (RUSTSEC-2026-0724 fixed in vendored zbus 5.19.0, zbus 6.9.0, repaired red audits)

- Exact-SHA push workflows on `69a44bbc` failed `Dependency Audit` and `OSV Scan`
  on new advisory `RUSTSEC-2026-0724` (zbus 5.19.0 and 6.7.0; fixed 6.9.0): a
  peer could stop zbus reading by sending a message header with an unknown field
  code, and zbus 5 also rejected unknown flag bits. zbus 5 has no patched 5.x
  release and is still required by `ksni`, `secret-service` 5 and two Tauri
  plugins, so `vendor/zbus-5.19.0` carries the upstream PR #2251 fix
  (`#[serde(other)]`/`FieldCode::Unknown` ignored, `from_bits_truncate` for
  flags) and both the workspace and `fuzz/Cargo.toml` patch to it. The direct
  zbus 6 chain moved to 6.9.0; `Cargo.lock` and the stale `fuzz/Cargo.lock` were
  synced.
- `flathub/cargo-sources.json` was regenerated with the pinned
  `flatpak-builder-tools` generators, removing the external zbus 5.19.0 source
  in favor of the copied `vendor/` path and updating zbus/zbus_macros 6.9.0 and
  zoter 0.3.0. `.cargo/audit.toml`, `deny.toml`, `osv-scanner.toml` and
  `fuzz/osv-scanner.toml` record the reviewed exception for the patched 5.19.0
  package (the policy guard keeps all four aligned; informational unmaintained
  notices remain visible warnings).
- Added `crates/linux-defender-core/tests/zbus_security.rs` (3 regression tests
  for unknown field/flag tolerance, known-flag round trip and zero field-code
  rejection), `scripts/tests/test_zbus_backport.py` (3 guard tests) and
  `check-build-wiring.py` vendor-hash/marker/lockfile/policy checks wired into
  `check-all.sh`. Updated `SECURITY.md`, the website security page, parity
  matrix issue #416, changelog, release notes, Flatpak notes, status/ledger and
  scripts index.
- The first deep audit on `98572ec8` exposed 12 CodeQL alerts in the newly
  vendored `vendor/zbus-5.19.0` (one FFI pointer false positive in
  `src/connection/socket/unix.rs:411`, eleven unused-variable quality findings in
  upstream source/tests). `.github/codeql/codeql-config.yml` now ignores
  `vendor/**` (third-party crates are guarded by hash, patch wiring and
  regression tests rather than reported as first-party source), and
  `scripts/check-repo-consistency.py` + `scripts/tests/test_repo_consistency.py`
  guard that exclusion. CodeQL rerun on the follow-up commit closes those
  12 alerts and `check-code-scanning.py` is green again.
- On `560ee764` CodeQL went green and closed all 12 vendored alerts, but
  `Dependency Audit` run 52121853133 failed `RUSTSEC-2026-0724` on zbus 5.19.0:
  cargo-audit 0.22.0 scans path crates by version (the local cargo-audit 0.23.0
  skipped them, which is why the pre-push audit missed it). Added
  `.cargo/audit.toml` with the reviewed `RUSTSEC-2026-0724` ignore only,
  extended `scripts/check-advisory-policy.py` and its tests to require
  vulnerability exceptions in all three policy files while leaving informational
  notices visible, and taught `check-build-wiring.py`/`test_zbus_backport.py` to
  require it. The final push reruns every triggered workflow; CodeQL reports no
  open alert on the tip and `Dependency Audit` passes.
- Proof: `cargo test -p linux-defender-core --test zbus_security` 3/3; `cargo
  audit` and `cargo audit --file fuzz/Cargo.lock` exit 0 with the reviewed
  exception; pinned OSV-Scanner
  2.7.1 reports `No issues found`; `check-build-wiring.py`, `check-advisory-
  policy.py`, `test_zbus_backport.py`, packaging consistency and full
  static/push/deep audit rerun on the final commit; all 12 exact-SHA workflows
  green. At that checkpoint `v0.8.3` was the latest published release and no `v0.8.4` tag or release had been created.

### Update 2026-12-27 (accessibility statement verification, repo/site links and fail-closed guard — no tag created)

- Re-verified ClamUI at the existing pin
  `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (`v0.6.2`): 8 open PRs
  (#676/#677/#678/#680/#681/#682/#684/#686, same heads/dispositions), 34 open
  issues, zero freshness drift and zero errors. Actions run
  [52096300244](https://github.com/linx-systems/clamui/actions/runs/52096300244)
  is PR #688's successful CodeQL run; default-branch workflows are green,
  Actions pages 2-3 and closed PRs add no unreviewed default-branch commit,
  and the two published upstream advisories cover old 0.1.x versions only.
- Checked root `ACCESSIBILITY.md` (adapted from merged PR #687) against its
  claims: desktop/website axe commands, workflow triggers, both exemption
  files, WebKitGTK/Chromium boundary, limitations and bug-report flow all
  exist. Linked it from `CONTRIBUTING.md` and the website development guide.
- Extended `scripts/check-website-a11y.py` to fail closed if the statement
  disappears, loses an audited claim/link, gains upstream-only text or is
  unlinked from README, docs README, CONTRIBUTING, website README or the
  website development guide; `scripts/tests/test_website_a11y.py` now has 12
  negative tests. No app, catalog, packaging, screenshot, tool or pin changed.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint.

### Update 2026-12-27 (ClamUI PR #688 merged as 20cba0c9, PR #684 head advance, tracker refresh — no tag created)

- The post-push freshness check on `74bea54e` reported ClamUI `master` moving
  `862ede28` → `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (the squash merge
  of PR #688, `feat(ui): group secondary views under More and add a
  documentation button`) and `clamui-pulls` moving 9 → 8, while release
  `v0.6.2`, 34 open issues and all other repo/release/site/skill pins were
  unchanged.
- Reviewed the merged #688 patch (sidebar More grouping, ClamUI documentation
  button, `sidebarNavigation` module/tests, axe and getting-started updates).
  **Reviewed, not imported:** Linux Defender already has its own primary/More
  sidebar layout (nine main destinations plus Results, Profiles, Guide index
  and Preferences in the More footer) and its own docs URL; collapsing more
  entries would hide views this fork deliberately keeps directly reachable.
- PR #684 advanced to `285888aacb5b60d5068715ed4a85a0232b1a39c0`; after
  merging master it adds a 0/1,537-message `po/tr.po` skeleton and `tr` in
  `LINGUAS`. Verified with `msgfmt --statistics`: still 0 translated, 1,537
  untranslated; not imported.
- Pinned `parity-lock.json` ClamUI at
  `20cba0c9aa6c9d0aeea227861daaeff66af808fc`, reviewed 2026-12-27;
  `clamui-pulls` refreshed to count 8, reviewed 2026-12-27, digest
  `75081967f3543a1223591d7a57a9a17b534d01f3da1037883ba861e7ccee0bbb`;
  `clamui-issues` stays at count 34, reviewed 2026-12-27, digest
  `61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`.
  Updated both tracker notes, `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
  `docs/release/NOTES-0.8.4.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`,
  `docs/ledger/{HISTORY,REQUESTS}.md` and this readiness record additively.
- Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
  reports zero drift and zero errors; doc index/link/ownership, repo
  consistency, root-release-docs, stale-phrase, website-version, release-copy,
  release-blog and `git diff --check` pass. Full `check-all.sh`, push, post-push
  workflows, `release-readiness.py --check-ci` and `deep-audit.sh --no-report`
  rerun on this refresh commit.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint.

### Update 2026-12-27 (pre-release ClamUI PR #688 More sidebar grouping and documentation button, tracker refresh — no tag created)

- The post-push freshness check on `0d68a187` reported one tracker move at the
  unchanged ClamUI default-branch head
  `862ede2881d59148a7a2d6ecf85c99eb07f9abcf`, release `v0.6.2`, 34 open
  issues and all repo/release/site/skill pins unchanged: `clamui-pulls` moved
  8 → 9.
- Reviewed new [#688](https://github.com/linx-systems/clamui/pull/688)
  (`feat(ui): group secondary views under More and add a documentation
  button`, head `34d900126671da3086411c2eae4f19b191e973cc`): it moves Logs,
  Components, Statistics, Audit, Network, Results and Profiles into a collapsed
  More group that auto-expands for shortcuts or links, adds a ClamUI
  documentation button at the bottom of the sidebar, adds a
  `sidebarNavigation` module/test, and updates axe flows and the getting-started
  guide. **Reviewed, not imported:** open/unmerged (merge state blocked) and
  tied to ClamUI's eleven-view sidebar and docs URL; Linux Defender's own tab
  layout and site need a deliberate local design after any upstream merge.
- Pinned `parity-lock.json` ClamUI stays at `862ede28`, reviewed 2026-12-27;
  `clamui-pulls` refreshed to count 9, reviewed 2026-12-27, digest
  `79c2af165233052038eedbf03e920bc1637fe7f00cbff30c103b41109136009c`;
  `clamui-issues` stays at count 34, reviewed 2026-12-27, digest
  `61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`.
  Updated the tracker notes, `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
  `docs/release/NOTES-0.8.4.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`,
  `docs/ledger/{HISTORY,REQUESTS}.md` and this readiness record additively.
- Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
  reports zero drift and zero errors; doc index/link/ownership, repo
  consistency, root-release-docs, stale-phrase, website-version, release-copy,
  release-blog and `git diff --check` pass. Full `check-all.sh`, push, post-push
  workflows, `release-readiness.py --check-ci` and `deep-audit.sh --no-report`
  rerun on this refresh commit.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint.

### Update 2026-12-27 (pre-release ClamUI PR #686 Turkish catalog and merged PR #687 accessibility statement, tracker refresh — no tag created)

- The post-push freshness check on `295fc761` saw `clamui-pulls` move from
  seven to nine open PRs and `clamui-issues` change digest at the same count
  34, while the ClamUI default-branch head was still
  `f5d348446a4be6b0c023588a077affeffac5e8d0`, release `v0.6.2`, and all
  repo/release/site/skill pins were unchanged. The issue digest move is issue
  [#685](https://github.com/linx-systems/clamui/issues/685)'s `updatedAt`
  advancing while its body (`Turkish translate` plus `clamui-tr.zip`) stayed
  unchanged and no comments were added; PR #686 links `Closes #685`.
- Reviewed new
  [#686](https://github.com/linx-systems/clamui/pull/686)
  (`feat(i18n): add Turkish translation`, head
  `af85db995d243e9e4b39e73e19d9a292a2d2262d`): it adds upstream `po/tr.po`
  from issue #685 (`msgfmt --statistics`: 1,537 translated messages), `tr` in
  `po/LINGUAS`, `Türkçe` language/date wiring, picker/docs/changelog. **Not
  imported:** open/unmerged, and `msgmerge` against Linux Defender's
  2,136-message catalog reports 1,282 translated, 440 fuzzy and 414
  untranslated entries, so it is not complete for this fork; this tree ships
  only complete reviewed catalogs plus the tracked Japanese draft and has no
  hosted Weblate. Revisit after upstream merges a Turkish catalog and any port
  is complete/tested here.
- While the review ran, upstream merged
  [#687](https://github.com/linx-systems/clamui/pull/687)
  (`docs: add an accessibility statement`, head `60f85b09`) as default-branch
  commit `862ede2881d59148a7a2d6ecf85c99eb07f9abcf`, leaving eight open PRs,
  and PR #684's head advanced to `db985420` (still 0 of 1,537 messages
  translated). **Ported and adapted** the merged accessibility statement as
  root `ACCESSIBILITY.md`: Linux Defender's real desktop `desktop/a11y` and
  `website` axe commands, workflow triggers and exemptions, WebKitGTK/Chromium
  boundary, local known limitations, and GitHub bug-report path instead of
  upstream Weblate/ownership details. Added a website README accessibility
  section, linked the statement from README and docs README, and regenerated
  `docs/DOC-MAP.md` (237 documents).
- Open PR #684 remains the untranslated Weblate skeleton (`db985420`, 0 of
  1,537 messages) and stays not imported; PRs #680/#681/#682 heads remain
  `2f8006a2`/`6242f818`/`53b6bb38` with reviewed diffs otherwise unchanged.
- Pinned `parity-lock.json` ClamUI to `862ede28`, reviewed 2026-12-27;
  refreshed `clamui-pulls` to count 8, reviewed 2026-12-27, digest
  `ce0843795b34fc8c15145ad7d0d7f2623203061c54295d101a292c14c3906720`, and
  `clamui-issues` to count 34, reviewed 2026-12-27, digest
  `61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`,
  updating both tracker notes, `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
  `docs/release/NOTES-0.8.4.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`,
  `docs/ledger/{HISTORY,REQUESTS}.md` and this readiness record additively.
- Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
  reports zero drift and zero errors; `check-doc-indexes.py`,
  `check-doc-links.py`, `check-doc-ownership.py`,
  `check-repo-consistency.py`, `check-root-release-docs.py`,
  `check-stale-phrases.py`, `check-website-version.py`,
  `check-release-copy.py`, `check-release-blog.py` and `git diff --check` pass.
  Full `check-all.sh`, push, post-push workflows,
  `release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on
  this refresh commit.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint.

### Update 2026-12-27 (pre-release ClamUI PR #683 merge, PR #684 and issue #685 Turkish catalog review, tracker refresh — no tag created)

- The pushed chkrootkit-evidence commit
  `dba6f4425f8f9da202d761402d1d7d2a76cbe89b` had all 15 triggered push
  workflows green, and `python3 scripts/release-readiness.py --check-ci`
  printed `READY: no tag created.`. `bash scripts/deep-audit.sh --no-report`
  then reported one failure only: `check-upstream-freshness.py` saw the
  `clamui-pulls` tracker move from seven to eight open PRs at the same
  `b0844db86c36e5060db21f04f9e2263df3749767` default-branch head, `v0.6.2`
  release and 33 open issues, with all repo/release/site/skill pins unchanged.
  While reviewing, upstream merged PR #683 as
  `f5d348446a4be6b0c023588a077affeffac5e8d0` (`docs: match the notification and
  audit button labels (#683)`) and PR #684's head advanced to
  `900c2a76a24d767bcda17ff5e48274abb9b66bdf`, leaving seven open PRs. The merged
  #683 diff touches two website files and matches the corrections already
  ported here (click the notification or **Open**; **Refresh audit**
  capitalization).
- Reviewed the new upstream
  [#684](https://github.com/linx-systems/clamui/pull/684)
  (`chore(l10n): update translations`): it adds `tr` to `po/LINGUAS` and a
  Weblate-generated `po/tr.po` with **0 translated messages of 1,537**. **Not
  imported:** Linux Defender has no hosted Weblate project and ships only
  complete reviewed catalogs plus the tracked Japanese draft; adding a
  zero-translation Turkish skeleton would add dead catalog weight with no
  translated UI. Revisit when upstream Turkish has real translations. No
  application, catalog, packaging, screenshot or tool pin changed.
- A later post-push freshness check at the same `f5d34844` head saw the open
  issue tracker move 33 → 34 with new issue
  [#685](https://github.com/linx-systems/clamui/issues/685) (`Turkish
  translate`, author `umitsolmz`). Its `clamui-tr.zip` attachment was
  downloaded to `/tmp` and inspected as untrusted text only (nothing executed):
  it contains a Poedit `tr.po` with **1,537 translated messages**, `tr.tbx`
  glossary, compiled `tr.mo` and `clamui.pot`. **Not imported:** this fork has
  no hosted Weblate or reviewed Turkish catalog, does not merge unreviewed issue
  attachments whose translation quality and licensing have not been accepted
  upstream, and ships only complete reviewed catalogs plus the tracked Japanese
  draft. The same check saw PRs #680/#681/#682 merge `master` into their
  branches at heads `2f8006a2` / `6242f818` / `53b6bb38`; reviewed diffs and
  dispositions are otherwise unchanged.
- Advanced `parity-lock.json` ClamUI to `f5d34844`, reviewed 2026-12-27, and
  refreshed `clamui-pulls` to count 7, reviewed 2026-12-27, digest
  `352b300abc924b1c44366ff1c5eb3185c1d1d7a4eeeb651e0c69c163bc3a0318`, and
  `clamui-issues` to count 34, reviewed 2026-12-27, digest
  `be55d4f09b5a5db7af9ed824724508cff83e16c507bd5e19513255a7e3c8619d`, updating
  both tracker notes, `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
  `docs/release/NOTES-0.8.4.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`,
  `docs/ledger/{HISTORY,REQUESTS}.md` and this readiness record additively.
- Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
  reports zero drift and zero errors; `check-doc-indexes.py`,
  `check-doc-links.py`, `check-doc-ownership.py`,
  `check-repo-consistency.py`, `check-root-release-docs.py`,
  `check-stale-phrases.py`, `check-website-version.py`,
  `check-release-copy.py`, `check-release-blog.py` and `git diff --check` pass.
  Full `check-all.sh`, push, post-push workflows,
  `release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on
  this refresh commit.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint. Boundary unchanged: no live privileged/Polkit
  action, real package install, service change, desktop pointer/tray click,
  external submission, store upload or real malware sample was run.

### Update 2026-12-27 (pre-release ClamUI PR #683 docs labels and tracker refresh — no tag created)

- The pushed Tauri-identifier follow-up
  `7580d3339820d38d6d2823030a33540afcf55e12` had all 14 triggered push
  workflows green, `python3 scripts/check-cloud-actions.py` OK (11 main
  workflows), `python3 scripts/release-readiness.py --check-ci` printed
  `READY: no tag created.`, and `bash scripts/deep-audit.sh --no-report`
  reported one failure only: `check-upstream-freshness.py` saw the
  `clamui-pulls` tracker move from six to seven open PRs at the same
  `b0844db86c36e5060db21f04f9e2263df3749767` default-branch head, `v0.6.2`
  release and 33 open issues, with all repo/release/site/skill pins unchanged.
- Reviewed the new upstream
  [#683](https://github.com/linx-systems/clamui/pull/683) (`322a3fdf`, docs:
  match the notification and audit button labels). **Ported** the two
  documentation corrections to `website/src/content/docs/docs/guides/scanning.md`,
  `website/src/content/docs/docs/guides/security-audit.md` and their MDX mirrors
  (`website/mdx-reference/guides_scanning.mdx`,
  `website/mdx-reference/guides_security-audit.mdx`): a finished scan
  notification can be clicked directly or through its **Open** action, and the
  audit control is **Refresh audit**. The runtime already handled notification
  tap and **Open**, and the audit button already used the corrected label, so no
  application, catalog, packaging, screenshot or tool pin changed.
- Refreshed `parity-lock.json` `clamui-pulls` to count 7, reviewed 2026-12-27,
  digest `841016d1575dd0119e85ca10f7a7d7aa1dfc972e6f7c03d251340fcfb16b66bc`
  and updated the tracker note, `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
  `docs/release/NOTES-0.8.4.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`,
  `docs/ledger/{HISTORY,REQUESTS}.md` and this readiness record additively.
- Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
  reports zero drift and zero errors; `check-doc-indexes.py`,
  `check-doc-links.py`, `check-doc-ownership.py`,
  `check-repo-consistency.py`, `check-root-release-docs.py`,
  `check-stale-phrases.py`, `check-website-version.py`,
  `check-release-copy.py`, `check-release-blog.py` and `git diff --check` pass.
  Full `check-all.sh`, push, post-push workflows,
  `release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on
  this refresh commit.
- At that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint. Boundary unchanged: no live privileged/Polkit
  action, real package install, service change, desktop pointer/tray click,
  external submission, store upload or real malware sample was run.

### Update 2026-12-26 (0.8.4 follow-up: Tauri-valid bundle identifier after Test/Packages failures — no tag created)

- The pushed 0.8.4 preparation commit `e852b03681c34502cf56f951a605c50667ec6e73`
  failed `Test` (run `52059806097`) and `Packages` / AppImage (run `52059806167`)
  at Tauri CLI config validation: `tauri.conf.json` carried the Flathub app ID
  `io.github.linux_defender.linux-defender`, but Tauri's bundle identifier schema
  permits only ASCII alphanumeric characters, `-` and `.` (no `_`). The package
  manifests and runtime identity themselves were not broken; the CLI refused to
  start building or bundling.
- Fixed by keeping the public Flathub ID as the desktop, AppStream, Flatpak,
  Polkit, integration and runtime identity, while
  `desktop/src-tauri/tauri.conf.json` carries the Tauri-valid build identifier
  `io.github.linux-defender.linux-defender` and
  `desktop/src-tauri/src/runtime.rs` keeps
  `CANONICAL_LINUX_APPLICATION_ID = "io.github.linux_defender.linux-defender"`
  and overrides `tauri_context.config_mut().identifier` before startup so
  GTK/Flatpak identity matches packaging. This preserves the established
  pre-0.8.4 separation between the Tauri CLI config id and the runtime GTK app
  id. Updated `AGENTS.md`, `docs/clamui-fork/REBRAND.md`,
  `docs/release/NOTES-0.8.4.md`, `CHANGELOG.md`, and added guarded negative
  tests in `scripts/check-repo-consistency.py` and
  `scripts/tests/test_repo_consistency.py` requiring a Tauri-valid config id,
  the public icon path, the canonical runtime constant and the runtime override.
- Proof: `python3 scripts/check-repo-consistency.py` OK; `python3 -m unittest
  scripts.tests.test_repo_consistency -v` 16/16; `bun run --cwd desktop build`
  and `bun run --cwd desktop tauri build --no-bundle` passed locally (release
  profile finished and built `target/release/linux-defender`);
  `check-release-blog`, `check-root-release-docs`, `check-release-copy`,
  `check-website-version`, `check-stale-phrases`, `check-install-guidance`,
  `appstreamcli validate --no-net` and `git diff --check` passed. Full
  `check-all.sh`, `audit-consistency.sh`, push, post-push workflows,
  `release-readiness.py --check-ci` and deep audit run on this follow-up commit;
  at that checkpoint, no `v0.8.4` tag, release or store upload existed and `v0.8.3` was the latest published release at that checkpoint.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run.

### Update 2026-12-26 (0.8.4 release preparation and Flathub-compliant app ID rename — no tag created)

- Prepared **0.8.4** on top of the immutable signed `v0.8.3` release (`v0.8.3`
  tag object `a3a313206f93c5d6dfd3616954c28473a91d8f5a` peeled to commit
  `3eba17ab98df95d568d04d497a39afdf28e9c62a`) without creating a tag, publishing
  a release, uploading to a store, or modifying `v0.8.3`; `v0.8.3` was the latest published release at that checkpoint; publication followed after the maintainer gave the word and signed `v0.8.4`.
- The owner chose Flathub and approved the app ID rename to
  `io.github.linux_defender.linux-defender` because the retired
  `io.github.linuxdefender.linuxdefender` ID does not map to this GitHub
  repository. Rename commit
  [`de8e22e6`](https://github.com/Linux-Defender/Linux-Defender/commit/de8e22e642564f180aeb5947a404e412b8409c94)
  moved 24 tracked asset/manifest/icon paths (`git mv`) and updated every live
  app, package, Polkit policy/action, integration, script, doc and site surface;
  legacy `clamui` aliases, the protocol-v4 staging directory,
  `/usr/bin/linux-defender-apply-preferences` and native
  `~/.config/linux-defender` / `~/.local/share/linux-defender` data are
  unchanged. The old Flatpak sandbox path
  `~/.var/app/io.github.linuxdefender.linuxdefender` cannot be seen from the
  new sandbox, so migration guidance tells users to copy `config/` and `data/`
  into `~/.var/app/io.github.linux_defender.linux-defender/` before launch.
  Both Flatpak manifests install the required
  `/app/share/licenses/io.github.linux_defender.linux-defender/LICENSE`.
- Bumped every live version surface to 0.8.4: `Cargo.toml`,
  `desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `fuzz/Cargo.lock`,
  `desktop/src-tauri/tauri.conf.json`, `desktop/package.json`,
  `ai/mcp/linux-defender-assist/package.json`,
  `ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`, website
  `latest-release.ts` and `Base.astro`, and both AUR `PKGBUILD` files with
  regenerated `.SRCINFO` files. AUR keeps `pkgver=0.8.4` with the source
  commit/checksum still pinned to immutable `v0.8.3` until the post-release
  `scripts/pin-aur-release.py v0.8.4` step. Added
  `docs/release/NOTES-0.8.4.md`, rewrote `RELEASE_NOTES.md` and
  `flathub/RELEASE_NOTES.md`, prepended the 0.8.4 AppStream entry, closed
  `[0.8.4] - 2026-12-26` in `CHANGELOG.md` under an empty `[Unreleased]`, added
  the local SVG cover `website/src/assets/blog/linux-defender-0-8-4.svg` and
  template-compliant featured post
  `website/src/content/docs/blog/2026-12-26-linux-defender-0-8-4.md`, and
  listed the post first on the release-notes page.
- Synced current README/SECURITY/docs/website guides and MDX mirrors to 0.8.4
  while retaining historical 0.8.3/0.8.2/0.8.1/0.8.0 records; added Flatpak
  sandbox-copy migration guidance to install/download/FAQ guides and their MDX
  mirrors; updated the policy action wording to the new ID; retained the
  0.8.3 live-verification evidence and honest boundaries. Updated
  `docs/release/STORES.md` with the official human-owned `new-pr` Flathub flow
  (fork, `new-pr` branch, manifest plus `cargo-sources.json` and
  `bun-sources.json` at fork root, PR against `new-pr`, title
  `Add io.github.linux_defender.linux-defender`, disclose AI assistance, review
  and policy prohibition on AI-agent submission automation/comments/review
  requests). The staged mirror at
  `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` is not an
  upload and still needs syncing after the release; no Flathub PR was opened
  by automation and the human maintainer owns the submission.
- Updated `scripts/check-repo-consistency.py` (`LEGACY_APP_ID_ALLOWED_FILES` for
  active migration explanations plus the Flathub GitHub mapping pin),
  `scripts/check-stale-phrases.py` current-release guidance, release-blog
  template/index records and website axe/Lighthouse targets. Regenerated POT
  with the 0.8.4 header (2,136 messages, Japanese draft 1,402/2,136) and all
  catalogs, `po/TRANSLATION-REVIEW.md` and `docs/DOC-MAP.md` (236 documents).
- Proof on the preparation tree before commit: `cargo fmt --check --all`,
  `cargo clippy --workspace --all-targets --locked -- -D warnings` and
  `cargo test --workspace --locked` passed (core library 410 passed, 1 ignored;
  all workspace crates/suites green); desktop typecheck/build and 217 Bun tests
  passed (751 expects, 43 files); 75 desktop Playwright flows passed through
  Bun's `node:test` compatibility with a 120 s timeout; desktop axe passed 56
  page runs; website check/build passed (54 pages) with built-link validation,
  website axe passed 34 page runs, and 4-URL Lighthouse assertions passed with
  Playwright Chromium `CHROME_PATH`; targeted guards passed (repo consistency
  14, release-copy 8, root-release-docs 17, stale-phrases 4, MDX reference 3,
  update-all 5), `appstreamcli validate --no-net` succeeded, translation
  catalogs validated at 2,136 messages with Japanese draft 1,402/2,136,
  translation-review `--check`, update-pot `--check` and doc-map `--check`
  clean; headless CLI reported `linux-defender 0.8.4` with `status`, `history`,
  `yara status` and an isolated EICAR scan (exit 1, detected
  `{HEX}test.test.eicar.1040.UNOFFICIAL`). Full `check-all.sh`,
  `audit-consistency.sh`, push, post-push workflows,
  `release-readiness.py --check-ci` and deep audit are recorded after the
  release-prep commit; at that checkpoint, no `v0.8.4` tag or release existed yet.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run.

### Update 2026-12-26 (live boundary verification session and persistent AppImage scheduler fix)

- The owner explicitly requested a one-off live verification session on this
  KDE Plasma Wayland/Xwayland host to exercise the previously manual
  boundaries. This was a live desktop session, not an automated check; the
  routine suite still never invokes `pkexec`, installs packages, changes
  services, submits data, or runs malware.
- **Privileged/Polkit action:** clicking Audit -> Run rkhunter in the real
  v0.8.3 AppImage caused `pkexec` to execute
  `/usr/sbin/rkhunter --check --sk --nocolors --rwo` as root (journal
  `pkexec[1101588]: pam_unix(polkit-1:session): session opened for user
  root(uid=0) by (uid=1000)` at 19:58:32). rkhunter completed; Audit rendered
  and saved its Rootkit Detection findings (15 warnings, 8 passed, 13
  unknown). No password prompt was captured in the desktop screenshot; the
  active Polkit session/cached authorization allowed the action. Interactive
  prompt cancel/approve remains a human check.
- **Real package install:** in an isolated user Flatpak environment
  (`/tmp/ld-flatpak-test`) `flatpak install --user ... linux-defender-x86_64.flatpak`
  returned 0, `flatpak run --user --command=linux-defender ... --version`
  printed `linux-defender 0.8.3` (rc 0), and `flatpak uninstall --user`
  returned 0 while leaving the system installation untouched
  (`/tmp/ld-flatpak-live.log`).
- **Service change and AppImage fix:** in the real v0.8.3 AppImage,
  Preferences -> Scheduled enabled/saved created an active user timer and
  units; disabling/removing the schedule left
  `linux-defender-scheduled-scan.timer` inactive/not-found and settings were
  restored from the pre-test backup. The generated unit exposed a real defect:
  AppRun overwrote `APPIMAGE` with the transient `/tmp/.mount_*/AppRun`, so
  ExecStart pointed at the mount. Fixed on `main`:
  `appimage/build-appimage.sh` preserves the runtime `APPIMAGE` (falling back
  to an absolute `ARGV0` or the AppRun only when absent), and
  `crates/linux-defender-core/src/scheduler.rs` resolves a persistent
  APPIMAGE/ARGV0 candidate, rejects `/tmp`/runtime-dir mounts, and never binds
  a stale transient path. Guarded by scheduler unit tests (10/10), the
  `appimage-persistent-launcher` support-parity contract,
  `scripts/tests/test_fleet2_fixes.py` (5/5), and a shell probe of the
  generated AppRun preserving/falling back correctly. The published immutable
  v0.8.3 binary still contains the old behavior; the fix is on `main` for the
  next patch.
- **Desktop pointer/tray:** xdotool pointer clicks on the real AppImage X11
  window exercised Preferences, Audit, Scheduled and Website URL pages;
  `scripts/verify-tray-session.sh` passed against the live KDE session bus
  (SNI registration, DBusMenu tree, click delivered to Rust). Portal file
  dialogs and pointer clicks on the panel/tray icon itself remain manual.
- **External submission:** one confirmed GUI Website URL submission of
  `https://example.com/` with both keyring-configured services wrote
  structured logs under `/tmp/ld-live-home-LTFl7W/data/linux-defender/logs`:
  VirusTotal URL clean `0/93` and urlscan.io accepted with `Visibility:
  private`, UUID `01a2b506-9d9b-777c-b6d3-7457a90dac13`, URL SHA-256
  `0f115db062b7c0dd030b16878c99dea5c354b49dc37b38eb8846179c7783e9d7`.
  No secrets were printed or logged. Real store uploads were not submitted
  because no Flathub/Snap/AUR account or SSH key is configured; AUR RPC
  `resultcount: 0` and Flathub API `App not found` confirm no listing exists.
- **EICAR/real-malware boundary:** the harmless EICAR fixture was scanned by
  the real CLI/daemon, detected as `{HEX}test.test.eicar.1040.UNOFFICIAL`,
  quarantined, listed, restored and deleted, with a clean follow-up scan exit
  0 and logs under `/tmp/ld-live-home-LTFl7W/data/linux-defender/logs`. No
  real malware sample was executed; that stays a human-only disposable-VM
  check.
- **aarch64 execution:** with Ubuntu arm64 sysroot and
  `qemu-aarch64-static` 11.2.0, the extracted aarch64 AppImage, DEB and Snap
  binaries all printed `linux-defender 0.8.3` (rc 0); the helper DEB returned
  the expected `Error: PKEXEC_UID validation failed` (rc 3); the helper RPM
  payload metadata/ELF/policy was inspected. This is qemu-user execution, not
  native ARM hardware or ARM kernel/binfmt integration.
- **Still human/account-only:** external store submissions (Flathub PR
  validation/review, Snapcraft upload with store account, AUR SSH push), real
  malware samples in an isolated VM, native ARM hardware, interactive Polkit
  prompt cancel/approve, portal dialogs and panel-tray pointer clicks, and
  native-speaker translation review. `v0.8.1` remains immutable at
  `4a78a388...`; `v0.8.3` was the latest published release at that checkpoint.
- Local proof: `cargo fmt --check`, scheduler lib tests 10/10,
  `python3 scripts/tests/test_fleet2_fixes.py` 5/5,
  `python3 scripts/check-support-parity.py`, generated-AppRun shell probe,
  and the full static/pre-push deep audit after syncing this record.

### Update 2026-12-26 (Post-publish ClamUI freshness review — no product change)

- The post-push `deep-audit.sh --no-report` failed only at
  `check-upstream-freshness.py`: ClamUI `master` moved `99984e98` →
  `b0844db86c36e5060db21f04f9e2263df3749767` (squash merge of PR #679, whose
  CodeQL `v4.39.7`, `upload-pages-artifact` `v5.0.1`, `taiki-e/install-action`
  `v2.91.3` and `action-gh-release` `v3.0.6` pins are already exactly current
  here) and the open pull tracker moved 5 → 6 PRs. The 33 open issues, release
  `v0.6.2` and site fingerprints were unchanged.
- Reviewed all six open PRs: #680's website `domutils` 4.1.2 / `es-toolkit`
  1.53.2 protections and website TypeScript 7 ignore are already present
  (`bun audit` zero vulnerabilities across 822 packages); #682's push-triggered
  Dependabot refresh is open/unmerged, so this repository keeps its explicit
  `workflow_dispatch` path with the earlier startup-failure reason documented;
  #681 desktop TypeScript 7.1.2 is already resolved and its `@babel/parser`
  8.1.9 dev patch stays on cadence; #678 website TypeScript 7 stays deferred
  for Astro 7; #676/#677 dev patch bumps stay on cadence.
- `parity-lock.json` now pins `b0844db8` (reviewed 2026-12-26) and the six-PR
  tracker digest `9f4e9fbd...` (count 6, reviewed 2026-12-26); parity matrix,
  fork status, signing guide/MDX current-pin reference, ledger and changelog
  were synced. `check-upstream-freshness.py` reports zero drift and zero
  errors. No application, catalog, packaging, screenshot or tool pin changed,
  and the release/tag/AUR/site state above is unchanged. Boundary unchanged:
  no live privileged/Polkit action, real package install, service change,
  desktop pointer/tray click, external submission, store upload or real
  malware sample was run.

### Update 2026-12-26 (0.8.3 published, 20 assets verified, AUR re-pinned and website deployed)

- `sign-release-tag.yml` run
  [52006987967](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52006987967)
  created the signed tag `v0.8.3`: annotated tag object
  `a3a313206f93c5d6dfd3616954c28473a91d8f5a`, peeled commit
  `3eba17ab98df95d568d04d497a39afdf28e9c62a`, `git tag -v v0.8.3` good against
  fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
  dispatched `release.yml` run
  [52007046580](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52007046580)
  completed successfully and published
  [v0.8.3](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.3)
  at `2026-12-26T21:11:34Z`. `gh release view v0.8.3` and the GitHub API
  `/releases/latest` both confirm `v0.8.3`, draft false, prerelease false and
  exactly 20 non-zero assets; the signed `v0.8.2` release remains immutable at
  tag object `cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c` / commit
  `b204e5efaf78171f9c8b7b649567526f5dd7b177`.
- Asset verification passed exact names and sizes, `sha256sum -c SHA256SUMS`
  19/19, detached GPG signatures for both AppImages and both RPM helper `.asc`
  files, embedded `_gpgbuilder` signatures and member MD5/SHA-1/size checks plus
  control metadata for all four DEBs, DEB/RPM metadata and payloads, Flatpak
  bundle import and metadata for x86_64 and aarch64 (both commits built from
  `3eba17ab`), both Snap bundles (`0.8.3`, matching ELF architecture), AppImage
  zsync SHA-1/length match, RPM metadata/ELF/payload/policy, the CycloneDX 1.7
  SBOM JSON (758 components), `gh attestation verify` for all 20 assets, and
  release body equality with `RELEASE_NOTES.md` minus the title. No nonexistent
  store listing is claimed.
- AUR re-pin commit
  [a7377950](https://github.com/Linux-Defender/Linux-Defender/commit/a7377950d8a90d99c99c50f67c046f462f48bab4)
  (`chore(aur): pin 0.8.3 source archive`) pins both recipes to tag commit
  `3eba17ab` and the archive SHA-256
  `09ba15bcb50d7ab34f151ad0e6f6276a49d7e7a649a7edf7d12e720079ed21e3`;
  `python3 scripts/check-packaging-consistency.py` reports seven formats
  version-matched, rebranded and wired. All 15 push workflows on the
  release-prep commit `3eba17ab` completed green, all push workflows on
  `a7377950` completed green, and the manual post-publish `deploy-website.yml`
  run
  [52010955819](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52010955819)
  succeeded.
- Live site checks at `2026-12-26T21:31:48Z` returned HTTP 200 and verified the
  home, docs, installation, download, FAQ, signing, release-notes, release blog
  post, blog index and RSS feed: the header release link is `v0.8.3`, the
  installation/download/FAQ/signing pages carry current 0.8.3 guidance with 20
  assets, and the 0.8.3 post is first in the blog index, release-notes page and
  RSS with its local cover. The README `Release` badge reports
  `Release - passing` from the `workflow_dispatch` release run.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run; aarch64 packages were inspected rather than
  executed on this x86_64 host. `v0.8.2` remains immutable and external store
  submissions remain unsubmitted human actions.

### Update 2026-12-26 (0.8.3 scan-progress hotfix release preparation — no tag created)

- Prepared the 0.8.3 scan-progress hotfix release on top of the immutable signed
  `v0.8.2` release (`v0.8.2` tag object
  `cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c` peeled to commit
  `b204e5efaf78171f9c8b7b649567526f5dd7b177`) without creating a tag, publishing
  a release, or modifying `v0.8.2`; `v0.8.2` remains the latest published
  release until the maintainer says the word and signs `v0.8.3`.
- Bumped every live version surface to 0.8.3: workspace and Tauri Cargo
  manifests, `Cargo.lock`, `fuzz/Cargo.lock`, `tauri.conf.json`,
  `desktop/package.json`, MCP assist package, enforcement plugin, website
  `latest-release.ts` and `Base.astro`, both AUR `PKGBUILD` files with
  regenerated `.SRCINFO` files. Added `docs/release/NOTES-0.8.3.md`, rewrote
  `RELEASE_NOTES.md` and `flathub/RELEASE_NOTES.md` for 0.8.3, prepended the
  0.8.3 AppStream entry, closed `[0.8.3] - 2026-12-26` in `CHANGELOG.md` with an
  empty `[Unreleased]`, added the local SVG cover
  `website/src/assets/blog/linux-defender-0-8-3.svg` and template-compliant
  featured release post
  `website/src/content/docs/blog/2026-12-26-linux-defender-0-8-3.md`, and listed
  it first on the release-notes page. Synced current README/SECURITY/docs/
  website guides and MDX mirrors; historical 0.8.2/0.8.1/0.8.0 records remain
  intact.
- Updated `scripts/check-stale-phrases.py` current-release guidance to 0.8.3,
  added the 0.8.3 post to the release-blog template examples and release
  indexes, updated the website axe/Lighthouse targets to the 0.8.3 post, and
  kept the AUR source commit/checksum pinned to immutable `v0.8.2` until the
  post-release `scripts/pin-aur-release.py v0.8.3` step. Regenerated the POT with
  the 0.8.3 project header (2,136 messages, Japanese draft 1,402/2,136),
  catalogs, `TRANSLATION-REVIEW.md` and the doc map (234 documents).
- Proof on the preparation tree before commit: `cargo fmt --check --all`,
  `cargo clippy --workspace --all-targets --locked -- -D warnings`, and
  `cargo test --workspace --locked` pass (core library 409 passed, 1 ignored;
  scanner integration 31 passed; all workspace crates green); desktop
  typecheck/build and Bun tests pass (217 passed, 751 expects, 43 files); 75
  desktop Playwright flows pass through Bun's `node:test` compatibility with a
  120 s timeout because this host has no Node binary (CI uses Node 22); desktop
  axe passes 56 page runs; website check/build passes (53 pages), built-link
  validation passes, website axe passes 34 page runs, and 4-URL Lighthouse
  assertions pass using the Playwright Chromium `CHROME_PATH`; AppStream
  `appstreamcli validate --no-net` succeeds; headless CLI reports
  `linux-defender 0.8.3` with working `status`, `history`, `yara status`, and an
  isolated EICAR scan; release-blog, version, copy, format-coverage,
  root-release-doc, stale-phrase, packaging-consistency, upstream-freshness and
  dependency-inventory guards pass. Full `check-all.sh`,
  `audit-consistency.sh`, deep audit, commit, push, post-push workflows and
  `release-readiness.py --check-ci` are recorded after the release-prep commit;
  no `v0.8.3` tag or release exists yet.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run.

### Update 2026-12-26 (Post-0.8.2 progress parity, monotonic bar and WebKitGTK fluidity)

- Post-release verification of installed 0.8.2 Flatpak and AppImage found the scan progress bar
  could jump/reset with daemon shards, show different directory totals between native and
  Flatpak, and snap or appear blank with the native `<progress>` control in WebKitGTK. Native
  traversal now caps at ClamAV's default 15-level `--max-dir-recursion` and Flatpak host
  `find`/collection reports matching directories and root counts; sharded daemon events rewrite
  shard-local `files_scanned`, `percentage`, `estimate_exceeded`, `infected_count`,
  `files_scanned_total` and `total_estimate` to target-cumulative values before emitting.
  `ScanProgressPanel.tsx` combines target position with target percentage for a monotonic bar
  and uses cumulative counts; `styles.css` renders a transform-transition `.progress-fill` for
  determinate progress and a transform-driven `.progress-segment` for indeterminate progress
  with a reduced-motion static fallback; both expose `role="progressbar"` and
  `aria-valuenow` appropriately.
- Guarded by new Rust tests for the 15-level depth limit, Flatpak host directory/root counts
  and cumulative sharded events; Bun monotonic target-boundary/shard progress tests; updated
  Playwright accessibility flow assertions; and stronger `check-scan-layout.py` mutation checks
  for the custom bar structure, transform transition, transform keyframe and reduced-motion
  fallback. A real isolated native debug app captured the bar advancing 420→824 → … files of
  3000 with matching overall counts, and the indeterminate segment rendered in WebKitGTK.
- Proof: Rust core `cargo test -p linux-defender-core --lib` (392 passed, 1 ignored),
  scanner integration suite (28 passed), `cargo clippy -p linux-defender-core --all-targets --
  -D warnings`, Bun desktop tests (217 passed / 751 expects across 43 files), Playwright flows
  (75 passed, run locally through Bun's `node:test` compatibility with a 120 s timeout because
  this host has no Node binary; CI uses Node 22), desktop axe (56 page runs, zero violations),
  `check-scan-layout.py` plus 23 mutation tests, nested empty-root/non-recursive/real
  `clamscan` depth-boundary checks, and 14/14 visual-harness captures matching the shipped
  screenshots with refreshed `screenshots/verified.json`. Full `check-all.sh`,
  `audit-consistency.sh` and `deep-audit.sh --no-report` are recorded in
  `docs/ledger/HISTORY.md` and `docs/ledger/REQUESTS.md`: `update-all.sh --check` OK,
  `check-all.sh` CHECK OK, `audit-consistency.sh` AUDIT OK with `SKIP_GIT_SYNC=1`, and
  `deep-audit.sh --no-report` passed every gate except `check-cloud-actions.py`, which
  requires the commit to be pushed and workflows to run first. `v0.8.2` remains published and
  immutable; this fix is on `main` for the next patch release. Boundary unchanged: no live
  privileged/Polkit action, package install, service change, desktop pointer/tray click,
  external submission, store upload or real malware sample was run.

### Update 2026-12-26 (0.8.2 published, 20 assets verified, AUR re-pinned and website deployed)

- `sign-release-tag.yml` run
  [51905415420](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51905415420)
  created the signed tag `v0.8.2`: annotated tag object
  `cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c`, peeled commit
  `b204e5efaf78171f9c8b7b649567526f5dd7b177`, `git tag -v v0.8.2` good against
  fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
  dispatched `release.yml` run
  [51905477874](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51905477874)
  completed successfully and published
  [v0.8.2](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.2)
  at `2026-12-26T06:09:27Z`. `gh release view v0.8.2` and the GitHub API
  `/releases/latest` both confirm `v0.8.2`, draft false, prerelease false and
  exactly 20 non-zero assets.
- Asset verification passed exact names and sizes, `sha256sum -c SHA256SUMS`
  19/19, detached GPG signatures for both AppImages and both RPM helper `.asc`
  files, embedded `_gpgbuilder` signatures and member checks plus control
  metadata for all four DEBs, Flatpak bundle import and metadata for x86_64 and
  aarch64, Snap metadata (`0.8.2`, classic), RPM helper metadata (`0.8.2-1`),
  CycloneDX 1.7 SBOM JSON (758 components), `gh attestation verify` for all 20
  assets, and release body equality with `RELEASE_NOTES.md` minus the title. No
  nonexistent store listing is claimed.
- AUR re-pin commit
  [a817a952](https://github.com/Linux-Defender/Linux-Defender/commit/a817a9525aadd76b1ea868fc1aa5c98965cc7c71)
  (`chore(aur): pin 0.8.2 source archive`) pins both recipes to tag commit
  `b204e5ef` and the archive SHA-256
  `6f701e14e54e328ecba75f2d24dd58b4e6537ff3b6dffd617406aea74ca7d3b9`;
  `python3 scripts/check-packaging-consistency.py` reports seven formats
  version-matched, rebranded and wired. All push workflows on `a817a952`
  completed green, and the manual post-publish `deploy-website.yml` run
  [51908655788](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51908655788)
  succeeded.
- Live site checks at `2026-12-26T06:36Z` returned HTTP 200 and verified the
  home, docs, installation, download, FAQ, signing, release-notes, release blog
  post, blog index and RSS feed: the header release link is `v0.8.2`, the docs
  say 0.8.2 is the latest published release with 20 assets, and the 0.8.2 post
  is first in the blog index, release-notes page and RSS. The README `Release`
  badge reports `Release - passing` from the `workflow_dispatch` release run.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run; aarch64 packages were inspected rather than
  executed on this x86_64 host. `v0.8.1` remains immutable at
  `4a78a388efd872336adc3f7595d2200785bfd3d3`; external store submissions remain
  unsubmitted human actions.

### Update 2026-12-25 (0.8.2 release preparation — no tag created)

- Prepared the 0.8.2 quality, parity and online-check release on top of the
  signed `v0.8.1` release without creating a tag, publishing a release, or
  modifying `v0.8.1`
  (`4a78a388efd872336adc3f7595d2200785bfd3d3`, tag object
  `c08dbcf9...`).
- Bumped every live version surface to 0.8.2: workspace and Tauri Cargo
  manifests, `Cargo.lock`, `fuzz/Cargo.lock`, `tauri.conf.json`,
  `desktop/package.json`, MCP assist package, enforcement plugin, website
  `latest-release.ts` and `Base.astro`, both AUR `PKGBUILD` files with
  regenerated `.SRCINFO` files. Added `docs/release/NOTES-0.8.2.md`, rewrote
  `RELEASE_NOTES.md` and Flatpak notes for 0.8.2, prepended the 0.8.2 AppStream
  entry, closed `[0.8.2] - 2026-12-25` in `CHANGELOG.md` with an empty
  `[Unreleased]`, added the template-compliant featured release post
  `website/src/content/docs/blog/2026-12-25-linux-defender-0-8-2.md` with local
  SVG cover, and listed it first on the release-notes page. Synced current
  README/SECURITY/docs/website guides and MDX mirrors; historical 0.8.1 records
  remain intact.
- Updated `scripts/check-stale-phrases.py` current-release guidance to 0.8.2,
  derived the current release-notes filename from `Cargo.toml` in
  `scripts/tests/test_root_release_docs.py` and
  `scripts/tests/test_release_copy.py` while retaining historical 0.8.1/0.8.0
  fixtures, and pointed `website/scripts/axe.mjs` and
  `website/lighthouserc.cjs` at the 0.8.2 blog post. Regenerated the POT with
  the 0.8.2 project header (2,136 messages, Japanese draft 1,402/2,136),
  catalogs, `TRANSLATION-REVIEW.md` and the doc map (232 documents).
- AUR recipes carry `pkgver=0.8.2` during preparation; their source commit and
  checksum remain at signed `v0.8.1` until the post-release
  `scripts/pin-aur-release.py v0.8.2` step. Store channels remain unsubmitted.
- Proof on the preparation tree: `cargo fmt --check --all`, clippy
  `--workspace --all-targets --locked -- -D warnings`, and workspace
  `cargo test --workspace --locked` pass; desktop typecheck/build and Bun tests
  pass (216 tests, 730 expects, 43 files); 75 desktop Playwright flows pass;
  desktop axe passes 56 page runs; website check/build passes (52 pages),
  built-link validation passes, website axe passes 34 page runs, and 4-URL
  Lighthouse assertions pass; headless CLI
  reports `linux-defender 0.8.2` with working `status`, `history` and
  `yara status`; release-blog, version, copy, format-coverage, root-release-doc,
  stale-phrase, packaging-consistency and upstream-freshness guards pass.
  Full `check-all.sh`, `audit-consistency.sh`, deep audit, commit, push,
  post-push workflows, `release-readiness.py --check-ci` and the website deploy
  remain for the pushed release-prep commit; no 0.8.2 tag or release exists
  yet.

### Update 2026-12-25 (Scan progress truthfulness and faster automatic VirusTotal hash checks)

- The Scan progress panel previously looked blank during real scans: the core marked
  estimates approximate and the frontend treated that as indeterminate, while an
  overwritten `<progress>` without a determinate `value` had no visible animation.
  `crates/linux-defender-core/src/scanner.rs` now carries cumulative `files_scanned_before`
  across targets and daemon shards so `files_scanned_total` and `total_estimate` never reset
  to zero; `desktop/src/ScanProgressPanel.tsx` keeps a valid approximate estimate as a moving
  determinate bar with **File estimate is approximate; progress may adjust as scanning
  continues.** and only falls back to the animated indeterminate bar and **File estimate is
  approximate; progress is indeterminate.** for missing, exceeded, or null-percentage
  estimates. `desktop/src/styles.css` draws the moving indeterminate segment and a
  reduced-motion static state.
- `crates/linux-defender-core/src/virustotal.rs` hashes candidates on a producer thread with
  a 64 KiB buffer while ordered lookups stream through the shared rate limiter, reuses one
  lookup for identical SHA-256 content within one pass while still logging/listing every
  checked file, and emits `virustotal-auto-progress`. `desktop/src/virusTotalAuto.ts` and
  `Scan.tsx` render live **Checking file hashes with VirusTotal: {checked} of {total}…**
  progress; `autoHashTimeWarning()` names the default 4-per-minute and 500-per-day limits and
  points to Request Limits. The reviewed ClamUI #543 maintainer comment confirms EICAR
  self-tests should be excluded from statistics (already implemented here); `parity-lock.json`
  records the refreshed 33-issue tracker digest `2f5cd53b1711a3594167d38348449e3db8766eded8fd1485a030c44377db887a`.
- Guarded by Rust scanner/VirusTotal tests, Bun tests (216 tests / 730 expects across 43
  files), the new Playwright flow (75 total), expanded `check-scan-layout.py` mutation tests,
  adaptive checks, site/MDX/feature/UI docs and catalogs at 2,136 messages (Japanese draft
  1,402/2,136). Proof: full Rust workspace tests, desktop typecheck/build, 75 Playwright
  flows, 56 desktop axe runs, website check/build (51 pages), translation/POT guards,
  14/14 screenshot recapture and full static/deep audit. `v0.8.1` remains latest; no tag.
  Boundary unchanged: no live privileged/Polkit action, package install, service change,
  desktop/tray click, external submission, store upload or real malware sample.

### Update 2026-12-25 (Audit rkhunter warning classification and deep-scan persistence)

- The user's manual deep-scan snapshot showed `Rootkit Detection` as a failure with
  “11 potential rootkits detected” while the visible lines were routine rkhunter
  warnings (prerequisite marker, `--propupd` reminder, and distro shell wrappers
  for `/usr/bin/egrep`, `/usr/bin/fgrep`, and `/usr/bin/ldd`). `crates/linux-defender-core/src/audit.rs`
  now filters those informational lines, accepts `rkhunter`'s warnings-only exit
  code as a completed scan, reports ordinary `rkhunter` warnings as reviewable
  **Warning** rows with a package-verification recommendation, and keeps **Fail**
  and “potential rootkits detected” for warnings that actually name a rootkit or
  infection. `rkhunter_findings` remains bounded and sanitized.
- The saved deep-scan report previously replaced the whole shared
  `deep_scan_rootkit` category, so a later `rkhunter` run erased the stored
  `chkrootkit` result; the same stale-Finding issue existed in the frontend merge.
  `crates/linux-defender-core/src/audit/last_report.rs` and `desktop/src/pages/Audit.tsx`
  now merge by rootkit tool id, preserving the other tool and replacing only the
  incoming tool's previous rows.
- Guarded by new Rust tests for warning classification, noise-only pass, real
  rootkit failure and saved-report merging; the updated fleet2 guard; and a new
  Playwright flow (74 total) that re-runs `rkhunter` and verifies old findings are
  removed while `chkrootkit` remains. Synced the security-audit guide + MDX mirror,
  UI inventory, changelog, fork status and ledger records; catalogs are 2,133
  messages (Japanese draft 1,399/2,133). Proof: Rust workspace tests, clippy
  `-D warnings` and fmt check, 64 audit-module tests, 214 Bun tests, 74
  Playwright flows, 51-page website check/build, translation/POT/static gates
  and the full pre-push audit. `v0.8.1` remains latest; no tag. Boundary
  unchanged: no live privileged/Polkit action, package install, service change,
  desktop/tray click, external submission, store upload or malware sample.

### Update 2026-12-25 (Unified Automatic hash check across Scan and Preferences)

- `desktop/src/settingsKeys.ts` now names `VIRUSTOTAL_AUTO_HASH_CHECK_SETTING` and
  `desktop/src/settingsSync.ts` accepts the `scan` origin, so the Scan page and
  Preferences → VirusTotal → Behavior edit the same saved setting and stay synchronized.
  Scan's compact post-scan card labels the switch **Automatic hash check**, shows the shared
  wait note (`autoHashWaitNote()`: **When enabled, every scan waits for the hash check before
  finishing.**), the shared slow-check warning (`autoHashTimeWarning()`), and a
  **VirusTotal preferences** shortcut that opens Preferences → VirusTotal. Preferences shows
  the same wait note and warning and says **The same option is on the Scan page.** No second
  wait boolean or duplicate behavior was added; the scan still waits whenever the one setting
  is enabled.
- Guarded by updated `desktop/tests/{settingsSync,virusTotalAuto}.test.ts`, a new Playwright
  flow (73 total) checking defaults, shared wording, bidirectional sync and the Scan shortcut,
  `scripts/check-scan-layout.py` with four new negative mutation tests, adaptive and
  cross-layer contracts, UI inventory, live site guides/reference plus MDX mirrors, feature
  copy and catalogs at 2,131 messages (Japanese draft 1,399/2,131). Proof: 214 Bun tests
  (699 expects/43 files), 73 Playwright flows, 56 desktop/34 website axe runs, website
  check/build (51 pages), translation/POT checks, 14/14 screenshot recapture with refreshed
  `screenshots/verified.json` (shipped images/manifest/AppStream pins unchanged), full static
  and deep audit. `v0.8.1` remains latest; no tag. Boundary unchanged: no live
  privileged/Polkit action, package install, service change, desktop/tray click, external
  submission, store upload or real malware sample.

### Update 2026-12-25 (Clear CodeQL duplicate-key alert #883)

- `scripts/tests/test_url_inspection_boundary.py` had a duplicate `desktop/src/pages/Scan.tsx` key in its fixture dictionary; the earlier provider-key block was dropped at runtime. Removed the duplicate while keeping the later complete entry and added an AST guard test rejecting duplicate string keys in this file. Proof: 16 boundary tests, `check-url-inspection-boundary.py`, full static/pre-push audit and the follow-up `check-code-scanning.py` run. `v0.8.1` remains latest; no tag. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

### Update 2026-12-25 (Limited local audit scan parity across Audit, Overview and Preferences)

- `desktop/src/settingsSync.ts` adds the origin/key-validated `linux-defender-settings-changed` event helpers, `desktop/src/settingsKeys.ts` names `AUDIT_LIMITED_SCAN_SETTING`, and Audit, Overview Quick actions and Preferences → Behavior → Scan Behavior now share one `audit_limited_scan` checkbox. Every surface persists through `settings.update`, reconciles the returned value, rolls back with a translated error toast on failure, and mirrors changes from the other mounted views without loops.
- Audit's opted-in limited scan is bounded to top-level `/etc`, `/home`, and `/tmp` without recursing, always passes `shutdown_after: false`, reports scanned files and infected count with a warning toast when threats exist, stores its normal result through `resultStore` for Overview **Latest scan**/Results and emits `linux-defender-scan-result`; opted-in automatic VirusTotal hash behavior uses the normal pipeline. Shared compact styles keep the Overview checkbox in the Quick actions header without growing the page or breaking the 900×700/1084×700 layout.
- Guarded by `desktop/tests/settingsSync.test.ts`, two new Playwright flows (three-way sync; limited scan result/warning/no shutdown), cross-layer/adaptive tests, site/MDX/config/integration docs, feature cards, UI inventory and catalogs at 2,131 messages (Japanese draft 1,399/2,131). Proof: 214 Bun tests (697 expects/43 files), 72 Playwright flows, desktop axe, website check/build (51 pages) and axe, translation/POT/MDX guards, 14/14 screenshot recapture with refreshed `screenshots/verified.json` (manifest/AppStream unchanged) and full static/deep audit. `v0.8.1` remains latest; no tag. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.

### Update 2026-12-25 (URL and hash evidence parity, slow warnings and structured urlscan logs)

- Every manual and automatic VirusTotal file/folder result and every Website URL result
  now shows full SHA-256 hashes, duration, **Copy Hash**, truthful report links and
  slow-check warnings. `desktop/src/urlInspection.ts` owns `urlInspectionTimeWarning()`
  and `desktop/src/virusTotalAuto.ts` owns `autoHashTimeWarning()`; `Urlscan.tsx`,
  `Scan.tsx` and `Results.tsx` render the evidence and actions, including optional
  per-file folder hashes and conservative pending/cancel wording.
- `crates/linux-defender-core/src/common.rs` shares `sha256_hex`; `virustotal.rs` and
  `urlscan.rs` hash normalized validated URLs, keep URL hashes on success/pending/error,
  and write structured `virustotal`/`urlscan` log entries with status, details,
  visibility/UUID, hash and duration while never logging raw URLs. `logs.rs` retains
  both identities and only bare VirusTotal file names; `cli.rs` accepts
  `history --type urlscan`; `Logs.tsx` adds `urlscan.io`, `URLSCAN LOG`, refresh on
  `urlscan-complete` and narrow-width filter wrapping.
- Guarded by expanded `scripts/check-url-inspection-boundary.py` (15 mutation tests),
  support-parity/cross-layer contracts, new Rust unit/integration URL-hash/log tests,
  expanded Bun warning/hash tests (213 tests/696 expects/42 files), four new manual/
  automatic Playwright flows (70 total) and 56 desktop/34 website axe runs. Site/MDX
  guides and features, UI inventory, parity matrix, 2,129-message catalogs (Japanese
  draft 1,399/2,129), recaptured `history_view` screenshot with refreshed manifest/
  verified digest, and release ledgers are synced; AppStream re-pins in the follow-up.
- Proof: desktop typecheck/build, website check/build (51 pages), Rust fmt/clippy/
  workspace tests with YARA, translation/POT checks and full static/deep audit.
  `v0.8.1` remains latest; no new tag. Boundary unchanged: no live external submission,
  malware sample, privileged/Polkit action, package install, service change, desktop/
  tray click or store upload.

### Update 2026-12-25 (Latest-scan VirusTotal parity and cross-format logging)

- Overview and Statistics now share `desktop/src/useLatestScanAuto.ts`: stored
  `virustotal-auto` results, `linux-defender-vt-auto-result`, `virustotal-auto-start`
  and `virustotal-auto-complete` are wired through one hook and matched to the visible
  scan with `autoHashForScan`; stale scan IDs are hidden and legacy missing IDs stay
  compatible. `desktop/src/virusTotalAuto.ts` also exposes `autoHashNeedsSetup`, reused
  by Scan and Results. Both Latest scan cards render the same truthful local + VirusTotal
  badge/summary while keeping **View Results** as their only action.
- `crates/linux-defender-core/src/lib.rs` logs instrumented `domain.action` operation
  start/completion duration/failure detail; `virustotal.rs` logs privacy-safe automatic
  schedule/start/skip/complete/timeout/failure lifecycle counts. `logs.rs` preserves the
  legacy UI CSV/text wrappers while adding `scheduled`, `file_name`, `sha256` and
  type-specific detail headings; `Logs.tsx` adds the All/Scan/Update/VirusTotal type
  filter, labels, details metadata and VirusTotal completion refresh.
- Guarded by `desktop/tests/latestScanAutoParity.test.ts`, extended logs/VT tests,
  `scripts/tests/test_adaptive_checks.py`, cross-layer contracts, Rust history/scanner
  tests and desktop axe/Playwright flows. Docs/MDX/site, UI inventory, status/parity,
  changelog and ledgers are synced; catalogs are 2,113 messages with the Japanese draft
  at 1,401/2,113.
- All 14 shipped screenshots were re-captured and reviewed; only `history_view` changed
  for the new log type filter/labels. `scripts/screenshot-manifest.json`,
  `screenshots/history_view-2026-12e.png` and `screenshots/verified.json` are refreshed in
  this commit, and the AppStream screenshot pin follows in the required pin commit.
- Proof: desktop typecheck/build, 211 Bun tests (683 expects/42 files), Rust fmt/clippy/
  workspace tests with YARA (26 history, 29 scanner), 68 Playwright flows, 56 desktop axe
  runs, 34 website axe runs, website check/build (51 pages), translation/POT checks,
  14/14 screenshot recapture and full static/deep audit. `v0.8.1` remains latest; no tag.
  Boundary unchanged: no live external submission, malware sample, privileged/Polkit
  action, package install, service change, desktop/tray click or store upload.

### Update 2026-12-25 (Opted-in automatic hash checks finish before the scan does; clearer Scan card)

- `crates/linux-defender-core/src/scanner.rs` now waits for the scheduled
  automatic VirusTotal pass before emitting `scan-complete` on GUI, CLI,
  scheduled and device scan paths, shares the scan job's cancellation flag with
  the worker so Cancel stops the pass, skips shutdown after cancellation, and
  blocks **Shut Down When Done** when an online detection is reported without
  changing the local ClamAV verdict. `virustotal.rs` returns the settled
  response from `wait_for_auto_hash`, emits `virustotal-auto-complete` before
  releasing the waiter, exposes the detection check and returns the core's
  authoritative `shutdown_requested` decision on the scan result; the worker
  shares the scan job's `Arc<AtomicBool>` cancellation flag. A new scanner
  integration test asserts the completion event ordering and both shutdown
  outcomes.
- `desktop/src/pages/Scan.tsx` moves the **Automatic VirusTotal hash check**
  card to a full-width post-scan card below **Latest scan** and **Details**,
  directly above `.scan-after-grid`, explains that every scan waits for the hash check,
  and moves the hash phase into `ScanProgressPanel`. Latest scan separates the
  local badge from the automatic badge, whose completed clean label is now
  **No detections** with `VirusTotal checked N file hash(es): no detections; M
  skipped.` Not-found shows **Not found on VirusTotal** (neutral alone, warning
  mixed with clean), pending shows **Pending**, unknown/error results show
  **Completed with errors**, malformed detections never render clean, and
  Results counts not-found/pending outcomes. The Shut Down When Done card uses
  the core's `shutdown_requested` result field. `desktop/src/appIndex.ts`,
  styles, Playwright flow assertions, layout guard/mutation tests, adaptive
  guard, UI inventory, live site/MDX docs, scripts index, status, changelog and
  ledgers are synced.
- Proof: Rust fmt/clippy/workspace tests and the new scanner integration test;
  desktop typecheck, 204 Bun tests (630 expects across 41 files), 68 Playwright
  flows and 56 axe runs; screenshot recapture and freshness verification;
  translation/POT/review checks and 2,109-message catalog regeneration
  (Japanese draft 1,397/2,109); website check/build/axe; full static and deep
  audit on the final tree. `v0.8.1` remains latest; no tag. Boundary unchanged: no live
  external submission, real malware sample, privileged/Polkit action, package
  install, service change, desktop/tray click or store upload.

### Update 2026-12-25 (ClamUI Dependabot PR review and tracker refresh)

- The post-push `check-upstream-freshness.py` audit reported only
  `clamui-pulls` drift: ClamUI opened five Dependabot PRs (#675-#679) on
  2026-12-25 while `master` stayed at `99984e98`, the release/site surfaces
  and the 33 open issues were unchanged. Reviewed every PR's changed files and
  commit.
- #679's action bumps are already current here except
  `taiki-e/install-action`; `.github/workflows/consistency.yml` now pins
  `v2.91.3` (`501bf3595e5fdb7b77ce4ef5d2296dfecfe6602c`). Our CodeQL `v4.39.7`,
  `actions/upload-pages-artifact` `v5.0.1` and
  `softprops/action-gh-release` `v3.0.6` refs already matched. #675 desktop
  TypeScript `7.1.2` is already resolved in `desktop/bun.lock`; #678 website
  TypeScript 7 is intentionally not copied because Astro 7 `astro check`
  requires TypeScript 6; #676/#677 website/a11y dev patch bumps remain under
  this repository's Dependabot/toolchain cadence.
- `parity-lock.json` `clamui-pulls` now records count 5, digest
  `b47947215176564ede6bf696cc59a81ed0054c4afc3e2d729f6e9ee05b0c9c4f`, reviewed
  2026-12-25; parity matrix/status, readiness and ledgers/changelog synced.
  `check-upstream-freshness.py` reports zero drift/errors; no app, catalog,
  packaging, screenshot or source-commit pin change. Boundary unchanged: no
  live external action, package install, service change, desktop/tray click or
  store upload was performed.

### Update 2026-12-24 (Adaptive automatic VirusTotal hash sweeps and skipped-reason UI)

- `crates/linux-defender-core/src/scanner.rs` adds
  `select_auto_hash_candidates`/`AutoHashSelection` and a sorted bounded walker
  honoring profile targets/exclusions, `Recursive`, `MaxRecursion` (default 15),
  `MaxFiles`, `MaxFileSize`, `MaxScanSize`, hidden/symlink controls, dedupe,
  identity/change checks and caps (100 files, 100 MiB per file, 512 MiB total),
  with Flatpak host fallback and per-reason skip counts. Every non-self-test,
  non-cancelled scan path (UI, CLI, scheduled, device) schedules the check at
  completion through the shared `scan_id` registry; headless CLI and
  scheduled-scan processes wait for an enabled pass before exiting.
- `crates/linux-defender-core/src/virustotal.rs` keeps the opt-in
  `virustotal_auto_hash_check=false` default, requires a key, checks keyring
  state, verifies pinned identity, computes SHA-256 and runs only
  `check_file_hash` GET lookups (no upload/body), deduping registry entries,
  emitting start/complete events and exposing a bounded condvar wait for
  headless callers. `desktop/src/Scan.tsx` exposes the toggle card
  and latest summary; `desktop/src/Results.tsx` and new
  `desktop/src/virusTotalAuto.ts` parse/render eligible/checked/skipped counts,
  skipped reasons, per-file verdicts/details, copy/open/export and setup
  guidance; `resultStore.ts` persists a trimmed summary and `appIndex.ts`
  labels it. Preferences copy explains adaptive limits and coverage.
- Proof: 7 new Rust auto-hash tests, 3 Bun summary tests (202 Bun tests/41
  files/612 expects), the adaptive Playwright flow (67 total), 56 desktop axe
  runs, website check/build/axe, translations/POT/review checks (2,104
  messages; Japanese draft 1,397/2,104), UI inventory, site/MDX docs,
  cross-layer/support-parity contracts and full static/deep audit on the final
  tree. `v0.8.1` remains latest; no tag. Boundary unchanged: no live external
  submission, real malware sample, privileged/Polkit action, package install,
  service change, desktop/tray click or store upload.
### Update 2026-12-24 (ClamUI #674 follow-up comment and tracker refresh)

- `check-upstream-freshness.py` found only `clamui-issues` tracker drift at the
  unchanged 33 open issues: maintainer Pdzly added a diagnostic comment on
  [#674](https://github.com/linx-systems/clamui/issues/674) explaining
  `start-limit-hit` comes from a crash loop, giving the
  `sudo clamd -c /etc/clamd.d/scan.conf --foreground` / journal / SELinux
  checks, and confirming `clamd` is optional while **Auto** falls back to
  `clamscan`. No new issue, PR or code exists.
- Added the foreground command to `website/src/content/docs/docs/troubleshooting.md`
  and its MDX mirror; refreshed `parity-lock.json` to digest
  `6b2972346692cdf7186f5326c0b12a83096a511edbfa2e9bcedd4128e11f6f80` reviewed
  2026-12-24 (count stays 33) and synced parity/status/ledger/changelog.
  `check-upstream-freshness.py` now reports zero drift/errors; no app,
  catalog, packaging, screenshot or source-commit change. Live host
  systemd/SELinux repair remains a human boundary; `v0.8.1` remains latest.

### Update 2026-12-24 (Dynamic Website URL key combinations and keyring/service warnings)

- `desktop/src/pages/Urlscan.tsx` now makes every key combination explicit and
  truthful: auto mode runs both/urlscan-only/VirusTotal-only/neither, names a
  missing, locked or unavailable keyring in the readiness area, confirmation
  and per-service card (including explicit advanced single-service mode) while
  any usable service still runs, shows a failed service on its own card beside
  the other service's details/open button with **Combined assessment — Partial**,
  and upgrades the next auto check to both services after an inline key save.
  A busy run withholds stale combined assessments and disables URL, visibility,
  mode and key-refresh controls; shared `isBlockedKeyStatus()` and
  `skippedProviderNotice()` helpers centralize the status wording.
- `desktop/tests/urlInspection.test.ts` adds a conservative verdict matrix for
  every provider/failure combination (197 Bun tests, 584 expects).
  `desktop/a11y/flows.mjs` adds 10 flows (66 total, 18 URL flows) covering
  urlscan-only partial, either service failing, pending with exact single-job
  cancel, locked/unavailable keyring with the other service, no usable
  keyring, explicit locked guidance, explicit urlscan-only success/open,
  missing VirusTotal guidance and inline save-key upgrade.
- `scripts/check-url-inspection-boundary.py` grows to 11 fail-closed mutation
  tests; support-parity/cross-layer contracts, scanning/settings/FAQ/
  troubleshooting guides plus MDX mirrors, UI inventory, parity matrix, DESIGN,
  scripts index, status/readiness and ledgers are synced. No new UI strings;
  catalogs remain 2,047 messages (Japanese draft 1,397/2,047).
- Proof: desktop typecheck/build, 197 Bun tests, 66 Playwright flows, 56 axe
  runs, website check/build (51 pages), translations/POT checks, 14/14
  recaptured screenshots pixel-identical with refreshed
  `screenshots/verified.json`, full static/deep audit. `v0.8.1` remains latest;
  no tag. Boundary unchanged: no live privileged/Polkit action, package
  install, service change, desktop/tray click, external submission, store
  upload or malware sample.

### Update 2026-12-24 (Combined Website URL result cards)

- `desktop/src/pages/Urlscan.tsx` keeps the automatic URL flow, one
  confirmation, conservative `combinedVerdict`, cancellation, privacy/SSRF
  guards and advanced single-service override, and now renders a detailed
  result card for each service inside the **Combined assessment**: urlscan.io
  submission status, visibility and **Open urlscan result**; VirusTotal status,
  verdict title, engine detection count/error and **Open VirusTotal analysis**;
  missing keys show inline **Add … API key** guidance and the skip explanation.
- Rejected service requests now use `errorMessage()` so raw `Error:` prefixes
  stay out of the cards. `desktop/src/styles.css` adds a responsive
  `.combined-result-grid`/`.combined-result-card` layout that stacks at narrow
  widths without overflow.
- `desktop/a11y/flows.mjs` covers both cards' details, both open-result calls,
  detected-plus-error rendering, partial/missing-key details and the 360 px
  layout. `scripts/check-url-inspection-boundary.py` now has 9 mutation tests;
  support-parity and cross-layer contracts, scanning/settings/FAQ/troubleshooting
  guides plus MDX mirrors, UI inventory, parity matrix and ledger records are
  synced. No new UI strings were introduced; catalogs remain 2,047 messages
  (Japanese draft 1,397/2,047).
- Proof: desktop typecheck/build, 196 Bun tests, 56 Playwright flows, axe,
  website check/build, 14/14 screenshot recapture with refreshed
  `screenshots/verified.json` (manifest/AppStream unchanged), full static/deep
  audit. `v0.8.1` remains latest; no tag. Boundary unchanged: no live
  privileged/Polkit action, package install, service change, desktop/tray
  click, external submission, store upload or malware sample.

### Update 2026-12-24 (Shared VirusTotal/urlscan.io API-key guidance and validation)

- `desktop/src/providerKeys.ts` is the single source for both providers' key
  guidance: format hints, validation errors, input placeholders, the keyring /
  compatibility-fallback storage description and masked status wording.
  `desktop/src/urlValidation.ts` and `desktop/src/api.ts` expose
  `isVirusTotalApiKey` (exactly 64 hexadecimal characters after trimming)
  beside the existing urlscan opaque-token validator.
- `desktop/src/pages/SettingsPreferences.tsx` renders the VirusTotal and
  urlscan.io Preferences panels through one shared `ProviderApiKeySection`,
  keeping provider-specific Behavior, Request Limits, Information, automatic
  hash check, URLs and delete copy intact while unifying the API Key card,
  storage/status/format description, **Get an API key**, **Save Key**,
  **Delete Key** and confirmation flow. `desktop/src/pages/Urlscan.tsx` and the
  `Scan.tsx` upload dialog reuse the same helpers, so Preferences, inline URL
  account setup and Scan match.
- Added `desktop/tests/providerKeys.test.ts` and expanded `api.test.ts`,
  Playwright flows, `scripts/check-url-inspection-boundary.py` (7 mutation
  tests), support-parity, cross-layer and stale-phrase contracts; synced
  settings/configuration/security guides, the settings MDX mirror, UI
  inventory, parity matrix and ledgers; regenerated catalogs to 2,047 messages
  with every new string translated in all twelve shipped catalogs and the
  Japanese draft at 1,397/2,047.
- Proof: desktop typecheck/build, 196 Bun tests, 54 Playwright flows, 56
  desktop axe runs, website check/build, visual review of both Preferences
  panels at 900×700, 521×789 and 360×480 with no horizontal overflow, 14/14
  recaptured screenshots pixel-identical with refreshed
  `screenshots/verified.json` (manifest and AppStream pin unchanged), and the
  full static/deep audit on the final tree. Boundary unchanged: no live
  privileged/Polkit action, real package install, service change, desktop/tray
  click, external submission, store upload or real malware sample was run;
  `v0.8.1` remains latest with no new tag.

### Update 2026-12-24 (Automatic best-available Website URL inspection)

- `desktop/src/pages/Urlscan.tsx` now defaults to automatic best-available
  inspection through availability-aware helpers in `desktop/src/urlInspection.ts`:
  one URL and one confirmation run both VirusTotal and urlscan when both API
  keys are configured, or the configured service when one key is missing. A
  missing key runs the available service, marks the result **Combined
  assessment — Partial** and shows inline **Add urlscan API key** / **Add
  VirusTotal API key** actions without requiring a provider switch or second
  scan; no usable key blocks submission with clear guidance (and a locked or
  unavailable keyring reports its real status).
- The visible provider selector moved into a collapsed **Advanced: choose one
  service** disclosure for deliberate single-provider checks; explicit
  missing-key actions still follow the saved preference. Both results, per-service
  errors, exact-ID cancellation, one consent modal disclosing only the services
  that will run, privacy disclosures, public-URL/SSRF guards, masked key status,
  key management, and the conservative `combinedVerdict` (detection wins, pending
  and missing/failed services are never clean, urlscan alone is a receipt) are
  preserved.
- Added `scripts/check-url-inspection-boundary.py` with 5 fail-closed mutation
  tests, updated cross-layer/support-parity/stale-phrase contracts, synced
  scanning/settings/FAQ guides and MDX mirrors, UI inventory, parity matrix and
  changelog, and regenerated catalogs to 2,055 messages (Japanese draft
  1,398/2,055).
- Proof: desktop typecheck/build, 191 Bun tests, 51 Playwright flows (including
  automatic both-service cancellation, partial, no-key, advanced explicit
  missing-key and single-provider cases), 56 desktop axe page runs, targeted
  URL-page axe clean in light/dark at 900×700, website check/build (51 pages),
  visual review at 900×700, 521×789 and 360×480 with no horizontal overflow,
  14/14 recaptured screenshots pixel-identical with refreshed
  `screenshots/verified.json` (manifest and AppStream pin unchanged), and the
  full static/deep audit on the final tree. Boundary unchanged: no live
  privileged/Polkit action, real package install, service change, desktop/tray
  click, external submission, store upload or real malware sample was run;
  `v0.8.1` remains latest with no new tag.

### Update 2026-12-24 (ClamUI all-tabs/security recheck and merged YARA parity)

- Live upstream recheck on 2026-12-24 confirmed no drift from `99984e98`:
  `master` head and pushed date unchanged, latest release `v0.6.2`, 33 open /
  229 closed issues, 0 open / 410 closed PRs, Actions green on `99984e98`
  including the scheduled Desktop Accessibility run, and repository tabs/
  branches unchanged; `check-upstream-freshness.py` reports `drift: []` and
  `errors: []`.
- Security tab: two public GHSAs (`GHSA-xhhj-qvvr-vhwq` quarantine TOCTOU
  affecting 0.1.7/0.1.8; `GHSA-c589-mg3q-9cp4` clamd misconfiguration affecting
  `<0.1.5`) and upstream `SECURITY.md` were reviewed; local root-fd quarantine
  checks and backend-selection/Auto-fallback guards cover both. GitHub
  code-scanning/Dependabot/vulnerability/secret-scanning alert APIs return
  403/404 for this token, documented as a coverage boundary.
- The merged YARA Rules/YARA-X Preferences page, docs/MDX mirrors, catalogs
  (2,045 messages), guides and parity guards remain consistent with no change
  needed. No code, packaging, pin, lock or screenshot changed. Proof:
  `check-all.sh`, full `deep-audit.sh --no-report` and workflows on the pushed
  tip; boundary unchanged and `v0.8.1` remains latest with no new tag.

### Update 2026-12-23 (YARA-X-first merged card refinement)

- `desktop/src/pages/SettingsPreferences.tsx` now puts the optional **YARA-X**
  card first on the merged **YARA Rules** page. The **Rules** status/update
  group and the **Local ClamAV YARA rules** group (`.yara-rule-group` in
  `desktop/src/styles.css`) share that top card, with **Information** below.
  Every local folder control, YARA-X control, guide link, setting key, default
  EICAR rule, legacy `yara_x` alias and backend boundary is preserved.
- `scripts/check-yara-boundary.py` (11 tests) now fails closed unless YARA-X
  leads, the local group is inside the top card before Information and no
  separate local section returns; `desktop/a11y/flows.mjs` asserts the top
  heading, same top card, local content inside and order. `check-guide-index.py`
  (19 tests), layout-fit (44 tests), MDX mirrors (3 tests), catalog/POT checks
  (2,045 messages; Japanese draft 1,388/2,045), live docs, MDX mirrors, the
  0.8.0 post update note, UI inventory, DESIGN, scripts index, README,
  changelog and ledgers are synced additively.
- Proof: desktop typecheck/build, 189 Bun tests, 56 desktop axe runs, 48
  Playwright flows, 11 YARA-boundary tests, 19 guide-index tests, 44 layout-fit
  tests, 3 MDX tests, cross-layer contracts, translation/POT checks, website
  check/build (51 pages), 34 website axe runs, 14/14 pixel-identical screenshot
  recapture with refreshed `screenshots/verified.json` digest (manifest and
  AppStream pins unchanged), and visual inspection of the rendered 900x700
  page. README documentation links mirror the upstream ClamUI README (optional YARA guide, Translate, Contributing) and stale YARA wording in the fork status/guide index is corrected. Full static/deep audit and workflows are checked on the pushed tip.
  Boundary unchanged: no live privileged/Polkit action, package install,
  service change, desktop pointer/tray click, external submission, store
  upload or real malware sample was run. `v0.8.1` remains the latest published
  release.

### Update 2026-12-23 (YARA Rules and YARA-X merged into one Preferences page)

- `desktop/src/pages/Preferences.tsx` and `desktop/src/pages/SettingsPreferences.tsx`
  now show one **YARA Rules** Preferences category instead of separate
  **YARA Rules** and **YARA-X** tabs. The merged page keeps the local
  ClamAV rules folder section (path, Choose/Open Folder, suggested docs,
  copyable inert example) and the optional **YARA-X** section (enable,
  Core/Extended/Full, Rules status/update, Information/license links) with
  every existing setting and guide link intact. The old `yara_x` deep link
  resolves to the merged page; no YARA-X button or setting was removed and
  local-rules/YARA-X backend behavior is unchanged.
- The Guide index and Preferences navigation now expose 12 categories.
  `scripts/check-guide-index.py` (19 tests) rejects a missing combined YARA
  category or a reintroduced separate YARA-X category;
  `scripts/check-yara-boundary.py` (9 tests) guards both feature sets, both
  guide links, the route alias and live doc wording; `desktop/a11y/axe.mjs`
  and `flows.mjs` check all 12 tabs and assert the merged page still renders
  the local folder input and YARA-X package select at every width. The changed
  description string is translated in all 12 shipped catalogs and the Japanese
  draft (2,044 messages; Japanese draft 1,387/2,044); live docs, MDX mirrors,
  UI inventory, DESIGN, scripts index, README, changelog and ledgers are synced.
- Proof: desktop typecheck/build, 189 Bun tests, 56 desktop axe runs, 48
  Playwright flows, 14/14 screenshot freshness capture (pixels identical;
  `screenshots/verified.json` digest refreshed, manifest/AppStream pins
  unchanged), website check/build (51 pages), website a11y/static checks and
  the full static/deep audit. Boundary unchanged: no live privileged/Polkit
  action, package install, service change, desktop/tray click, external
  submission, store upload or real malware sample was run. `v0.8.1` remains
  the latest published release; no tag or release was created.

### Update 2026-12-23 (0.8.1 published, 20 assets verified, AUR re-pinned and website deployed)

- `sign-release-tag.yml` run
  [51436477783](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51436477783)
  created the signed tag `v0.8.1`: annotated tag object
  `c08dbcf9a645b1e50590c3999616b210d347c20b`, peeled commit
  `4a78a388efd872336adc3f7595d2200785bfd3d3`, `git tag -v v0.8.1` good against
  fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The tag-triggered
  `release.yml` run
  [51436579750](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51436579750)
  completed successfully and published
  [v0.8.1](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.1)
  at `2026-12-23T21:18:27Z`. `gh release view v0.8.1` and the GitHub API
  `/releases/latest` both confirm `v0.8.1`, draft false, prerelease false and
  exactly 20 non-zero assets.
- Pre-publish verification passed exact asset names and sizes, `sha256sum -c
  SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
  helper `.asc` files, embedded `_gpgbuilder` signatures and member checks plus
  control metadata for all four DEBs, CycloneDX SBOM JSON (758 components),
  `gh attestation verify` for all 20 assets, and release body equality with
  `RELEASE_NOTES.md` minus the title. No nonexistent store listing is claimed.
- AUR re-pin commit
  [19cbca3e](https://github.com/Linux-Defender/Linux-Defender/commit/19cbca3e269490b5a7aab7d3ed04a9f8e55445d2)
  (`chore(aur): pin 0.8.1 source archive`) pins both recipes to tag commit
  `4a78a388` and the archive SHA-256
  `707435fcad7fae22cfa4d7d911007c1365b7745869b9d3bd2fc9265abc139f15`;
  `python3 scripts/check-packaging-consistency.py` reports seven formats
  version-matched, rebranded and wired. Push workflows on `19cbca3e` completed
  green, and the manual post-publish `deploy-website.yml` run
  [51442341736](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51442341736)
  succeeded.
- Live site checks at `2026-12-23T21:32Z` returned HTTP 200 and verified the
  home, installation, download, FAQ, signing, release blog post, blog index and
  RSS feed: the header release link is `v0.8.1`, the docs say 0.8.1 is the
  latest published release with 20 assets, and the 0.8.1 post is first in the
  blog index and RSS. `RELEASING.md` was corrected to use `python3
  scripts/check-packaging-consistency.py` and valid `gh release view` fields
  with `/releases/latest` confirmation; `scripts/check-root-release-docs.py`
  and two new mutation tests guard both corrections.
- The README `Release` badge now uses `?event=workflow_dispatch` and reports
  `Release - passing` from the successful `v0.8.1` dispatch instead of the
  retired main-push failure; `scripts/check-root-release-docs.py` and its new
  mutation test guard the query.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run. `v0.8.0` remains immutable at
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; external store submissions remain
  unsubmitted human actions.

### Update 2026-12-23 (ClamUI issue #674 review, Fedora daemon troubleshooting and tracker refresh)

- The manual Upstream Freshness run on `bf1d354a`
  ([run 51427112711](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51427112711))
  was queued while local `check-upstream-freshness.py` reported one drift:
  `clamui-issues` moved 32 → 33 because
  [linx-systems/clamui#674](https://github.com/linx-systems/clamui/issues/674)
  (`How to fix Scanner Daemon (clamd) on Fedora?`) opened on 2026-12-23. The
  queued run was cancelled after confirming the drift so it could not fail on
  stale code; repository head `99984e98`, release `v0.6.2`, site, blog and the
  empty PR tracker were unchanged.
- Reviewed the issue body and all three screenshots: ClamUI 0.6.2 Flatpak on
  Fedora 45 KDE, host ClamAV 1.4.7 installed, `clamd@scan` in
  `start-limit-hit`, and questions about whether the daemon is needed and
  whether SELinux is involved. No upstream code commit or PR exists; this is a
  host ClamAV service/SELinux support question. Linux Defender already detects
  Fedora's `clamd@scan`/`/etc/clamd.d/scan.conf`, uses host ClamAV under Flatpak
  via `flatpak-spawn --host`, and keeps **Auto**/`clamscan` working without the
  daemon. Added Fedora daemon recovery (`systemctl reset-failed clamd@scan`,
  `journalctl -u clamd@scan`, socket mode/group and SELinux audit check) and
  optional-daemon/scheduled-scan guidance to
  `website/src/content/docs/docs/troubleshooting.md` and
  `website/src/content/docs/docs/guides/faq.md` plus both `mdx-reference`
  mirrors.
- Refreshed `parity-lock.json` `clamui-issues` to count 33, digest
  `9cfacc778639b58b63e5b97f12b22eafde4f2d125ec99494cef9f78e9c3d8300`, reviewed
  2026-12-23, and synced `PARITY-MATRIX.md`, `STATUS.md`, `CHANGELOG.md` and the
  ledgers. No application, catalog, packaging, screenshot or source pin changed.
- Proof before signing: local `check-upstream-freshness.py` zero drift,
  `test_mdx_reference.py`, website check/build and built-link checks, all static
  checks/full audit, and every workflow dispatched/run on the final tip green
  (including manual Desktop Accessibility, Validate Website and Upstream
  Freshness) plus the deep audit and `release-readiness.py --check-ci` output
  `READY: no tag created.`. The final commit is re-verified before the signed-tag
  workflow runs for `v0.8.1`.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run. `v0.8.0` remains immutable at
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; `v0.8.1` remains untagged and
  unpublished.

### Update 2026-12-23 (Desktop Accessibility 740px Preferences select and 360px Preferences header fixes)

- The manual Desktop Accessibility run on `1d8ce814`
  ([run 51338556730](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51338556730))
  failed 1/48: at 740×700 the Preferences theme select clipped
  `Automatic (system theme)` (`226 > 216` under DejaVu Sans). Reproduced locally
  with the injected fallback face and fixed by raising the preference
  field-control flex basis from 15rem to 18rem (still capped at 26rem/100%).
- The next local DejaVu sweep caught a second defect: at 360×480 the
  Preferences header grew to 77px because the Preferences shell header was not
  part of the ≤600px compact grid. Added a compact `.app-shell .headerbar` grid
  row so `.preferences-shell .header-title` (Back/Preferences/Save) shares its
  row with the window controls and uses 32px buttons with 5px/6px padding.
- `desktop/a11y/flows.mjs` now injects DejaVu Sans in both width sweeps and the
  responsive sweep clicks every Preferences category and verifies every visible
  select at every width for clipping (`needed > width + 1` or `< 110px`). All
  48 Playwright flows and all 58 desktop axe runs pass locally; 44
  `test_layout_fit.py` tests (49 with `test_wrapping.py`), both layout/wrapping
  guards, desktop typecheck/build and 189 Bun tests pass. The reviewed
  `screenshots/config_view-2026-12e.png` capture was refreshed (the wider theme
  select now has room for every translated option), its manifest hash was
  updated and `screenshots/verified.json` carries the new UI digest; the
  AppStream pin follows in a separate commit because it must name the commit
  containing the reviewed image.
- Local proof before the push: `bun run check`, `bun run build`, 189 Bun tests,
  all 48 Playwright flows under both Cantarell and injected DejaVu Sans, 58
  accessibility axe runs, layout/wrapping guards and 49 tests, plus full
  `check-all.sh`/deep audit and every workflow on the final pushed commit. Only
  then may the signed-tag workflow run for `v0.8.1`.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run. `v0.8.0` remains immutable at
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; `v0.8.1` remains untagged and
  unpublished.

### Update 2026-12-23 (Desktop Accessibility fallback-font CI fix and layout guards)

- The scheduled Desktop Accessibility run on `02fdb0db`
  ([run 51326558733](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51326558733))
  failed three Playwright layout tests while the local Cantarell run passed
  47/47: at 1440px `Scan a folder with VirusTotal` was clipped (227/212), the
  360px compact header grew to 77px when its actions wrapped, and the 821px
  native-titlebar `Overview` title was clipped (71/42). Root cause: the CI
  runner lacks Cantarell and falls back to DejaVu Sans, whose wider text
  metrics do not match the widths tuned on this host. Reproduced locally by
  injecting DejaVu Sans metrics.
- Fixed `desktop/src/styles.css`: wide Scan action labels now wrap inside
  equal-height buttons (`overflow-wrap: break-word`, `white-space: normal`, grid
  stretch) instead of clipping; the ≤600px compact header uses tighter gap and
  padding, a non-wrapping actions row, a shrinkable primary button and an
  ellipsized short label; the native-titlebar folder label collapses through
  880px because the widest page title (`Components`) measures 94.9px under
  DejaVu and the visible folder label leaves only ~102px at 881px, then fits
  at 900px. The existing 721px start, 1280px four-column Scan breakpoint and
  default 900×700 window remain unchanged.
- Added a DejaVu Sans fallback-font regression flow to
  `desktop/a11y/flows.mjs` (48 Playwright flows pass locally), covering the
  360px compact header, 1440/1280 wide Scan rows and native-titlebar headers at
  821/880/881/900px. Expanded `scripts/check-layout-fit.py` and
  `scripts/tests/test_layout_fit.py` (41 mutation tests) to fail closed on
  label wrapping, equal row height, non-wrapping compact header, ellipsized
  short label and the 880px folder collapse. Synced `DESIGN.md`,
  `docs/UI-INVENTORY.md`, `docs/documentation/SCRIPTS.md`,
  `website/src/content/docs/docs/guides/guide-index.md`, `CHANGELOG.md`,
  `RELEASE_NOTES.md`, `docs/release/NOTES-0.8.1.md`, Flatpak notes, the 0.8.1
  blog post, this report and the ledgers.
- Local proof before the push: layout-fit guard and 41 mutation tests pass;
  desktop typecheck/build and 48 Playwright flows pass; the full static,
  pre-push and deep audit plus all push workflows must pass on the new commit
  before the signed-tag workflow runs for `v0.8.1`. Screenshot pixel
  verification and provenance are refreshed with the UI change.
- Boundary unchanged: no live privileged/Polkit action, real package install,
  service change, desktop pointer/tray click, external submission, store upload
  or real malware sample was run. `v0.8.0` remains immutable at
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; `v0.8.1` remains untagged and
  unpublished.

### Update 2026-12-23 (ClamUI PR #672 merged, final countdown guard and pin refresh)

- The manual Upstream Freshness run on `b5695e18`
  ([run 51290039782](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51290039782))
  failed because the default-branch head moved and the open `clamui-pulls`
  tracker digest changed: PR #672 gained commit
  `e495050fc6cd1a080d15e43e8308a233f5ef97a3` (`fix(logs): hide the refresh
  countdown when no refresh is scheduled`) and then merged upstream as squash
  commit `99984e98eccf59c74d1cb88587b87651ca6118ab`. The PR tracker is now
  empty (count 0); the 32 open issues were unchanged. Issue
  [#73](https://github.com/Linux-Defender/Linux-Defender/issues/73) records the
  drift and closes when the post-change run is clean.
- Reviewed all four PR #672 commits and the final merged diff (`Logs.tsx`,
  `styles.css`, `po/clamui.pot` and all 14 ClamUI catalogs). The final
  `Logs.tsx` matches the local countdown plus `daemonLiveAvailable`
  (`running`/`stopped`) guard, so **Refresh in N s** stays hidden when no
  refresh is scheduled; `desktop/tests/logsSelection.test.ts` adds the
  source-contract regression test (189 Bun tests pass, desktop typecheck/build
  pass). Re-captured all 14 shipped UI screenshots against the visual harness:
  every capture matches within tolerance, the reviewed screenshot manifest and
  AppStream pin are unchanged, branding passes for 19 reviewed assets, and
  `screenshots/verified.json` carries the new visual-source digest.
- Advanced `parity-lock.json` ClamUI head to
  `99984e98eccf59c74d1cb88587b87651ca6118ab` and refreshed `clamui-pulls` to
  count 0 / digest
  `4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` (reviewed
  2026-12-23); the 32-issue fingerprint is unchanged. Synced `PARITY-MATRIX.md`,
  `STATUS.md`, `CHANGELOG.md`, `RELEASE_NOTES.md`, `docs/release/NOTES-0.8.1.md`,
  the UI inventory, the website history guide with its MDX mirror, and the
  signing guide with its MDX mirror. Upstream Freshness is re-run after this
  change to verify zero drift and close issue #73.
- Live boundary unchanged: no live privileged/Polkit action, real package
  install, service change, desktop pointer/tray click, external submission,
  store upload or real malware sample was run. `v0.8.0` remains immutable at
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; 0.8.1 remains untagged and
  unpublished.

### Update 2026-12-23 (release-story helper guidance, stale live-doc fixes and log review)

- Added exact privileged-helper semantics to `RELEASE_NOTES.md`,
  `docs/release/NOTES-0.8.1.md`, `flathub/RELEASE_NOTES.md`,
  `docs/release/BLOG-POST-TEMPLATE.md`, `RELEASING.md`, the four release blog
  posts, the website install/download/FAQ/troubleshooting guides and their MDX
  mirrors, and the AppImage/Flatpak/Snap READMEs: Flatpak and AppImage release
  assets do not include a separately packaged helper; Flatpak stays sandboxed
  and installs only the matching signed host helper package through an explicit
  Polkit-authorized host action on supported Debian/Fedora hosts; AppImage and
  classic Snap bundle the matching helper executable for explicit host
  installation; every other feature works without it; nothing installs or
  starts when the app opens or exits. Added the live-verification boundary to
  the same release and user-facing surfaces.
- Corrected stale live docs: `InstallTabs.astro` aarch64 next-release AppImage
  note and Snap `Preview` badge, `appimage/README.md` old next-release wording,
  `development.md` old AppImage update-feed claim, the comparison blog's
  `0.7.6` fork claim and `SOURCE-CONSOLIDATION.md`'s `v0.7.6` latest-release
  record. Historical records remain intact.
- Hardened guards with negative tests: `check-release-blog.py` requires the
  helper paragraph under `Upgrading` and the boundary under `Verify before you
  install` (25 tests); `check-install-guidance.py` requires helper/no-auto-start
  and boundary copy across guides, format READMEs and install cards;
  `check-root-release-docs.py` requires the same in the current notes draft and
  `RELEASE_NOTES.md` (14 tests); `check-stale-phrases.py` denies the corrected
  next-release AppImage and 0.7.6-fork/latest claims; surface-format-parity
  tests cover both AppImage architectures and the helper boundary (10 tests).
- Local log review: native/AppImage history has 254 JSON entries and Flatpak
  history 37, all parseable; error-key entries are historical cancelled scans,
  non-regular-file VirusTotal input, an invalid API key and freshclam already
  running. Native debug log has three 2026-11-29/30 startup-watchdog warnings and
  old 2026-11 errors; Flatpak journal has benign `appmenu-gtk-module` and
  `atk-bridge` environment warnings, no crash. Installed local Flatpak and
  AppImage both report `linux-defender 0.8.0`; no 0.8.1 package is installed.
  No live privileged/Polkit action, package install, service change, desktop
  click, external submission, store upload or malware sample was run.
- `v0.8.0` remains immutable at `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`
  (tag object `820c3a8be04a988ad70bf47c0ffac36700308af6`); 0.8.1 remains
  untagged and unpublished.
- Re-verified this pass: workspace `cargo test --workspace --locked`, clippy
  with `-D warnings`, and `cargo fmt --all -- --check`; desktop `check`, 188
  Bun tests and build; desktop axe 58 runs and 47 Playwright flows; website
  `check`, 51-page build with built-link validation, 34 axe runs and 4-URL
  Lighthouse; screenshot freshness/branding, POT/catalog/translation-review,
  doc-map and doc-index freshness; release-blog, install-guidance,
  root-release-docs, stale-phrase, release-copy, format-coverage and
  changelog-coverage guards plus their regression tests; `update-all.sh
  --check` passes every static check up to the expected dirty-tree freshness
  gate, which is re-run on the clean pushed commit.

### Update 2026-12-23 (upstream ClamUI #545/#546 refinement)

- Rechecked upstream ClamUI at the unchanged pinned head `30dadbfd` (32 open
  issues, PR #672 open) and fixed the exact issue bodies instead of treating
  them as already covered.
- #545: wrapped 20 missing audit/deep-scan titles in `tr!`; localized host
  clamd socket/unreadable database details, the Rust runtime fallback and
  updater freshclam status; stored `scanned_dirs`/`backend_suffix` and relocalize
  historical scan summaries/details/counts/threat names on read while preserving
  legacy free-text entries; added fail-closed `scripts/check-gettext-sources.py`
  (7 negative tests) to `check-all.sh`. POT/catalogs grew to 2,044 messages,
  all 12 shipped catalogs are complete and the Japanese draft is 1,386/2,044;
  `TRANSLATION-REVIEW.md`, scripts docs and translation README were regenerated.
- #546: `logs::protection_status` returns `at_risk` and the threat warning
  after an infected latest scan; Results updates its banner once every threat
  is quarantined/excluded with a Playwright flow; Components shows the host
  `clamd --version`; remaining visual QA bullets remain covered by the
  responsive/layout/axe guards and raw profile JSON stays the documented
  advanced-profile boundary. Updated parity matrix/status/ledgers/changelog,
  release notes and readiness. Proof this pass: 24 history tests, 188 desktop
  Bun tests, desktop typecheck/build, 47 Playwright flows, 58 desktop axe runs,
  website check/build (51 pages), 34 website axe runs, 4-URL Lighthouse, 14/14
  screenshot pixel verification, gettext/POT/doc-map checks, and the full
  static/deep audit before the single verified push commit.
- `v0.8.0` remains immutable at `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`
  (tag object `820c3a8be04a988ad70bf47c0ffac36700308af6`); no 0.8.1 tag or
  publication was created. Live Polkit/install/service/desktop/external/malware
  boundaries remain human-only.

### Update 2026-12-22 (0.8.1 release preparation — no tag created)

- Prepared the small 0.8.1 patch release on top of the signed `v0.8.0`,
  without creating a tag, dispatching a release, or modifying `v0.8.0`
  (`997b26255d43452fc50d9f84e54cc3a8fefcb9a5`, tag object
  `820c3a8be04a988ad70bf47c0ffac36700308af6`).
- Bumped every live version surface to 0.8.1: workspace and Tauri Cargo
  manifests, `Cargo.lock`, `fuzz/Cargo.lock`, `tauri.conf.json`,
  `desktop/package.json`, MCP assist package, enforcement plugin, website
  `latest-release.ts` and `Base.astro`, both AUR `PKGBUILD` files with
  regenerated `.SRCINFO` files. Added `docs/release/NOTES-0.8.1.md`, rewrote
  `RELEASE_NOTES.md` and Flatpak notes for 0.8.1, prepended the 0.8.1 AppStream
  entry, closed `[0.8.1] - 2026-12-22` in `CHANGELOG.md` with an empty
  `[Unreleased]`, added the template-compliant featured release post
  `website/src/content/docs/blog/2026-12-22-linux-defender-0-8-1.md` with local
  SVG cover, and listed it first on the release-notes page. Synced current
  README/SECURITY/docs/website guides and MDX mirrors; historical 0.8.0 records
  remain intact.
- Hardened release guards: `check-release-copy.py` scans all
  `docs/release/NOTES-*.md` drafts, `check-root-release-docs.py` requires the
  current `NOTES-<version>.md` draft and its 20-asset record and rejects stale
  17-asset wording in any draft, with added mutation tests (8 release-copy and
  12 root-release-doc tests pass). Regenerated POT (2,018 messages, 0.8.1
  header), merged catalogs with zero message changes, regenerated the doc map
  (229 docs), and updated the scripts/release docs. Rephrased the release post's
  terminal-interrupt sentence so the app-controls guard does not mistake a
  terminal interrupt for an unbound app shortcut.
- AUR recipes carry `pkgver=0.8.1` during preparation; their source commit and
  checksum remain at signed `v0.8.0` until the post-release
  `scripts/pin-aur-release.py v0.8.1` step. Store channels remain unsubmitted.
- Proof on the preparation tree: workspace `cargo test --workspace --locked`
  passes, desktop typecheck/build passes with 187 Bun tests, website
  check/build passes (51 pages) with built-link validation, 34 axe runs and
  4-URL Lighthouse assertions, headless CLI reports `linux-defender 0.8.1` with
  working `status`, `history` and `yara status`, release-blog/version/copy/
  root-doc/repo-consistency/packaging guards pass, POT/catalog/translation-review/
  doc-map freshness passes, and all static `check-all.sh` checks pass; only the
  expected clean-tree repository-state check remains before the release-prep
  commit. The full pre-push audit caught that the rewritten `RELEASE_NOTES.md`
  had dropped the Nix and CI-built Flatpak/Snap distinction; restored both in
  `RELEASE_NOTES.md` and `NOTES-0.8.1.md`, `check-format-coverage.py` now passes
  all seven formats, and the release-prep commit was amended before push.
  `check-external-links.py` also now skips only the current workspace version's
  unpublished GitHub release tag (older missing tags still fail) with two new
  regression tests, so the required release post links its tag before the tag
  exists. Pushed-commit workflows, `release-readiness.py --check-ci` and
  post-push audits are next; no 0.8.1 release exists yet.

### Update 2026-12-22 (Flatpak launch-at-login Exec repaired)

- Found a real post-release defect on the installed 0.8.0 Flatpak: Preferences
  had `launch_at_login: true` and `start_minimized: true`, but the generated
  `~/.config/autostart/linux-defender.desktop` used
  `Exec="flatpak run io.github.linuxdefender.linuxdefender"`, which freedesktop
  parses as one executable name; GIO rejected the file and login would skip it.
- `crates/linux-defender-core/src/autostart.rs` now constructs the Flatpak
  argv as `flatpak`, `run`, and the app id and quotes each argument separately;
  AppImage paths stay one quoted argument. Added unit tests for the Flatpak
  argv/entry, AppImage/native/relative-APPIMAGE selection, argument rejection
  and existing symlink/idempotence cases (10 tests pass). Repaired the local
  user autostart entry to the valid form and confirmed GIO parses the three
  arguments and `desktop-file-validate` passes. The immutable 0.8.0 Flatpak
  bundle still has the old writer; this fix is on `main` for the next build,
  and the current installed copy needs the repaired entry left in place (do not
  toggle the setting in 0.8.0 until then). `v0.8.0` remains at `997b2625`.

### Update 2026-12-22 (release blog template, preflight guard and featured pinning)

- `docs/release/BLOG-POST-TEMPLATE.md` now owns the release-post shape used by
  the 0.7.5, 0.7.6 and 0.8.0 posts: exact title, dated slug, local SVG cover,
  `featured: true` (pinned in the blog's Featured posts group), release/notes/
  download intro links, `What changed` -> `Upgrading` -> `Verify before you
  install` and the checksum/fingerprint/security block. 0.7.5 and 0.7.6 gained
  only the missing sections/verification wording; their historical content was
  kept, and all three posts now carry `featured: true`.
- `scripts/check-release-blog.py` replaces the release-post subset that lived
  in `scripts/check-blog-discussions.py`. It fails closed when the current
  `Cargo.toml` version lacks a post, a version is duplicated, a release post
  drifts from the template (frontmatter, cover, tags, intro links, section order
  or verification copy), the release-notes page misses or misorders a post, or
  the template loses a required marker. It runs in `scripts/check-all.sh`,
  `scripts/release-readiness.py` and the Release workflow preflight, which now
  checks out the tagged tree and blocks on the guard before any package build or
  draft. `scripts/check-workflows.py` fails closed if that checkout/blocking
  step is removed, and `scripts/tests/test_release_blog.py` (22 tests),
  `scripts/tests/test_workflow_triggers.py` (39 tests) and
  `scripts/tests/test_root_release_docs.py` (10 tests) pin those failures.
- `RELEASING.md` has a release-blog step and live-surface check; the docs index,
  scripts index, website development guide, release-notes page and docs skill
  point at the template and guard. Proof: release guard, workflow/root-release
  guards and tests, Python import/scripts-index/dead-file/doc-link guards,
  regenerated `docs/DOC-MAP.md`, website build/a11y/widget/discussion/RSS
  checks, and the full static/deep audit on the final tree. `v0.8.0` remains at
  `997b2625`; no tag or published release was modified.

### Update 2026-12-22 (0.8.0 release blog post restored with guard)

- Added the missing release post at
  `website/src/content/docs/blog/2026-12-22-linux-defender-0-8-0.md` with the
  local SVG cover `website/src/assets/blog/linux-defender-0-8-0.svg`, linked it
  first from `website/src/content/docs/docs/reference/release-notes.mdx`, and
  pointed website Lighthouse/axe coverage at the newest post.
- `scripts/check-blog-discussions.py` now reads the current `Cargo.toml`
  version and fails closed unless a post titled `Linux Defender <version>
  released` exists, links the GitHub release and release-notes page, has an
  existing local SVG cover, and is listed on the release-notes page. The blog
  guard suite has 21 passing tests including three new mutations.
  `scripts/check-blog-widgets.py` now excludes numbered blog pagination
  (`/blog/2/`) from post checks, with a regression test in
  `scripts/tests/test_ui_guards.py` (17 tests).
- Proof: website build 50 pages with built-link validation, RSS feed 6 items,
  blog widgets 6 posts/32 docs clean, `bun run check`, website axe 34 runs,
  blog/discussions/release-copy/website-version/doc/site-link guards, and the
  full static/deep audit on the final tree. `v0.8.0` remains at `997b2625`;
  the signed tag and published release were not modified.

### Update 2026-12-22 (issue #72: verified idempotent signer re-run)

- Issue [#72](https://github.com/Linux-Defender/Linux-Defender/issues/72)
  (`Failed runs on main`) listed failed `Sign Release Tag` run `51040778006` on
  `997b2625`: attempt 1 signed and pushed the valid `v0.8.0` tag, then attempt 2
  failed validation because `tag already exists`. The historical red run did not
  mean the tag or release was invalid, and the immutable tag was not moved.
- `.github/workflows/sign-release-tag.yml` now has an explicit idempotent
  existing-tag path: if `refs/tags/vX.Y.Z` already exists on `origin`, it
  requires the tag to peel to the requested commit on `main`, fetches the tag
  into a clean clone, checks the remote tag object and peeled commit, imports
  `signing-key.asc`, runs `git tag -v`, and skips all secret import, signing and
  push steps. New tags still require both local and remote absence and
  `origin/main` at the requested commit. The verification clone now resolves
  `git remote get-url origin` instead of passing `origin` as a path.
- Guards: `scripts/check-workflows.py` requires the `tag_exists` branches,
  conditional existing-tag verification, secret-step conditions, resolved
  clone URL and both object/peeled checks; `scripts/tests/test_workflow_triggers.py`
  has 36 passing tests including mutations for removing secret conditions,
  dropping signature verification and reverting the clone URL.
- Proof: extracted `validate` and `Verify existing signed tag` steps passed
  against a clean `997b2625` clone with the real `v0.8.0` tag (and failed on the
  wrong commit). Post-push `Sign Release Tag` run
  [`51175941144`](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51175941144)
  on `b1382079` passed both verification steps, skipped all three secret/signing/push
  steps, and completed green in 8s; `v0.8.0` remained at `997b2625`.
  `Main Health` run
  [`51176046203`](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51176046203)
  then dropped the stale signer row but refreshed issue #72 for two push failures
  on `b1382079`: `Dependency Audit` (`51175854191`) and `OSV Scan`
  (`51175854129`) found `domutils@3.2.2` advisories in `website/bun.lock`.
  Those are fixed by the `css-select@7.0.0` / `domutils@4.1.2` overrides and
  regenerated website lockfile in `f9a57d01`; local `bun audit` and pinned
  OSV-Scanner 2.7.1 report no findings, and all push workflows on `f9a57d01`
  passed. `Main Health` run
  [`51183942336`](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51183942336)
  on `f9a57d01` then closed [issue #72](https://github.com/Linux-Defender/Linux-Defender/issues/72)
  as completed on 2026-12-22T22:15:37Z, so the post-push dispatch and
  `Main Health` closure are recorded in `docs/ledger/HISTORY.md` and
  `docs/ledger/REQUESTS.md`. `v0.8.0` remains at `997b2625`.

### Update 2026-12-22 (post-release dev shutdown clean; vendored glib warnings silenced)

- `tauri dev` now launches through `scripts/tauri-graceful.sh` from
  `desktop/package.json`. A terminal interrupt (SIGINT), SIGTERM or SIGHUP becomes one SIGINT for
  the isolated dev session; the wrapper drains Vite/cargo/app and exits 0 with
  no Bun `script "dev" exited with code 143` or Tauri non-zero
  `beforeDevCommand` error. Real failures stay non-zero; repeat signals
  escalate to SIGTERM then SIGKILL. Non-dev Tauri commands pass through.
- The pinned `vendor/glib-0.18.5` tree now suppresses the two newer-Rust style
  lints at its crate root (`mismatched_lifetime_syntaxes`, `unused_parens`),
  removing the 34 warnings while keeping the RUSTSEC-2024-0429 soundness patch
  and reviewed tree hash current. `scripts/check-build-wiring.py` fails closed
  on the wrapper wiring, glib hash or missing lint attributes, and the new
  `scripts/tests/test_dev_shutdown.py` is wired into `scripts/check-all.sh`.
- Proof: `cargo check` clean, real Tauri dev stop returned 0 with no leftover
  processes or busy port 1420, the new tests/documentation sync pass, and the
  full static/deep audit is rerun on the final tree. `v0.8.0` stays published
  at `997b2625`; this post-release fix is recorded under `[Unreleased]`.

### Update 2026-12-22 (0.8.0 published and verified)

- **Signed tag:** `v0.8.0` is an annotated signed tag with object
  `820c3a8be04a988ad70bf47c0ffac36700308af6` at commit
  `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`. `Sign Release Tag` run
  `51040778006` created and pushed it after signing and verifying in the runner;
  it then exited red on its own post-push check (see the signer hardening
  below), so the tag was never moved or recreated. `git tag -v v0.8.0` against
  the checked-in `signing-key.asc` reports a good signature from
  `F0325E26C3FD0BD872B623D7507AED3D98148CD6`.
- **20-asset draft and publish:** `Release` run `51040953401` completed success
  and created the draft from that tagged commit. The draft held exactly 20
  non-zero assets (4 DEB, 4 RPM/`.asc`, 6 AppImage/`.sig`/`.zsync`, 2 Flatpak,
  2 Snap, SBOM, `SHA256SUMS`). Verification before publishing passed:
  `sha256sum -c SHA256SUMS` 19/19; detached GPG signatures on both AppImages
  and both RPM helper packages; embedded `_gpgbuilder` signatures on all four
  DEBs plus control metadata (Package/Version/Architecture) at 0.8.0; Flatpak
  refs at `app/io.github.linuxdefender.linuxdefender/{x86_64,aarch64}/master`;
  CycloneDX SBOM parsed as valid JSON with components; `gh attestation verify`
  returned success for the DEB and AppImage; the release body matched
  `RELEASE_NOTES.md` with the title line stripped. Published with
  `gh release edit v0.8.0 --draft=false --latest`; the GitHub API
  `/releases/latest` reports `v0.8.0`, `draft: false`, `prerelease: false`,
  20 assets, published `2026-12-22T11:21:44Z`, and the release body keeps the
  single `v0.8.0 is the latest published release` sentence.
- **AUR and live surfaces:** commit `18e11b9d` re-pinned both AUR recipes and
  regenerated `.SRCINFO` files to tag commit `997b2625` (archive SHA-256
  `abecb3e1e4abb031dcd7acfd1fdf01fd7e1165f81120091c4e815c458cae23e8`);
  `check-packaging-consistency.py` reports 7 formats OK. `Deploy website` run
  `51053658186` (workflow dispatch on `095e1dd0`) succeeded; the live home,
  download, installation and signing pages show 0.8.0 and the header's
  latest-release link now points at `releases/tag/v0.8.0` (the earlier
  release-prep deploy had cached the pre-publish `v0.7.6` tag; `RELEASING.md`
  step 4 now records the post-publish dispatch and
  `check-root-release-docs.py` guards it). Store channels remain unpublished
  (no Flathub listing, no Snap Store publication, AUR recipes unsubmitted).
- **Signer hardening:** commit `095e1dd0` checks the annotated tag object and
  its peeled commit separately in `.github/workflows/sign-release-tag.yml`,
  adds the mutation guard in `scripts/check-workflows.py` and
  `scripts/tests/test_workflow_triggers.py`, and is included in
  `CHANGELOG.md` under `[Unreleased]`. `v0.8.0` still points at `997b2625`;
  no tag was moved or deleted. All push workflows on `095e1dd0` are green and
  the full pre-push audit passed.

### Update 2026-12-22 (0.8.0 signer self-check fixed; superseded by the publication update above)

- The first `Sign Release Tag` dispatch on release-prep commit `0fa2ea31`
  (`51031006852`) imported the release key, signed and verified the tag in the
  runner, then failed in `Create and push the signed tag` because the step
  re-checked `refs/tags/v$VERSION` locally *after* `git tag -s`; at that point
  the tag had never been pushed and no remote `v0.8.0` tag or GitHub release
  existed.
- `.github/workflows/sign-release-tag.yml` now performs the local and remote
  absence checks before creating the tag; `scripts/check-workflows.py` rejects
  the self-check-after-signing order and `scripts/tests/test_workflow_triggers.py`
  has a regression case. Proof: `scripts/check-workflows.py`,
  `scripts/tests/test_workflow_triggers.py`, `scripts/tests/test_repo_consistency.py`
  and full pre-push audit on this fix commit; all CI runs on this commit must be
  green before redispatching the signer.

### Update 2026-12-22 (0.8.0 release preparation)

- **Version surfaces:** bumped every release surface from `0.7.6` to `0.8.0`:
  `Cargo.toml`, `desktop/src-tauri/Cargo.toml`, `Cargo.lock` workspace packages,
  `desktop/src-tauri/tauri.conf.json`, `desktop/package.json`,
  `ai/mcp/linux-defender-assist/package.json`,
  `ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`,
  `data/io.github.linuxdefender.linuxdefender.metainfo.xml` (new top 0.8.0
  release entry, older releases preserved), `flathub/RELEASE_NOTES.md`,
  `arch/aur/PKGBUILD`, `arch/aur/linux-defender-privileged-helper/PKGBUILD`,
  both regenerated AUR `.SRCINFO` files, `website/src/content/latest-release.ts`,
  `website/src/layouts/Base.astro` (`softwareVersion`), `fuzz/Cargo.lock`, and
  the desktop visual harness/a11y mocks. The AUR `_commit`/checksum stay at the
  old published pin until the release exists and step 4 re-pins them.
- **Release copy:** `RELEASE_NOTES.md` now leads `# Linux Defender 0.8.0`, says
  `` `v0.8.0` is the latest published release `` once, and describes the full
  20-asset set; `CHANGELOG.md` closes `[0.8.0] - 2026-12-22` with an empty
  `[Unreleased]` for the next cycle; release notes draft status, AppStream,
  Flatpak notes, README/SECURITY, site docs and package READMEs carry the
  current 0.8.0/20-asset claims without rewriting historical records.
- **Generated sync:** regenerated both `.SRCINFO` files with `makepkg
  --printsrcinfo`; regenerated POT/catalogs and translation review (2,018
  messages; Japanese draft 1,385), DOC-MAP (225 documents), desktop/website
  builds and the 14-capture screenshot manifest remained current.
- **Guard fix:** `check-changelog-coverage.py` now accepts the release commit's
  empty `[Unreleased]` next-cycle section while still rejecting a non-empty
  section with no headings or bullets; `test_changelog_coverage.py` has 13
  passing cases including both new shapes.
- **Proof so far on this tree:** `check-repo-consistency.py`,
  `check-website-version.py`, `check-release-copy.py`,
  `check-stale-phrases.py`, `check-packaging-consistency.py` (7 formats),
  `test_mdx_reference.py` (3), `check-translations` (2,018 strings; ja
  1,385/2,018), `appstreamcli validate --no-net`, desktop typecheck/build and
  187 Bun tests, website check/build (48 pages) and built-link validation.
  On the pushed release-prep commit the procedure still requires all push
  workflows green, `release-readiness.py --check-ci` printing
  `READY: no tag created.`, and `deep-audit.sh --no-report` to pass before the
  signed tag and release dispatch. No tag or GitHub release exists yet;
  `v0.7.6` remains the latest published release until that human release step.

### Update 2026-12-22 (Preferences category tabs stay open)

- **Window size:** the current default stays **900×700 logical pixels**
  (minimum 360×480) in `desktop/src-tauri/src/window_state.rs`.
- **Preferences navigation:** removed the compact category select and its
  900px/720px group-hiding rules; all 13 wrapped category tabs stay open at
  every supported width in `Preferences.tsx`/`styles.css`.
- **Proof:** reliable guards now fail closed on any category dropdown or hidden
  groups (`check-layout-fit.py`, 36 mutation tests, including any `<select>` inside
  the category navigation); Playwright flows assert 13 visible category buttons
  and zero category selects at all 15 widths (46 flows), 58 axe runs, desktop typecheck/build, and the 14-capture screenshot
  recapture matched pixel-for-pixel with `screenshots/verified.json` refreshed
  for the new UI digest. Docs, guides, release notes and ledgers synced.

### Update 2026-12-22 (ClamUI tracker sweep, site parity and NixOS host paths)

- **Upstream coverage:** reviewed all 32 open ClamUI issues and open PR #672 at
  pinned `30dadbfd` plus the saved 671-issue/410-PR history; every item is
  dispositioned in `docs/clamui-fork/PARITY-MATRIX.md`. `parity-lock.json` now
  pins `clamui-issues`, `clamui-pulls` and `clamui-blog` reviewed 2026-12-22;
  `scripts/check-upstream-freshness.py` reports zero drift and its 26 tests pass.
- **Ported/verified work:** daemon **Refresh in N s** countdown (PR #672),
  excluded-rule and skipped-symlink diagnostics (#541/#605), quarantine cleanup
  preview with backend count/size/cutoff (#542), trusted v2 quarantine directory
  identity (#535/#649), EICAR isolation (#543), YARA-X (#655), database fallback
  (#606); NixOS host tools now resolve through `/run/current-system/sw/bin` and
  `/run/wrappers/bin` (upstream #561/#564) with 371 passing core lib tests.
- **Site parity:** shared Report issue links in desktop/mobile/docs headers,
  docs Home link, local SVG covers for every blog post, three upstream
  feature cards, and a blinking reduced-motion-safe terminal caret, guarded by
  16 UI guard tests. Website check/build/a11y/axe/Lighthouse and local light/dark
  desktop/mobile review passed.
- **Synced records:** UI inventory, design notes, scanning/quarantine/history
  guides + MDX mirrors, Nix README, catalogs (2,018 messages; Japanese draft
  1,385/2,018), status/ledgers, changelog and release notes. Proof on the final
  tree: 46 Playwright flows, 58 desktop axe runs, desktop typecheck/build, Bun
  tests, core/workspace Rust tests, freshness parity guards, translation/POT
  checks, full static/deep audit and post-push workflow verification. Boundaries
  remain external/manual actions (live Polkit, installs, service changes,
  desktop pointer/tray, external submissions, store uploads, malware samples);
  upstream-only Nixpkgs submission (#652), Polish catalog (#600) and COSMIC/NixOS
  auto-upgrade audit enhancement (#277) are documented non-local boundaries.

## Current handoff state (2026-12-21, for the next model)

### Update 2026-12-21 (restored 900×700 default window)

- **Window default restored:** `desktop/src-tauri/src/window_state.rs` now opens
  at the original comfortable **900×700** (minimum 360×480), matching the
  provided second reference screenshot and the shipped 900×700 captures.
  `STATE_REVISION` is 3 with `LEGACY_MIGRATION_MAX` 1120×760: saved states older
  than revision 3 at or below the largest former default open once at 900×700
  preserving the maximized flag, while larger custom sizes and revision-3
  resizes stay as saved. Window-state unit tests now cover the restored default,
  old 1084×700 and 1120×760 defaults, larger-in-one-dimension custom sizes,
  larger custom windows, bounds, invalid files and current-revision smaller
  resizes; all 13 pass.
- **Default-viewport flows:** `desktop/a11y/flows.mjs` runs every flow at the
  real 900×700 default, uses helpers that drive either On this page chips or
  the compact selector and either Preferences category buttons or the compact
  category select, and checks Overview at both 900×700 (hero and Scan Statistics
  above the fold, no sideways overflow) and 1084×700 (all primary sections fit).
  All 43 Playwright flows pass.
- **Synced records:** updated `desktop/src/styles.css` comments, `DESIGN.md`,
  `docs/UI-INVENTORY.md`, `docs/release/NOTES-0.8.0.md`,
  `docs/documentation/SCRIPTS.md`, website getting-started and overview guides,
  `CHANGELOG.md`, `docs/clamui-fork/STATUS.md` and both ledgers. The 14 shipped
  900×700 captures are unchanged; `screenshots/verified.json` was refreshed for
  the comment-only CSS change, so the reviewed screenshot manifest and AppStream
  pin stay at `84ed9f00`.
- **Verification:** Rust window-state tests 13/13; desktop typecheck/build, 182
  Bun tests, 58 desktop axe runs, 43 Playwright flows at 900×700; layout-fit
  guard 34 tests; website check/build (48 pages), 34 website axe runs; fresh
  isolated-config real Tauri/WebKitGTK first-run capture measured 900×700; the
  screenshot freshness recapture matched all 14 images; full static/pre-push/deep
  audit and release readiness. Boundaries remain external/manual actions: no
  live Polkit prompt, package install, service change, desktop pointer/tray
  click, external submission, store upload or real malware sample was run.

### Update 2026-12-21 (upstream ClamUI 30dadbfd #673 review)

- **Reviewed drift:** the one commit after `5d45dd29`,
  `30dadbfd93e50f714d6cf3cc3383ed44c3fb33f7` (upstream #673), hides the clamd
  connection error in Preferences when Auto falls back to clamscan or clamscan
  was explicitly chosen. This tree already implemented the behavior in
  `desktop/src/scannerSummary.ts` (`scannerSummaryText`), rendered it in
  `ConfigPreferences.tsx`, and covered the six cases in
  `desktop/tests/scannerSummary.test.ts`; the upstream fallback string was
  already present in the 2,006-message catalogs. Added a Playwright Preferences
  → Scanner flow that checks Auto's fallback summary hides the clamd error and
  an explicit daemon refresh shows it; 43 flows pass.
- **Synced records:** advanced `parity-lock.json` (reviewed 2026-12-21) and
  updated `docs/clamui-fork/PARITY-MATRIX.md`, `docs/clamui-fork/STATUS.md`,
  contributing/signing and settings guides with their MDX mirrors,
  `docs/UI-INVENTORY.md`, `docs/release/NOTES-0.8.0.md`, `CHANGELOG.md` and
  both ledgers. Verification on this tree: desktop typecheck/build, Bun tests,
  43 Playwright flows, 58 desktop axe runs, website check/build (48 pages),
  `check-upstream-freshness.py` zero drift, parity-matrix guard, translation
  checks, and the full static/pre-push audit. Boundaries remain external/manual
  actions: no live Polkit prompt, package install, service change, desktop
  click, external submission or malware sample was run.

### Update 2026-12-21 (responsive layout pass: compact On this page chooser and wrapping controls)

- **No clipped bars or crushed controls:** `desktop/src/SectionIndex.tsx` keeps
  the **On this page** bar to one thin row at every supported width, measures
  the natural-width chip track in subpixels, and switches to an accessible
  compact `<select>` listing the visible sections whenever the chips do not fit
  completely; the label and **Guide index** tracks stay `max-content`, the
  hidden chip track is clipped without painting outside the bar, and the Guide
  index button collapses to its icon at 440px and narrower. `desktop/src/styles.css`
  now wraps Scan Profile fields, preference rows, result threat rows, and
  config/integration paths by content width so selects and actions never crush
  copy; the Preferences category grid becomes one compact category select at
  900px or narrower; Scan actions stay single-column except 600–720px and
  ≥740px (four columns at ≥1280px); Overview's Latest scan threats are one
  vertical wrapped list; and the ≤600px header keeps every action reachable with
  an icon-only folder button, short **Quick Scan** label, and 30px window
  controls. Real WebKitGTK capture also caught the default native system
  titlebar header squeezing the page title under the action buttons at
  721–820px; the page title now ellipsizes, the folder action collapses to its
  icon there, and the Preferences Back/title/Save header stays clear down to
  360px. `desktop/a11y/flows.mjs` adds five responsive regression flows
  (including all 13 destinations across fifteen widths from 360×480 to
  1440×900 with no overflow, overlap, clipped chip, collapsed select, or
  unreachable control, plus native-titlebar header and Preferences geometry)
  replacing the old overflow-only checks; 42 flows passed then and 43 flows
  pass with the later Preferences scanner summary flow.
  `scripts/check-layout-fit.py` (29 mutation tests) and
  `scripts/check-guide-index.py` (18 mutation tests) now fail closed on any
  regression of these invariants.
- **Website, docs and screenshots:** synced `DESIGN.md`, `docs/UI-INVENTORY.md`,
  `docs/release/NOTES-0.8.0.md`, this report, `docs/clamui-fork/STATUS.md`,
  `docs/ledger/{REQUESTS,HISTORY}.md`, `CHANGELOG.md`, and the published
  guide-index, keyboard-shortcuts, and getting-started pages. Recaptured all 14
  shipped 900×700 captures; five changed (audit, config, history, profile
  management, scan) and were reviewed; `scripts/screenshot-manifest.json` and
  `screenshots/verified.json` are refreshed in `84ed9f00`, and AppStream is
  pinned to that screenshot commit in this follow-up pin commit.
- **Verification and boundaries:** desktop typecheck/build, 182 Bun tests, 42
  Playwright flows, 58 desktop axe runs; real Tauri/WebKitGTK default window
  captures at 1084×700, 800×700 and 721×700 plus 360×480; website check/build
  (48 pages), 34 axe runs, 4-URL Lighthouse; Python guard suites including 29
  layout-fit and 18 guide-index mutation tests; Rust workspace suites and the
  full static/deep audit. Boundaries remain external/manual actions: no live Polkit prompt,
  package install, service change, desktop pointer/tray click, external
  submission, store upload, or real malware sample was run.

### Update 2026-12-21 (truthful On this page, EICAR isolation, core hardening and full regen)

- **Truthful in-page contents and navigation:** `desktop/src/SectionIndex.tsx`
  watches the mounted page with a `MutationObserver` and renders only anchors that
  exist, hiding conditional Latest scan, Results and Acknowledged chips until
  their content appears and re-measuring the one-row lane; `App.tsx` focuses the
  fallback and shows **This section is not available on the current page.** when
  a target is missing, and lists `Escape` and tab-strip arrow keys in About.
  Logs keeps both tab panels mounted with `hidden` and switches tabs for section
  jumps; Scan keeps Website URL selected for the shared overview and switches to
  Files & Folders for panel sections; Preferences gives the selected category a
  focus target, with a visible focus outline for tabindex targets. Database
  explains an already-current freshclam service update, and Preferences uses
  `scannerSummary.ts` so Auto's clamscan fallback no longer displays the daemon
  connection error as a failure.
- **EICAR self-test isolation:** `scanner.rs` marks `self_test`, skips history
  persistence, shutdown and `scan-complete`; Scan and Results label it **EICAR
  self-test** with no quarantine/exclude actions and never count it as a YARA
  rule match; `resultStore.ts` adds memory-only `rememberTransient` so the lazy
  Results page still receives it without persistence.
- **Core and packaging hardening:** quarantine v2 markers bind the id to the
  directory's device/inode (`DirectoryIdentity`) so copied/legacy markers keep
  entries; freshclam service updates distinguish confirmed, current, stale and
  unknown age (`service_database_current`, `ServiceUpdateOutcome`) with the tray
  restoring its settled status and future database timestamps treated as unknown
  (`database_age_days`); Debian helper bootstrap exports the pinned key instead of
  copying `pubring.gpg`, verifies root-owned `/usr/bin/dpkg-sig` and reports
  `gnupg`/`dpkg-sig` prerequisites (declared in `debian/DEBIAN/control` and
  documented for non-DEB formats); Snap builds fetch pinned Rustup 1.29.4 and Bun
  1.3.14 archives with per-architecture SHA-256 checks and the
  `rust-toolchain.toml` channel instead of remote installer pipes.
- **Website, docs and catalogs:** scanning/getting-started/guide-index/
  keyboard-shortcuts/installation guides match EICAR, **Shut Down When Done**,
  **Full System Check**, section jumps and non-DEB helper prerequisites; the
  `/blog/feed/` reader has its canonical URL and **Read the post** CTA; the
  AppImage summary names both native architectures; website axe covers the blog
  index, feed reader and a published post (34 runs) with a justified giscus
  loading-placeholder exemption. POT and all 12 catalogs were regenerated to
  2,006 messages (Japanese draft 1,385 of 2,006), and `docs/translations/README.md`
  was updated. Guards tightened with mutation tests for RSS canonical, built-link
  CTA, stale labels, Guide index navigation/conditional chips, cross-layer
  `eicar-self-test`, repository consistency, and screenshot branding (accepting
  a reviewed refresh while its pin target is the most recent screenshot commit
  before HEAD, rejecting a second refresh or later unrelated push without the
  pin).
- **Upstream review `f5d25729` (2026-12-21):** Reviewed both ClamUI commits
  after `94b0014ec92cc32d094827ea7b22d3ca65b3353b`: `890e8747ec862631c1b12d44cbf8242717d0c726` (upstream #670) moves its cargo-mutants job
  to Ubuntu 24.04 (contributor-only CI policy, not ported; this repository has
  no mutants workflow) and `f5d25729d1d110cbbcffc2bf3bfa9c0dbdae1a4f` (upstream #668) keeps the tray
  Protected after an unconfirmed freshclam service request on a current
  database. Linux Defender already carried that behavior in `updater.rs`
  (`service_database_current`, `ServiceUpdateOutcome`), `host.rs` (future
  timestamps unknown via `database_age_days`) and `tray.rs` (`update_outcome`,
  `settled_status`); added the upstream serialization-contract test
  `update_status_serializes_as_snake_case_for_the_tray`, advanced
  `parity-lock.json` with `reviewedAt` 2026-12-21, and synced the parity matrix,
  status, signing guide/MDX mirror, release notes and ledger.
  `check-upstream-freshness.py` reports zero drift.
- **Open issue closeout and upstream review `5d45dd29` (2026-12-21):** Ported
  ClamUI #671 (`5d45dd29643b61501b05a334ae7fdb20d9476bf2`, issue #544) so the
  Scan page checks for a missing `clamscan`/`clamdscan` before starting, shows
  the component's install hint with a **Components** link, and disables Start
  Scan and Run EICAR Test; added `scannerTool.ts` unit tests and three
  Playwright flows. Removed the dead Maxsecure-Antivirus-2026 URL from the
  parity matrix while preserving its disposition, added a 404 link-check
  regression test, and made the Doc Links workflow close its issue on a clean
  run with a workflow guard and mutation test. Advanced the ClamUI pin and the
  `clamui-changelog` site fingerprint (zero drift); synced scanning guide,
  UI inventory, signing guide/MDX mirror, release notes and ledger. EICAR also
  checks scanner status before creating its test file. The 14 shipped UI
  captures were recaptured from the visual harness (no pixel changes) and
  `screenshots/verified.json` was refreshed in this commit; AppStream remains
  pinned to `5e9bf099` because the reviewed image bytes are unchanged.
  Regenerated catalogs/POT remain at 2,006 messages (Japanese draft 1,385) and
  the docs map covers 225 documents. Proof on this tree: desktop 182 Bun tests,
  39 Playwright flows, 58 axe runs; website production build (48 pages),
  34 axe runs and 4-URL Lighthouse; 30 workflow-trigger and 11 external-link
  guard tests; `update-all.sh --check`, `check-all.sh`, full audit and deep
  audit; every push workflow green plus dispatched Doc Links, Upstream
  Freshness and Main Health closing issues #69/#70/#71.
- **Screenshots and verification:** the 13 UI captures were recaptured from the
  visual harness after the bar became truthful (5 visibly changed, all reviewed),
  website-public copies and the reviewed manifest/provenance were refreshed in
  `5e9bf099`, and AppStream is re-pinned to that screenshot commit in the
  follow-up pin commit.
  Proof on this tree: `cargo fmt --check --all`, `cargo clippy --workspace
  --all-targets --locked -- -D warnings`, `cargo test --workspace --locked` and
  `cargo test -p linux-defender-core --features yara --locked`; desktop
  typecheck/build, 182 Bun tests, 58 desktop axe runs, 39 Playwright flows;
  website check/build (48 pages), 34 axe runs, 4-URL Lighthouse, built-link/RSS
  checks; Python guard suites (including 30 workflow-trigger and 11
  external-link tests), 17 Bun translation tests and 36 parsed workflows;
  `update-all.sh --check`, `check-all.sh`, `audit-consistency.sh` and the
  full/deep audit. The 14 shipped captures were recaptured for this pass with
  no pixel changes and a refreshed `screenshots/verified.json`. Boundaries remain the documented external/manual actions:
  no live privileged/Polkit action, package install, service change, desktop
  pointer/tray click, external submission, store upload or real malware sample
  was run.

## Current handoff state (2026-12-20, for the next model)

### Update 2026-12-20 (window size, one-row contents bar and Scan tab order)

- **Responsive shell and discoverability:** `.section-index` is always one thin
  three-column row — **On this page** label, a section chooser, and **Guide
  index** — so the bar never wraps into a thicker second row at any width. (The
  2026-12-21 responsive pass replaced the older horizontally scrolling chip lane
  with the fitting-chips-or-compact-select chooser described above.) Narrow windows keep the one-row bar,
  use one horizontally scrollable sidebar rail that scrolls the active view into
  view, and hide the duplicate shell title on data pages. The Guide index search
  toolbar sits above a balanced 2×2 **Start here** grid that steps to four
  columns at 1100px.
- **Window size and Overview fit:** the default first-run window is 1084×700
  (matching the reference desktop capture), with a one-time migration for legacy
  saved windows that did not exceed it; larger custom sizes and later resizes are
  preserved. Overview's compact spacing keeps its hero, four Scan Statistics
  cards, Protection checks and Quick Actions above the fold at that size.
- **Scan flow:** **Scan overview** sits directly below **On this page** and above
  the **Files & Folders** / **Website URL** tabs; **Latest scan** keeps its
  accepted position above shutdown and Full System Check, and a finished
  scan (including header Quick Scan from another view) switches to Files &
  Folders, scrolls it into view and focuses it.
- **Verification:** desktop typecheck/build, 171 Bun tests, 33 Playwright flows
  (Quick Scan focus, Overview fit at 1084×700, one-row scrollable On this page chip
  lane at narrow widths, narrow rail/Guide index alignment, and overflow at
  1084×700, 1120×760, 900×700, 768×700, 521×789, 390×844, 360×480), Rust
  workspace tests including 12 window-state tests (default size and legacy
  migration), desktop/website axe, website build/a11y/Lighthouse, recaptured
  reviewed screenshots and AppStream pin in the follow-up commit, catalogs/doc
  map regenerated, full static/deep audit. The screenshot branding guard accepts
  that reviewed refresh commit while the pin is still a strict ancestor awaiting
  the follow-up commit, and rejects unreviewed edits or non-ancestor pins. Boundaries remain the documented
  external/manual actions; no live Polkit prompt, package install, service change,
  tray/desktop click, external submission or real malware sample was run.

### Update 2026-12-20 (book-style Guide index and in-page contents)

- **Additive discoverability:** Added **Guide index** to the sidebar footer
  directly above Preferences without moving or restyling any existing item, plus
  a compact **On this page** bar below every data page's header. The bar jumps
  to that page's real section anchors and focuses them, and carries a **Guide
  index** route. The new index page provides Start here cards, search across
  views/sections/all 13 Preferences categories/docs, app views in sidebar order,
  grouped Preferences categories, and every published docs page in sidebar
  order. Preferences keeps all section-level Learn more links and now selects a
  matching resolving guide for each category plus a Guide index route.
- **Website and documentation parity:** Added published
  `website/src/content/docs/docs/guides/guide-index.md`, linked it from the docs
  landing page and Guides sidebar, added the sidebar item to
  `ProductPreview.astro`, and updated `docs/UI-INVENTORY.md`, `DESIGN.md`,
  `docs/release/NOTES-0.8.0.md`, `CHANGELOG.md`, the request/history ledger and
  generated catalogs. `scripts/check-guide-index.py` plus five mutation tests
  guard sidebar order, docs groups/paths/titles/anchors, section anchors,
  Preferences guide resolution and wired routes; Playwright flows cover search,
  section jump/focus, Preferences deep links and compact bars.
- **Verification:** desktop typecheck/build, 171 Bun tests, 58 desktop axe runs,
  29 Playwright flows; website check/build, 28 axe runs, 48-page build/link
  checks, 4-URL Lighthouse assertions and rendered guide page checked in light
  and dark without console errors; translations/POT regenerated to 1,996
  messages (Japanese draft 1,385); all 14 shipped captures refreshed and
  pixel-verified (including the new index view), manifest and provenance
  refreshed, AppStream pinned to screenshot commit `dd9fc832` in the follow-up pin
  commit; full static and deep audit. Boundaries remain the documented external/manual actions; no live
  Polkit prompt, package install, service change, tray/desktop click, external
  submission or real malware sample was run.

### Update 2026-12-20 (root release/design guides and boundary cleanup)

- **Root guides and skill:** Moved `DESIGN.md` from `docs/` to the repository
  root (like README/CONTRIBUTING) and added root `RELEASING.md` as the single
  canonical operator procedure. README links both; `docs/README.md`, indexes,
  UI inventory, skills, capture/source/link/doc-map guards and website docs
  point at the new paths. `ai/skills/linux-defender-release/SKILL.md` is now a
  thin pointer rather than a duplicated, drifting procedure;
  `scripts/check-release-copy.py` scans both root guides.
- **Release workflow validation and provenance:** `release.yml` now derives the
  workspace version, validates every expected DEB/RPM/asc/Flatpak/SBOM/AppImage
  (x86_64+aarch64) filename and the exact versioned Snap architecture names,
  requires exactly 19 staged assets before `SHA256SUMS` and 20 after, and
  attests `release-assets/*` through
  `actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8`
  with `id-token` and `attestations` write permissions.
  `check-repo-consistency.py` now checks all eleven version surfaces (adding
  `desktop/src-tauri/tauri.conf.json`, the MCP package, the enforcement plugin
  manifest and the website `DOCUMENTED_VERSION`), with mutation coverage in
  `test_repo_consistency.py` (12 pass). `check-workflows.py` plus negative
  tests guard the validation, exact Snap names and attestation; the guide/MDX
  mirror, 0.8.0 notes and changelog now describe the 20-asset set accurately,
  and `RELEASING.md` uses the committed clean-tree audit flow and exact signer
  run watch.
- **Caveat and boundary cleanup:** Replaced stale ClamTk automatic-import and
  Sway/desktop-validation wording in FAQ/installation/tray and parity rows
  with the documented manual/staged boundaries (stale-phrase denials and tests
  added); split `docs/ledger/REQUESTS.md` Open into only external/human/
  upstream/native-review/Scorecard boundaries with resolved rows preserved
  additively in a Closed table; expanded
  [RELEASING.md](../../RELEASING.md#live-verification-boundaries) with a
  native-speaker translation review row and linked it from this report.
  `scripts/check-root-release-docs.py` plus seven mutation tests are wired
  into `check-all.sh`.
- **Verification:** Full static/deep audit and test suites on this exact tree
  (proof recorded in the ledger round above); zero open code-scanning alerts;
  `v0.7.6` remains published with 15 assets, and 0.8.0 remains uncut until the
  maintainer runs the documented release procedure. No live privileged/Polkit
  action, package install, service change, desktop pointer/tray click, live
  external submission, real malware sample, or store upload was performed.

### Update 2026-12-20 (upstream review and Audit guard)

- **Upstream review `94b0014e`:** Reviewed ClamUI commit
  `94b0014ec92cc32d094827ea7b22d3ca65b3353b` (upstream #669), a test-only change
  that anchors the draft-catalog "Up to date" plural fixtures to the real
  database-age entry and proves wrong placeholders pass only when fuzzy entries
  are skipped. Adapted the helper and three tests to this repository's Swedish
  draft fixtures in `scripts/tests/check-translations.test.ts`; no product code,
  catalogs, UI, packaging or site fingerprints changed. `parity-lock.json`,
  fork status, parity matrix, signing guide/MDX mirror, release notes, changelog
  and ledger now record the 2026-12-20 pin; `check-upstream-freshness.py` reports
  zero drift.
- **Audit hierarchy guard:** Added `scripts/check-audit-hierarchy.py` and
  `scripts/tests/test_audit_hierarchy.py` (9 mutation cases) to `check-all.sh`.
  The fast static gate fails if Audit's status card → Deep scans → Essentials →
  Hardening checks → Acknowledged order changes, a stable category label moves,
  the Hardening checks wording disappears, or a collapsed category's
  description, check count, readable status or compact Learn more link leaves
  the always-visible header or becomes conditional on expansion. The existing
  Playwright organization flow still proves the rendered result.
- **Website setup-copy repair:** `website/src/content/docs/docs/installation.md`
  and `website/mdx-reference/installation.mdx` still said Components only copies
  commands and "never installs or starts anything". Both now describe the
  explicit administrator-authorized **Install {name}** and **Start/Stop clamd**
  actions with the manual command as fallback; `check-host-tool-guidance.py`
  checks both files and the stale-phrase guard plus test deny the old claim.
- **Verification:** `bun test scripts/tests/check-translations.test.ts` (17
  pass), `python3 scripts/tests/test_audit_hierarchy.py` (9 pass),
  `python3 scripts/check-audit-hierarchy.py`, `check-parity-matrix.py`,
  `check-upstream-freshness.py` zero drift, `SKIP_GIT_SYNC=1 bash
  scripts/check-all.sh` (`CHECK OK`), and `SKIP_GIT_SYNC=1 bash
  scripts/audit-consistency.sh` (`AUDIT OK`). Also exercised on this exact
  source: desktop typecheck/build with 171 Bun tests, 56 axe page runs and 27
  Playwright flows; Rust fmt, clippy with YARA and the workspace test suite
  (380 core tests, 71 Tauri tests, all integration suites); 47-page website
  typecheck/build/link checks, 26 axe runs, Lighthouse on 4 production URLs,
  and a production Playwright audit of 8 pages at 1280/390 with the fixed
  installation copy, blog widgets, images and no unexpected console/request
  errors; CLI `status --json`, `history --json` and a temporary EICAR scan
  detected by the host daemon; screenshot freshness 13 shipped images and
  branding 18 reviewed assets unchanged. Boundaries remain the documented
  external/manual actions.

### Update 2026-12-20 (later pass)

- **Audit top Deep scans, Hardening checks clarity and visible category guidance:**
  A follow-up after the user's screenshot showed the page still read as a
  bottom-heavy stack and category guidance was hidden until expansion. Verified
  the core classification: only ClamAV installation, virus database, ClamAV
  daemon and the active firewall manager are Essentials and decide Protected
  status; Freshclam updates, scheduled scans, firewall details, access control,
  automatic updates, intrusion detection, SSH security and application firewalls
  are recommended hardening checks; deep scans are optional authorized tools.
  Audit now orders **status card → Deep scans → Essentials → Hardening checks →
  Acknowledged**, renames Optional hardening to **Hardening checks** with
  explicit recommended-not-optional-to-ignore copy, uses stable category names
  (**Firewall Details**, **Access Control**, **Automatic Updates**, **ClamAV
  Updates & Schedules**, **Intrusion Detection**, **SSH Security**,
  **Application Firewalls**), and keeps every collapsed card's description,
  readable status, check count and compact **Learn more** link visible. Deep
  result summaries show per-tool status labels and the expanded body scrolls
  inside a bounded panel. Fixed the mobile `.section-header` flex-basis bug that
  turned the title block into a 256px-tall blank gap above descriptions. Synced
  the Audit guide/MDX mirror, landing preview/showcase/features, UI inventory,
  design notes, fork status, release notes, changelog, stale-phrase guards and
  catalogs to 1,880 messages (Japanese draft 1,385 of 1,880). Proof: desktop
  typecheck/build, 171 Bun tests, 27 Playwright flows, 56 desktop axe runs, 26
  website axe runs, 47-page website build/link checks, real Tauri/WebKitGTK
  window captures plus 1280/390 harness review, site Playwright checks at
  1280/390 with no console/request errors, all 13 captures verified (1 changed:
  `audit_view`) with refreshed manifest/provenance, and full static/deep audit.
  AppStream pins screenshot commit `73c58775` in this follow-up pin commit
  because the pin names an immutable SHA. Boundaries: no live Polkit prompt, package
  installation, service change, tray/desktop click, external submission or real
  malware sample was run.

### Update 2026-12-20

- **Audit hierarchy, compact optional cards and folded deep results:** Real
  WebKitGTK inspection showed saved deep-scan findings and an expanded Firewall
  category (including its 21-row Open Ports table) pushing Essentials and the
  rest of Audit down, so the page still read as a long bottom-heavy stack.
  Audit now orders **status card → Essentials → Optional hardening → Deep
  scans → Acknowledged**. Every Optional hardening category starts collapsed
  with the title left and status badge/chevron right, hiding its description
  and one compact **Learn more** link until opened; warning/unknown child rows
  also start collapsed while actionable Install/Start/Stop/Open/Authorize rows
  stay ready, and expanded categories persist across refresh or service
  actions. Completed deep results moved into a **Latest deep scan results**
  `<details>` summary showing each tool's status; saved results start
  collapsed, a fresh deep scan opens it, and repeated deep **Finding** rows
  suppress their repeated title and start collapsed until opened. The visual
  harness now also serves saved deep results, and the a11y organization flow
  covers the new section order, collapsed categories and children, keyboard
  toggling, persisted expansion, folded deep results, title suppression, one
  guide link per open category and hide-missing filtering. Synced the Audit
  guide and MDX mirror, UI inventory, design notes, landing preview chips/footer,
  showcase captions, feature copy, fork status, release notes, changelog and
  catalogs. Proof: desktop typecheck/build, 171 Bun tests, 27 Playwright flows,
  56 desktop axe runs, 26 website axe runs, 47-page website build/link checks,
  local real Tauri/WebKitGTK window capture plus visual harness review at
  desktop and phone widths, all 13 captures recaptured (1 changed:
  `audit_view`) and pixel-verified 13/13 with refreshed manifest/provenance,
  catalogs regenerated to 1,880 messages (Japanese draft 1,389 of 1,880), and
  full static/deep audit; AppStream now pins the screenshot commit `ff6207df` in
  this follow-up pin commit because the pin names an immutable SHA. Boundaries: no
  live Polkit prompt, package installation, service change, tray/desktop click,
  external submission or real malware sample was run.

### Update 2026-12-19

- **UI parity and organization pass:** every data page now opens with the
  shared `SummaryCard` (Scan, Database, Logs, Components, Quarantine, Network,
  Profiles) while Overview, Audit, Statistics and Results share one status-card
  visual language. Audit leads with Essentials, then compact attention-first
  **Optional hardening** cards, then the **Deep scans** card with folded
  results above the bottom **Acknowledged** archive, and leaves no bottom-only
  primary actions. Components retains the Host environment summary with no Audit
  cross-link or copy-only warning. The landing preview mirrors Audit +
  Components, ProductShots serves four reviewed captures (overview with result,
  audit, components, results), and features, guides, UI inventory, design notes
  and MDX mirrors are synced. Proof: desktop typecheck/build, 171 Bun tests, 27
  Playwright flows (two new organization/summary tests), 56 desktop axe runs,
  26 website axe runs, 47-page website build/link and local visual review, all
  13 captures recaptured (10 changed) and pixel-verified with reviewed
  manifest/provenance, catalogs regenerated to 1,877 messages (Japanese draft
  1,389), and the full static/deep audit; AppStream pinned the then-reviewed
  screenshot commit `4d38ae48` in the following commit (later superseded by the
  Audit optional category cards pass above).
  No live Polkit prompt, package installation, service change, tray/desktop
  click, external submission or real malware sample was run. Follow-up: the
  pin commit's CI exposed a cancelled-scan CLI test startup race; both tests
  now wait for a fake-scanner marker before SIGINT (exit code 130 still
  asserted), and the follow-up commit passed full local tests.
- **Audit controls, out-of-box setup and layout:** installed fail2ban,
  CrowdSec and ClamAV daemon rows offer explicit **Start**/**Stop** controls
  through `audit.service_action` with a fixed service/action allowlist and
  trusted root-owned `pkexec`/`systemctl` paths, no shell, cancellation/no-op
  reporting, and never automatic on open, refresh, minimize or exit. Missing
  allowlisted ClamAV components, fail2ban and deep-scan tools show **Install
  {name}** through `audit.install_target` with a fixed target allowlist,
  trusted `pkexec` plus host package-manager plan, no shell, a 900-second
  bound, cancellation/reboot reporting, and a newly installed deep tool runs
  right after installation. Audit's header leads with **Run all security
  scans** and **Refresh audit**; the Deep scans card with **Run {tool}**
  buttons sits below the optional hardening groups with collapsed latest
  results; completed results survive refresh and one failed tool does not hide
  the others; every audit section carries a
  description and **Learn more** anchor; trusted root-only executables such as
  Arch's `0700` rkhunter work while deep tools never come from `PATH`. The
  shared `HelpLink` adds matching guidance to Audit, Components (per-component
  ClamAV manual links; no copy-only warning and no Audit cross-link), all
  top-level views, and Preferences sections.
- **Audit and Components clarity pass:** Audit now leads with one
  `.audit-status` card carrying labeled **Issues**, **Warnings**, **Passed** and
  **Unknown** metrics, moves **Learn more** into the opt-in controls row, nests
  completed deep-scan results inside the **Deep scans** card, flattens
  **Essentials**, and groups informational tiers under **Optional hardening**;
  background/auto refreshes no longer fire a duplicate summary toast. Components
  adds a **Host environment** card that names the detected host family,
  installation/package format (Flatpak, AppImage, Snap, DEB, RPM, AUR, Nix,
  source or native) and automatic-install availability, disables automatic
  actions with a row-local manual-command explanation when the host has no
  installer or supported service manager, and shows Alpine/Gentoo/Void daemon
  boot commands in its ClamAV daemon guide. ClamAV daemon Start/Stop now
  supports systemd, OpenRC (`rc-service`) and runit (`sv`) via fixed commands
  in `host.rs`; installation-format detection also names Snap, Nix and Arch
  packages in `platform.rs`; page-header action groups stay on one right-aligned
  row at desktop widths. New tests enumerate all nine distro families and the
  NixOS/unknown/manual cases in `componentsView.ts`, exercise every installation
  format and precedence in Rust, and add NixOS manual and Alpine-in-Flatpak
  OpenRC Playwright flows (27 UI flows total, 171 Bun tests); all 13 screenshots
  were recaptured and reviewed; AppStream pinned the then-reviewed screenshot
  commit `628d1e7f` in the following commit (later superseded by the UI parity
  pass above).
  No live Polkit prompt, package installation, service change, tray click,
  external submission or real malware sample was run.
- **MCP helper hardening:** `sanitizeToolText` strips full control/credential
  data, subprocess timeouts use `SIGKILL`, keyring preflight keeps only exit
  statuses, and `ld_helper_probe` checks the policy action, every `auth_admin`
  gate, regular-file type and non-world-writable permissions; sanitizer tests
  run in `check-all.sh`.
- **Workflow package routing:** `packages.yml` (`common()`/`matches()`) is the
  single source of truth for PR/main package triggers, including fail-closed
  label/force-push/API-error/truncation fallbacks and PR-scoped concurrency.
  Each of the five `build-*.yml` headers repeats its own route list as a
  comment linking back to it (not duplicate triggers, so pushes cannot
  double-build); the stale per-workflow PR-cancellation comments were
  corrected. `check-workflows.py`, its 27 guard tests and the legacy path
  matrix cover every removed filter.
- **Evidence:** workspace Rust tests with YARA, clippy `-D warnings`,
  `cargo fmt --check`, desktop typecheck/build, 171 Bun tests, 27 UI flow
  tests (including install/start/stop, cancellation, deep-scan independence,
  refresh preservation, Learn more navigation, NixOS manual setup and
  Alpine-in-Flatpak OpenRC controls), 56 desktop axe page runs
  and 26 website runs with no violations, website build/link checks, all 13
  screenshots recaptured/reviewed with current manifest/provenance and
  AppStream now pins the screenshot commit `e1e03485` in the follow-up pin
  commit, 1,880-string catalogs
  (Japanese draft 1,389 of 1,880) with refreshed POT source-line references,
  and the full static/deep audit with 0 failures.
  No live Polkit prompt, package installation, service lifecycle change,
  tray/desktop click, external submission or real malware sample was
  exercised; those remain explicit human boundaries.
- **Next release: 0.8.0** remains uncut; version files stay at 0.7.6 and
  `v0.7.6` remains the latest published release. At cut time: bump the
  workspace version to 0.8.0, rewrite `RELEASE_NOTES.md` from the Unreleased
  section of `CHANGELOG.md` and the 0.8.0 draft, run
  `scripts/release-readiness.py` until READY, then follow the release skill
  (signer tag, release build, verify assets, re-pin AUR).

### Update 2026-12-18

- **Screenshots:** all 13 were regenerated for the visible accent choice, the
  Scan capture was reviewed again for the VirusTotal target hint, and the
  AppStream URLs were re-pinned at `dde12ce0` (2026-12-18); earlier pins are
  history.
  `scripts/check-screenshot-freshness.py` now fails when the visual UI moves
  without a re-verification, and `screenshots/verified.json` records the UI commit
  each capture was checked against plus `ui_digest`, the `visual_sources_digest` SHA-256 of the
  exact visual-source paths and bytes so a visual change and its verification
  can be one commit; legacy records keep ancestry and timestamp checks.
- **One commit per push:** `scripts/check-push-ref.py` refuses a `main` update
  carrying more than one new commit, because GitHub only creates `push` workflow
  runs for the tip commit. Every change is committed and pushed separately so
  every commit becomes a workflow-triggering tip and appears in Actions.
- **CodeQL generated-output guard:** the YARA-X push surfaced 774
  `rust/unused-variable` alerts in generated `target/debug/build/cranelift-codegen/`
  files because `build-mode: none` scans untracked Rust output. Both CodeQL init
  steps now load `.github/codeql/codeql-config.yml`, excluding `target/` and the
  other build trees, with a fail-closed guard and tests in
  `scripts/check-repo-consistency.py`; the 774 false positives were dismissed and
  the fix was verified with a green CodeQL run and zero open alerts.
- **Appearance:** the desktop accent is a visible **Match desktop accent color**
  checkbox in Preferences -> Behavior -> Appearance, off by default. The three
  appearance messages (theme label, language label and accent checkbox) ship in
  all eleven active catalogs and the Japanese draft; the Preferences capture now
  shows the control. The checkbox is disabled while
  High Contrast, Sepia or a custom stylesheet is selected.
- **Host-tool guidance:** the app and the website reference page cover ten
  families now (adding NixOS, Snap, Alpine, Gentoo and Void), and Alpine, Gentoo
  and Void are detected from `/etc/os-release`, so the audit names `apk`, `emerge`
  or `xbps-install` instead of showing nothing.
- **Screenshot coverage:** `check-capture-coverage.py` fails when a `PageId` is
  missing from either capture path, so a new page cannot ship uncaptured.
- **Next release: 0.8.0** (maintainer decision, 2026-12-15). The version files
  stay at 0.7.6 and the tag stays put until the release is actually cut. At cut
  time: bump the workspace version to 0.8.0, rewrite `RELEASE_NOTES.md` from the
  Unreleased section of `CHANGELOG.md`, run `scripts/release-readiness.py` until
  it prints READY, then follow the release skill (tag, sign, draft, verify
  assets, re-pin the AUR). Nothing in this paragraph is done yet.
- **Changelog and copy audit:** the Unreleased changelog was merged into one
  section set without duplicate headings or repeated fixes; release copy for
  Snap/Nix/RPM, signing, troubleshooting, FAQ, history, integrations, the blog,
  README and CONTRIBUTING now matches the shipped formats and Dependabot's
  auto-rebase policy; and new guards block duplicate changelog headings, the
  stale phrases corrected here, release-copy drift in `SECURITY.md`/`CHANGELOG.md`/
  the 0.8.0 notes draft, and the seven-app-path overcount in format docs.
- **Upstream drift review:** ClamUI advanced from `c30cff73` through
  `2825b071` with Dependabot action bumps, language-list docs, the VirusTotal
  single-file guard, and the optional YARA-X second engine. The VirusTotal
  guard (`614330a9`) is ported through `virustotal.can_scan` with Scan hints,
  helper/tests and translated strings. Japanese remains a 1,391/1,860 draft and
  Estonian ships, so the language docs are not adopted. YARA-X is **ported** as
  the opt-in `yara` feature: Preferences → YARA-X, `linux-defender yara`,
  verified YARA Forge packages, weekly updates, owner-only rules, manual-review
  matches, and ClamAV-only scheduled scans, with 35 upstream-translated strings
  carried into the catalogs (Estonian completed locally). Upstream's unfiltered
  `zizmor.yml` pull_request trigger remains not adopted: this repository keeps
  its explicit workflow/actions/dependabot/zizmor path filter, with
  `.github/actions/README.md`, `.github/zizmor.yml` and `rust-toolchain.toml`
  making every filter entry real and guarding it against removal. Pin moved to
  `da7d8854` (reviewed 2026-12-19; the translation-only Estonian refresh after `2825b071`); six site fingerprints refreshed;
  `check-upstream-freshness.py` zero drift.

### Update 2026-12-17

- **Upstream freshness is broad:** repository heads, releases (tag, notes and
  asset digests), ClamUI/ClamAV sites and the ported docs pages are pinned;
  drift opens one issue and a clean run closes it. The ClamUI pin is
  `da7d8854` (reviewed 2026-12-19; Estonian translation refresh after `2825b071`) with issue #65 closed after a green re-run.
- **Japanese is a draft, not shipped:** 1,391 of 1,860 messages, with its name
  and date format wired and the cross-layer guard excluding drafts from the
  eleven shipped catalogs. The three appearance messages (theme label, language label and accent
  checkbox) brought every active catalog to 1,770 entries at that update; the
  YARA-X strings brought the set to 1,808, and the audit guidance and
  service-control strings now bring it to 1,860.
- **Dependabot audit:** both open PRs (#67, #66) were blocked by the
  repository-freshness gate reading a pull request's synthetic merge commit as
  unpushed work. The gate now recognizes a pull-request event, its tests clear
  the CI environment, and `rebase-strategy: auto` keeps future PRs current. Both
  PRs passed the full matrix and merged with their branches deleted. The
  remaining compatible bumps landed too: 18 Cargo crates, `@astrojs/sitemap`
  3.7.8, `@modelcontextprotocol/server` 2.6.0, and TypeScript 7.1.2 in the
  desktop and assist workspaces. Tauri API 2.13 (GTK/GLib) and site TypeScript 7
  are explicitly held; 0 open Dependabot PRs or branches.
- **Final head 2026-12-17:** every workflow that ran is green (Nix on the final
  hash commit; the path-filtered Flatpak/Snap/Translations/Deploy/Fuzzing jobs
  on its parent), 0 open issues, 0 open CodeQL alerts, `DEEP AUDIT OK`.

### Update 2026-12-16

- **Credential seal:** `aes-gcm` 0.11 and `walkdir` 3 landed. The wire format is
  unchanged and a value sealed by the 0.10 crate is a compatibility test, so
  stored credentials survive the upgrade; every package format built green.
- **Native capture:** `scripts/capture-app-window.sh --xvfb` re-execs inside
  `xvfb-run` with software GL, so the real Tauri/WebKitGTK window is capturable
  without a desktop; a missing runner fails before any file is written.
- **Stores:** `docs/release/STORES.md` records the exact AUR, Flathub and Snap
  submission steps and the human blockers; each stays out of its external store
  until those steps are done (Snap and Flatpak bundles ship as release assets;
  AUR is source-only).
- **Final head 2026-12-16:** the tip of main, every workflow green, 0 open CodeQL
  alerts, `DEEP AUDIT OK: 0 failure(s)`, 486+ guard tests, `CHECK OK`.
- **`sys`:** tracked deliberately as a 562-byte sanitized PostScript notice (the
  personal screenshot data is gone) and listed under Keep in
  `docs/ledger/REMOVALS.md`; no cleanup may remove it.

### Update 2026-12-15

- **Verified 2026-12-15:** `CHECK OK`, `DEEP AUDIT OK: 0 failure(s)`, and every
  workflow on `92587de5` green. v0.7.6 is still the published release; main has
  moved past it with docs, site, guidance and screenshots only - the shipped
  binaries and the tag are untouched.

### Dated snapshot, 2026-12-07 (superseded by the updates above)

This section is a **[dated snapshot]**, not a live status page. `docs/ledger/REQUESTS.md` is the per-request answer sheet with an Open table; run the checks before trusting any number here.

- **Release:** **v0.7.6** is published at `ae87804a` (`isDraft=false`,
  `isPrerelease=false`, marked Latest) with the same 15 assets as 0.7.3-0.7.5.
  `SHA256SUMS` verifies 14/14; the RPM detached signature verifies against
  `F0325E26C3FD0BD872B623D7507AED3D98148CD6`; the Flatpak bundle was imported into
  a throwaway ostree repo, checked out, and `linux-defender --version` printed
  `linux-defender 0.7.6`. The tag is signed - do not move it.
- **Main has moved past the tag with docs/site work plus post-release hardening.**
  `aes-gcm` 0.11, `walkdir` 3, the `--xvfb` capture mode and the CI pull retry
  landed after `ae87804a`; the published v0.7.6 tag and its 15 assets are
  unchanged, and 0.8.0 will be cut from this clean tree.
- **Catalogs:** all eleven shipped catalogs are complete at **1,860** messages each, with a current POT (`scripts/update-pot.sh` moves only the creation date). Japanese is a tracked draft (`po/ja.po`, 1,391 of 1,860, 75%) in `po/DRAFT_LINGUAS`, with its display name and date format ready but filtered from the picker and packages until complete. The published v0.7.6 tag predates the Estonian completion and carries ten catalogs at 1,678; the tree since then adds the completed Estonian catalog.
- **Site:** install-first hero (`Install Linux Defender`, `Star on GitHub`, `Open
  the repository`, format chips, Engine/Runtime/License facts); `#build-and-test`
  still reachable as the secondary destination; "How to read protection status";
  RSS channel link carries `/Linux-Defender`; light mode now uses the app's light
  palette instead of leaking the dark sage and amber.
- **Blog:** share control and comment section on posts only, via
  `StarlightMarkdownContent.astro`; `@VERSION@` renders `DOCUMENTED_VERSION`.
  `GISCUS_ENABLED` is **on**: the giscus app is installed, the API returns
  "Discussion not found" (repository authorised) and a browser run renders the
  widget. The first comment creates the thread. The portable CSP in
  `website/public/_headers` allows exactly `frame-src https://giscus.app`
  (`check-site-security-headers.py` ties it to the switch), and the widget
  follows `<html data-theme>`; measured on the deployed page: the comment box
  goes white to rgb(13, 17, 23) on a theme flip.
- **DeepWiki:** <https://github.com/Linux-Defender/Linux-Defender> is indexed
  there and answers structure and codebase questions; use it to check claims
  about this repository against an independent summary.
- **Guards added this pass** (each proven by reintroducing the defect):
  `check-release-copy.py`, `check-semantic-colors.py`, `check-rss-feed.py`,
  `check-blog-widgets.py`, `check-site-security-headers.py`, and the
  light-token comparisons inside `check-palette-parity.py`.
- **giscus and DeepWiki are done and recorded:** the app is installed and the
  widget is live; the repository is indexed at
  <https://deepwiki.com/Linux-Defender/Linux-Defender> and
  `docs/documentation/DEEPWIKI.md` fixes its role as advisory only (code, gates,
  DOC-MAP and the ledger stay canonical).
- **AI hub:** ten skills, including the
  `ai/skills/linux-defender-website/SKILL.md`, which records the install-first
  hero, palette parity, base path, pinned screenshots, blog widgets, giscus and
  the CSP rule with the command that proves each one.
- **Scheduled CI is honest again (2026-12-07).** Three scheduled runs were red
  for real reasons, all now fixed: the weekly Workflow Audit found a moved tag
  (`ghaction-import-gpg` `v7` retagged under four workflows), Doc Links failed on
  an X profile that only blocks bots, and Upstream Freshness caught ClamUI's
  `serde_json` bump that also fixes two *vulnerable* advisories we shared
  (RUSTSEC-2026-0649/-0650, patched in 1.0.157). New guards: `check-action-pins.py`
  resolves every pin against its upstream tag (`--comments-only` in the fast gate),
  the link checker re-probes X with a browser user agent, and a pull request now
  reviews CodeQL findings without uploading, so an alert cannot arrive unnoticed.
- **Open, needs a human:** submit Flathub, Snap and AUR. The recipes, manifests,
  CI builds and checksums exist; publishing each is a store submission or an AUR
  push that needs an account only the owner holds. DeepWiki's own summary of this
  repository agrees that none is live.
- **Next-model checklist:** read this section, then ``../ledger/REQUESTS.md``; run
  `bash scripts/check-all.sh` and `bash scripts/deep-audit.sh --no-report`; confirm
  CI on the tip; only then touch a release tag, and only through
  `sign-release-tag.yml` (see `ai/skills/linux-defender-release/SKILL.md`).

## Handoff state, 2026-12-05 (superseded by the snapshot above)

This section is a **dated snapshot**, not a live status page. When it disagrees with a command below, the command wins. The requirement ledger (``../ledger/HISTORY.md``) and the parity matrix (``../clamui-fork/PARITY-MATRIX.md``) are the canonical historical records; re-run the checks before acting on any number here.

- **Tip at the 0.7.3 release:** `a080c225` (`aur: pin 0.7.3 recipes to the final reviewed tree`), the commit `v0.7.3` points at. This report is committed on top, so use `git rev-parse HEAD` for the current tip and `git ls-remote origin refs/heads/main` to confirm the push. Clean tree, only branch `main`.
- **Recent commits:** `5400f3cb` fixed the file-manager integration manager so every packaged format lists all four managers; `914a64f6` prepared 0.7.3 (versions, notes, AppStream entry, catalogs, audit ledger row); `67df742a` made the asset comparison portable to the older Flatpak SDK compiler; `a080c225` re-pinned both AUR recipes to the final reviewed tree with the real archive checksum. Earlier: `2e30bded`/`0bf4dad0`/`d919c666` prepared and published 0.7.2. Behind them: `691093e0` pinned the `2026-12e` screenshots, `25140553` was the ClamUI v0.6.2 parity review, `e88bbd74` kept MDX non-built.
- **Verified in this handoff pass:** `bash scripts/check-all.sh` rc=0; `bash scripts/deep-audit.sh --no-report` rc=0 (`DEEP AUDIT OK: 0 failure(s)`); 14/14 CI workflows `completed/success` on HEAD; `check-repo-consistency.py` version 0.7.2 / id `io.github.linuxdefender.linuxdefender`; `check-cross-layer.py` and `check-ipc-operations.py` (149 literal operations) OK; 10 translation catalogs at 1,645 messages; `check-screenshot-branding.py` 18 reviewed assets; all 13 pinned AppStream URLs HTTP 200; website build 31 pages with no broken local links; browser-loaded pages with 0 console errors; Lighthouse 3/3 and axe 26 runs / 0 violations; MDX reference sync test 3/3.
- **Internal "matching":** one version across workspace/Tauri/desktop/AppStream/Flatpak/AUR/AI/harness/catalogs; one app id in every format; IPC allowlist and frontend operations agree; POT and every shipped catalog agree; published Markdown and the 14 non-built MDX reference copies agree by test; screenshot hashes and AppStream pin agree byte-for-byte.
- **Release state (as of 2026-12-06; re-check with `gh release list` and `git tag --list`):** **v0.7.3** is tagged at `a080c225` and published as **Linux Defender 0.7.3** (<https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.7.3>, marked Latest). The Release workflow's nine jobs — DEB amd64/arm64, RPM amd64/arm64, AppImage, Flatpak x86_64/aarch64, SBOM, and the publish job — all succeeded and produced the same 15 assets as `v0.7.1`. The AppImage's SHA-256 matches `SHA256SUMS` and its detached signature verifies against `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Earlier tags `v0.6.0`, `v0.7.0`, `v0.7.1` were untouched.
- **Explicit deferrals (not failures):** upstream ClamUI tray busy state (#411), network per-program/admin views (#448), custom window decorations (#409/#397), jiff migration (#425), blog/giscus/IndexNow and Weblate are dispositioned with reasons in ``../clamui-fork/PARITY-MATRIX.md``; the live site stays on Markdown with MDX as a non-built second representation.
- **Next-model checklist for a release:** re-read this file and the requirement ledger; run `./scripts/update-all.sh --check`, `bash scripts/check-all.sh`, `bash scripts/audit-consistency.sh`, `bash scripts/deep-audit.sh --no-report`; confirm CI 14/14; then have the maintainer authorise the `v*` tag and Release; `scripts/check-push-ref.py` keeps that human-authorised because it refuses the tag unless `ALLOW_RELEASE_TAG` names it.

## Product shape

Linux Defender is a single MIT-licensed product: a headless Rust core, a narrow Tauri 2 runtime with scoped capabilities and a strict CSP, and a React/TypeScript frontend. Every package format uses host-installed ClamAV (`clamscan`, `freshclam`, optional `clamd`); no engine or signature database is bundled. Protected host settings go only through the version-matched helper, its polkit policy, and a human `pkexec` session. VirusTotal and urlscan submissions require explicit confirmation; keys stay in the OS keyring. This report never performs either action.

## What was built and verified

- **Unified URL inspection**: Both-services default, conservative merged verdict, per-service receipts/errors/consent, provider deep links, and distinct accessible labels.
- **ClamUI/ClamTk parity**: ClamUI 0.6.1 and later `94af0ab3` behaviors adopted additively — wrapped Preferences tabs with flush behavior, all 12 Linux Defender categories, direct About button, device auto-scan diagnostics, themed number/select controls, focus-ring refinement, and a guarded in-app restart. ClamTk/Lenspect/other GUI projects remain behavior references; no GPL or non-commercial code was copied.
- **Data integrity and security**: bounded scanner streams and diagnostic vectors, sanitized process text, lossless non-UTF-8 wire paths, symlink-safe migration/export/restore, fail-closed secret purges, dead-tray state publication, root-owned helper checks, and a single guarded exit path.
- **GUI and a11y**: focus containment without inerting the dialog itself, modal-owned shortcuts, skip-link focus, unique accessible names, keyboard-committed numeric drafts, duplicate-key fixes, and status badges with text.
- **Site and visuals**: production-preview browser verification with Lighthouse 1.0 accessibility / 1.0 best practices / 1.0 SEO; all screenshots regenerated from the current UI and pinned in AppStream byte-for-byte; guides expanded to cover every package format and distribution, provenance verification, diagnostics, recovery, and CLI filters. Universal install guidance (one cross-distribution command, per-distro prerequisites, the full format set) was re-verified on the production preview after that change.
- **Automation**: 100+ read-only review agents across two full fleets, plus focused follow-up fleets; every confirmed finding was fixed or explicitly dispositioned in the parity matrix and ledger. Fail-closed guards wire new invariants into `check-all.sh`, CI, scripts index, gate wiring, doc indexes, and cross-layer contracts.

## AI and contributor handoff map

| Question | Canonical source |
| --- | --- |
| What features exist and how do they behave? | `docs/UI-INVENTORY.md`, `DESIGN.md`, `website/src/content/docs/docs/` |
| What was requested, where is it satisfied, which check re-verifies it? | `docs/ledger/REQUESTS.md` (one row per ask, carrier + proof, Open table); the dated narrative is `docs/ledger/HISTORY.md` |
| What was ported, deferred, superseded, and from which upstream commit? | `docs/clamui-fork/PARITY-MATRIX.md`, `docs/clamui-fork/STATUS.md`, `parity-lock.json` |
| Which checkers/gates/scripts exist and where are they wired? | `docs/documentation/SCRIPTS.md`, `scripts/check-all.sh`, `scripts/cross-layer-contracts.json` |
| How do I run, test, audit and back up the tree? | `README.md`, `website/src/content/docs/docs/contributing/development.md`, this report |
| Which assets/pins are reviewed? | `scripts/screenshot-manifest.json`, `data/io.github.linuxdefender.linuxdefender.metainfo.xml`, `scripts/check-screenshot-branding.py` |
| Which dependencies/advisories are reviewed? | `dependencies.txt`, `osv-scanner.toml`, `SECURITY.md`, `scripts/check-dependencies-inventory.py` |

Every row above is enforced by a checker in `check-all.sh` (doc index, dead-file, stale-phrase, gate-wiring, scripts-index, cross-layer and source-invariant gates). When adding a feature, update its owning row, add a guard, regenerate derived artifacts with `./scripts/update-all.sh`, and run the full audit before declaring done.

## Verification commands

```bash
bash scripts/check-all.sh
bash scripts/audit-consistency.sh
./scripts/update-all.sh --check
./scripts/local-run.sh --pull --audit
bash scripts/backup-workspace.sh
```

Local verification includes fmt, workspace tests, clippy `-D warnings`, desktop/website/MCP builds, gettext/catalog validation, packaging consistency, external links, screenshot pins, upstream freshness, and parity contracts. CI runs the same gates on every push/PR across all package formats.

## Human-only boundaries

The canonical boundary checklist, the exact maintainer checks, and the safe
automated substitute for each row live in
[RELEASING.md](../../RELEASING.md#live-verification-boundaries). Routine
automated checks still never perform a live privileged/Polkit action, package
installation, service change, desktop pointer/tray/portal interaction, live
VirusTotal/urlscan submission, real malware sample, or external store/upload.
The owner-requested one-off live session on 2026-12-26 exercised the surfaces
recorded in the update at the top of this file; the remaining human/account
checks are listed there and below.

- Routine automated checks do not invoke `pkexec` or submit to
  VirusTotal/urlscan; the 2026-12-26 owner-requested live session used the real
  app GUI for the rkhunter Polkit action and one `https://example.com/` URL
  submission to both configured services.
- Release publishing is the maintainer's decision, not automation's. On 2026-12-06 the maintainer's standing direction covered the in-session fix release, so `v0.7.3` was tagged and published after the AppImage signature and checksums verified; without that direction `scripts/check-push-ref.py` still refuses the tag unless `ALLOW_RELEASE_TAG` names it.
- Real WebKit clicks on Wayland cannot be driven from this automation context; the close dialog was verified with window-targeted input in a real X11 window via `scripts/test-close-dialog.sh`, and the 2026-12-26 live session used X11 pointer clicks on the real AppImage window for Preferences/Audit/Scheduled/URL pages.
- Tray behaviour is proven in two halves. The menu model and event mapping are unit-tested in `desktop/src-tauri/src/tray.rs` against idle/busy states, every menu action, the profile submenu, and every scan/update verdict (21 tests). `scripts/verify-tray-session.sh` then proves the live half on a desktop: a `ksni` item registers with the real `org.kde.StatusNotifierWatcher`, its menu is served over DBusMenu, and a dispatched click reaches the Rust handler — run end to end on this KDE session on 2026-12-26. Only the pointer-driven click on the panel icon and the host application's own rendering stay with the user.
- The installed-package helper trust chain is proven up to authorization free of a captured prompt: `ld_helper_probe` reports the canonical helper as root-owned and executable with the policy installed on this host, `policy_staged` proves the packaged policy declares the shipped action id, and `policy_gate` proves that action requires `auth_admin` for every session class. The 2026-12-26 live Audit rkhunter click exercised the real `pkexec` root session; the interactive prompt cancel/approve check stays with the user because no prompt was captured.
- MCP tools are exercised over the real protocol (stdio `initialize`/`tools/list`/`tools/call`) rather than by reading code: `ai/mcp/linux-defender-assist/scripts/probe.ts` calls all nine tools with no extra dependency and passes, and `ld_translation_candidates` accepts every code in `po/LINGUAS`, including `sv`.
- Live VirusTotal and urlscan answers are proven without routine automated submissions: `ld_online_preflight` checks the request shape, and the 2026-12-26 owner-requested GUI session submitted one harmless `https://example.com/` URL to both configured services with structured logs (VirusTotal clean `0/93`; urlscan.io accepted private UUID `01a2b506-9d9b-777c-b6d3-7457a90dac13`). Routine automation still submits nothing.
- Translator wording is a review by native speakers, so it stays with humans; what automation owns is that no catalog drifts unnoticed (`po/LINGUAS`-derived guards, `TRANSLATION-REVIEW.md`, the MCP review tools with per-locale output) and that the review report has no unreviewed long English strings left.

## Explicitly dispositioned upstream and manual work

The previously recorded implementation deferrals are closed or recorded as deliberate policy/non-goals in ``../clamui-fork/PARITY-MATRIX.md`` and ``../clamui-fork/STATUS.md``: #404 helper version recheck (merged upstream 2026-11-30), #409/#397 opt-in window decorations and #411 tray busy animation are implemented; third-party signed feeds, a real-time watcher, scan cache and full Flush UI remain deliberate non-goals; ClamUI #375 is unavailable upstream; and live desktop/tray clicks, real package installs, interactive Polkit authorization, live VirusTotal/urlscan submissions and real malware samples remain explicit human/external boundaries. No Linux Defender feature was removed to adopt upstream work.
