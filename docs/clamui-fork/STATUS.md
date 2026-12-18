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
| **Translations** | POT regenerated; every shipped catalog merged with all source messages and passing `check-translations.sh`, `msgcmp`, `msgfmt -c`, `update-pot.sh --check`. All eleven shipped catalogs carry the 1,805 source entries. Japanese is a draft (`po/ja.po`, 1,351 of 1,805, 75%) listed in `po/LINGUAS` and `po/DRAFT_LINGUAS`, with its picker name and date format already wired but filtered from the picker and packages until complete. Human review of remaining identical-English candidates is recorded in `po/TRANSLATION-REVIEW.md`. |
| **Upstream freshness** | The weekly check pins each reviewed repository head, its latest release tag and a digest of the notes/assets, the ClamUI site/docs/sitemap and ClamAV site as readable-text fingerprints, and the ClamAV engine release. Drift and fetch errors open one issue, the run fails, and a clean run closes it. See `docs/upstream/FRESHNESS.md`. |
| **Upstream port 4be06d1c** | Dependencies refreshed from `cb21471d`; Quit and old-item delete confirmations documented from `fdbdf921`, with the close path now staying open when a cancelled scan does not stop in five seconds; Japanese draft plus locale-aware statistics dates and totals from `4be06d1c`, pinned and tested. |
| **Upstream review 2825b071** | Four commits after `c30cff73` reviewed: `6d2b8200` Dependabot action bumps (CI-only); `f7a2c7d7` language-list docs (not adopted: Japanese remains a 1,351/1,805 draft and Estonian ships); `614330a9` VirusTotal single-file guard (**ported** as `virustotal.can_scan` plus `virusTotalActionState` and Scan hints/tests); `2825b071` optional YARA-X second engine (**ported**). Upstream's unfiltered zizmor pull_request trigger remains not adopted; explicit path filters with real backing files and the workflow guard stay. Pin advanced in `parity-lock.json` (reviewed 2026-12-18), zero drift. |
| **YARA-X (ported)** | Upstream #655 adds optional YARA-X with downloadable YARA Forge packages. Ported opt-in as the `yara` Cargo feature (enabled by the desktop app; separate package builds leave it out of the scheduled-scan helper and scheduled scans skip YARA-X at runtime): YARA Forge `core`/`extended`/`full` packages verified by published SHA-256, weekly checks, owner-only rules and compiled data, per-rule compile skips, Preferences → YARA-X, scan progress, **Rule match (YARA)** results, manual quarantine only (never device/CLI auto-quarantine or **Quarantine All**), explicit ClamAV-only scheduled scans, and `linux-defender yara status|update|scan`. Existing local `.yar`/`.yara` rules through ClamAV remain separate and unchanged. 35 upstream translations are ported into shipped catalogs and Japanese, with Estonian completed locally; the new YARA guide and all affected docs are linked and checked. |
| **Docs** | This folder (README, STATUS, PARITY-MATRIX, REBRAND), `docs/upstream/` (REPOSITORIES inventory), `docs/release/` (readiness and notes), `docs/ledger/` (proof), `docs/documentation/`, `docs/README.md`, `docs/translations/`, `po/MISSING_TRANSLATIONS.txt`. |
| **Packaging matrix** | All seven formats are checked together by `scripts/check-packaging-consistency.py` (version, rebranded app id, workflow, README badge, helper path, host-ClamAV boundary, release asset patterns): DEB (app + helper), RPM (helper), AppImage, Flatpak, Snap, AUR (app + helper), and Nix (flake package, NixOS module, Home Manager module, NixOS VM test, kept in agreement with the core by `scripts/check-nix-packaging.py`). Host-tool component guides are aligned between app and website and checked against the reviewed upstream snapshot by `scripts/check-host-tool-guidance.py`; `Build AUR` is a standalone peer of `Build Snap`/`Build Debian Package`; `Build All Packages` calls the six native build workflows plus `Nix`, which also runs on its own, `check-integration-parity.py` verifies format-correct launcher variants, and `Packaging Sync` runs weekly. AppImage builds natively for x86_64 and aarch64 (no cross-compilation), with pinned appimagetool/runtime and per-architecture signatures; `v0.7.6` published the x86_64 image and the aarch64 asset ships with the next release. None of the formats bundle an engine or signature database. |
| **Arch/AUR + Sway support** | `aur/PKGBUILD` + `aur/linux-defender-privileged-helper/PKGBUILD` + generated `.SRCINFO` build the Rust/Tauri app, scheduled-scan CLI, and version-matched root-owned helper from one pinned source commit; rebranded assets and all eleven translated gettext catalogs installed; host ClamAV/database never bundled; Sway/wlroots tray and portal `optdepends` documented in the installation and tray guides; `scripts/check-packaging-consistency.py` enforces all seven formats in `check-all.sh`; reference `Estemobs/aur-clamui` reviewed and independently reimplemented, not copied. Not published to the AUR, and Sway launch, SNI icon, and grim capture are validated; deeper tray interactions remain unverified. |
| **Agent tooling** | `linux-defender-parity` + `linux-defender-integrations` skills; `scripts/check-all.sh` single source of truth for static checks and `scripts/audit-consistency.sh` full audit; pre-commit/pre-push hooks and `.github/workflows/consistency.yml` enforce them; `scripts/cross-layer-contracts.json` + `check-cross-layer.py` enforce feature parity across layers; `check-repo-consistency.py` enforces version/app-id/inventory agreement; `check-signatures.py` + `check-signature-feeds.py` and the `Signature Database` workflow verify host database, EICAR, and the product-default URLhaus feed (key redacted, nothing bundled); `ai/AI-ENFORCEMENT.md` injected via the Claude Code settings hooks, with git hooks and CI as the tool-neutral path shared by Claude Code and DeepAI Code; `Upstream Freshness` workflow auto-detects skill drift; imported skills locally adapted; PR-triggered workflows cancel superseded runs per PR (upstream ClamUI #363 behavior, enforced by `check-workflows.py`); `AGENTS.md` and `CLAUDE.md` stay at the root; all other AI content lives in the `ai/` hub with thin Claude Code and DeepAI Code links. |
| **Validation** | `cargo fmt/clippy/test`, `bun check/build/test`, and `bash scripts/audit-consistency.sh` pass. Historical counts and environment-dependent helper/CLI failures are recorded in `docs/ledger/HISTORY.md`; they are not re-claimed as passing here. |

## Current deferral records

Older scanner-concurrency and Flush deferrals are detailed below; newer items
are recorded with reasons in the ledger and parity review, not forgotten:
daemon thread pool, urlscan cancellation and quarantine cleanup timing, openSUSE `os-update.timer`,
package `Replaces`/`Conflicts`, staging TOCTOU, CSP inline-style exceptions,
ClamUI #375 (an unimplemented UX request), and several performance items. See
`docs/ledger/HISTORY.md` (rows 94, 95, 104, 114, 116) and
`docs/clamui-fork/PARITY-MATRIX.md` for the current dispositions.

## Deliberate deferral (documented, not forgotten)

Porting status for previously deferred upstream work. Anything still open here
carries the reason it is open.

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
service-menu MIME coverage. **Deliberately deferred:** the Nautilus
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
