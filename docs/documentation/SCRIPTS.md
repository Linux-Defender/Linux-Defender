# Scripts index

Every tracked executable script in `scripts/` is listed here so none is forgotten. Declarative data files are also listed below. This
is internal contributor documentation; scripts are development aids, not
application runtime dependencies.

## Main entry points

- `scripts/check-all.sh` — single source of truth for static checks (pre-commit runs it).
- `scripts/audit-consistency.sh` — full audit: builds, tests, clippy, static checks, git/CI sync (pre-push runs it).
- `scripts/update-all.sh` — single regeneration entry point for POT, catalogs, translation review, doc map, and (with `--full`) locked packaging sources; verifies with `check-all.sh`.
- `scripts/local-run.sh` — canonical local command: sync deps and start Tauri from any directory, free stale port 1420, `--pull` for the one merged command (fast-forward pull then dev run), `--verify` for all builds/tests/formats/gates, `--audit` for deep audit.
- `scripts/merge-catalogs.py` — regenerate POT, merge it into every active gettext catalog, and give only *newly added* messages the documented English fallback; existing translations, deliberately empty pending entries, plural forms and obsolete `#~` history are never rewritten.
- `scripts/generate-doc-map.py` — regenerate `docs/DOC-MAP.md`.
- `scripts/generate-translation-review.py` — regenerate `po/TRANSLATION-REVIEW.md`; draft locales (`po/DRAFT_LINGUAS`) are labelled and excluded from the candidate review.
- `scripts/sync-ai-adapters.py` — regenerate `ai/deepseek/AGENTS.md`, `ai/deepseek/rules/linux-defender.md`, `ai/adapters.json`, and the tool symlinks (`.claude/*`, `.deepseek/*`, `.mcp.json`) from the `ai/` hub (`--check` fails closed on drift).
- `scripts/link-user-agent-skills.sh` — link the shared skills into the user roots an assistant scans outside a repository (`~/.agents/skills`, `$DSH_HOME/skills`); `--check` verifies them.
- `scripts/axe-support.mjs` — shared axe-core static server and exemption helpers for the website and desktop accessibility checks.
- `website/scripts/axe.mjs` — axe-core WCAG 2.2 A/AA run over the built Starlight site in light and dark themes.
- `website/scripts/lighthouse.mjs` — Lighthouse CI against the built site served under the GitHub Pages base path.
- `scripts/tests/test_ai_enforcement_wiring.py` — negative tests proving the adapter generator fails closed on drift and missing adapters.
- `scripts/tests/test_check_push_ref.py` — negative tests for the single-branch pre-push guard.
- `scripts/tests/test_skill_twins.py` — an imported skill's compiled guide must resolve under both names; fails when `AGENTS.md` and its `REFERENCE.md` twin drift, or when the gate stops guarding them.
- `scripts/tests/test_continue_on_error.py` — negative tests proving the `continue-on-error` guard rejects an unjustified step, a moved step, and a recorded step that vanished.
- `scripts/tests/test_upstream_freshness.py` — negative tests proving a throttled GitHub API falls back to the authenticated client and that a genuine double failure still raises instead of guessing a branch.
- `scripts/check-preview-nav.py` — fails when the homepage's illustrative interface preview stops matching the app's real navigation in `desktop/src/App.tsx` (destination order, labels, and the "more views" group).
- `scripts/tests/test_preview_nav.py` — negative tests for the preview guard: a missing destination, an invented one, a reordered list, and a misplaced or absent group divider each fail.
- `scripts/check-app-control-feedback.py` — every `<button>` must be wired (handler, submit, or a stated reason it is disabled), a save/apply handler must never `return` silently while the page believes it has unsaved edits, and an awaited request must have failure handling in its own handler. Caps the class of bug where Save & Apply answers a click with nothing.
- `scripts/check-app-controls.py` — fails when an app page has no navigation entry, a destination has no page, two destinations share a shortcut, the UI calls an operation the runtime does not allow, or a documented shortcut is not the one the app binds.
- `scripts/check-format-payloads.py` — resolves each format's own app-id variable and fails when a GUI format stops installing the desktop entry, either icon, the AppStream metadata, the integration actions, or the license, or when the helper-only RPM starts shipping the app entry.
- `scripts/check-blog-discussions.py` — proves every blog post renders a unique giscus term and that the thread body is the one documented in BLOG-COMMENTS.md; `--sync` checks the live giscus binding and `--apply` rewrites a thread whose body drifted.
- `scripts/check-parity-matrix.py` — fails when `parity-lock.json` records a reviewed ClamUI commit or date the parity matrix never explains, so a review cannot quietly outrun the document that describes it.
- `scripts/check-site-links.py` — follows every absolute `linux-defender.github.io` link in the README and docs and fails on a 404 or 410, since the relative dead-link gate cannot see them; template placeholders and network errors are skipped.
- `scripts/tests/test_site_links.py` — offline extraction tests for the self-link guard, including placeholder prefixes and trailing punctuation.
- `scripts/check-site-navigation.py` — compares the published pages under `website/src/content/docs` with the Starlight sidebar in `website/astro.config.mjs` and fails on either kind of drift: a page nobody can navigate to, or an entry pointing at a page that no longer exists. The two known root pages are recorded with the reason they are unlisted, and a stale exception is reported too.
- `scripts/tests/test_nix_packaging.py` — negative tests for the Nix guard: a renamed helper, a package without the release feature, a flake missing an output, a lockfile without a NAR hash, an unbalanced file, and the upstream brand reappearing.
- `scripts/tests/test_site_navigation.py` — negative tests for the navigation guard: an orphan page, a dangling entry, a recorded exception the sidebar now lists, one whose page vanished, and a parser that stops matching.
- `scripts/tests/test_blog_discussions.py` — offline tests for the term, the documented body, the dated slug, and the route-derived term.
- `scripts/tests/test_uninstall_documented.py` — the guide's removal commands, the script's flags, and the user-data promise both make.
- `scripts/tests/test_surface_format_parity.py` — the landing-page hero, the install cards, the app's About dialog and `recommend-format.sh` name every shipped format; one test deletes a hero chip in a copy of the tree to prove the guard fails.
- `scripts/tests/test_format_payloads.py` — negative tests for the format payload guard, including an unresolvable app-id variable and a helper that starts shipping the application.
- `scripts/tests/test_app_controls.py` — negative tests for the app control guard, covering each of those five failure modes plus generic `request<T>()` parsing.
- `scripts/tests/test_describe_capture.py` — the capture describer reports a rendered, flat, or unreadable capture correctly, and its terminal rendering stays inside the requested width.
- `scripts/tests/test_merge_catalogs.py` — proves the catalog merge helper fills only new empty messages, never overwrites a translation, plural form, wrapped msgstr, or obsolete `#~` history, and is idempotent.
- `scripts/tests/test_dependabot_config.py` — negative tests proving the Dependabot group guard rejects `update-types` on `github-actions` and a missing schedule while accepting supported groups.
- `scripts/tests/test_website_a11y.py` — negative tests proving the accessibility/Lighthouse wiring guard fails closed on missing files, budget drift, and unreasoned exemptions.

## Static checks

- `scripts/check-ai-enforcement-wiring.py` — AI adapters read the canonical rules.
- `scripts/check-push-ref.py` — pre-push guard: only `main` may be pushed; stray-branch deletion is allowed; tag updates, unexpected tags, and main deletion are refused. Creating the exact reviewed stable release tag is allowed only when `ALLOW_RELEASE_TAG=vX.Y.Z` names it.
- `scripts/check-website-a11y.py` — fail-closed guard for the Starlight search label and light-header contrast, plus the axe-core suites, Lighthouse budgets, both themes, and the desktop harness.
- `desktop/a11y/axe.mjs` — axe-core WCAG 2.2 A/AA over the real desktop frontend with a mocked native bridge, in light and dark themes; `desktop/a11y/mock-ipc.ts` answers `settings.get` with the core defaults, and `scripts/check-app-controls.py` keeps that table beside `settings.rs`.
- `desktop/a11y/mock-ipc.ts` — fixed answers for every desktop native operation used by the UI harness.
- `desktop/vite.a11y.config.ts` — builds the frontend into `.a11y-dist` for the desktop accessibility check.
- `website/scripts/axe.mjs` — axe-core WCAG 2.2 A/AA over the built Starlight site in light and dark themes.
- `website/scripts/lighthouse.mjs` — Lighthouse CI against the built site served under the GitHub Pages base path.
- `website/public/scrollable-regions.js` — keyboard access and region labels for overflowing code blocks and tables.
- `scripts/check-aur-consistency.py` — named AUR-only wrapper over the unified packaging check.
- `scripts/check-badges.py` — every workflow has a README status badge.
- `scripts/check-cii-criteria.py` — the OpenSSF Best Practices claims still hold: license and LICENSES/, CONTRIBUTING, CODE_OF_CONDUCT and SECURITY, release notes that are prose, SemVer release tags, one version across surfaces, and the README badge.
- `scripts/check-credential-sealing.py` — every stored credential (VirusTotal, urlscan, URLhaus, Portmaster) is sealed with AES-256-GCM under an HKDF-SHA256 key derived from the machine id and authenticated per account before it can reach `settings.json`; it fails when the write path stops sealing, when a secret key is added without being sealed, when the read path stops opening, when an unsealable value would fall through to plaintext, when the reviewed construction or random-nonce source changes, or when the docs stop saying the fallback is sealed.
- `scripts/check-frontend-guards.py` — no view maps over a value whose parent is guarded but whose own field is not (`x?.y.map` guards `x`, never `y`); this is the shape that produced ten identical 12KB screenshots of a blank window. Static arrays are allowlisted explicitly rather than by pattern.
- `scripts/check-boot-diagnostics.py` — pre-React placeholder, CSP-safe boot script, host-aware log path, and blank-window probe.
- `scripts/check-build-wiring.py` — `tauri dev` → Vite → `dist`, vendored glib patch.
- `scripts/check-url-list-layout.py` — full-width provider URL rows with wrapped URLs and unsqueezed Remove buttons.
- `scripts/check-metric-grid-layout.py` — Overview and Statistics start on matching all-time totals, and the Overview four-card grid stays balanced until four columns fit.
- `scripts/tests/test_metric_grid_layout.py` — negative tests proving the metric-grid guard fails closed when the balanced columns or the Overview class disappear.
- `scripts/check-narrow-header.py` — below 720 px the stacked page header gives the title block its natural height, so titles do not leave a page of empty space above the content.
- `scripts/tests/test_narrow_header.py` — negative tests proving the narrow header guard fails closed when the title block keeps its row basis while stacked.
- `scripts/check-button-focus-ring.py` — filled buttons (primary, danger, destructive) keep an inner focus ring in their own foreground colour, only on `:focus-visible`, and soft tints never get one.
- `scripts/tests/test_button_focus_ring.py` — negative tests proving the focus-ring guard fails closed on a missing, mis-coloured, permanent, or soft-tint ring, and is not satisfied by a comment.
- `scripts/check-wrapping.py` — user-facing text may break between words (`break-word`, never `anywhere`) and page headers wrap, so long translations cannot split a word or run past the window (upstream PR #547).
- `scripts/tests/test_wrapping.py` — negative tests proving the wrapping guard fails closed on a word-splitting badge and a header that cannot wrap.
- `scripts/check-nothing-lost.py` — every recorded setting, IPC operation, page, locale, CLI command, cargo feature, Tauri command, and public core module still exists; a disappearance fails by name and must be re-recorded with `--write` in the same commit.
- `scripts/tests/test_nothing_lost.py` — negative tests proving the inventory guard names a deleted setting and operation, allows additions, and fails closed without a snapshot.
- `scripts/tests/test_translation_review.py` — the review report stays current, labels every `po/DRAFT_LINGUAS` locale as a draft that is not reviewed as a gap, and never reports a shipped catalog as partially translated.
- `scripts/check-built-links.py` — built-site links, anchors, and HTML/CSS structure.
- `scripts/check-compiled-catalogs.ts` — compiled catalog identity check; `draft:` entries allow untranslated entries but still validate every translated one.
- `scripts/check-po-plurals.ts` — reads PO source for plural entries that fill only some forms (msgfmt silently drops a half-translated plural).
- `scripts/check-cross-layer.py` — IPC/CLI/locale/feature contracts from source, plus every `desktop/src/settingsKeys.ts` key against the core settings defaults.
- `scripts/check-support-parity.py` — declarative cross-service support invariants (VT/urlscan/urlhaus, frontend validators, scheduler, quarantine, capabilities, sanitization).
- `scripts/check-dead-files.py` — orphaned docs/modules/skills.
- `scripts/check-dependabot-config.py` — Dependabot groups the updater can resolve (no `update-types` for `github-actions`, whose grouped PRs otherwise open ungrouped and stall `Refresh Dependabot sources`).
- `scripts/check-doc-indexes.py` — every internal doc linked from its folder index, and every docs sub-folder listed in `docs/README.md`.
- `scripts/check-doc-ownership.py` — every owning folder (`upstream`, `revival`, `clamui-fork`, `documentation`, `translations`, `ai-tooling`) still has an index that declares what it owns, in the same words as `docs/README.md` and `ai/skills/linux-defender-docs/SKILL.md`; `scripts/tests/test_doc_ownership.py` proves it fails closed.
- `scripts/check-code-scanning.py` — asks the code-scanning API whether CodeQL has an open alert and fails when one was analysed at the current tip; an alert analysed before the tip is reported as awaiting re-analysis rather than failed, because the code may already be fixed. It exists because every other gate reads files while CodeQL reads code: without it an alert can stay open while all local checks are green and every workflow succeeds. It defers loudly when the API is unreachable, and `./scripts/deep-audit.sh` runs it. `scripts/tests/test_code_scanning.py` pins the tip-versus-older judgement, including that an alert whose commit is unknown is never assumed fixed.
- `scripts/check-cloud-actions.py` — every workflow that runs on every push to `main` has a green run for the exact tip commit (queued, cancelled, skipped, and requestable runs count as not green); it defers loudly instead of failing when the API is unreachable. Run it after a push, and `./scripts/deep-audit.sh` runs it too. `scripts/tests/test_cloud_actions.py` pins the trigger reading: an unfiltered `push` to `main` is gated, while a `paths:`/`tags:` narrowed or `pull_request`-only workflow can never make the gate demand a run that cannot exist.
- `scripts/check-doc-links.py` — broken relative Markdown links; blog feeds/indexes that the Starlight build generates (for example `/Linux-Defender/blog/rss.xml`) resolve through `website/astro.config.mjs`, and `bun run build` remains the second guard.
- `scripts/check-external-links.py` — dead external documentation links (no egress defers). A 403 is not taken at face value: crates.io/npm pages are verified through their registry APIs, and X/Twitter profiles with a browser user agent, so a bot-blocked but live link is skipped with its proof while a genuinely gone profile still fails.
- `scripts/check-file-modes.py` — shebang and Debian maintainer scripts are executable.
- `scripts/cross-layer-contracts.json`, `scripts/screenshot-manifest.json`, `scripts/support-parity-contracts.json` — declarative guard data.
- `scripts/check-format-coverage.py` — all seven formats stay documented in every master doc, and a sentence that counts them cannot disagree with the list.
- `scripts/check-clamav-upgrade-guidance.py` — host-owned engine, patch-only 1.5.5 claims, independent signatures.
- `scripts/check-clamav-host.sh` — read-only installed/repository engine version, daemon state and signature health.
- `scripts/check-gate-wiring.py` — every checker is wired to a gate and every gate path exists.
- `scripts/check-install-guidance.py` — every distro and package format stays documented in README/site/format READMEs.
- `scripts/check-host-tool-guidance.py` — app/site ClamAV commands.
- `scripts/check-integration-parity.py` — Flatpak vs native launcher assets.
- `scripts/check-ipc-operations.py` — every literal frontend IPC operation resolves to a core handler, and the runtime's closed `FRONTEND_OPERATIONS` allowlist stays in exact two-way sync with the frontend.
- `scripts/check-packaging-license.py` — every format ships LICENSE and no build-only signing key.
- `scripts/check-packaging-consistency.py` — all seven formats.
- `scripts/check-nix-packaging.py` — the flake, the NixOS and Home Manager modules, `nix/package.nix` and the NixOS VM test against the core's helper path, the polkit policy id, every shipped binary, the workspace version and the `host-power-off` feature the other formats enable.
- `scripts/check-packaging-freshness.py` — reviewed packaging reference drift.
- `scripts/check-potfiles.sh` — Rust/TS gettext source coverage.
- `scripts/check-repo-state.py` — local release work stays on one `main` branch with no extra tags; CI PR checkouts may be detached but must target `main`.
- `scripts/check-unused-code-guard.py` — TypeScript configs reject unused locals/parameters before CodeQL.
- `scripts/check-release-profile.py` — size-conscious release profile used by every package format.
- `scripts/check-repo-consistency.py` — versions, identity, workflow/scheduled counts in `AGENTS.md`, and workflow/script inventory.
- `scripts/check-scripts-index.py` — every tracked script is listed in this index.
- `scripts/check-screenshot-branding.py` — reviewed SHA-256 manifest plus OCR for stale ClamUI/Dashboard screenshots.
- `scripts/check-signature-feeds.py` — URLhaus export health with key redacted.
- `scripts/check-signatures.py` — host database age + EICAR.
- `scripts/test-close-dialog.sh` — optional real-X11 test of the close dialog (Cancel, modal X, Minimize to tray, Quit); sends window-targeted events only and skips honestly on Wayland or without a window.
- `scripts/verify-tray-session.sh` — proves the tray on a live session: builds a throwaway `ksni` item, waits for the real `org.kde.StatusNotifierWatcher`, opens its DBusMenu, clicks the entry and checks the click reached Rust. Skips (exit 77) without a session bus, watcher, `dbus-python` or `cargo`; exits 1 on any failure. Run by hand where a desktop exists.
- `scripts/check-mcp-tool-parity.py` — verifies the registered MCP tool list matches AGENTS.md, CLAUDE.md and ai/mcp/README.md.
- `scripts/check-semantic-colors.py` — parses `desktop/src/styles.css` rule blocks and fails when a caution state (`at_risk`, `unprotected`) is painted with `--danger`, `--error-bg` or `--error-line`. The overview hero glowed pink on a healthy machine with an old scan; caution is amber now and red is reserved for findings and failures.
- `scripts/check-rss-feed.py` — validates the built `blog/rss.xml`: channel `<link>` must carry the site base (starlight-blog built it from `site` alone, so readers resolved against the wrong root), every item link must start with the base, and each item needs `pubDate` and `guid`. Skips when the site is not built.
- `scripts/check-release-copy.py` — fails when a shipped page or doc calls Linux Defender unfinished; the hero preview caption claimed the app was still being built while 0.7.6 was published. Description of the rule lives here, the phrases themselves are built at runtime so this page does not trip its own check.
- `scripts/check-palette-parity.py` — parses `desktop/src/styles.css` and `website/src/styles/global.css` in both colour schemes and fails when the app and site disagree on accent, accent-hover, accent-foreground, warning, or any of the seven `--status-*` tokens site's "How to read protection status" section paints (ok, caution, danger, unknown, and their three surfaces); the two products had drifted to forest-with-white-text on the site versus sage-with-dark-text in the app.
- `scripts/check-button-display.py` — fails when an unprefixed Tailwind `hidden` sits next to `btn`/`btn-primary`/`btn-ghost`; the component display rule outranks that utility, so the element never hides and the header overflows on phones.
- `scripts/check-website-version.py` — verifies every website version literal matches the workspace version in Cargo.toml.
- `scripts/check-dependencies-inventory.py` — regenerates and verifies `dependencies.txt` from Cargo.toml, Cargo.lock and desktop/package.json.
- `scripts/check-source-invariants.py` — explicit-apply path, retired event channel, CSP.
- `scripts/check-stale-phrases.py` — known stale claims.
- `scripts/check-sway-integration.py` — Sway wiring (build-time).
- `scripts/check-translations.sh` — gettext catalog validation gate.
- `scripts/check-upstream-freshness.py` — imported skill drift.
- `scripts/check-upstream-urls.py` — upstream inventory URLs; the egress probe tries two independent hosts through urllib and curl, and at least half of the inventory (rounded up) must verify after the retry passes. A `curl` fallback confirms URLs when urllib hits a transport-only failure, so a network dip cannot masquerade as dead links; a partial or total egress outage defers loudly, while a proven dead link still fails.
- `scripts/check-action-pins.py` — every pinned action resolves to the tag named in its trailing comment. Tags move (crazy-max/ghaction-import-gpg retagged `v7` on 2026-12-07, leaving four workflows on an older commit); `--comments-only` is the offline form used by `check-all.sh`, and `--update` rewrites a stale pin. Branch refs (`# v4` on codeql-action, `# v1` on rust-toolchain) move by design and are skipped; rust-toolchain is pinned to the commit the `v1` tag and `master` share and passes `toolchain: stable` explicitly, because the `stable` branch is force-pushed and an older pin there stops existing.
- `scripts/check-workflows.py` — workflow YAML parses, named, triggerable; every `run:` block passes `bash -n`, so a syntax error is caught before the run; the Pages deploy stays on `main` pushes plus the weekly cron and never re-adds a `release` trigger (regression tests in `scripts/tests/test_workflow_triggers.py`).
- `scripts/check-continue-on-error.py` — every `continue-on-error` step in a workflow is recorded with the reason it cannot hide a failure, and fails when an unlisted one appears or a recorded one disappears.
- `scripts/check-yara-boundary.py` — no bundled YARA rules, bounded user rules, accurate docs.
- `scripts/check-watchers.py` — every scheduled workflow is indexed in `WATCHERS.md`.
- `scripts/check-reuse-compliance.py` — `REUSE.toml` covers every tracked file, `LICENSES/` matches the declared ids, `.gitleaks.toml` allowlists stay live (paths and commit SHAs), and the REUSE/Secret Scan workflows keep hash-pinned tooling (regression tests in `scripts/tests/test_reuse_compliance.py`).
- `scripts/check-advisory-policy.py` — `deny.toml` and `osv-scanner.toml` name the same reviewed advisory exceptions with written reasons, and every deny.toml policy section stays present (regression tests in `scripts/tests/test_advisory_policy.py`).
- `scripts/check-website-a11y.py` — Starlight search-button accessible name and light-header hover contract.
- `scripts/extract-typescript-gettext.ts` — TS/TSX extraction.
- `scripts/update-pot.sh` — Rust/Tauri POT regeneration; `--check` compares message text with source references, timestamps, and line wrapping normalized, so gettext 0.21 (Ubuntu 22.04) and 1.0 produce the same verdict while any change to a translatable string still fails.

## Packaging and integrations

- `scripts/flatpak-release-source.awk`, `scripts/generate-flatpak-sources.sh`, `scripts/refresh-dependabot-sources.sh` — Flatpak locked sources.
- `scripts/install-nemo-actions.sh` (host-side installer from this checkout), `scripts/linux-defender-scan-nautilus.sh`, `scripts/linux-defender-virustotal-nautilus.sh` — file-manager helpers.
- `scripts/install-dev-integrations.sh` — user-level installer/remover for all eight file-manager actions when running the app from a source checkout (`--manager`, `--remove`); no root or `pkexec`.
- `scripts/tests/test_dev_integrations.py` — regression tests for the source-checkout installer (all eight assets, local binary path, no privilege escalation).
- `scripts/tests/test_adaptive_checks.py` — regression tests for the opt-in hash-only VirusTotal and bounded audit checks.
- `scripts/tests/test_fleet3_fixes.py` — regression tests for the fleet wave 3 host-read, daemon-log, scheduler and path guards.

## Validation helpers

- `scripts/deep-audit.sh` — canonical deep audit: regenerated-artifact checks, all gates, parity/signature/image guards, CI status, and agent-fleet brief (`--quick`, `--fleet`).
- `fuzz/` — optional cargo-fuzz harness (`fuzz_targets/` for scan output, config, freshclam output; seeds under `fuzz/seeds/freshclam_output/database-status.txt`, `fuzz/seeds/scan_output/clamscan-clean.txt`, `fuzz/seeds/clamav_config/clamd.conf.json`, `fuzz/seeds/freshclam_output/rate-limit.txt`, and `fuzz/seeds/scan_output/clamdscan-found.txt`).
- `scripts/backup-workspace.sh` — creates a reproducible archive of tracked files at HEAD plus any uncommitted diff, without committing or tagging.
- `scripts/capture-all.sh` — one entry point combining the native window, all browser/site captures, optional pre-capture gates (`--verify`) and an agent-desktop accessibility snapshot (`--agent`) (site preview: `bun run --cwd website preview`, default `http://127.0.0.1:4321/Linux-Defender/`).
- `scripts/capture-app-window.sh` — real Tauri/WebKitGTK screenshot.
- `scripts/describe-capture.py` — describe a captured PNG as text (size, colour shares, blank-window verdict, optional terminal rendering), so a layout can be checked without putting an image in a model's context.
- `scripts/capture-browser.mjs` — Playwright capture of every harness view and the site in both color schemes.
- `scripts/check-site-security-headers.py` - asserts the portable `website/public/_headers` block keeps its security headers and that `frame-src` matches the giscus switch, so the comment widget cannot be silently blocked on hosts that honour the file.
- `scripts/check-blog-widgets.py` — asserts every built blog post carries one share control and exactly one giscus widget, and that no docs page renders either (the override and the widget are both easy to lose silently).
- `scripts/capture-screenshots.mjs` — regenerates the shipped `screenshots/*-2026-12e.png` set from the harness at the AppStream 900×700 size, mapping each view to its shipped filename and refreshing the three copies the landing page serves; run it with the desktop dev server up, then refresh the manifest digests and the AppStream pins deliberately.
- `scripts/recommend-format.sh` — read-only host detection that recommends one Linux Defender format with a universal fallback.
- `scripts/inspect-blank-window.py` — read-only local WebKit inspector probe for blank-window diagnosis; never uploads data, and warns that the inspector itself can freeze startup.
- `scripts/fix-yarn-lock-specs.py` — restores exact-version Yarn lockfile keys for offline Flatpak builds.
- `scripts/release-readiness.py` — read-only release checks and safe local tag preparation (never pushes); validates that release tags are annotated and reachable, while permitting historical tags.
- `scripts/pin-aur-release.py` — re-pins both AUR recipes (`_commit`, `pkgver`, `source`, `sha256sums`) to a released tag and regenerates `.SRCINFO`; `--check` verifies offline that the two recipes still agree on version, commit, and checksum.
- `scripts/validate-sway.sh` — interactive Sway checklist runner.
- `scripts/hooks/ai-enforcement-context.py`, `scripts/hooks/install-hooks.sh`, `scripts/hooks/pre-commit`, `scripts/hooks/pre-push` — git/AI hooks.
- `scripts/tests/test_capture_wiring.py`, `scripts/tests/test_deep_audit.py`, `scripts/tests/test_external_links.py`, `scripts/tests/test_fleet_fixes.py`, `scripts/tests/test_fleet2_fixes.py`, `scripts/tests/test_cii_criteria.py`, `scripts/tests/test_credential_sealing.py`, `scripts/tests/test_frontend_guards.py`, `scripts/tests/test_format_coverage.py`, `scripts/tests/test_clamav_upgrade_guidance.py`, `scripts/tests/test_yara_boundary.py`, `scripts/tests/test_release_profile.py`, `scripts/tests/test_update_all.py`, `scripts/tests/test_signature_check.py`, `scripts/tests/test_screenshot_branding.py`, `scripts/tests/test_support_parity.py`, `scripts/tests/test_ui_guards.py`, `scripts/tests/test_mdx_reference.py`, `scripts/tests/test_url_list_layout.py`, `scripts/tests/test_upstream_urls.py`, `scripts/tests/test_repo_consistency.py`, `scripts/tests/test_provider_loss_guards.py`, `scripts/tests/check-translations.test.ts` — checker regression tests.
