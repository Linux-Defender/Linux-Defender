# ClamUI Fork — Status

Written so a successor can continue without loss.

## Completed

| Work | Detail |
|---|---|
| **Rust core port** (audit refactor) | `crates/linux-defender-core/src/audit.rs`, `audit/firewall.rs`, `audit/opensnitch.rs`, `audit/acknowledgements.rs`, `audit/tests.rs`, `scanner/host_count.rs` — from upstream `clamui-core/`. `network.rs` `listener_snapshot*` ported. `privileged.rs` helper install via pkexec + ancestor-chain local-tool validation. |
| **Snap runtime support** | `common.rs` `is_snap()`/`snap_root()`/`without_snap_entries()` + host-command snap-variable stripping; `scheduler.rs` `is_snap_scheduled_scan_command`/`snap_launcher_command`; `runtime.rs` `open_with_desktop` snap xdg-open routing; `tests/snap.rs`; `.github/workflows/build-snap.yml`; `snap/local/linux-defender-launch`. |
| **Config elevation probe** | `config.rs` `config.needs_elevation` dispatch action (`needs_elevation_check`) matching upstream. |
| **Stability** | `host_probe.rs` `reap_limited_child()` — off-thread child reaping so a stuck host command never blocks the request thread. |
| **Desktop port** | `accent_color.rs`, `clipboard.rs` (GTK), `Dashboard`/`ScanOverview` superseded by LD's `Overview`; modules `accentColor.ts`, `configAuthorize.ts`, `configDraft.ts`, `initialMountedPages.ts`, `pageId.ts`, `pathList.ts`, `savePlan.ts`, `ScanProgressPanel.tsx` — all wired; tests in `desktop/tests/`. |
| **Desktop wiring** | `main.rs`, `runtime.rs` (accent + clipboard + snap opener + guarded app_restart), `model.rs` (`StartupState.accent`), `Cargo.toml` deps. |
| **Packaging/distro** | `snap/`, `icons/`, `scripts/install-nemo-actions.sh`, `data/` desktop, AppStream, Nautilus and PolicyKit files, screenshots, `.github/FUNDING.yml`, `build-snap.yml`, `flathub/cargo-sources.json` refreshed for cookie 0.18.3. |
| **Translations** | POT regenerated; every shipped catalog merged with all source messages and passing `check-translations.sh`, `msgcmp`, `msgfmt -c`, `update-pot.sh --check`. All eleven shipped catalogs carry the 1,996 source entries. Japanese is a draft (`po/ja.po`, 1,385 of 1,996, 69%) listed in `po/LINGUAS` and `po/DRAFT_LINGUAS`, with its picker name and date format already wired but filtered from the picker and packages until complete. Human review of remaining identical-English candidates is recorded in `po/TRANSLATION-REVIEW.md`. |
| **Upstream freshness** | The weekly check pins each reviewed repository head, its latest release tag and a digest of the notes/assets, the ClamUI site/docs/sitemap and ClamAV site as readable-text fingerprints, and the ClamAV engine release. Drift and fetch errors open one issue, the run fails, and a clean run closes it. See `docs/upstream/FRESHNESS.md`. |
| **Upstream port 4be06d1c** | Dependencies refreshed from `cb21471d`; Quit and old-item delete confirmations documented from `fdbdf921`, with the close path now staying open when a cancelled scan does not stop in five seconds; Japanese draft plus locale-aware statistics dates and totals from `4be06d1c`, pinned and tested. |
| **Upstream review 94b0014e** | One test-only commit after `da7d8854` reviewed: `94b0014ec92cc32d094827ea7b22d3ca65b3353b` (upstream #669) hardens the draft-catalog translation tests by rewriting the real database-age "Up to date" plural entry through an anchored helper, asserting wrong placeholders pass only because fuzzy entries do not compile, and covering a blank line after flags. **Adapted** to this repository's Swedish draft fixtures (`setUpToDate` + `makeDraft` + `setFirstPlural`) in `scripts/tests/check-translations.test.ts`; no product code, UI, catalog, packaging or site-fingerprint changes. Pin advanced in `parity-lock.json` (reviewed 2026-12-20), zero drift. |
| **Upstream review da7d8854** | One translation-only commit after `2825b071` reviewed: `da7d8854700c129a6b0f60008cac7c5491c80139` (upstream #667, Estonian Weblate refresh) filled in and corrected 26 Estonian entries, including singular/plural database-age strings and labels for Contributors, Paths, Debug, Phishing and General. **Synced** into `po/et.po` (1,849/1,849 active strings); no code, UI, packaging or site-fingerprint changes. Pin advanced in `parity-lock.json` (reviewed 2026-12-19), zero drift. |
| **Upstream review 2825b071** | Four commits after `c30cff73` reviewed: `6d2b8200` Dependabot action bumps (CI-only); `f7a2c7d7` language-list docs (not adopted: Japanese remains a 1,395/1,849 draft and Estonian ships); `614330a9` VirusTotal single-file guard (**ported** as `virustotal.can_scan` plus `virusTotalActionState` and Scan hints/tests); `2825b071` optional YARA-X second engine (**ported**). Upstream's unfiltered zizmor pull_request trigger remains not adopted; explicit path filters with real backing files and the workflow guard stay. Pin advanced in `parity-lock.json` (reviewed 2026-12-18), zero drift. |
| **YARA-X (ported)** | Upstream #655 adds optional YARA-X with downloadable YARA Forge packages. Ported opt-in as the `yara` Cargo feature (enabled by the desktop app; separate package builds leave it out of the scheduled-scan helper and scheduled scans skip YARA-X at runtime): YARA Forge `core`/`extended`/`full` packages verified by published SHA-256, weekly checks, owner-only rules and compiled data, per-rule compile skips, Preferences → YARA-X, scan progress, **Rule match (YARA)** results, manual quarantine only (never device/CLI auto-quarantine or **Quarantine All**), explicit ClamAV-only scheduled scans, and `linux-defender yara status|update|scan`. Existing local `.yar`/`.yara` rules through ClamAV remain separate and unchanged. 35 upstream translations are ported into shipped catalogs and Japanese, with Estonian completed locally; the new YARA guide and all affected docs are linked and checked. |
| **Docs** | This folder (README, STATUS, PARITY-MATRIX, REBRAND), `docs/upstream/` (REPOSITORIES inventory), `docs/release/` (readiness and notes), `docs/ledger/` (proof), `docs/documentation/`, `docs/README.md`, `docs/translations/`, `po/MISSING_TRANSLATIONS.txt`. |
| **Packaging matrix** | All seven formats are checked together by `scripts/check-packaging-consistency.py` (version, rebranded app id, workflow, README badge, helper path, host-ClamAV boundary, release asset patterns): DEB (app + helper), RPM (helper), AppImage, Flatpak, Snap, AUR (app + helper), and Nix (flake package, NixOS module, Home Manager module, NixOS VM test, kept in agreement with the core by `scripts/check-nix-packaging.py`). Host-tool component guides are aligned between app and website and checked against the reviewed upstream snapshot by `scripts/check-host-tool-guidance.py`; `Build AUR` is a standalone peer of `Build Snap`/`Build Debian Package`; `Packages` gates the five package-workflow builds on pull requests and pushes to main by changed package inputs or the `build-packages` label (fail-closed on API/truncation/force-push/empty diffs; `packages.yml` has no path filter of its own so the changes job can decide), while `Build All Packages` calls the six native build workflows plus `Nix`, which also runs on its own, `check-integration-parity.py` verifies format-correct launcher variants, and `Packaging Sync` runs weekly. AppImage builds natively for x86_64 and aarch64 (no cross-compilation), with pinned appimagetool/runtime and per-architecture signatures; `v0.7.6` published the x86_64 image, and the current release workflow ships both AppImage architectures plus both classic Snap packages in its validated 20-asset set (`RELEASING.md`). None of the formats bundle an engine or signature database. |
| **Arch/AUR + Sway support** | `aur/PKGBUILD` + `aur/linux-defender-privileged-helper/PKGBUILD` + generated `.SRCINFO` build the Rust/Tauri app, scheduled-scan CLI, and version-matched root-owned helper from one pinned source commit; rebranded assets and all eleven translated gettext catalogs installed; host ClamAV/database never bundled; Sway/wlroots tray and portal `optdepends` documented in the installation and tray guides; `scripts/check-packaging-consistency.py` enforces all seven formats in `check-all.sh`; reference `Estemobs/aur-clamui` reviewed and independently reimplemented, not copied. Not published to the AUR (external account step in `docs/ledger/REQUESTS.md`), and an initial Sway/CachyOS launch, SNI icon, and grim capture pass is recorded; live pointer/tray interaction remains the documented human boundary in `RELEASING.md#live-verification-boundaries`. |
| **Agent tooling** | `linux-defender-parity` + `linux-defender-integrations` skills; `scripts/check-all.sh` single source of truth for static checks and `scripts/audit-consistency.sh` full audit; pre-commit/pre-push hooks and `.github/workflows/consistency.yml` enforce them; `scripts/cross-layer-contracts.json` + `check-cross-layer.py` enforce feature parity across layers; `check-repo-consistency.py` enforces version/app-id/inventory agreement; `check-signatures.py` + `check-signature-feeds.py` and the `Signature Database` workflow verify host database, EICAR, and the product-default URLhaus feed (key redacted, nothing bundled); `ai/AI-ENFORCEMENT.md` injected via the Claude Code settings hooks, with git hooks and CI as the tool-neutral path shared by Claude Code and DeepAI Code; `Upstream Freshness` workflow auto-detects skill drift; imported skills locally adapted; PR-triggered workflows cancel superseded runs per PR (upstream ClamUI #363 behavior, enforced by `check-workflows.py`); `AGENTS.md` and `CLAUDE.md` stay at the root; all other AI content lives in the `ai/` hub with thin Claude Code and DeepAI Code links. |
| **Hardening closing pass (2026-12-18)** | Closed the recorded implementation deferrals: updater service-confirmation marker + cancellation tests and custom-feed secret-safe diagnostics (#427/#458); helper version mismatch detection and post-save recheck with translated Update Helper dialog (#404); root-fd `openat`/`O_NOFOLLOW` staging verification; `urlscan.cancel` with cancellation/SSRF resolution guards; bounded descendant-safe host/audit command pipes; crontab non-UTF-8 refusal; openSUSE `os-update.timer` and both reboot-needed markers; `atomic_write` safe parent walking; registered-secret redaction for bare tokens; changed-value config validation; tray SNI label sanitization; release tag preflight before signed builds. |
| **CI and packaging closure (2026-12-18)** | Ported upstream `packages.yml` gating for the five package builds (PR label/changed-file/fail-closed comparison, no path filter on the dispatcher), keeping reusable `workflow_call`/`workflow_dispatch` builds and Flatpak/Snap tag triggers; 36 workflows badged and consistent; Playwright desktop UI flows wired into `a11y-desktop.yml`; Packages badge and watcher docs updated. |
| **Validation** | `cargo fmt/clippy/test`, `bun check/build/test`, and `bash scripts/audit-consistency.sh` pass. Historical counts and environment-dependent helper/CLI failures are recorded in `docs/ledger/HISTORY.md`; they are not re-claimed as passing here. |
| **Audit guidance, service controls and helper hardening (2026-12-19)** | `crates/linux-defender-core/src/audit/services.rs`, `crates/linux-defender-core/src/audit.rs`, `crates/linux-defender-core/src/{privileged,updater}.rs`, `desktop/src/HelpLink.tsx`, `desktop/src/auditView.ts`, `desktop/src/pages/`, `desktop/a11y/{mock-ipc.ts,flows.mjs}`, `scripts/cross-layer-contracts.json`, `po/`, website guides; explicit authorized Start/Stop for fail2ban/CrowdSec (fixed allowlist, trusted pkexec/systemctl, no shell, never lifecycle-managed), Learn more guidance across Audit, Components and all main views, deep-scan refresh preservation and tool-failure independence, root-only rkhunter trust, and trusted privileged updater paths. |
| **UI parity and organization pass (2026-12-19)** | `desktop/src/SummaryCard.tsx`, `desktop/src/pages/{Overview,Scan,Database,Logs,Components,Quarantine,Statistics,Network,Profiles,Audit}.tsx`, `desktop/src/styles.css`, `desktop/visual-harness.html`, `desktop/a11y/{mock-ipc.ts,flows.mjs}`, `website/src/components/{ProductPreview,ProductShots}.astro`, `website/src/content/features.ts`, website Audit/Settings guides and MDX mirrors, `docs/{UI-INVENTORY,DESIGN,translations/README}.md`, catalogs, screenshots, manifest and provenance. Added the shared `SummaryCard` to every data page (Scan, Database, Logs, Components, Quarantine, Network, Profiles), unified Overview/Audit/Statistics/Results on `.page-status`, moved Audit's informational **Optional hardening** group above the bottom **Acknowledged** archive with **Learn more** guidance, and synced the landing-page preview, four-shot showcase and guides to the desktop UI. Added two Playwright organization/summary flows (27 total) and refreshed all 13 captures (10 changed). |
| **Audit setup actions and layout repair (2026-12-19)** | `crates/linux-defender-core/src/audit/packages.rs`, `audit/services.rs`, `audit.rs`, `host.rs` install plans; `desktop/src/pages/{Audit,Components}.tsx`, `desktop/src/styles.css`, runtime allowlist, a11y mocks/flows, tests, cross-layer contracts, `po/`, UI inventory and website guides. Added explicit administrator-authorized **Install {name}** for missing allowlisted security tools and ClamAV components, extended Start/Stop to the ClamAV daemon, moved the primary **Run all security scans** action to the Audit header with a top Deep scans launcher and individual **Run {tool}** buttons, removed the Components-to-Audit cross-link and copy-only warning, and kept all actions opt-in with no lifecycle auto-start/stop. |
| **Audit top Deep scans, Hardening checks clarity and visible category guidance (2026-12-20)** | `desktop/src/pages/Audit.tsx`, `desktop/src/styles.css`, `desktop/a11y/flows.mjs`, website Audit guide + MDX mirror, `website/src/components/{ProductPreview,ProductShots}.astro`, `website/src/content/features.ts`, `docs/{UI-INVENTORY,DESIGN,translations/README,clamui-fork/STATUS,release/{READINESS,NOTES-0.8.0}}.md`, `po/`, `screenshots/`, `scripts/screenshot-manifest.json`, `screenshots/verified.json`, `CHANGELOG.md`, `scripts/{check-stale-phrases.py,tests/test_stale_phrases.py}`. Moved **Deep scans** directly below the status card (above Essentials), renamed the misleading **Optional hardening** group to **Hardening checks** with explicit "recommended, never changes Protected status" copy, made category names stable and specific (Firewall Details, Access Control, Automatic Updates, ClamAV Updates & Schedules, Intrusion Detection, SSH Security, Application Firewalls), and kept every collapsed category's scope description, status label, check count, and compact Learn more link visible. Deep result summaries now show readable per-tool status labels and the open results body is bounded/scrollable; Essentials names the four Protected checks. Synced site/docs/help/catalogs/screenshot/provenance; AppStream pinned to screenshot commit `73c58775` in the follow-up pin commit; proof recorded in the ledger row. |
| **Audit hierarchy, compact optional cards and folded deep results (2026-12-20)** | `desktop/src/pages/Audit.tsx`, `desktop/src/styles.css`, `desktop/visual-harness.html`, `desktop/a11y/flows.mjs`, website Audit guide + MDX mirror, `website/src/components/{ProductPreview,ProductShots}.astro`, `website/src/content/features.ts`, `docs/{UI-INVENTORY,DESIGN}.md`, catalogs, screenshots, manifest and provenance. Audit now orders status → Essentials → Optional hardening → Deep scans → Acknowledged. Optional hardening categories all start collapsed (title left, status badge + chevron right, description and compact Learn more only when opened), warning/unknown child rows stay folded and expanded categories persist across refresh/service actions. Completed deep results live in a **Latest deep scan results** disclosure that starts collapsed, opens after a fresh deep scan, and collapses repeated Finding rows with titles suppressed so saved rootkit output cannot push checks down. Proof: desktop typecheck/build, Bun tests, 27 Playwright flows, desktop axe, website build/axe, local real WebKitGTK window capture and site review, recaptured screenshots/manifest/provenance, and full static/deep audit; AppStream pinned to screenshot commit `ff6207df` in this follow-up pin commit. |
| **Audit optional category cards (2026-12-20)** — superseded by **Audit hierarchy, compact optional cards and folded deep results** above | `desktop/src/pages/Audit.tsx`, `desktop/src/styles.css`, `desktop/visual-harness.html`, `desktop/a11y/{mock-ipc.ts,flows.mjs}`, `website/src/components/{ProductPreview,ProductShots}.astro`, `website/src/content/features.ts`, website Audit guide + MDX mirror, `docs/{UI-INVENTORY,DESIGN}.md`, catalogs, screenshots, manifest and provenance. Optional hardening categories became compact expandable cards sorted attention-first (fail/warning/unknown/checking/pass/skipped) with one header description, one compact **Learn more** link, an `aria-expanded` title toggle, and repeated single-check titles suppressed. Attention/actionable cards open by default; pass/skipped cards start collapsed with their body hidden in the DOM for `aria-controls`. Added **Learn more** to Essentials and pointed the Optional hardening wrapper at its new guide anchors; synced the landing preview chips/footer, showcase captions and guide, and aligned the harness/a11y firewall mock with the core essential active-firewall row. |
| **Book-style Guide index and in-page contents (2026-12-20)** | `desktop/src/{App.tsx,pageId.ts,Icon.tsx,appIndex.ts,SectionIndex.tsx,styles.css}`, `desktop/src/pages/{Index,Preferences,Overview,Scan,Database,Logs,Components,Quarantine,Statistics,Audit,Network,Profiles,Results}.tsx`, `desktop/a11y/{axe.mjs,flows.mjs}`, `scripts/{check-guide-index.py,tests/test_guide_index.py,check-all.sh,check-screenshot-freshness.py,capture-screenshots.mjs,capture-browser.mjs,nothing-lost.json,screenshot-manifest.json}`, website `guide-index.md` + sidebar/preview, docs, `po/`, screenshots, manifest and provenance. Added **Guide index** in the sidebar footer directly above Preferences (no existing item moved) with a searchable book-style map of all 12 app views, 54 jump targets, all 13 Preferences categories, and every published docs page in sidebar order, plus a compact **On this page** bar on all 11 data pages that scrolls to and focuses real anchors (retrying async targets) and a **Guide index** route. Preferences selects a resolving **Learn more** guide for each category and offers Guide index; added the published guide and site navigation sync. Guarded by `check-guide-index.py` + 5 mutation tests, 2 new Playwright flows (29 total), updated axe lists (58 desktop / 28 website runs), 14 recaptured/reviewed captures including `index_view`, and catalogs regenerated to 1,996 messages. AppStream pinned to screenshot commit `dd9fc832` in the follow-up pin commit. |
| **Responsive rail, On this page alignment, Scan focus and default-window fit (2026-12-20)** | `desktop/src/{SectionIndex.tsx,App.tsx,styles.css}`, `desktop/src/pages/{Scan.tsx,Index.tsx}`, `desktop/src-tauri/src/window_state.rs`, `desktop/a11y/flows.mjs`, `desktop/visual-harness.html`, `scripts/{check-guide-index,check-scan-layout,check-layout-fit}.py` with mutation tests, `DESIGN.md`, `docs/UI-INVENTORY.md`, release notes/readiness, this table, website guides. Grouped On this page label + Guide index in `.section-index-head`, made the narrow sidebar one scrollable rail that keeps the active view visible, hid the duplicate shell title on narrow data pages, moved Scan overview directly under the Files/Website tabs, kept Latest scan in place while focusing/scrolling it after a scan and switching to Files & Folders for Quick Scan, moved Guide index search above a 2×2 Start here grid (four across at 1100px), and raised the default first-run window to 1120×760 so Overview fits all five blocks. New Playwright flows cover Quick Scan focus, Overview fit, narrow alignment/active-rail flow and six-width overflow; proof in the ledger round. |
| **Root release/design guides and boundary synchronization (2026-12-20)** | `RELEASING.md` at the repository root (canonical 20-asset release procedure, signer `GITHUB_TOKEN` dispatch rule, live verification boundaries, stop conditions), `DESIGN.md` moved from `docs/`, release skill reduced to a pointer, README/docs links and release-copy guard updated, `release.yml` validates the 20-asset set and emits build provenance attestations, stale validation wording replaced by documented human boundaries, `docs/ledger/REQUESTS.md` Open split into only external/human/upstream boundaries with closed evidence preserved, and `scripts/check-root-release-docs.py` + tests wired into `check-all.sh`. |

## Remaining boundaries (no open implementation deferral)

Every safely actionable item from the recorded deferral list is implemented and
covered by tests in this tree: daemon thread-pool scanning (#225 sharding),
urlscan cancellation, quarantine cleanup throttling and unmounted-volume safety,
openSUSE `os-update.timer` and reboot markers, protected-save helper version
recheck (#404), FreshClam service-update verification (#427/#458), staging
root-fd TOCTOU closure, CSP (`style-src 'self'` with CSSOM custom styles),
performance items (coalesced desktop progress, bounded log/database work,
incremental configuration loading), tray label sanitization, and the workflow
gating port. What remains is deliberately not local implementation work:

- **External/manual boundaries:** live desktop pointer/tray rendering, actual
  package installation through a desktop Polkit prompt, live VirusTotal/urlscan
  submissions, real malware samples, live external stores (Flathub/Snap Store/AUR),
  native-speaker translation review, and repository settings/accounts held by the
  owner. The exact checks and automated substitutes are in
  [RELEASING.md](../../RELEASING.md#live-verification-boundaries).
- **Upstream-unavailable or policy non-goals:** ClamUI #375 has no upstream code;
  package-level `Replaces`/`Conflicts` for pre-rename packages are declined to
  avoid removing an installed upstream app without consent; upstream
  contributor-only CI policies (CODEOWNERS, cargo-mutants, DCO/title gates) are
  not copied; upstream branding/demo scaffolding and cosmetically superseded
  pages are not used.
- **Desktop-API limits:** `open_path` revalidates immediately before opening but
  a portal/fd-based opener does not exist uniformly; host-specific
  systemd/cron directory layouts stay a per-distro policy boundary.

## Prior deferral closure notes

Porting status for previously deferred upstream work is now closed; the notes
below keep the historical detail and what was intentionally not adopted.

`crates/linux-defender-core/src/scanner.rs`: upstream's concurrent daemon scan
sharding (`run_daemon_file_lists`, `daemon_worker_count`,
`merge_daemon_worker_outputs`, cumulative `ProgressReporter` fields) is **now
ported** (see `#225` in `PARITY-MATRIX.md`). `daemon_worker_count` and
`shard_paths` are upstream's algorithm; the runner reuses LD's own
`run_daemon_phase` so detection parsing, truncation limits and cancelled-scan
semantics are unchanged, each shard keeps its own process group so cancel stops
every worker, and per-shard progress folds into one counter under a lock instead
of upstream's cumulative reporter. Unit tests cover the worker-count curve and
that sharding never loses or duplicates a path. Measured on 400 fresh 200 KB
files: 29.9 s single-process vs 4.3 s sharded, with EICAR still detected.

Also intentionally not ported: cosmetic `desktop/src/assets/linux-defender-logo.svg`
(LD uses the shield icon in `App.tsx`), and `docs/issue-325-screenshots/*` (upstream
issue-specific screenshots).

From the unmaintained ClamTk companion plugins
(`clamtk-gnome`, `clamtk-kde`, `nemo-sendto-clamtk`, `thunar-sendto-clamtk`), the
portable behaviors are already present or adopted independently: multi-target
`%F` pass-through, list-form launching without a shell, and full-file-type KDE
service-menu MIME coverage. **Deliberately not adopted:** the Nautilus
folder-background “Scan directory for threats...” item (it needs a
`nautilus-python` extension, conflicting with the no-Python-runtime rule), the
~50 translated desktop-file labels in each action file (new IDs require POT +
11-catalog parity), and Thunar `TryExec`/`StartupNotify` metadata (native and
Flatpak assets must remain launcher-aligned). These are recorded, not forgotten,
in `docs/clamui-fork/PARITY-MATRIX.md`.

Upstream's autosave/batched "Flush" flow is now ported additively: `PreferencesHandle.flush("direct" | "full")` writes non-privileged edits on section exit and batches pending privileged edits when Preferences closes or the app quits, while the explicit **Save & Apply** button and **Save** category remain. Shared helpers `savePlan.ts` (`pendingProposals`) and `configDraft.ts` supply proposal and dirty detection.

`Dashboard.tsx`, `pages/ScanOverview.tsx` and `scanHistory.ts` were **removed**:
upstream's Dashboard is a thin wrapper around `ScanOverview`, but Linux Defender
has an independent, richer `pages/Overview.tsx` that serves the same role with
its own history handling. Nothing referenced them; their tests covered only the
removed helper. Superseded, not lost.

## Docs adopted from upstream (rebranded)

- `AGENTS.md`: "Security first" (least privilege, CSP/navigation, IPC trust
  boundary, scoped native access, isolation), "Native commands and state", and
  "Release builds and dependency hygiene" sections.
- `CONTRIBUTING.md`: git-hooks install step (`./scripts/hooks/install-hooks.sh`).
- `.github/workflows/auto-assign.yml` from the Linux-Guardians org demo repo.
- `README.md`: CI status badges (org demo pattern), adapted to our workflows.

The demo repo's `package.json`/`index.html`/demo `README.md` were
reviewed and intentionally not copied: they are demo scaffolding, redundant with
our real manifests/site link checker, or would duplicate our project README.

## Compatibility contracts (kept deliberately, per AGENTS.md)

Legacy identifiers — `clamui-apply-preferences`, `clamui-scheduled-scan`,
`~/.config/clamui`, `~/.cache/clamui/privileged-staging`, `clamui.log*`, the
`clamui` Nautilus-script fallback, `uninstall.sh` pre-rename cleanup, and
`Scheduler` cron markers — are retained only as compatibility/migration
contracts with dedicated tests. Do not "rebrand" these.

## Notes for the next model

- All catalog checks pass; `./scripts/check-translations.sh` is the gate.
- The former `/tmp/translations.json` backup was consumed; German translations live in `po/de.po`.
- Hand-rolled PO editors are unreliable; prefer `polib` or the documented recipe.
- CI: all workflows green; keep it that way by running `cargo fmt --check`,
  `cargo clippy -- -D warnings`, `cargo test`, `bun check/build/test`, and the
  i18n scripts before committing.
