# Final revival and release-readiness report

Date: 2026-11-30; current handoff state 2026-12-05. Scope: the whole Linux Defender workspace — Rust core, Tauri runtime, React frontend, website, docs, catalogs, images, packaging, workflows, MCP/skills, and upstream references.

## Current handoff state (2026-12-05, for the next model)

This section is a **dated snapshot**, not a live status page. When it disagrees with a command below, the command wins. The requirement ledger (`CHAT-AND-PROJECT-AUDIT.md`) and the parity matrix (`RELATED-PROJECT-REVIEW.md`) are the canonical historical records; re-run the checks before acting on any number here.

- **Tip before this handoff report:** `691093e09207eba5e234c995631ec9f0384ee351` (`docs: pin AppStream to fresh 2026-12e screenshots`); this report is committed on top, so use `git rev-parse HEAD` for the current tip and `git ls-remote origin refs/heads/main` to confirm the push. Clean tree, only branch `main`.
- **Recent commits:** `e88bbd74` MDX kept as non-built reference copies; `2f654532` reverted the fragile live MDX conversion; `aad4b045` (superseded) was that conversion; `37ff9c64` + `691093e0` staged and pinned the fresh `2026-12e` screenshot set; `25140553` ClamUI v0.6.2 parity; `ae278bc7` CodeQL alert fix; `948b8365` shared-history correction.
- **Verified in this handoff pass:** `bash scripts/check-all.sh` rc=0; `bash scripts/deep-audit.sh --no-report` rc=0 (`DEEP AUDIT OK: 0 failure(s)`); 14/14 CI workflows `completed/success` on HEAD; `check-repo-consistency.py` version 0.7.1 / id `io.github.linuxdefender.linuxdefender`; `check-cross-layer.py` and `check-ipc-operations.py` (149 literal operations) OK; 10 translation catalogs at 1,645 messages; `check-screenshot-branding.py` 18 reviewed assets; all 13 pinned AppStream URLs HTTP 200; website build 31 pages with no broken local links; browser-loaded pages with 0 console errors; Lighthouse 3/3 and axe 26 runs / 0 violations; MDX reference sync test 3/3.
- **Internal "matching":** one version across workspace/Tauri/desktop/AppStream/Flatpak/AUR/AI/harness/catalogs; one app id in all six formats; IPC allowlist and frontend operations agree; POT and all 10 catalogs agree; published Markdown and the 14 non-built MDX reference copies agree by test; screenshot hashes and AppStream pin agree byte-for-byte.
- **Release state (as of 2026-12-05; re-check with `gh release list` and `git tag --list`):** latest published release was **v0.7.1**; tags `v0.6.0`, `v0.7.0`, `v0.7.1` existed and were untouched. No new tag was created and no Release was dispatched. Release remains human-only.
- **Explicit deferrals (not failures):** upstream ClamUI tray busy state (#411), network per-program/admin views (#448), custom window decorations (#409/#397), jiff migration (#425), blog/giscus/IndexNow and Weblate are dispositioned with reasons in `RELATED-PROJECT-REVIEW.md`; the live site stays on Markdown with MDX as a non-built second representation.
- **Next-model checklist for a release:** re-read this file and the requirement ledger; run `./scripts/update-all.sh --check`, `bash scripts/check-all.sh`, `bash scripts/audit-consistency.sh`, `bash scripts/deep-audit.sh --no-report`; confirm CI 14/14; then let a human create the `v*` tag and dispatch Release — never do those from automation.

## Product shape

Linux Defender is a single MIT-licensed product: a headless Rust core, a narrow Tauri 2 runtime with scoped capabilities and a strict CSP, and a React/TypeScript frontend. Every package format uses host-installed ClamAV (`clamscan`, `freshclam`, optional `clamd`); no engine or signature database is bundled. Protected host settings go only through the version-matched helper, its polkit policy, and a human `pkexec` session. VirusTotal and urlscan submissions require explicit confirmation; keys stay in the OS keyring. This report never performs either action.

## What was built and verified

- **Unified URL inspection**: Both-services default, conservative merged verdict, per-service receipts/errors/consent, provider deep links, and distinct accessible labels.
- **ClamUI/ClamTk parity**: ClamUI 0.6.1 and later `94af0ab3` behaviors adopted additively — wrapped Preferences tabs with flush behavior, all 12 Linux Defender categories, direct About button, device auto-scan diagnostics, themed number/select controls, focus-ring refinement, and a guarded in-app restart. ClamTk/Lenspect/other GUI projects remain behavior references; no GPL or non-commercial code was copied.
- **Data integrity and security**: bounded scanner streams and diagnostic vectors, sanitized process text, lossless non-UTF-8 wire paths, symlink-safe migration/export/restore, fail-closed secret purges, dead-tray state publication, root-owned helper checks, and a single guarded exit path.
- **GUI and a11y**: focus containment without inerting the dialog itself, modal-owned shortcuts, skip-link focus, unique accessible names, keyboard-committed numeric drafts, duplicate-key fixes, and status badges with text.
- **Site and visuals**: production-preview browser verification with Lighthouse 1.0 accessibility / 1.0 best practices / 1.0 SEO; all screenshots regenerated from the current UI and pinned in AppStream byte-for-byte; guides expanded to cover every package format and distribution, provenance verification, diagnostics, recovery, and CLI filters. Universal install guidance (one cross-distribution command, per-distro prerequisites, six formats) was re-verified on the production preview after that change.
- **Automation**: 100+ read-only review agents across two full fleets, plus focused follow-up fleets; every confirmed finding was fixed or explicitly dispositioned in the parity matrix and ledger. Fail-closed guards wire new invariants into `check-all.sh`, CI, scripts index, gate wiring, doc indexes, and cross-layer contracts.

## AI and contributor handoff map

| Question | Canonical source |
| --- | --- |
| What features exist and how do they behave? | `docs/UI-INVENTORY.md`, `docs/DESIGN.md`, `website/src/content/docs/docs/` |
| What was requested, where is it satisfied, which check re-verifies it? | `docs/revival/CHAT-AND-PROJECT-AUDIT.md` (ledger rows 1–180) |
| What was ported, deferred, superseded, and from which upstream commit? | `docs/revival/RELATED-PROJECT-REVIEW.md`, `docs/clamui-fork/STATUS.md`, `parity-lock.json` |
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

Local verification includes fmt, workspace tests, clippy `-D warnings`, desktop/website/MCP builds, gettext/catalog validation, packaging consistency, external links, screenshot pins, upstream freshness, and parity contracts. CI runs the same gates on every push/PR across all six package formats.

## Human-only boundaries

- No `pkexec` and no real VirusTotal/urlscan submissions were performed.
- No `v*` tag or Release dispatch was created; release stays human-only.
- Real WebKit clicks on Wayland cannot be driven from this automation context; the close dialog was verified with window-targeted input in a real X11 window via `scripts/test-close-dialog.sh`.

## Open, explicitly dispositioned upstream work

Restart-helper version recheck (#404, merged upstream 2026-11-30 but deferred here), client-side window decorations (#409/#397), tray busy animation (#411), third-party signed feeds, and an app-side real-time watcher are recorded in `RELATED-PROJECT-REVIEW.md` with reasons; none was silently skipped, and no Linux Defender feature was removed to adopt upstream work.
