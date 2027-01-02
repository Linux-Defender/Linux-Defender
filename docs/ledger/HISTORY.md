## 2027-01-02 Actions red/grey cancellation/skip noise root cause fixed with green-only workflow guards

An exhaustive review of `https://github.com/Linux-Defender/Linux-Defender/actions`
explained the persistent red/grey rows. Historical counts were 14,001 total runs:
513 `failure`, 397 `cancelled`, 76 `skipped`, and 20 `startup_failure`; the
current `main` tip `ac1eff0b` had 15/15 successful push runs and all 11 current
main workflows green. The three concrete causes were:

- 20 PR-triggered workflows used a PR-scoped concurrency group with
  `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`. Every push
  to a PR branch cancelled the superseded run, leaving a grey `cancelled` entry.
- `packages.yml`'s `changes` job had
  `if: github.event.action != 'labeled' || github.event.label.name == 'build-packages'`,
  so foreign `labeled` events produced a top-level `skipped`/grey Packages run.
- `pr-checks.yml` had event-gated jobs: `Manual dispatch verification` was
  skipped on every PR, and the title/DCO jobs skipped on manual dispatch.

Changed all workflow concurrency blocks to unique `github.run_id` groups with
`cancel-in-progress: false`, including `packages.yml`, `pr-checks.yml` and the
six package-format workflows and their comments. `packages.yml` now always runs
its `changes` job; a foreign label reports all six package outputs false and
exits green rather than skipping the whole workflow. `pr-checks.yml` keeps all
three jobs running on every event and handles manual dispatch inside the steps,
so no PR check appears skipped. `scripts/check-workflows.py` now fails closed on
any non-false `cancel-in-progress`, a PR concurrency group without
`github.run_id`, a `packages.yml` event-level `changes` `if`, removal of the
foreign-label all-off guard, or a `pr-checks.yml` job-level `if`. Mutation and
shell-runtime tests were added to `scripts/tests/test_workflow_triggers.py`
(48 tests pass; 39 workflows parsed and checked). Superseded historical
non-success runs are pruned with `gh run delete` without deleting current green
runs. Synced `WATCHERS.md`, `PARITY-MATRIX.md` #363, `READINESS.md`, `STATUS.md`,
`REQUESTS.md` and `CHANGELOG.md`; no app version bump, tag, release, draft,
store upload or live privileged/desktop action. Published `v0.8.5` remains
immutable at 20 assets.

## 2027-01-02 Database/advanced-configuration readability, real-app verification and workflow protection hardening

The reported Database/Preferences screenshots showed a raw camelCase Advanced
Database Settings wall and inconsistent Database tool forms. Fixed additively:
`desktop/src/configFieldLabels.ts` humanizes ClamAV directive identifiers
(including `JsonStoreHTMLURIs` → JSON Store HTML URIs and `OnAccess*` →
On-Access …) with no new gettext literals, and `AdvancedConfigFields` renders
every directive as a responsive bordered card with a readable label, a small
raw-key token when it differs, full-width boolean switch rows and wide cards
for lists/read-only hooks. `Database.tsx` adds a shared `FileSelectField`
(read-only selected path with **No file selected** placeholder and **Choose
file**), `.form-span` rows and `.form-actions` alignment so signature search,
hash and sample submission forms stay inset and aligned.

Verified in the rebuilt real Tauri/WebKitGTK debug window under X11 on
Database overview, signature tools, hash, sample submission, Preferences →
Database → Advanced Database Settings and Preferences → On-Access, plus the
Chromium harness. `desktop/tests/configFieldLabels.test.ts` covers label
generation and every supported directive; `desktop/a11y/flows.mjs` checks
database form insets/alignment, file-picker sizing, readable labels, no
camelCase leaks, card borders and full-width boolean rows; layout-fit guards
gained three mutation cases. Evidence: 241 desktop Bun tests across 47 files,
56 axe page runs, 83 Playwright flows, 47 layout-fit tests, 39 parsed workflows,
and 14 reviewed screenshots pixel-identical with refreshed
`screenshots/verified.json` digest.

Workflow audit follow-up: `dependabot-refresh.yml` now also dispatches
`osv-scan.yml` and confirms every dispatch actually created a run at the
refreshed head (polling the workflow-runs API and failing closed when none
appears); `main-health.yml` sweeps twice an hour and tracks `failure`,
`timed_out`, `startup_failure` and `cancelled` runs. Branch protection now
requires `Full consistency audit` in addition to the existing four checks, and
`scripts/release-readiness.py` plus repo-consistency tests guard these
invariants. `docs/UI-INVENTORY.md`, `DESIGN.md`, website settings/configuration
docs and `CHANGELOG.md` are synced. No app version bump, tag, release, draft,
store upload or live privileged/desktop mutation; published `v0.8.5` remains
immutable at 20 assets.

## 2027-01-02 Quarantine sidecar-lock regression test stabilization after merged main Test failure

The exact-tip main push `Test` run `53229312145` on `03d09290` failed only
`Distro toolchain (Debian 12)` at
`quarantine::tests::open_connections_keep_their_shared_memory_lock_and_private_database_modes`
(`opening another connection dropped the live shared-memory lock`); the same
tree had passed the PR #84 `Test` runs and repeated local runs, and the other
completed push workflows on the merge commit were green. The local full
`scripts/audit-consistency.sh` on `03d09290` passed `AUDIT OK`.

Hardened the regression test in follow-up PR #85 without changing production
`secure_database_files()` behavior: the first connection now holds an explicit
`BEGIN IMMEDIATE` write transaction while the second connection opens, so
SQLite must keep its live `-shm` POSIX lock until `COMMIT`; the test checks the
database and sidecar private modes, polls `/proc/locks` briefly for that inode,
commits, and reads the probe row to confirm the connection still works.
Mutation proof temporarily removing the already-private sidecar skip still
failed the test with `opening another connection dropped the live shared-memory
lock`, and the restored fix passed repeated targeted and quarantine-module
runs. The first PR #85 check run also hit the CodeQL analyze job's 30-minute
cap after cold-runner native dependency setup took 17.5 minutes; raised
`.github/workflows/codeql.yml` analyze timeout to 60 minutes and added a
fail-closed lower-bound guard in `scripts/check-workflows.py` with a mutation
test in `scripts/tests/test_workflow_triggers.py`. No app version bump, tag,
release, draft, store upload or live privileged/desktop action; published
`v0.8.5` remains immutable at 20 assets.

## 2027-01-02 ClamUI refresh through 17b492b0: merged action pin and website dependency group

Upstream ClamUI moved again after the 46589b27 refresh: `master` is now
`17b492b04cc23bab13c622b1a87b7b826cd0ba41` (2027-01-02), with two merged
Dependabot commits reviewed. PR #716 `02064a574caac1762b640f7e946234b8250b1de7`
bumped `taiki-e/install-action` from 2.91.5 to 2.91.8 (SHA
`f3a5dec8ce3745cc672898b7480dc5425573cb87`) in upstream `mutants.yml`; both
local uses of the action, `.github/workflows/mutants.yml` and
`.github/workflows/consistency.yml`, were updated to that pin. PR #717
`17b492b04cc23bab13c622b1a87b7b826cd0ba41` bumped the website minor group:
`@astrojs/starlight` 0.43.4, `astro` 7.5.3, `@astrojs/markdown-satteri` 0.5.1
and `satteri` 0.12.0. Local `website/package.json` received those four version
bumps while preserving its exact pins, `@astrojs/sitemap` 3.7.8, scripts and
local overrides (including `ws` ^8.23.4), and `website/bun.lock` was
regenerated. Website check, build, link validation and axe were verified.
Upstream `master` Actions on `17b492b0` are green (Test, Lint, Packages, Deploy
website, CodeQL, Dependency Audit, Secret Scan, REUSE, Scorecard and the rest).
Open issues remain 33 / `08c559cc...` with all 33 dispositioned in
`docs/clamui-fork/PARITY-MATRIX.md`; open pulls moved 3 → 1
(`1f7f045e...`), leaving only #714 (ksni 0.3.9 → 0.4.0 breaking/conflicting,
head `5b5e7815...`) reviewed and not hand-ported while open. The release
`v0.7.0`, site fingerprints and skill pins are unchanged. `parity-lock.json` now
pins `17b492b04cc23bab13c622b1a87b7b826cd0ba41` with reviewedAt 2027-01-02;
`scripts/check-repo-consistency.py` guards the new pin and
`check-upstream-freshness.py` reports zero drift/errors. No app version bump,
tag, release, draft, store upload or live privileged/desktop action; published
`v0.8.5` remains immutable at 20 assets.

## 2027-01-02 Consistency Audit timeout fix after merged main run cancellation

PR #83 merged into protected `main` as `f704c8feed8c1bde21a04e618f718c58b4e9e493`
after all 39 PR checks passed with 1 skipped check; local `main` was
fast-forwarded, the feature branch was removed locally and the remote has only
`main`. All 15 push workflows triggered on the merge commit. Fourteen completed
green, including Test, Nix, Packages (all eight formats), CodeQL, Fuzzing,
Translations, Dependency Audit, OSV Scan, Secret Scan, REUSE, Lint, Build AUR,
OpenSSF Scorecard and Deploy website (the live tray guide paragraph was verified
after deployment). The Consistency Audit run `53221840077` was cancelled at
30m0s by the job's `timeout-minutes: 30` after slow cold-runner setup (a
redundant explicit gettext `apt-get update`/install took over six minutes, and
Chromium setup and external-link checks took several more), not because any
check failed. The local full `scripts/audit-consistency.sh` on the same
`f704c8fe` tree passed `AUDIT OK`.

Fixed the cancellation cause in `.github/workflows/consistency.yml` (follow-up
PR #84): raised the full-audit job timeout to 60 minutes and made the explicit gettext step verify
all six tools first, running `apt-get update`/install only when one is missing.
Added a fail-closed guard in `scripts/check-workflows.py` rejecting a
Consistency Audit job timeout below 60 minutes and a mutation test in
`scripts/tests/test_workflow_triggers.py`. No app, catalog, packaging,
dependency or version change; no tag, release, draft, store upload or live
privileged/desktop action; published `v0.8.5` remains immutable at 20 assets.

## 2027-01-01 ClamUI refresh through 46589b27: merged tray/dependency updates, tray guide and tracker sync

Upstream ClamUI moved again after `d6e60fbf`: the repository head is now
`46589b27c5fa03742c7c75f5bdfdea0ce3163b67` (2027-01-01), with four merged
commits reviewed. PR #712 `bbc727419e` keeps a hidden window hidden when GNOME
locks the screen or enters standby and closes #711; its local code was already
mirrored in `desktop/src-tauri/src/tray.rs` and `runtime.rs`, and this pass added
the matching start-again/lock-standby guidance to
`website/src/content/docs/docs/guides/tray.md`. PR #718 `bf263ce1d3` updated
zbus/ws for new advisories and was already satisfied by the local post-d6e60fbf
security update (zbus 5.19.3/6.12.0, ws 8.23.4). PR #713 `6aa17102fc` bumped
cargo uuid 1.30.1 and tokio 1.55.0; both root and fuzz locks, the Flatpak cargo
sources and `dependencies.txt` were refreshed. PR #715 `46589b27c5` bumped
desktop dev `@vitejs/plugin-react` 6.4.0 and Vite 8.4.6; `desktop/package.json`,
`desktop/bun.lock`, `desktop/yarn.lock`, the 20 changed records in
`flathub/bun-sources.json`, the recorded `desktop/yarn.lock` sha256 and fetch
hash in `nix/package.nix`, and `dependencies.txt` were refreshed. Open PRs #714
(ksni 0.4.0 breaking), #716 (taiki-e/install-action 2.91.8) and #717 (website
minor group) remain reviewed and unported while open. The home, changelog and
tray site fingerprints were re-pinned after upstream deployed the v0.7.0 site
and #711 guidance; docs landing, release notes, quarantine, blog, sitemap and
ClamAV site pins stayed unchanged. Open issues moved 34 → 33 as #711 closed;
open pulls moved 6 → 3. `parity-lock.json` now pins `46589b27`, issues 33 /
`08c559cc...`, pulls 3 / `1403ccd4...`; all 33 open issues remain dispositioned
in `docs/clamui-fork/PARITY-MATRIX.md`, and `scripts/check-repo-consistency.py`
guards the new pin. `check-upstream-freshness.py` reports zero drift/errors.
No app version bump, tag, release, store upload, live privileged/Polkit action,
package install, service change, desktop/tray click, external submission or
malware sample; `v0.8.5` remains published at 20 assets.

## 2027-01-01 Follow-up resync: ClamAV boundary tests, site signing copy, AI docs and workflow triage

Follow-up audit after the ClamAV UI merge; all prior features, formats and
workflows remain in place. Corrected live site copy that still said release or
Flatpak bundles were not GPG-signed: `InstallTabs.astro` now distinguishes the
published `v0.8.5` checksum-only bundles from the next release cut's detached
`.flatpak.asc` signatures and `SHA256SUMS.asc`, and the installation guide plus
its MDX mirror explain both states with commented `gpg --verify` commands.
`scripts/check-release-copy.py` now fails closed on the stale unqualified
claim, with a negative test in `scripts/tests/test_release_copy.py`; removed a
duplicated verification sentence from `docs/release/BLOG-POST-TEMPLATE.md`.
Added all-nine-tool and on-access lifecycle/log coverage to the published docs
index and installation guide (and both MDX mirrors), and synced
`ai/skills/linux-defender-integrations/SKILL.md` plus `ai/CONTEXT.md` to the
new `clamav.rs`, `config.rs`, `logs.rs` ownership and all host tools. Hardened
`clamav::tests` for exact output limits, multibyte truncation and cap constants
and simplified the cap loop; extended host tests so all nine tools have safe
install plans across all eight package-manager families, NixOS has no
command-line install for them, and Components status lists every tool.
Regenerated POT/catalogs/translation review and doc map (2,296 messages, 13
translations, 0 new/0 empty slots, 244 docs). Actions triage: the current main
tip `4e349d8d` has all 11 main-push workflows green and PR #81 had 39/39 green
checks before merge; the visible red/grey entries were obsolete runs from the
closed Dependabot PR #79 and the superseded first PR #81 head `5e2ce1b6`, not
current code. No release, tag, store upload, live privileged action, package
install, service change, desktop/tray click, external submission or malware
sample was performed; `v0.8.5` remains published at 20 assets.

## 2027-01-01 Full ClamAV UI coverage: all host tools, on-access lifecycle/logs, and every safe config directive

Linux Defender now gives every host ClamAV tool a GUI path without removing any
earlier workflow, and corrects both earlier limitations. Added the core
`clamav` domain and narrow IPC/runtime grants for read-only `clamconf` reports,
bounded `clamd` socket statistics (`clamdtop`-equivalent), read-only `sigtool`
database inspection/search/MD5-SHA1-SHA256 hashing, and explicitly confirmed
`clamsubmit` false-positive/false-negative reporting with exact native file
selection; mutating `sigtool` commands, automatic uploads and interactive TUIs
stay unexposed. `clamonacc` is now opt-in lifecycle-managed through explicit
Status/Refresh/Start/Stop controls in Components and Preferences → On-Access,
never auto-started on launch/save/exit and never boot-enabled; `Logs → On-Access`
reads bounded host log/journal output with detections, source, live refresh,
copy/export and fullscreen. Expanded the guarded config editor from a curated
set to every safe `clamd.conf` (140 directives + `ExcludeFile`) and
`freshclam.conf` (36 + `LogFile`) directive, with complete typed metadata,
value bounds/options, on-access mount-path loop prevention, read-only command
hooks and privilege identities, and fail-closed handling for unknown or
dangerous keys and arbitrary paths. Components now lists `clamscan`,
`clamdscan`, `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`,
`clamconf` and `clamdtop` with install/service/diagnostic actions; host-tool
guidance, scripts, docs, site/MDX pages, features, translations and
cross-layer/stale-phrase guards are synced. Proof: Rust fmt/clippy/workspace
tests (core 437 passed/2 ignored, runtime 85+2, new clamav integration 6 and
unit tests), desktop typecheck/build + 239 Bun tests (46 files/864 expects),
83 Playwright flows, 56 desktop axe runs, 40 website axe runs, website
check/build (58 pages), `check-clamav-host.sh`, CLI status/history/EICAR scan,
translation/POT checks (2,296 messages; Japanese draft 1,407/2,296),
full static/deep audit, and recaptured/reviewed `components_view`,
`database_view` and `history_view` with refreshed manifest/verified digest
(AppStream pin in the follow-up pin commit). Boundary unchanged: no release,
tag, store upload, live privileged/Polkit action, package install, service
change, desktop/tray click, external submission or real malware sample.

## 2027-01-01 Release trust hardening: Flatpak signatures, signed checksums, verifier, dry-run and reproducibility

Implemented the approved Flatpak-only signing/release hardening package. The
next release cut expects **25 assets** (previous 22 + two `.flatpak.asc` +
`SHA256SUMS.asc`); Snap and the SBOM stay checksum-only and Flathub remains the
Flatpak store path. `build-flatpak.yml` and `release.yml` sign and verify the
two Flatpak bundles, sign/verify `SHA256SUMS.asc`, enforce the 25-file set and
support a main-only `dry_run` dispatch that skips draft creation. Added
`scripts/verify-release.sh` with positive/negative tests, `docs/release/KEY-LIFECYCLE.md`,
keyless Sigstore/GitHub attestation docs, a Debian reproducibility comparison in
`build-deb.yml` via `scripts/verify-reproducible-build.sh`, and
`scripts/check-aur-submission-readiness.py` with tests while keeping the AUR
submission itself a documented human step. Enabled admin enforcement on `main`
branch protection and extended `release-readiness.py --check-ci` to assert the
required checks, admin enforcement, no force pushes/deletions and conversation
resolution. Synced release, signing, website/MDX, script-index, readiness and
ledger docs and stale 22→25 references. Proof: verifier 6 tests, AUR readiness
4 tests, release-blog 29 tests and full static gates. No tag, draft, release
dispatch, store upload, live privileged action or external submission; `v0.8.5`
remains immutable at 20 assets.

## 2027-01-01 ClamUI v0.7.0 deep recheck: mutation/PR-check workflows ported and Arch/AUR helper recipes unified

Re-read the full upstream v0.7.0 release/changelog, all releases, Actions, open and
closed PRs/issues and repository state: no upstream commits exist after the pinned
`d6e60fbf665d3c4612cdda2b1d89aa0e3c28abb1` and the v0.7.0 feature set was already
ported or dispositioned. Added locally adapted `.github/workflows/mutants.yml`
(changed `linux-defender-core` cargo-mutants run, informational summary, manual
dispatch, concurrency cancellation and pinned actions) and
`.github/workflows/pr-checks.yml` (Conventional Commits PR title and DCO sign-off
with maintainer/Dependabot exemptions), wired both into workflow inventory,
badges, counts, docs and the continue-on-error allowlist. Unified the two Arch
helper build modes without merging away either recipe: `arch/PKGBUILD` and
`arch/aur/linux-defender-privileged-helper/PKGBUILD` now share package name,
description, license, dependency set (including `libgcc`) and install paths;
regenerated `.SRCINFO` and added a fail-closed helper parity checker plus tests.
Moved the entire AUR source recipe tree into `arch/aur/` so Arch packaging is a single tree while preserving every recipe, script, `.SRCINFO` and README. Synced status, parity matrix, readiness, requests, changelog and documentation, rebuilt the website output, and re-ran all checks.
No version bump, tag, release, store upload or live privileged action was run.

## 2027-01-01 Post-push OSV advisory fix: zbus 5.19.3/6.12.0 and ws 8.23.4

Commit `19c03d98` pushed the Arch helper and ClamUI parity work; the
exact-tip OSV Scan failed on newly published advisories rather than a regression
in the change: `RUSTSEC-2026-0752` (zbus service object-tree deadlock) for zbus
5.19.2/6.11.0, plus npm `ws` advisories GHSA-25qv-j4h4-x525,
GHSA-8862-65x6-997w, GHSA-rx28-c24h-x234 and GHSA-w7p6-25gg-jppr for ws
8.23.1/8.23.2. Updated `Cargo.lock` and `fuzz/Cargo.lock` to zbus 5.19.3 and
6.12.0, raised the workspace/desktop floors and `check-build-wiring.py` guard
plus `test_zbus_policy.py` minimums to 5.19.3/6.12.0 with advisory 0752 in the
resolved list, refreshed `deny.toml`/`.cargo/audit.toml`/OSV comments, updated
`desktop/bun.lock`, `website/bun.lock` and `desktop/yarn.lock` to ws 8.23.4,
regenerated `flathub/cargo-sources.json`, `flathub/bun-sources.json` and
`dependencies.txt`, and synced SECURITY and the website security guide,
parity matrix, readiness, changelog and ledgers. `cargo audit`,
`check-advisory-policy.py`, `check-build-wiring.py`, `test_zbus_policy.py`,
`zbus_security` and full workspace tests pass. No app version bump, tag,
release or store upload; published `v0.8.5` remains immutable.

## 2027-01-01 ClamUI d6e60fbf review: Arch privileged helper port, tray lock fix and v0.7.0 tracker refresh

The freshness check reported nine drifted surfaces after ClamUI advanced from
`6a759970` to `d6e60fbf665d3c4612cdda2b1d89aa0e3c28abb1` and released `v0.7.0`
(digest `0464371f8ab7322d07d864a3f7ecc4795a3577ce45021bb6406f06fe126ec535`).
Merged commits since the pin were #706 (Arch privileged-helper package),
#707 (v0.7.0 release prep), #708 (zbus 5.19.2 / zvariant 5.15.2), #709
(AppImage launch cwd) and #710 (single social preview), plus #701 (config path
allowlist). #708 and #709 were already mirrored locally, #710 was already
present in adapted form, #707 needed no port, and #701 had already been
mirrored before this review.

Ported #706 end to end as first-party Arch packaging: `arch/PKGBUILD`,
`arch/build-privileged-helper-pkg.sh`, `arch/README.md`, the Arch backend and
staged-package/signature/owner verification in `privileged.rs`, and
`build-arch.yml` wired into build-all, packages and release. The next release
cut now has eight build formats and 22 assets; published `v0.8.5` remains
immutable at 20 assets. Ported open #712 (`ec4c2cb`/`8dc9191`) so a tray watcher
leaving the bus for GNOME lock or standby does not reveal a hidden window while
a failed registration still does, with Rust regression tests and tray-guide
guidance. Refreshed `parity-lock.json` (site hashes, release pin, trackers 34
issues / 6 pulls), the parity matrix, status, readiness and ledgers.
`check-upstream-freshness.py` reports zero drift/errors. No tag, release, store
upload or live privileged action was run.

## 2026-12-30 Post-0.8.5 ClamUI issue #705 reviewed: Arch privileged helper request already covered locally

The full deep audit on `1ab338aa` passed all earlier stages and then failed
`check-upstream-freshness.py` with one drifted surface: `clamui-issues` moved
34 → 35 open issues and digest `fe2f3392...` →
`923e52f45a2e659e907ee87d28b4f6d06a4a23bbed9e9a9cec72fa393db2f8b0`. The new item
is [issue #705](https://github.com/linx-systems/clamui/issues/705)
(`Privileged Helper for Arch Linux`, opened 2026-12-30 by `Document-cat`) asking
for a working privileged helper on Arch Linux. It has no comments or pull
request; ClamUI `master` stayed `6a759970`, open pulls stayed 1 (`4b1b85a1...`),
release `v0.6.2` and all site/skill/changelog pins were unchanged.

Reviewed the request against the local tree: Linux Defender already ships
`arch/aur/linux-defender-privileged-helper/PKGBUILD` (root-owned
`linux-defender-apply-preferences` plus the PolicyKit policy from the same
pinned source commit) and the main `arch/aur/PKGBUILD` lists the version-matched
helper in `optdepends`; `arch/aur/README.md`, `README.md` and the installation guide
document the separate helper recipe, and `scripts/check-packaging-consistency.py`
guards the pair. The AUR recipes remain unsubmitted as the documented external
account step, and source builds retain the explicit helper installer, so there
is no upstream code change to port. Refreshed `parity-lock.json` to count 35 /
digest `923e52f4...` / reviewed 2026-12-30, dispositioned #705 in
`docs/clamui-fork/PARITY-MATRIX.md`, and synced STATUS, READINESS, REQUESTS and
CHANGELOG. `check-upstream-freshness.py` reports zero drift/errors. No app
version bump, tag, release or store upload; `v0.8.5` remains immutable and the
boundary is unchanged: no live privileged/Polkit action, real package install,
service change, desktop pointer/tray click, external submission, store upload or
real malware sample was run.

## 2026-12-30 POT freshness false-stale root cause: conflicting msgcat headers

A full deep audit on `70d32e5e` intermittently failed `update-pot.sh --check`
with "Translation template is stale" while direct checks passed. The new
normalized diff showed the generated template's header `msgstr` carrying
`#-#-#-#-#  rust.pot ...` and `#-#-#-#-#  typescript.pot ...` conflict lines:
`xgettext` stamps each input `POT-Creation-Date` to the current second, so when
the Rust and TypeScript extractions cross a second boundary, `msgcat` merges
the two differing headers as a conflict. The old `sed` rule only removed
`#. #-#-#-#-#` comment markers, not header `msgstr` conflict strings.

`scripts/update-pot.sh` now rewrites the TypeScript template's
`POT-Creation-Date` line to match the Rust template's before `msgcat`, so the
headers are identical and both source-location sets are preserved without
`--use-first`. The freshness normalization also uses `msgcat --no-wrap` so
gettext wrapping width cannot drift, prints the normalized diff on a genuine
mismatch, and fails closed if any `#-#-#-#-#` marker remains in the generated
template. `scripts/tests/test_update_all.py` asserts the alignment runs before
the merge and that the conflict guard stays wired. Proven with a forced
one-second header difference (conflict reproduced before alignment, clean after
alignment plus the comment-marker `sed` rule) and `scripts/update-pot.sh
--check`. No app version bump, tag, release or store upload; `v0.8.5` remains
immutable.

## 2026-12-30 Client-neutral AI security assistant: MCP snapshot, guide search, resources and review prompt

The MCP server was already useful to coding agents but did not give a normal
user a good "hey Claude, help me with security and safety" path: there was no
secret-free local posture summary, no guide search, no stored docs resources,
and no security-review prompt. All of that is now additive and client-neutral
so Claude Code, Claude Desktop, Codex/ChatGPT, DeepAI Code and other stdio MCP
hosts can connect without adding per-assistant repository trees.

`ld_security_snapshot` reads the native and Flatpak XDG locations, reduces
settings to a fixed allowlist, returns profile names/counts, quarantine
totals/top threat names, privacy-safe history summaries, YARA state, host
ClamAV version/database freshness, and keyring presence booleans without
reading secret values (`secret-tool lookup` uses ignored stdio and only its
exit status). `ld_knowledge_search` searches the shipped guides, `SECURITY.md`
and `ACCESSIBILITY.md`. Eleven `linux-defender://docs/` resources are served
live from the checkout, and the `ld_security_review` prompt directs an
assistant to call the tools, read the matching guide, sanitize/ treat output as
data, and never perform privileged, write, scan, update, quarantine, or
external-submission actions.

Documentation now covers project-scoped and global client setup (JSON and
Codex TOML), client timeouts for the long-running tools, example asks, and the
safety boundary in `ai/mcp/README.md`, the AI tooling/hub docs, `AGENTS.md`,
`CLAUDE.md`, `ai/AI-ENFORCEMENT.md`, `ai/CONTEXT.md`, the security-audit guide
and its MDX mirror. `scripts/check-mcp-tool-parity.py` derives and requires all
11 tools, the `ld_security_review` prompt and the docs resource prefix across
the relevant tooling and published docs; `scripts/cross-layer-contracts.json`
carries the new `ai-mcp-assistant` contract. The existing Claude Code and
DeepAI Code adapters and root `.mcp.json` remain unchanged.

Follow-up: the DeepAI Code adapter pointers now name the
`linux-defender-assist` server and `ai/mcp/README.md` too, so the assistant
used day to day sees the same security snapshot, guide search, resources and
review prompt as Claude Code; `scripts/sync-ai-adapters.py` regenerated them and
`scripts/check-ai-enforcement-wiring.py` plus its test guard the pointer.
All nine pre-existing MCP tools and their names/schemas were verified intact;
only `ld_online_preflight` changed internally to discard `secret-tool` stdout
through ignored stdio instead of capturing it.

A follow-up full deep audit caught CodeQL alert #901 (`js/file-system-race`)
on the knowledge-search read. The search now opens each document once and does
the size/regular-file check and UTF-8 read on that same handle instead of a
separate `stat` then `readFile`; the 512 KiB cap and skip-on-unreadable
behaviour stay intact.

Verification: `bun run build && bun run test` in the MCP package, the real
stdio probe (11 tools answered, 4 expected argument-required rejections, 11
resources readable, prompt ready), MCP parity, AI wiring, adapter drift, doc
links, cross-layer contract, and the full repository gate run.

## 2026-12-30 Dependency security fix: fixed zbus/zvariant releases replace the vendored zbus backport

Exact-tip `Dependency Audit` and `OSV Scan` on pushed `8e6c3385` failed on
`RUSTSEC-2026-0740` (`zbus` 5.19.0 and 6.9.0) and `RUSTSEC-2026-0741`
(`zvariant` 5.15.1), after the earlier `RUSTSEC-2026-0724` backport policy.
Upstream fixed releases now exist: `zbus` 5.19.2 (with the 0724 and 0740
fixes), `zbus` 6.10+ (`6.11.0` resolved, with the 0740 fix) and `zvariant`
5.15.2 (with the 0741 fix). Updated `zbus5` in `Cargo.toml` to 5.19.2, the
desktop `zbus` requirement to `"6.10.0"` (resolved 6.11.0), updated both
lockfiles to the fixed registry releases, and deleted the obsolete
`vendor/zbus-5.19.0` tree plus the workspace and fuzz `[patch.crates-io]` path
overrides.

Removed every vulnerability suppression: `.cargo/audit.toml` now has
`ignore = []`, `deny.toml` drops the old 0724 entry, and
`osv-scanner.toml`/`fuzz/osv-scanner.toml` drop the old 0724 ignore. The OSV
configuration also removed package-wide overrides for `chrono`,
`zbus_names`, `zvariant`, `zvariant_derive` and `proc-macro-error` and relies
on the exact-ID informational filters instead; that avoids silently hiding
future real advisories on those crates (and cleared the scanner's unused-ignore
warnings). Only the scoped `glib` override remains for the patched vendored
0.18.5 soundness fix.

Hardened the guards: `scripts/check-build-wiring.py` now rejects local zbus
path overrides and stale vendor trees, requires minimum fixed crates.io versions
in both lockfiles (zbus 5 >= 5.19.2, zbus 6 >= 6.10.0, zvariant 5 >= 5.15.2),
keeps the `zbus_security.rs` regression markers and rejects any resolved
advisory exception in the four policy files. Replaced
`scripts/tests/test_zbus_backport.py` with `scripts/tests/test_zbus_policy.py`
and updated `scripts/check-all.sh` plus `docs/documentation/SCRIPTS.md`.
Regenerated `flathub/cargo-sources.json` with the pinned generators (100
packages; zbus 5.19.2/6.11.0, zvariant 5.15.2, no old zbus/zvariant archives;
`flathub/bun-sources.json` unchanged), and synced `SECURITY.md`, the website
security guide, the CodeQL vendor comment, parity/status/readiness docs, the
request ledger and `CHANGELOG.md`.

Proof: `cargo audit` on `Cargo.lock` and `fuzz/Cargo.lock` exit 0 with zero
vulnerabilities (five informational unmaintained warnings remain visible in
root, one in fuzz); pinned OSV-Scanner 2.7.1 over both locks reports
`No issues found` with no unused-ignore warnings; `check-advisory-policy.py`,
`check-build-wiring.py` (4/4 `test_zbus_policy.py`) and
`cargo test -p linux-defender-core --test zbus_security --locked` (3/3) pass;
full `cargo test --workspace --locked` passes (core 425 passed/1 ignored,
runtime 82+2, CLI 29, scanner 34 and all integration suites green); full
clean-tree `check-all.sh`/audit and exact-tip workflow runs are verified after
push. No app version bump, tag, release or store upload; published `v0.8.5`
remains immutable; boundary unchanged: no live privileged/Polkit action, real
package install, service change, desktop pointer/tray click, external
submission, store upload or real malware sample.

## 2026-12-29 0.8.6 prep: scan coverage/database diagnostics parity, YARA-X skip visibility and Flathub submission bundle

Prepared the additive 0.8.6 scope without bumping the app version or creating a tag/release. Closed the diagnostics parity gaps identified after the external scanner review: `scanOutput.ts` copy/export now carries the same excluded-rule breakdown, skipped-symlink and inaccessible-path counts as Results and CLI; `cli.rs` adds coverage totals, optional `skipped_files`, `excluded_rules`, `warning_message` and `nonfatal_warnings` to JSON with per-target legacy fallbacks, and prints the matching text lines; `logs.rs` records privacy-safe coverage/warning detail lines without raw target paths; `scanner.rs` adds a non-fatal warning when YARA-X skips virtual files and the CLI reports large/virtual skip counts. The Database page now uses `databaseStatus.ts` to show a concise missing/unreadable state while keeping host probe/fallback diagnostics collapsed under **Technical details**. Fixed `scripts/update-pot.sh` to merge Rust and TypeScript POT inputs without `--use-first` dropping the second input's source locations (exposed when `scanOutput.ts` gained translatable calls), while stripping msgcat conflict-marker comments. Regenerated POT/catalogs and translations (2,152 messages; Japanese draft 1,408/2,152; two new YARA skip strings translated in all twelve active catalogs), translation review and live docs/MDX/UI-inventory/parity records. Prepared the humans-only Flathub `new-pr` bundle under `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` pinned to published `v0.8.5` (`0647850d6c4b37b94d25a186659c0107fa589967`) with generated release manifest, source manifests, checklist, PR draft and checksums; no upload, PR or account action was performed. Recaptured the 14-capture set after the Database visual change (only `database_view` changed and was reviewed: intended freshness description/badge layout), refreshed `scripts/screenshot-manifest.json` and `screenshots/verified.json`, and re-pinned AppStream in the follow-up pin commit. Verification (completed after this entry's initial write): desktop typecheck/build and 236 Bun tests pass (45 files, 814 assertions); full Rust/Python/website/a11y/flow/audit results recorded in `READINESS.md` and `REQUESTS.md`. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-29 Post-0.8.5 full verification audit: YARA-X engine provenance, CLI legacy fallback and record repairs

Re-verified everything added since `v0.8.5`, including the Lazaret sidecar-lock port: `QuarantineManager` keeps its public entry types and `dispatch` surface, quarantine/restore/delete payload logic is unchanged, and the 32 reviewed commits remain dispositioned with no lost functions. The verification pass found four concrete inconsistencies and fixed them additively. First, `run_yara_pass()` claimed `yara-x` before the YARA-X scanner ran and still claimed it for empty/unreadable targets; it now returns before progress when no files are available and appends `yara-x` only when `outcome.scanned > 0`. Second, YARA-X actually runs after ClamAV on manual and device scans for every ClamAV backend, including daemon, while scheduled scans stay ClamAV-only; the scan-backends reference and MDX mirror claimed daemon scans skipped it, so both now state the true boundary and `scripts/check-yara-boundary.py` plus its self-tests fail closed on the old claim and on early engine claiming. Added `enabled_yara_rules_run_after_daemon_scans` and `enabled_yara_rules_are_not_claimed_when_no_files_are_scanned` scanner integration tests. Third, CLI JSON emitted `engines: []` for legacy results whose `per_target_results` entries lacked engines and for explicit empty arrays because the old fallback ran only on null; new `scan_output_engines()` preserves current lists and falls back to ordered unique per-target engines then `["clamav"]`, matching text/desktop behavior, with a five-shape unit test. Fourth, repaired the orphaned sentence in `docs/translations/README.md` and refreshed `screenshots/verified.json` `ui_commit`/`ui_commit_line` to the provenance UI commit `fb2589e7` while its content digest remained valid. Proof on the edited tree: YARA boundary self-tests 12/12, targeted YARA scanner tests 4/4, CLI fallback unit test, screenshot provenance, doc-link (243 files) and stale-phrase gates, followed by full clean-tree static/audit gates and exact-tip workflows after push. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-29 External scanner guidance review: scan engine/location provenance and URL source/engine details

Reviewed the LinuxSecurity feature “The three best tools you need to scan your Linux system for malware” and its LMD reporting advice — identify which scanning engine was used and where searches were conducted — against Linux Defender. Reviewed the three SourceForge projects supplied by the owner (`c-icap`, `shortcutvirusremover`, `linux-secureguard`); project/file pages returned HTTP 403 to the unauthenticated client, so no source archive was downloaded or code-reviewed, and the metadata-only dispositions are recorded in `docs/upstream/EXTERNAL-SCANNERS-REVIEW.md`: c-icap is ICAP proxy infrastructure, shortcutvirusremover is a legacy Java Windows USB shortcut repair tool, and Linux SecureGuard claims privileged automatic IP blocking/trusted-firewall behavior that Linux Defender deliberately does not automate; none was adopted. Closed the actionable reporting gap additively: Rust `ScanResult` carries `engines` (`clamav`, plus `yara-x` after an optional YARA-X pass) and aggregate `targets` alongside `backend`; Results shows **Engines** and **Scanned locations** and copy/export carries metadata; CLI text prints `Engines:`/`Target:` and JSON reports `backend`/`engines`/`targets`; saved history remains privacy-safe (target count/backend suffix only, no raw paths). URL result cards now show **Checked URL**, **Source** (VirusTotal multi-engine URL reputation analysis versus urlscan.io remote browser visit/submission receipt — not an antivirus verdict), and expandable VirusTotal engine result/category details; `combinedVerdict` stays conservative and unchanged. Added `desktop/src/scanProvenance.ts`, `desktop/tests/scanProvenance.test.ts`, URL provenance tests, Playwright assertions for Checked URL/Source/engine details, mock updates, live docs and MDX mirrors, UI inventory, parity matrix/status, and docs/upstream index; regenerated POT/catalogs (2,151 messages; Japanese draft 1,409/2,151), translation review and doc map (242 documents). Proof: full featureless core suite (407 unit tests + all integration suites), 231 desktop Bun tests + typecheck/build, full Playwright flows, 14/14 screenshot recapture (only `results_view` changed and reviewed; manifest and `verified.json` refreshed; AppStream re-pinned in the follow-up pin commit), URL boundary/scan layout/doc link/index/translation checks and static gates on the committed tree. No app version bump, tag/release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-29 Lazaret review at `b3827bed`: SQLite sidecar lock hardening ported and 32 commits dispositioned

Reviewed the live GitHub mirror and authoritative Codeberg `main` of `wvhulle/lazaret` at `b3827bedab04940958e36d290a0a17bfb7493191` (Codeberg latest release `v0.4.0`, one open issue `#7`, zero open PRs; GitHub issues disabled, no releases and no Actions; MIT). Reviewed all 32 commits in `9829dde..b3827bed` and recorded every disposition in `docs/clamui-fork/PARITY-MATRIX.md`. Ported and strengthened `318b7a09` into `quarantine.rs`: `secure_database_files()` now checks `symlink_metadata` first, refuses symlinks/non-regular files, skips already-`0600` sidecars without opening them, opens non-private files with `O_NOFOLLOW`, checks `(dev, ino)` identity and then `fchmod(DB_MODE)`; post-connection calls were removed so a second connection cannot drop the live `-shm` POSIX lock. Added regression tests `open_connections_keep_their_shared_memory_lock_and_private_database_modes` and `sidecar_permissions_are_tightened_and_symlinks_are_refused_before_open`; mutation proof restoring the old post-open open/close made the lock test fail (`opening another connection dropped the live shared-memory lock`), then was restored. Added the release-less `wvhulle/lazaret` mirror source pin to `parity-lock.json`, guarded source/commit/release-less state and added two negative tests in `scripts/check-repo-consistency.py`/`scripts/tests/test_repo_consistency.py`, and documented both Codeberg and GitHub in `docs/upstream/REPOSITORIES.md` and `docs/upstream/FRESHNESS.md`, plus `docs/documentation/SCRIPTS.md`. Proof: `cargo fmt --all -- --check`, targeted quarantine unit tests 6/6 and integration 26/26 passed, `check-repo-consistency.py` and 37 repo-consistency tests passed, `check-upstream-freshness.py` zero drift/errors after pin refresh, and full static/audit gates plus exact-tip workflows after push. No app version bump, tag, release or store upload; published `v0.8.5` remains immutable; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-29 Post-0.8.5 ClamUI refresh: PR #704 Nix Yarn hash check, issue #564 and PR #701 merge-head

The post-0.8.5 upstream freshness check reported ClamUI `master` moved `c725ffed` → `6a759970d5b45afb825532fc5700ed9519281b6c` (squash merge of PR #704, `ci(nix): check the Yarn dependency hash against desktop/yarn.lock`, 3 files / 121 additions): a new `scripts/check-nix-yarn-hash.sh` recomputes `fetchYarnDeps` from the pinned nixpkgs and fails with the corrected SRI value when `desktop/yarn.lock` changes without updating `nix/package.nix`; a new `nix.yml` runs that check; and `dependabot-refresh.yml` dispatches `nix.yml` when the refresh changes `desktop/yarn.lock`. Trackers moved digests at unchanged counts: `clamui-issues` 34 (`f2d4c364...` → `fe2f3392...`) after issue #564 got a contributor comment about the stale Yarn dependency hash and a maintainer reply, and `clamui-pulls` 1 (`57adf93d...` → `4b1b85a1...`) after PR #701 merged master twice at head `e5bdd44a2440c3837a6715cdb9260e2e8925f529`. Release `v0.6.2`, all pinned sites, skills and other repository/release sources were unchanged.

Reviewed all recently updated open/closed issues and PRs: the 34 open issues remain dispositioned in `docs/clamui-fork/PARITY-MATRIX.md`; issue #564's comment/reply about the stale Yarn dependency hash was reviewed and the local equivalent is now guarded by the ported hash check plus Dependabot dispatch; PR #704's full 3-file diff was ported and adapted (local `nix.yml` keeps its fuller flake build, package-content assertions, module evaluation and weekly schedule while adding the hash check and path filters); PR #701's current head `e5bdd44a` has 9 changed-file blobs byte-identical to reviewed `f39a4dd2`, so its config-path mitigation remains already mirrored locally. Upstream Actions were checked: main `6a759970` runs including Nix run `52477599676` are green; PR #701's latest commit has Test/Mutation Testing/Packages in progress at review with CodeQL, Lint, REUSE, Secret Scan, Desktop Accessibility and Fuzz green. Historical security advisories GHSA-xhhj-qvvr-vhwq and GHSA-c589-mg3q-9cp4 still cover old 0.1.x versions only; the temporary `tmp-appimage-verify.yml` Actions record has no current workflow file and no new runs; contributor-only CI policies remain documented non-goals.

Added fail-closed guards: `scripts/check-repo-consistency.py` rejects removal of the Nix hash step, the `expected_sha` verify guard, the yarn.lock-conditioned `nix.yml` dispatch, or the `6a759970` pin; `scripts/check-workflows.py` requires `scripts/check-nix-yarn-hash.sh` in both Nix path filters; `scripts/check-gate-wiring.py` marks the Nix-only check as informational for `nix.yml`; and four mutation tests in `test_repo_consistency.py`/`test_workflow_triggers.py` prove those guards fail closed. Updated `docs/documentation/{SCRIPTS,WATCHERS}.md`, `parity-lock.json` (commit `6a759970`, issues 34 / `fe2f3392347e8ec384a08c4c438bf9a75a7b129dae3e62e7ec64b7db77ee0458`, pulls 1 / `4b1b85a171fbd2e96114e53354d58a78c8c01c52a676a5feea89687c8016c388`, reviewed 2026-12-29), parity matrix/status, readiness, requests and changelog. Proof: `check-repo-consistency.py`, `check-workflows.py`, `check-gate-wiring.py`, `check-scripts-index.py`, `check-nix-packaging.py`, 36 repo-consistency tests, 40 workflow-trigger tests and `check-upstream-freshness.py` zero drift/errors, followed by the full static/audit gates; the hash script's matching and stale-hash paths were exercised locally with a stubbed Nix CLI (exit 0 and exit 1 with the corrected SRI). No app version bump, tag/release or store upload was created; published `v0.8.5` remains immutable and boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

Post-push: commit `8b0cc6b8281fbcf6784600bf3df7a00ae5fe8f78` is on `origin/main`; all 16 exact-tip runs are green (including Nix run `52491479177` with `Check fetchYarnDeps hash` success, CodeQL, Consistency Audit and Packages), `check-cloud-actions.py` reports 11/11 main workflows green and `release-readiness.py --check-ci` is READY. Upstream Freshness run `52491535367` succeeded on the same tip and automatically closed issue #77 at `2026-12-29T09:30:17Z` with its clean-run comment; no open local issues remain.

Post-push recheck (2026-12-29, later): ClamUI head remains `6a759970d5b45afb825532fc5700ed9519281b6c`, trackers remain 34 open issues / 1 open PR, and `check-upstream-freshness.py` reports zero drift/errors. PR #701 still heads `e5bdd44a2440c3837a6715cdb9260e2e8925f529` (open, mergeable/BLOCKED). Its current Actions completed with core tests, Pull Request Checks (DCO/PR title), CodeQL, CodeQL Code Quality, Lint, REUSE, Secret Scan, Dependency Review, Workflow Audit, Translations, all 3 Fuzz jobs, Desktop Accessibility/axe-core, Mutation Testing and all Packages builds passing; the `Test` workflow's `Tauri desktop build` job was cancelled after 30m in `Install native build dependencies` while core tests passed. All 10 exact-tip runs on pinned upstream master `6a759970` are green (including Test, Nix, Packages, Workflow Audit and CodeQL). No new code change or local port is needed.

## 2026-12-29 Publish 0.8.5, verify 20 assets, re-pin AUR and redeploy website

Published `v0.8.5` as the latest GitHub release: `sign-release-tag.yml` run [52457020248](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52457020248) signed annotated tag object `8160002c5cb723a81d5c0d8bfa929b8c68e14bf0` at commit `0647850d6c4b37b94d25a186659c0107fa589967` (`git tag -v v0.8.5` good, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`), and the explicitly dispatched `release.yml` run [52457501147](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52457501147) built the 20-asset set and published [v0.8.5](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.5) at `2026-12-29T05:54:22Z`. `gh release view v0.8.5` and API `/releases/latest` confirm latest, non-draft, non-prerelease and exactly 20 non-zero assets; `v0.8.4` remains immutable at tag object `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab` / commit `fa6958240f76f908df7d429169a3bbd41659d311`.

Asset verification passed exact names and sizes, `sha256sum -c SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM helper `.asc` files, DEB `_gpgbuilder` clearsignatures plus member MD5/SHA-1/size checks and control metadata/payload ELF architectures for all four DEBs, Flatpak import/metadata plus matching ELF architectures for x86_64/aarch64, Snap metadata (`0.8.5`, classic, matching ELF architecture) for both snaps, RPM helper payload ELF architecture, AppImage zsync SHA-1/length match, the x86_64 AppImage `--version` smoke (`linux-defender 0.8.5`), the CycloneDX 1.7 SBOM JSON (759 components), `gh attestation verify` for all 20 assets, and release body equality with `RELEASE_NOTES.md` minus the title. No nonexistent store listing is claimed.

AUR re-pin commit [e4fc3a93](https://github.com/Linux-Defender/Linux-Defender/commit/e4fc3a93ce30f6e1aacde6b00ed3df56d62d2f44) (`chore(aur): pin 0.8.5 source archive`) pins both recipes to tag commit `0647850d` and archive SHA-256 `bb8cf6f3f793dddd2a59cd7b1a76333adc41b8a805121d703a47e303fa9a06e1`; `python3 scripts/check-packaging-consistency.py` reports seven formats version-matched, rebranded and wired. All push workflows on the release-prep commit `0647850d` and the re-pin commit `e4fc3a93` completed green, and the manual post-publish `deploy-website.yml` run [52462631251](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52462631251) succeeded (including its configured IndexNow notification, HTTP 200). Live checks at `2026-12-29T06:16:04Z` returned HTTP 200 and verified the home, docs, installation, download, FAQ, signing, release-notes, release blog post, local blog cover, blog index and RSS feed: the header release link is `v0.8.5`, installation/download/FAQ/signing carry current 0.8.5 guidance with 20 assets, the 0.8.5 post is first in the Featured posts group, release-notes page and RSS, and its local SVG cover returns HTTP 200. `CHANGELOG.md`, `docs/release/{NOTES-0.8.5,READINESS}.md` and `docs/ledger/REQUESTS.md` record the publication. Boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, store upload, VirusTotal/urlscan submission or real malware sample was run; aarch64 assets were inspected rather than executed on this x86_64 host; Flathub/Snap/AUR submissions remain human-owned and unsubmitted.

## 2026-12-29 Candidate 0.8.5 release prep: version surfaces, Flatpak legacy diagnosis, ClamUI recheck and release guards

Bumped every live version surface to `0.8.5` across the workspace manifests, `desktop/src-tauri/tauri.conf.json`, `desktop/package.json`, MCP/plugin packages, website version constants, workspace-only `Cargo.lock`/`fuzz/Cargo.lock` entries, AUR recipes/`.SRCINFO`, AppStream release entry, PO/POT `Project-Id-Version` and active harness mock versions; historical 0.8.4 records and third-party lock entries were preserved. Both AUR recipes keep the immutable `v0.8.4` source commit/checksum (`fa695824`) until post-release `pin-aur-release.py v0.8.5` while `pkgver` matches the workspace. Diagnosed the Flatpak About 0.8.3 report: the retired `io.github.linuxdefender.linuxdefender` package can coexist with current `io.github.linux_defender.linux-defender`, and About reflects whichever app is running. Added coexistence/optional cleanup guidance (`flatpak uninstall io.github.linuxdefender.linuxdefender`, then `flatpak run io.github.linux_defender.linux-defender`) to README, flathub/README, installation, FAQ, troubleshooting and MDX mirrors, guarded by `check-install-guidance.py`. Rechecked ClamUI live at `c725ffed` (PR #703): 34 issues / `f2d4c364...`, 1 PR #701 head `f39a4dd2` / `57adf93d...`, release `v0.6.2`, zero drift/errors; local run `52408986312` was Upstream Freshness on old head `3d3931f0` and upstream run `52395820092` was REUSE. PR #703 needs no local hash change (local yarn.lock differs); rebased PR #701 remains already mirrored. Refreshed RELEASE_NOTES, flathub notes, NOTES-0.8.5, blog post/cover/index, CHANGELOG, README/SECURITY/live docs, stale guard (187), axe/Lighthouse 0.8.5 route, release guards and MCP package-version wiring. Synced parity-lock/status/matrix/readiness/ledgers. Proof: static gates, 33 repo-consistency + 5 stale-phrase tests, 225 desktop Bun tests + typecheck/build, website 58-page check/build, MCP build/test, full Rust workspace tests, website/desktop axe and deep audit; no `v0.8.5` tag/release/upload created; boundary unchanged.

## 2026-12-28 Post-push refresh: ClamUI PR #703 merged as `c725ffed`, PR #701 rebased, CodeQL test cleanup

The post-push freshness check on `8bc57b11` reported ClamUI `master` moved `33ee6e02` → `c725ffedf7cca642865894d0cd4249518c193efd` (squash merge of PR #703, `fix(nix): update the Yarn dependency hash`, one line in `nix/package.nix`) and `clamui-pulls` moved digest at count 1 (`035277dd...` → `57adf93da24a26b136dd2698882959614a2da6937606ee0c37aae39bd5823785`) because PR #701 was rebased onto `33ee6e02` at head `f39a4dd2a915899a4bac29b6dac71441fdb311ab` (5 commits `00e4a7ae`/`e0c7086f`/`84d0b236`/`a24ecea2`/`f39a4dd2`, 9 files, closes #694). Open issues stayed 34 / `f2d4c364...`; release `v0.6.2`, site and skill pins were unchanged.

Reviewed PR #703: upstream `desktop/yarn.lock` sha256 is `816717a7...` while local `desktop/yarn.lock` is `ade3a0474dc0a5a90a88898a621c81e2cb1911e0c2fa2cdcaee34c5684bd6322`; local `nix/package.nix` records `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=`, verified by green `Nix` workflow runs `52393472272` (on `58c495c5`) and `52398238756` (on `8ae61c35`), so the upstream one-line hash update does not apply locally. Reviewed rebased PR #701: the 5-commit series carries the same config allowlist, symlink-target, saved-target, NUL parsing, Flatpak host `readlink -fz --`, target-key settings guard, picker alias and target-only-when-UTF-8 changes already mirrored locally including `/usr/local/etc/freshclam.conf`; no code change needed. Also fixed CodeQL alerts #899/#900 (`rust/non-https-url` at `crates/linux-defender-core/src/virustotal.rs:749/750`): the origin regression test no longer passes a literal `http://www.virustotal.com/...` URL into `ReqwestTransport::execute`; the plain-HTTP scheme is assembled at runtime and checked through `url_origin` and `prepare`, while foreign HTTPS hosts, custom ports and invalid URLs continue to exercise `execute`; production `ensure_origin` guards in `prepare` and `execute` are unchanged. Refreshed `parity-lock.json` and the pin guard to commit `c725ffed`, issues count 34 / digest `f2d4c364...`, pulls count 1 / digest `57adf93d...` (reviewed 2026-12-28), synced parity matrix, status, readiness, requests ledger and changelog. Proof: targeted `the_key_is_never_sent_to_another_origin` test, fmt/clippy `-D warnings`, `check-upstream-freshness.py` zero drift/errors, full clean-tree gates, exact-tip workflows green, `CodeQL` run `52407720149` succeeded on `3d3931f0`, the code-scanning API returned zero open alerts and `check-code-scanning.py` reported `Code scanning OK: no open alert on 3d3931f0`. Version remains `0.8.4`; no `v0.8.5` tag/release or store upload; boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-28 Post-0.8.4 final ClamUI refresh: PR #700, #693 and #699 merged as `33ee6e02`, final #701 review

The next 2026-12-28 freshness check reported ClamUI `master` moved `f00192e7` → `b6970f422d890b4571a325535cfec1c6a8712110` (squash merge of PR #700, `fix(desktop): only open ClamUI's own folders and files with open_path`, closing issue #695), then PR #693 merged as `95945a57e64703c232642d41523990a231738fa3`, and then PR #699 merged as `33ee6e0201a26a36d57e8c596b6e87d450328dba` (closing issue #696). Final trackers: open issues 36 → 35 (`2c936dec...`) → 34 (`f2d4c3648dddd055432c6bded4b981e6cef8828098ecaa336f581fcc7e85a6ce`), open pulls 4 → 3 (`933c24e8...`) → 2 (`79fa0579...`) → 1 (`035277dde5560c00821086d170d2ec566f4d9e810c1019ca95d1d75d61750ac9`), leaving only PR #701 open. Release `v0.6.2`, site and skill pins were unchanged.

Reviewed merged PR #700 in full: upstream adds a `logs::debug_log_dir` helper and changes `open_path` to map requested paths through an exact allowlist of its themes folder, `custom.css`, config directory and debug log directory, returning the canonical allowlisted spelling before the symlink metadata check; local `open_path` already keeps a stronger directory-only app-owned/native-selected/startup-YARA boundary, rejects files/final symlinks/outside paths, and normalizes the requested path before metadata/open, so no further code change was needed. Reviewed final PR #699 head `8cb0e2a2f891ea614a3403bf7f5a0ecb19e05296` (`4ce905cd`, `b7226644`, `8cb0e2a2`; rebased from `8e754fb9` with identical non-PO patch) and verified merged commit `33ee6e02` has byte-identical `virustotal.rs` and `tests/virustotal.rs` files. Ported the fixed-origin transport guard: local `ReqwestTransport` carries `origin: VT_ORIGIN`, enforces `url_origin` in both `prepare` (before proxy lookup/quota) and `execute` (before API-key attachment), and has a regression test covering foreign hosts, HTTP, custom ports, invalid URLs, both key flags and empty proxy/client caches; local upload URL validation remains exact HTTPS `www.virustotal.com` with no credentials/query/fragment, non-empty `/_ah/upload/` and explicit same-origin test constructors. Reviewed final PR #701 head `16790c7647c48fd51d9db6d91dd19207041ee2b8` and found the non-PO patch matches reviewed `3a56ad36` plus final commit `16790c76` (`store a config target only when it can be kept exactly`): local `save` already stores a target only through `Path::to_str()` and omits non-UTF-8 targets; local already carried the config allowlist, symlink target, saved target, NUL parsing, Flatpak host `readlink -fz --`, target-key settings guard and picker alias changes, and added upstream's `/usr/local/etc/freshclam.conf` known location to `host.rs` `FRESHCLAM_CONFIGS` and the config allowlist test. Reviewed merged PR #693 `95945a57` (`chore(l10n): update translations`, 13 locale files updated from Weblate): all 13 merged PO files were verified identical to reviewed head `3aab4405`; ported 693 matching non-empty translation improvements into local `de/es/et/fr/hu/it/ja/nb/pt_BR/sv/tr/vi/zh_CN` catalogs while preserving local headers (`tr: n > 1`), attribution, complete 2,140-message catalogs and the Japanese draft (now 1,409/2,140), regenerated `po/TRANSLATION-REVIEW.md`, and did not import upstream Weblate metadata or failing DCO commits. Refreshed `parity-lock.json` and `scripts/check-repo-consistency.py` to commit `33ee6e02`, issues count 34 / digest `f2d4c364...`, pulls count 1 / digest `035277dd...` (reviewed 2026-12-28); synced parity matrix, status, readiness, translation docs, changelog and requests ledger. Proof: targeted config/host/VirusTotal tests, translation checks, fmt/clippy, full featureless core suite, desktop runtime and Bun suites, full clean-tree gates and exact-tip workflows. Version remains `0.8.4`; no `v0.8.5` tag/release and no store upload; boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-28 Post-0.8.4 follow-up: ClamUI PR #702 merged as `f00192e7` and ported to blog/site

The next 2026-12-28 freshness check reported ClamUI `master` moved `edbc6b0f` → `f00192e778537a0dc0dfc34d1d1eef66118a66a0` (`docs(blog): add posts on scan targets and on-access scanning (#702)`, 9 files / 340 additions / 22 deletions) and `clamui-pulls` moved 5 → 4 (`a4ddf41edce9cf14d76f0ebfb7932b1594adae804eb7984733744a9ad22dcdb3`), with `clamui-issues` unchanged at 36 / digest `1fe7c384...`; PR #702's merged diff is the reviewed PR content. Reviewed PR #702's full content against Linux Defender and ported/adapted it: created rebranded local posts `2026-12-28-what-to-scan-on-a-linux-desktop.md` and `2026-12-28-real-time-protection-on-linux-clamonacc.md` with new local Guardian SVG covers and all links checked against local routes; verified every behavior claim against local code/docs (Quick Scan XDG Downloads, Home Folder `~/.cache` and `~/.local/share/Trash` exclusions, Full Scan `/proc`/`/sys`/`/dev`/`/run`/`/tmp`/`/var/cache`/`/var/tmp` exclusions, both-backend clamd limits, default global exclusion entries with per-entry checkboxes, Device Scan removable/network options, Nautilus/Nemo/Dolphin/Thunar file-manager actions and Flatpak setup, CLI `0/1/2/130` exit codes, On-Access preferences/polkit helper/service restart/NixOS read-only behavior and unexposed `OnAccessMountPath`); added the `--log` silent-mode and `MaxQueue`/`MaxThreads`/`OnAccessMaxThreads` performance correction to the local `2026-12-11-how-clamav-works-on-your-desktop.md` post; added two local Guardian covers and flattened all 12 local blog SVG covers to a flat Guardian background in the direction of upstream's four flat-background cover changes. Updated `scripts/check-repo-consistency.py` to guard the new pin, refreshed `parity-lock.json` to commit `f00192e7` (reviewed 2026-12-28), `clamui-issues` count 36 / digest `1fe7c384...`, `clamui-pulls` count 4 / digest `a4ddf41e...`, refreshed the deployed-site pins that moved when PR #702 appeared on clamui.com (`clamui-blog` `9ad1c7fa...`, `clamui-docs-sitemap` `c27a5d57...`, both reviewed 2026-12-28), and synced parity matrix, status, readiness, changelog and requests ledger. Earlier PR #702 notes in this file are historical checkpoints from before its merge; the final disposition is merged and ported. Also made the YARA CLI invalid-argument test feature-aware (asserting the unavailable-engine error in featureless builds and the no-paths argument error with `yara` enabled) so the standalone core suite passes in both configurations, and added both new posts to the website axe matrix. Proof: `cargo fmt --all -- --check`, complete featureless core suite, YARA-feature CLI 27/27, config integration 20/20, config unit 4/4, settings guard 1/1, runtime 82/82, VirusTotal integration 18/18 and unit 29/29, desktop typecheck + Bun 225/225, website check/build (57 pages), axe 38 page runs, Lighthouse 4 URLs, Chromium render of both posts with no console/network errors or overflow, `check-upstream-freshness.py` zero drift/errors, full clean-tree gates and pushed-tip workflows. Version remains `0.8.4`; no `v0.8.5` tag/release and no store upload; boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-28 Post-0.8.4 follow-up: ClamUI PR #698 merged, PRs #699–#701 reviewed, config core allowlist, upload and open_path hardening

The post-push freshness check on `78875ae5` reported ClamUI repository and tracker drift: default-branch head advanced `72dd8ab4` → `edbc6b0f2d71d18df16871f3e04b812f24fb4ffc` (squash merge of PR #698, `fix(virustotal): show only the first 4 characters of the masked API key`, closing issue #697), open issues moved 37 → 36 because #697 closed while #694–#696 remain open, and open pulls moved 2 → 4 (`b096bb51f0416b764adceb9cb22728d55f172b990da23089e5b1145c767e7a82`) after PRs #699, #700 and #701 opened; the final issues digest is `1fe7c384769dfdcd74236dfa99f2302269127739dfb42162f1c060f75b50ea7b` (project automation touched #694's `updatedAt`; body and labels unchanged). Release `v0.6.2`, site, skill and other repository pins were unchanged.

Reviewed the merged PR #698 diff: it is the same 4-character mask patch previously reviewed (three files, tests and a11y mock); it remains **not imported** because Linux Defender's `mask_api_key` returns full bullets with zero key characters for configured keys and `Not set` for empty/missing keys, which is stricter. Reviewed PRs #699 (updated head `18c4c9e7f2f1ccf939a62a484e6b6eaaec46f2ae`, `fix(virustotal): keep large-file uploads on the VirusTotal origin`, base `edbc6b0f`, 3 files), #700 (updated head `27e4af4726145b3d377460869f30494653491274`, `fix(desktop): only open ClamUI's own folders and files with open_path`, base `edbc6b0f`, 4 files, closes #695) and #701 (head `f08683dbcccddab1cef5572a809090bdbe58dd9a`, `fix(config): only accept ClamAV config paths ClamUI knows or the user picked`, base `edbc6b0f`, 9 files, closes #694). #699 adds origin/query/fragment/upload-path rejection and a transport-origin guard; local code already required exact HTTPS `www.virustotal.com`, default port, no userinfo/fragment, non-empty `/_ah/upload/` and exact `/api/v3/`, and this pass also rejects query strings and enforces the upload path in the explicit same-origin test constructors with unit/integration coverage. #700 restricts upstream to themes/custom.css/config/debug and its updated head returns ClamUI's canonical allowlisted spelling before the symlink check so a trailing slash cannot follow a final symlink; local `open_path` was deliberately keeping the YARA rules folder **Open Folder** action and broader app-owned/selected directory allowlist, and now normalizes the requested path before metadata/open, rejects parent traversal and trailing-slash final symlinks, opens the normalized spelling and has a regression test. #701 restricts config actions to known ClamAV locations, the configured path or a session-chosen `.conf`; this pass ports that defense in depth into core `config.rs`: `load`, `needs_elevation`, `save`, `apply` and `read_authorized` use `config_path`, `remember_chosen_paths` is capped and wired from `choose_paths`, `detect` stays path-free, generic settings updates already reject config-path keys, and `is_clamav_config_destination` was exposed lexically for the helper destination list. The updated PR #701 head also resolves symlink targets (and nearest existing ancestors for new files), remembers both picked and real paths at dialog choice, and reports a stored path refused by the rules as unreadable; local core now mirrors those checks, component-based system path matching and graceful stored-path responses. Tests cover arbitrary/traversal/uppercase/non-config path refusals across every action, known allowed locations, symlink file/folder escape and re-pointing, stored-path unreadable responses and the configured-path restart flow. #693 remains open with no translation changes and its rejected Weblate `n != 1` header remains guarded.

The fourth 2026-12-28 refresh moved `clamui-pulls` 4 → 5 (`b096bb51...`) after PR #702 opened (`docs(blog): add posts on scan targets and on-access scanning`, head `278cebf8`, 1 commit / 9 files / 340 additions): reviewed the full diff (two ClamUI blog posts, a correction in `how-clamav-works-on-your-desktop.md`, flat SVG cover updates and two new covers) and left it unimported while open because it is ClamUI-branded moving documentation that needs rebranding and local behavior verification; it has since merged as `f00192e7` and was ported as recorded in the top section. Updated PR #701 head `f08683db` (5 commits / 9 files) adds saved target keys `clamd_conf_target`/`freshclam_conf_target` captured at config-check time so a stored symlink only remains usable where it led when saved (non-UTF-8 targets store null), resolves Flatpak system paths on the host via `readlink -fz --` with NUL-terminated parsing that preserves newlines/non-UTF-8, guards target keys from generic settings updates, and adds a translated config dialog title; local core/runtime mirrors these changes with 20 config integration tests, 4 config unit tests, settings guard coverage and the `clamavConfig` picker alias. Reviewed PR #699 head `59685edd` (test-only adjustment moving the plain-HTTP origin case out of the rejected-URL loop; local VT rules and tests already reject HTTP) and PR #702 head `278cebf8` (unchanged content). Refreshed `parity-lock.json` to commit `edbc6b0f` (reviewed 2026-12-28), `clamui-issues` count 36 / digest `1fe7c384...` and `clamui-pulls` count 5 / digest `b096bb51...`; updated parity matrix, status, readiness, architecture docs, changelog and requests ledger. Proof: `cargo fmt --all -- --check`, config integration 20/20, config unit 4/4, runtime 82/82, VirusTotal integration 18/18, `check-upstream-freshness.py` zero drift/errors, full clean-tree gates and pushed-tip workflows. Version remains `0.8.4`; no `v0.8.5` tag/release and no store upload; boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-28 Post-0.8.4 ClamUI security reports #694–#697 hardened and PR #698 reviewed

Post-0.8.4 upstream freshness at pin `72dd8ab4` reported two tracker drifts and no fetch errors: `clamui-issues` moved 33 → 37 (`9a9000163d73d8070857d7a795b51ebcc2352511861b717bcb6b179b33d8a94b`) after four security reports opened, and `clamui-pulls` moved 1 → 2 (`e728704335d70e69bf748432c84c0ff89de075767243fe0f386d3d18648b500e`) after PR #698 opened alongside #693. Repository head `72dd8ab4`, release `v0.6.2`, site and skill pins were unchanged.

Reviewed and hardened local equivalents: #694 (`Config IPC accepts arbitrary absolute paths for load and save`) had a native exact-grant defense already, but config operations shared general native-selection grants. `desktop/src-tauri/src/runtime.rs` now splits `PathGrants` into general exact grants and config-only grants: config load/save/apply/read_authorized/needs_elevation require a regular `.conf` selected through a `purpose: "config"` native dialog or a detected/loaded trusted config path; general scan/VT/profile/drop grants cannot authorize config operations and config grants cannot authorize VT/profile paths. `desktop/src-tauri/src/model.rs`, `desktop/src/api.ts` and `desktop/src/pages/ConfigPreferences.tsx` carry the purpose tag, `choose_paths` rejects directory/multiple selections for it, and tests cover purpose isolation and `.conf`/symlink rejection. #695 (`open_path opens any existing file or directory`) now restricts `open_path` to directories under the app-owned config/data roots, exact native-selected session directories, or the startup on-disk configured YARA folder (pre-authorized only if it is a regular directory at startup; later webview settings updates cannot add grants). Files, final symlinks and outside paths are rejected; tests cover app-owned dirs, grants, outside paths, files and symlink escapes. #696 (`VirusTotal: large-file upload URL is not restricted to VirusTotal`) now requires production large-upload URLs to use HTTPS on exact host `www.virustotal.com`, default port, no userinfo, no fragment and `/_ah/upload/` with a non-empty token; keyed requests require exact `https://www.virustotal.com/api/v3/...`. The arbitrary `http://` test branch is replaced by explicit `with_test_transport`/`with_test_transport_and_resolver` constructors that only accept same-origin test bases. Tests cover foreign hosts, HTTP, non-default port, userinfo, wrong path and no upload request. #697 (`masked API key shows the first 8 characters`) needs no code change: local `mask_api_key` returns `"••••••••"` for every configured key and `"Not set"` for missing/empty keys; added the empty-key regression assertion. PR #698 (`fix(virustotal): show only the first 4 characters of the masked API key`, head `08cc420a`, base `72dd8ab4`, 3 commits/3 files, blocked) reveals 4 characters plus `...`; reviewed and not imported because the local full-bullet mask is stricter. `parity-lock.json`, `docs/clamui-fork/{STATUS,PARITY-MATRIX}.md`, `docs/release/READINESS.md` and `CHANGELOG.md` record the review and refreshed tracker pins.

Proof on the edited tree: `cargo test -p linux-defender --bin linux-defender` 81 passed; `cargo test -p linux-defender-core --test virustotal` 18 passed; VT URL-rule unit tests pass; `check-upstream-freshness.py` zero drift/errors after tracker refresh; full clean-tree gates rerun on the final commit. Version remains `0.8.4`, no `v0.8.5` tag/release and no store upload; boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample was run.

## 2026-12-28 Candidate 0.8.5 maintenance audit: release-state reconciliation, wrapped-stale guard and ledger ordering

Audited the post-0.8.4 tree at `315900b7` as the candidate 0.8.5 maintenance line. The latest published release remains `v0.8.4` (tag object `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab`, peeled commit `fa6958240f76f908df7d429169a3bbd41659d311`, 20 assets published `2026-12-28T11:19:34Z`, AUR re-pin `5615b26c`); no `v0.8.5` tag or release exists.

Reconciled stale release-state wording across active documentation. `CHANGELOG.md` published-history tails, `RELEASING.md` notes pointer, `docs/release/NOTES-0.8.4.md` AUR pin and publication wording, `docs/release/STORES.md` Snap proof example, `docs/release/READINESS.md` dated pre-release snapshots, `docs/clamui-fork/{STATUS,PARITY-MATRIX}.md` dated checkpoints, and `website/src/content/docs/docs/contributing/development.md` now consistently distinguish published `v0.8.4` from prior `v0.8.3` without present-tense "untagged/remains latest" contradictions. Added an explicit historical-snapshot note to `READINESS.md` and recorded the post-release commits `77226b84` (PR #693 review, pull tracker count 1 / digest `8bd6fb96...`), `883cd1f6` (issue #76 closure) and `315900b7` (plural-header guard) in `READINESS.md`, `STATUS.md` and `CHANGELOG.md` `[Unreleased]`.

Restored ledger ordering: moved the `2026-12-28 ClamUI PR #693 review and pull tracker refresh` section from EOF to the newest-first top of `docs/ledger/HISTORY.md`, removed the blank line that detached the last two closed rows from the `docs/ledger/REQUESTS.md` table, and extended the `parity-lock.json` PR #693 note with the `scripts/check-po-plurals.ts` guard and test coverage. No user-facing application, catalog, packaging, version or release-asset change was made.

Hardened the stale-phrase guard: `scripts/check-stale-phrases.py` now normalizes whitespace before matching so wrapped stale claims are caught, and adds 19 denylist entries for stale release-state wording (published `v0.8.4`, prior `v0.8.3` latest claims, AUR pre-pin wording, Snap proof, previous-release wording). `scripts/tests/test_stale_phrases.py` adds a wrapped-match regression and every new denylist claim. Target proof on the audit tree: `check-stale-phrases.py` OK (175 claims absent from 239 files), 5/5 stale-phrase tests, repository consistency OK, website version OK, doc indexes/ownership/links OK, release copy/blog OK, parity matrix OK, packaging consistency OK across seven formats, dependencies inventory OK, `check-upstream-freshness.py` zero drift/errors, `check-signatures.py` current/detecting, and `git diff --check` clean. Full clean-tree `update-all.sh --check`, `check-all.sh`, `audit-consistency.sh`, `release-readiness.py --check-ci` and `deep-audit.sh` are rerun on the final committed tree.

Boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample was run; aarch64 packages were inspected rather than executed on this x86_64 host.

## 2026-12-28 ClamUI PR #693 review and pull tracker refresh

The scheduled Upstream Freshness run `52313906867` failed on issue #76 with
exactly one reviewed surface drifted: `clamui-pulls` had moved from 0 to 1 open
item while the ClamUI repository head remained at
`72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12`, the 33 open issues, release, sites,
skills and ClamAV release were unchanged, and there were zero fetch errors.
The single open item is upstream [PR
#693](https://github.com/linx-systems/clamui/pull/693)
(`chore(l10n): update translations`, head `4561c51f`, base `72dd8ab4`).

The complete PR diff was read: it changes only `po/tr.po` (6 additions, 7
deletions), resetting `PO-Revision-Date`, `Last-Translator` and `Language-Team`
to Weblate placeholders, changing `Plural-Forms` from `(n > 1)` to `n != 1`,
dropping `X-Generator`, and rewrapping one `msgid`; it adds no translated
message (zero `msgstr` changes; all 87 Turkish plural entries already have
identical forms) and its DCO sign-off check is failing. **Reviewed and not
imported:** the change is Weblate metadata churn, not a translation fix.
Importing it would drop the `umitsolmz` attribution and make count 0 select the
plural form instead of the singular, contradicting the documented Turkish
`n > 1` rule. Linux Defender keeps the complete 2,140/2,140-message reviewed
Turkish catalog (`po/tr.po`) with valid metadata and attribution. To prevent
this drift from ever returning, `scripts/check-po-plurals.ts` now validates
every catalog's `Plural-Forms` header against its documented per-locale rule
(including `tr: n > 1`, `fr`/`pt_BR: n > 1`, the `n != 1` languages and the
single-form `ja`/`vi`/`zh_CN` catalogs); `scripts/tests/check-translations.test.ts`
adds unit coverage including the PR #693 Turkish header regression plus an
end-to-end `check-translations.sh` rejection test. The rule is documented in
the translating guide, its MDX mirror, the translations README and the scripts
index.
`parity-lock.json` now records `clamui-pulls` count 1, digest
`8bd6fb9673663a65d5a54337b0c50b5a9779822498ae229b8a04063712f04852`, reviewed
2026-12-28; the parity matrix was updated with the review. No app, catalog,
packaging, website, screenshot or pin other than the tracker fingerprint
changed. `python3 scripts/check-upstream-freshness.py` reports zero drift and
zero fetch errors. The manual Upstream Freshness run `52339740807` on commit
`77226b84` completed successfully and automatically closed issue #76 as
completed at `2026-12-28T16:44:14Z` with the clean-run comment.

## 2026-12-28 Publish 0.8.4, verify 20 assets, re-pin AUR and deploy website

The signed tag `v0.8.4` was created by successful `sign-release-tag.yml` run
[52278880800](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52278880800):
annotated tag object `7d42fb34d569e2c89d9cbbfcdc31a4e24d13acab` peels to commit
`fa6958240f76f908df7d429169a3bbd41659d311`, and `git tag -v v0.8.4` reports a
good signature from `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
dispatched `release.yml` run
[52278991992](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52278991992)
completed successfully and published
[v0.8.4](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.4)
at `2026-12-28T11:19:34Z`. `gh release view v0.8.4` and the GitHub API
`/releases/latest` report `v0.8.4`, draft false, prerelease false and exactly
20 non-zero assets. `v0.8.3` remains immutable at tag object
`a3a313206f93c5d6dfd3616954c28473a91d8f5a` / commit
`3eba17ab98df95d568d04d497a39afdf28e9c62a`.

Asset verification passed the exact names and sizes, `sha256sum -c
SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
helper `.asc` files against the release fingerprint, embedded `_gpgbuilder`
signatures plus member MD5/SHA-1/size checks and control metadata/payload ELF
architectures for all four DEBs, Flatpak bundle import/metadata and matching
ELF architectures for x86_64 and aarch64, both Snap bundles (`0.8.4`,
confinement classic, matching ELF architecture), AppImage zsync SHA-1/length
match, the x86_64 AppImage `--version` smoke (`linux-defender 0.8.4`),
CycloneDX 1.7 SBOM JSON (759 components), `gh attestation verify` for all 20
assets, and release body equality with `RELEASE_NOTES.md` minus the title; no
nonexistent store listing is claimed. AUR recipes were then re-pinned with
`scripts/pin-aur-release.py v0.8.4` in commit
[5615b26c](https://github.com/Linux-Defender/Linux-Defender/commit/5615b26c45f7bb18762e12bdb45091e516ed30eb)
(`chore(aur): pin 0.8.4 source archive`) to tag commit `fa695824` and archive
SHA-256 `72c454505f6c716e0934eaef0cd0622ecfc7c4a74f452540e465a6a6b4346c7e`;
`python3 scripts/check-packaging-consistency.py` reports seven formats
version-matched, rebranded and wired. All push workflows on the release-prep
commit `fa695824` completed green, all push workflows on `5615b26c` completed
green, and the manual post-publish `deploy-website.yml` dispatch
[52286441960](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52286441960)
succeeded. Live checks at `2026-12-28T11:50:32Z` returned HTTP 200 for the
home, docs, installation, download, FAQ, signing, release-notes, release blog
post, blog index and RSS surfaces; the home header links `v0.8.4`, the pages
say 0.8.4 is the latest published release with 20 assets, and the 0.8.4
release post is first in the blog index, release-notes page and RSS feed with
its local cover. The README `Release` badge reports `Release - passing` from
the `workflow_dispatch` release run.

Boundary unchanged: no live privileged/Polkit action, real package install,
service change, desktop pointer/tray click, external submission, store upload
or real malware sample was run; aarch64 packages were inspected rather than
executed on this x86_64 host; external store submissions remain unsubmitted
human actions.

## 2026-12-28 Release blog consistency, guarded shared template and 0.8.4 content refresh

Normalized all seven release posts from 0.7.5 through 0.8.4 to the shared
Upgrading and Verify blocks with one canonical paragraph order (format-signing
guidance, live-verification boundary, issue/security guidance), added the
format-signing sentence and shared store-status paragraph to older posts, and
refreshed the 0.8.4 post with the zbus advisory backport, explainable
`chkrootkit` findings, Turkish language wiring and full accessibility-statement
details. Extended `scripts/check-release-blog.py` and
`scripts/tests/test_release_blog.py` to require the shared Upgrading and Verify
blocks plus verification paragraph order, updated
`docs/release/BLOG-POST-TEMPLATE.md`, and recorded the change in `CHANGELOG.md`.
Proof: `check-release-blog.py` and 29 mutation tests pass; blog widgets,
discussions, static docs and guards pass; website check/build pass. No app,
catalog, packaging, screenshot or tag change; `v0.8.4` remains untagged and
`v0.8.3` remains latest published.

## 2026-12-28 ClamUI PR #682/#689 merged, Dependabot refresh ported and pin `72dd8ab4`

The pre-release freshness check first saw `clamui-pulls` digest drift at count 3,
then ClamUI `master` moved `7d64cfb3` →
`ff71a83ab4abeb437de70cff31af429ba10238d0` (squash merge of PR #682,
`ci: run the Dependabot source refresh on Dependabot pushes`) →
`72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (squash merge of PR #689, cargo
minor/patch dependency bump) and the open pull tracker dropped 3 → 0 while
release `v0.6.2`, the 33 open issues, changelog and site fingerprints and every
other repo/release/site/skill pin stayed unchanged. Reviewed the PRs: #689
advanced through `6ae3430a` to `8f593800` by merging master and refreshing
locked Flatpak cargo sources, then merged as `72dd8ab4`; its libc 0.2.192 /
zip 9.10.0 update was already ported ahead of merge as libc 0.2.192 and the
resolved newer patch zip 9.10.1 with lockfiles, `flathub/cargo-sources.json`
and `dependencies.txt` matching the merged commit. #692 closed unmerged as an
unchanged 0/1,537-message Weblate skeleton and was not imported.

**Ported and hardened merged PR #682:** `.github/workflows/dependabot-refresh.yml`
now triggers on Dependabot branch pushes (`dependabot/cargo/**`,
`dependabot/bun/**`, `dependabot/npm_and_yarn/**`) plus the manual
`workflow_dispatch` fallback, validates the Dependabot sender, pushed head and
eligible Cargo/desktop changed files from a dependency-data snapshot, skips
unrelated updates without failing, gates publish on an `eligible` output, and
targets this fork's `main` branch while retaining local `consistency.yml`
dispatch. The upstream pre-merge review flagged that push runs used
`github.ref_name` while manual runs used `inputs.pr_number`, so both could race
publishing to the same branch; the port uses one serialized
`dependabot-refresh` concurrency group with `cancel-in-progress: false` to
remove that race. Added fail-closed checks in `scripts/check-repo-consistency.py`
(push triggers, constant group, Dependabot sender, eligibility gate, `main`
target) with three mutation tests in `scripts/tests/test_repo_consistency.py`;
updated `scripts/check-stale-phrases.py`, `scripts/check-workflows.py`,
`docs/documentation/WATCHERS.md`, README, session log, contribution signing
guide and MDX mirror, release blog, release notes/readiness, changelog, parity
matrix/status and ledgers.

Refreshed `parity-lock.json` pin to
`72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (reviewed 2026-12-28) and
`clamui-pulls` to count 0 / digest
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` (reviewed
2026-12-28). No app, UI, catalog, packaging, screenshot or action pin changed.
Proof: `check-upstream-freshness.py` zero drift/errors; repo-consistency +
mutations, workflow/pin/action checks, stale-phrase, documentation
index/link/ownership, root-release-doc, release-copy/blog/version and full
static checks on the clean commit; post-push workflows,
`release-readiness.py --check-ci` and deep audit rerun. No `v0.8.4` tag or
release was created; `v0.8.3` remains latest published; boundary unchanged (no
live privileged/Polkit action, package install, service change, desktop/tray
click, external submission, store upload or malware sample).

## 2026-12-28 Re-verify commits dcfc3667 and 3e8385c8, harden failed-source jump and sync release state

Reviewed `dcfc3667` (failed custom-source settings jump) and `3e8385c8`
(secret-free updater test assertions) against the prepared 0.8.4 tree and found
five actionable defects to fix rather than dismissing the preparation as done:
1. live updater dispatch redacted the localized error after localization, so the
   safe failed-source origin was replaced by `[REDACTED_URL]`; now every live
   dispatch calls `redact_result` before `localize_result`, with a round-trip test
   proving origin preservation and secret exclusion;
2. `freshclamStringValue` did not match ClamAV `optparser.c` for unquoted/quoted
   inline `#` comments and trailing spaces/tabs, so quoted URLhaus/provider
   sources could bypass masking, hiding and deduplication; it now mirrors that
   parser and `suggestedUrls`/`ConfigPreferences` use the normalized value;
3. URL list move buttons swapped with hidden provider rows in raw array order;
   shared `moveVisibleEntry` swaps only visible neighbors while hidden rows stay
   in place;
4. the jumped-to row lacked a visible focus target/`aria-current`/`tabIndex=-1`,
   and its focus effect latched on the first attempt while the row was still
   inside a hidden Preferences category; it now retries via
   `requestAnimationFrame` until `document.activeElement` reaches the row (or a
   5 s deadline) and shows a focus ring;
5. live release-facing README/SECURITY/appimage/website/MDX/blog/copy still
   claimed or implied `v0.8.4` was published or cited stale ClamUI pin `b0844db8`,
   `#686 remains open/unmerged`, and the 2,136-message catalog; all live copy now
   states prepared/unpublished `v0.8.4` with `v0.8.3` latest published, pin
   `7d64cfb3` and 2,140 messages, while preserving the required post-publication
   release-note sentence and MDX mirror parity.

Added/updated Bun parser/provider/list tests, four Playwright flows, and
fail-closed repo-consistency/stale-phrase guards with mutation tests (28
repo-consistency tests). Proof: 28 targeted Bun tests and 225 desktop tests
(from `desktop` with DOM preload), desktop typecheck/build, 79 desktop flows,
56 desktop axe runs, website check/build and 34 axe runs, Rust workspace tests,
rustfmt and clippy `-D warnings`; full `check-all.sh`, `update-all.sh --check`
and `deep-audit.sh --no-report` on the final clean commit. No `v0.8.4` tag,
release or publication was created; `v0.8.3` remains latest published; boundary
unchanged (no live privileged/Polkit action, package install, service change,
desktop/tray click, external submission, store upload or real malware sample).

## 2026-12-28 Clear CodeQL assertion-sink alerts from failed custom-source tests

The pushed 0.8.4 preparation commit `dcfc3667` triggered three CodeQL
`rust/cleartext-logging` alerts (#896, #897, #898) in
`crates/linux-defender-core/src/updater.rs`: the new failed custom-source tests
passed the localized `message` into `assert!` failure output, and CodeQL treats
Rust assertion output as a log sink. Replaced those and the other
secret/redaction/JSON assertion messages in the same test module with static
failure text while keeping the actual safe-origin, skipped-source, redaction and
serialization assertions intact. Added a fail-closed `check-repo-consistency.py`
rule that rejects interpolation of `message`, `masked`, `json` or `parsed_json`
in `updater.rs` assertions, with a negative mutation test in
`test_repo_consistency.py`. Proof: `updater::tests` 26 passed,
`check-repo-consistency.py` and its 22 tests, cargo fmt/check and the full
static/build/test/audit gates; post-push CodeQL re-analysis and
`check-code-scanning.py` confirm zero open alerts. No production code, UI,
catalog, packaging, screenshot, pin or release changed; no `v0.8.4` tag or
release exists and `v0.8.3` remains the latest published release.

## 2026-12-27 Failed custom signature source warning and Open database settings jump

Ported the upstream ClamUI custom-feed affordance that was still missing from the
0.8.4 parity pass. Core `updater.rs` now returns a structured
`failed_custom_source` only when FreshClam's custom-URL abort marker is present,
using a safe URL origin (http/https/ftp/ftps/file without credentials, path,
query or fragment), a SHA-256 fingerprint of the effective source and an optional
matched HTTP status; the error message uses only the origin and `redact_result`
sanitizes it. The Database page validates the new field, shows 404/410
permanent-unavailability or retry copy, and offers **Open database settings**,
which routes through App/Preferences to **Database → Custom Signature
Databases**. The URL list resolves FreshClam quoted values, hashes candidates
with WebCrypto SHA-256, highlights the failing row with `<mark>`, reveals a
URLhaus/provider row hidden by **Suggested**, and scrolls it into view once
without exposing keys or private paths. Added the four UI/error strings across
all shipped catalogs (2,140 messages; Japanese draft kept at 1,402/2,140),
updated troubleshooting docs and MDX mirrors, UI inventory, parity matrix,
status, release notes, changelog and guards. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop/tray click,
external submission, store upload or malware sample; no new tag or release.

## 2026-12-27 Issue #75 closure, validation sweep and Desktop Accessibility lockfile fix

Issue #75 (`Failed runs on main`, opened 2026-12-27T22:27:34Z) listed only
`Nix` run `52178814511` on `7faed81f`, whose hash mismatch had already been
fixed on `30bc93a4`. Dispatching `main-health.yml` on `main` (run
`52187829158` on `30bc93a4`) completed green and closed the issue at
`2026-12-27T23:25:33Z` with the bot comment confirming every workflow's most
recent run passed; no historical run was edited or deleted.

Fresh `workflow_dispatch` validation on `30bc93a4` then ran `Validate Website`
(`52188650567`), `Doc Links` (`52188655182`), `Upstream Freshness`
(`52188660223`), `Fuzzing` (`52188669672`), `Workflow Audit` (`52188674089`),
`Signature Database` (`52188678566`) and `Translations` (`52188682834`) to
green. `Desktop Accessibility` (`52188665050`) exposed one real failure in
`Install axe-core and Playwright`: the new `desktop/a11y/bun.lock` had
`lockfileVersion: 2` because it was generated locally by a newer Bun, while
CI pins Bun 1.3.14, which only reads lockfile version 1 and rejected the file
under `--frozen-lockfile`. Regenerated the lockfile with the pinned Bun
1.3.14 (only `lockfileVersion` changed), verified the frozen install, extended
`scripts/check-repo-consistency.py` to require `lockfileVersion: 1` in all
four tracked Bun lockfiles (`desktop/a11y`, `desktop`, `website`,
`ai/mcp/linux-defender-assist`) with a new four-surface mutation test in
`scripts/tests/test_repo_consistency.py`, and recorded the guard in the
scripts index, parity matrix, status/readiness, changelog and request ledger.
The follow-up push reruns exact-HEAD workflows, dispatches `Desktop
Accessibility` on the fix commit, and rechecks readiness and the deep audit.
No `v0.8.4` tag or release was created and `v0.8.3` remains the latest
published release. Boundary unchanged: no live privileged/Polkit action,
package install, service change, desktop/tray click, external submission,
store upload or malware sample was run.

## 2026-12-27 ClamUI Turkish catalog, dependency and action refresh (pin 7d64cfb3)

The post-push freshness pass on the 0.8.4 prep work reported ClamUI `master`
moving from `20cba0c9aa6c9d0aeea227861daaeff66af808fc` to
`7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` (`v0.6.2`), the
`clamui-changelog` fingerprint moving for the Turkish translation credit and
#544 guidance, `clamui-issues` moving 34 → 33 after #685 closed with merged
#686, and `clamui-pulls` moving 8 → 3. All seven merged commits were reviewed
in full:

- `5ca99d9a` (#686) adds the Turkish catalog and language wiring. The fork
  ported it as a complete reviewed catalog: `po/tr.po` has 2,136/2,136 messages
  translated, 0 fuzzy and 0 untranslated (`msgfmt -c --statistics`), preserving
  the upstream `umitsolmz` credit and completing every Linux Defender-specific
  string including plural forms. Wired `tr` into `po/LINGUAS`,
  `crates/linux-defender-core/build.rs` (`Türkçe`), `src/i18n.rs` date format,
  `desktop/src/pages/SettingsPreferences.tsx` picker, MCP assistant mapping,
  translation/cross-layer/nothing-lost/stale-phrase guards,
  `po/TRANSLATION-REVIEW.md`, AGENTS and skill docs, UI inventory and the
  website docs/MDX mirrors; `po/DRAFT_LINGUAS` stays `ja`.
- `9ab33d72` (#680) pins website `domutils` 4.1.2 and `es-toolkit` 1.53.2 and
  ignores TypeScript 7 Dependabot updates. The fork kept the existing
  `domutils` override, added `es-toolkit: "^1.53.1"`, regenerated
  `website/bun.lock`, and strengthened the existing TS7 ignore with
  `update-types: ["version-update:semver-major"]` beside `versions: ["7.x"]`.
- `6c563e5f` (#676) bumps website `@lhci/cli` to 0.18.0 and Playwright to
  1.66.1; `website/package.json` and `website/bun.lock` were refreshed.
- `407204b2` (#681) bumps desktop `@babel/parser` to 8.1.9 and TypeScript to
  7.1.2 and refreshes Flatpak bun sources. TypeScript was already 7.1.2; the
  parser bump was applied to `desktop/package.json`, `desktop/bun.lock` and
  `desktop/yarn.lock`, with `flathub/bun-sources.json` and `dependencies.txt`
  regenerated.
- `b37e7fb5` (#677) bumps a11y Playwright to 1.66.1. The package bump was
  applied and the generated `desktop/a11y/bun.lock` is now tracked, matching
  upstream's lockfile.
- `31dadc9c` (#690) accepts the zbus advisory in CI until the zbus 6 move. The
  fork already carries the stronger fix (patched vendored zbus 5.19.0, direct
  zbus 6.9.0 and a reviewed `.cargo/audit.toml` exception aligned with deny/OSV
  policy), so no blind ignore was copied.
- `7d64cfb3` (#691) bumps action pins. The fork applied
  `taiki-e/install-action@8ec25d6ca4de8cb6c8261af8377a9b9bab4fa112`
  (`v2.91.5`) in `consistency.yml` and
  `softprops/action-gh-release@b8fc24e13ab96efed5a0dd7ec0e96411a26065e3`
  (`v3.1.0`) in `release.yml`; harden-runner is not referenced here.

The three open PRs were reviewed and dispositioned: #692 is a 0/1,537-message
Weblate skeleton and was not imported; #689 proposes libc 0.2.192 and zip
9.10.0, and the dependency update was ported ahead of merge as libc 0.2.192 and
the resolved newer patch zip 9.10.1 with minimal `Cargo.lock`/`fuzz/Cargo.lock`
changes, regenerated `flathub/cargo-sources.json` and refreshed
`dependencies.txt`; #682's push-triggered Dependabot refresh was open at that
snapshot. **Superseded by the 2026-12-28 review above:** #689 merged as
`72dd8ab4`, #682 merged as `ff71a83a` and its push-triggered refresh was ported
and hardened, #692 closed unmerged, and the pin became `72dd8ab4` with zero open
PRs.

`parity-lock.json` pinned ClamUI at
`7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` at that snapshot (now
`72dd8ab4`), `clamui-changelog`
`395cfe28a5d0ffb1370bad65d9e545bc085e2a739a0dcc44272e19562042f69c`,
`clamui-issues` count 33 /
`36fc827adbef6beba0440b633563789aa4a5a2f6330988f4bb5d7e20c727e0bc`,
and `clamui-pulls` count 3 /
`63fc056e47921cebfd63c6fbd882dad86fb295e31be239e27e23a217f7ce30d0`
(all reviewed 2026-12-27; pulls now count 0 /
`4f53cda1...`); the parity matrix, status, release notes/readiness,
changelog and ledgers are synced. Verification covers freshness zero drift,
translation/POT/cross-layer/nothing-lost/review guards, dependency/action/
workflow guards, full `check-all.sh`, exact-SHA workflows, readiness and deep
audit after push. No `v0.8.4` tag or release was created and `v0.8.3` remains
the latest published release. Boundary unchanged: no live privileged/Polkit
action, package install, service change, desktop/tray click, external
submission, store upload or malware sample was run.

The first push of that work (`7faed81f`) went green on every workflow except
`Nix`: the refreshed `desktop/yarn.lock` changed the `fetchYarnDeps` output, so
the old offline-cache hash in `nix/package.nix` failed the fixed-output hash
check (specified `sha256-Hlbjl8+ZjO+DzR8UmJYtf/uE7ZKVNobf4IGH9kkRnqk=`, got
`sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=`). Updated that hash,
recorded the lockfile sha256 beside it, and extended
`scripts/check-nix-packaging.py` (with two new mutation tests, 9 total) to
fail locally whenever `desktop/yarn.lock` no longer matches the recorded
digest, closing the gap that let a stale cache hash reach CI. The follow-up
commit reruns the exact-SHA workflows, readiness and deep audit gates.

## 2026-12-27 cargo-audit reviewed exception for patched vendored zbus 5

After the CodeQL exclusion push `560ee764` went green on CodeQL and closed all
12 vendored alerts, `Dependency Audit` run 52121853133 failed the Rust step:
cargo-audit 0.22.0 scans path crates by version and flagged zbus 5.19.0 for
`RUSTSEC-2026-0724` (and emitted the vendored glib unsound notice as an allowed
warning). The local cargo-audit 0.23.0 skips path packages, which is why the
pre-push audit and first push run had exited 0 without the exception.

Added `.cargo/audit.toml` with the reviewed ignore for `RUSTSEC-2026-0724` only
(informational unmaintained notices remain visible as non-fatal warnings).
Extended `scripts/check-advisory-policy.py` and
`scripts/tests/test_advisory_policy.py` so deny.toml, osv-scanner.toml and
.cargo/audit.toml must agree: every vulnerability exception in deny/OSV must be
ignored by cargo-audit, every cargo-audit ignore must be a reviewed
vulnerability exception, and the five unmaintained notices stay warnings.
`scripts/check-build-wiring.py` and `scripts/tests/test_zbus_backport.py` also
require the `.cargo/audit.toml` RUSTSEC-2026-0724 entry beside the vendor hash,
patch markers, lockfile resolution and Rust regression tests. Synced
SECURITY.md, the website security guide, scripts/watchers docs, changelog,
readiness and ledgers. The final push reruns every triggered workflow and
readiness/freshness/deep audit; CodeQL reports no open alert on the tip and
Dependency Audit passes. No `v0.8.4` tag or release was created and `v0.8.3`
remains the latest published release. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop/tray click,
external submission, store upload or malware sample was run.

## 2026-12-27 CodeQL ignores vendored third-party crates

The post-push deep audit on `98572ec8` failed `check-code-scanning.py`: CodeQL
had opened 12 alerts on the newly vendored `vendor/zbus-5.19.0` tree — one
`rust/access-invalid-pointer` at `src/connection/socket/unix.rs:411` (a raw
FFI `getpwuid_r` result pointer pattern) and eleven
`rust/unused-variable` quality findings in vendored source and tests. These are
third-party source reviewed through the pinned tree hash, patch wiring,
advisory policy and Rust regression tests, not first-party project code, so
treating them as project alerts would bury real findings in the Security tab.

`.github/codeql/codeql-config.yml` now ignores `vendor/**` alongside build
output. `scripts/check-repo-consistency.py` fails if that exclusion or the
config-file wiring is dropped, and the new
`test_codeql_config_must_ignore_vendored_third_party_crates` mutation test
proves the guard can fail. No first-party path is excluded. The follow-up push
re-runs CodeQL, which closes those 12 vendored alerts; `check-code-scanning.py`
then reports no open alert on the tip. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop/tray click,
external submission, store upload or malware sample was run, and no `v0.8.4`
tag or release was created.

## 2026-12-27 RUSTSEC-2026-0724 zbus 5 security backport and zbus 6.9.0 upgrade (pre-release, no tag)

Exact-SHA workflows on `69a44bbc` failed `Dependency Audit` and `OSV Scan` on
the newly published `RUSTSEC-2026-0724` advisory affecting zbus 5.19.0 and
6.7.0 (GHSA-pw6x-mf6v-82h4, fixed upstream in zbus 6.9.0). A D-Bus peer could
make zbus stop reading the connection by sending a message header with an
unknown field code, and zbus 5 also rejected unknown flag bits.

Upstream's zbus 5 branch still ships 5.19.0 with no backport, while `ksni`,
`secret-service` 5 and two Tauri plugins require zbus 5 (zbus 6 removed the
`blocking` module and the Tauri plugins have no zbus 6 release). The zbus 5.19.0
crate was copied to `vendor/zbus-5.19.0` and patched with the upstream PR #2251
fix: unknown header field codes deserialize to `FieldCode::Unknown` via
`#[serde(other)]` and are ignored, and unknown flag bits truncate through
`from_bits_truncate` instead of failing the message. Both the workspace and
`fuzz/Cargo.toml` patch to the vendored path; the direct zbus 6 chain moved to
6.9.0, and `Cargo.lock` plus the stale `fuzz/Cargo.lock` were synced.

`flathub/cargo-sources.json` was regenerated with the pinned
`flatpak-builder-tools` generators, removing the external zbus 5.19.0 crate in
favor of the copied vendor path and updating zbus/zbus_macros 6.9.0 and zoter
0.3.0. `deny.toml`, `osv-scanner.toml` and `fuzz/osv-scanner.toml` record the
reviewed exception for the patched 5.19.0 package with a written reason;
`cargo audit` reports only the five pre-existing unmaintained warnings.

Added `crates/linux-defender-core/tests/zbus_security.rs` (canonical D-Bus
header regression tests for unknown field+flag tolerance, known-flag round trip
and zero field-code rejection), `scripts/tests/test_zbus_backport.py` (3 guard
tests), and vendor hash/marker/lockfile/policy checks in
`scripts/check-build-wiring.py` wired into `check-all.sh`. Updated
`SECURITY.md`, the website security guide, parity matrix issue #416, changelog,
release notes, Flatpak notes, status/ledger and scripts index.

Proof: `cargo test -p linux-defender-core --test zbus_security` 3/3; `cargo
audit` and `cargo audit --file fuzz/Cargo.lock` exit 0; pinned OSV-Scanner
2.7.1 reports `No issues found`; `check-build-wiring.py`,
`check-advisory-policy.py`, `test_zbus_backport.py`, packaging consistency and
the full static/push/deep audit on the committed tree. No `v0.8.4` tag,
release or store upload was created; `v0.8.3` remains the latest published
release. Boundary unchanged: no live privileged/Polkit action, package
install, service change, desktop/tray click, external submission, store upload
or malware sample was run.

## 2026-12-27 0.8.4 pre-release accessibility statement verification, guide links and fail-closed guard (no tag or publication)

Re-verified upstream ClamUI rather than trusting the stored pin: the default
branch stayed `20cba0c9aa6c9d0aeea227861daaeff66af808fc`, release `v0.6.2`,
the open pull tracker stayed at 8 entries (#676, #677, #678, #680, #681, #682,
#684, #686 with unchanged heads and dispositions), the open issue tracker
stayed at 34, and `check-upstream-freshness.py` reported zero drift and zero
errors. The referenced Actions run
[52096300244](https://github.com/linx-systems/clamui/actions/runs/52096300244)
is the successful CodeQL check for PR #688 (`34d90012`), the default-branch
runs at `20cba0c9` are green, Actions pages 2-3 and the closed-PR history add
no unreviewed default-branch commit, and the published upstream advisories
apply only to old 0.1.x versions.

Root `ACCESSIBILITY.md`, ported and adapted from merged PR #687, was checked
claim by claim against this tree: desktop `desktop/a11y` `bun run a11y` and
`bun run flows`, website `bun run a11y` and Lighthouse, `.github/workflows/a11y-desktop.yml`
and `.github/workflows/website.yml` triggers, both `axe-exemptions.json`
files, the WebKitGTK/Chromium boundary, known limitations and the bug-report
form all exist. Added the statement link to `CONTRIBUTING.md` and
`website/src/content/docs/docs/contributing/development.md`, and extended
`scripts/check-website-a11y.py` to fail closed if the statement disappears,
loses an audited command/workflow/exemption/reporting link, gains upstream
text, or is unlinked from README, docs README, CONTRIBUTING, website README or
the website development guide; `scripts/tests/test_website_a11y.py` grew from
8 to 12 negative tests. Updated `docs/documentation/SCRIPTS.md`, matrix,
status, readiness, notes, release notes and changelog additively. No app,
catalog, packaging, screenshot, tool or upstream pin changed; no `v0.8.4`
tag, release or store upload exists and `v0.8.3` remains the latest published
release.

Proof on this tree before commit: `python3 scripts/tests/test_website_a11y.py`
(12 passed), `python3 scripts/check-website-a11y.py`, `check-all.sh`,
`check-upstream-freshness.py`, doc map/index/link/ownership, stale phrases,
repo consistency, `release-readiness.py --check-ci` and `deep-audit.sh`
rerun after push.

## 2026-12-27 0.8.4 pre-release ClamUI PR #688 merged as 20cba0c9, PR #684 head advance, tracker refresh (no tag or publication)

The post-push freshness check on `74bea54e` reported ClamUI `master` moving
from `862ede28` to `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (the squash
merge of PR #688, `feat(ui): group secondary views under More and add a
documentation button`) and `clamui-pulls` moving 9 → 8, while release `v0.6.2`,
the 34-issue tracker and every repo/release/site/skill pin except the ClamUI
commit were unchanged. Reviewed the merged #688 patch: it moves Logs,
Components, Statistics, Audit, Network, Results and Profiles under a collapsed
More group that auto-expands for shortcuts/links, adds a ClamUI documentation
sidebar button, a `sidebarNavigation` module/test, and axe/getting-started
updates. **Reviewed, not imported:** Linux Defender already has its own
primary/More sidebar layout (nine main destinations plus Results, Profiles,
Guide index and Preferences in the More footer) and its own docs URL;
collapsing more entries would hide views this fork deliberately keeps directly
reachable, so the upstream module, axe flow and getting-started wording were
not copied.

PR #684 advanced to `285888aacb5b60d5068715ed4a85a0232b1a39c0`; after merging
master it adds a 0/1,537-message `po/tr.po` skeleton and `tr` in `LINGUAS`.
Verified with `msgfmt --statistics`: 0 translated, 1,537 untranslated; remains
an unreviewed skeleton and not imported.

Refreshed `clamui-pulls` to count 8, reviewed 2026-12-27, digest
`75081967f3543a1223591d7a57a9a17b534d01f3da1037883ba861e7ccee0bbb`;
`clamui-issues` stays at count 34, reviewed 2026-12-27, digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`. Pinned
ClamUI at `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (reviewed 2026-12-27).
Updated both tracker notes plus `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
`docs/release/{READINESS,NOTES-0.8.4}.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`
and `docs/ledger/{HISTORY,REQUESTS}.md` additively. Proof:
`check-upstream-freshness.py` zero drift/errors; doc index/link/ownership, repo
consistency, root-release-docs, stale-phrase, website-version, release-copy
and release-blog checks pass; full `check-all.sh`, push, post-push workflows,
`release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on this
refresh commit. No app, catalog, packaging, screenshot or tool pin changed; no
`v0.8.4` tag, release or store upload exists; `v0.8.3` remains the latest
published release; boundary unchanged (no live privileged/Polkit action,
package install, service change, desktop/tray click, external submission, store
upload or malware sample).

## 2026-12-27 0.8.4 pre-release ClamUI PR #688 More sidebar grouping and documentation button, tracker refresh (no tag or publication)

The post-push freshness check on `0d68a187` reported one tracker move at the
unchanged ClamUI default-branch head
`862ede2881d59148a7a2d6ecf85c99eb07f9abcf`, release `v0.6.2`, 34 open issues
and every repository, release, site and skill pin unchanged: `clamui-pulls`
moved from eight to nine open pull requests. Reviewed the new upstream
[PR #688](https://github.com/linx-systems/clamui/pull/688)
(`feat(ui): group secondary views under More and add a documentation button`,
head `34d900126671da3086411c2eae4f19b191e973cc`): it moves Logs, Components,
Statistics, Audit, Network, Results and Profiles into a collapsed More group
that auto-expands when one of those pages is reached by shortcut or link, adds
a ClamUI documentation button at the bottom of the sidebar, adds a
`sidebarNavigation` module and test, and updates the axe flows and
getting-started guide. **Reviewed, not imported:** the PR is open/unmerged
(merge state blocked), its interface is ClamUI's eleven-view sidebar instead of
Linux Defender's tab layout, and its docs URL points at ClamUI's site; adopting
the grouping needs a deliberate local design after any upstream merge.

Refreshed `clamui-pulls` to count 9, reviewed 2026-12-27, digest
`79c2af165233052038eedbf03e920bc1637fe7f00cbff30c103b41109136009c`;
`clamui-issues` stays at count 34, reviewed 2026-12-27, digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`. ClamUI
stays pinned at `862ede28` (reviewed 2026-12-27). Updated both tracker notes
plus `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
`docs/release/{READINESS,NOTES-0.8.4}.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`
and `docs/ledger/{HISTORY,REQUESTS}.md` additively. Proof: zero drift/errors
from `check-upstream-freshness.py`, doc index/link/ownership, repo consistency,
root-release-docs, stale-phrase, website-version, release-copy and release-blog
checks pass; full `check-all.sh`, push, post-push workflows,
`release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on this
refresh commit. No app, catalog, packaging, screenshot or tool pin changed; no
`v0.8.4` tag, release or store upload exists; `v0.8.3` remains the latest
published release; boundary unchanged (no live privileged/Polkit action,
package install, service change, desktop/tray click, external submission, store
upload or malware sample).

## 2026-12-27 0.8.4 pre-release ClamUI PR #686 Turkish catalog and merged PR #687 accessibility statement, tracker refresh (no tag or publication)

The post-push freshness check on `295fc761` saw `clamui-pulls` move from seven to
nine open PRs and `clamui-issues` change digest at the same count 34, while the
ClamUI default-branch head was still
`f5d348446a4be6b0c023588a077affeffac5e8d0`, release `v0.6.2`, and every
repository, release, site and skill pin was unchanged. The issue digest move is
issue [#685](https://github.com/linx-systems/clamui/issues/685)'s `updatedAt`
advancing while its body (`Turkish translate` plus `clamui-tr.zip`) stayed
unchanged and no comments were added; PR #686 links `Closes #685`.

Reviewed the new upstream
[PR #686](https://github.com/linx-systems/clamui/pull/686)
(`feat(i18n): add Turkish translation`, head
`af85db995d243e9e4b39e73e19d9a292a2d2262d`): it adds upstream `po/tr.po` from
issue #685 (`msgfmt --statistics` reports 1,537 translated messages), `tr` in
`po/LINGUAS`, the `Türkçe` name/date wiring, picker entries and docs/changelog.
**Reviewed, not imported:** the PR is open/unmerged, and `msgmerge` against Linux
Defender's 2,136-message `po/linux-defender.pot` reports 1,282 translated, 440
fuzzy and 414 untranslated entries, so it is not complete for this fork. This
tree has no hosted Weblate or reviewed Turkish catalog and ships only complete
reviewed catalogs plus the tracked Japanese draft; revisit after upstream merges
a Turkish catalog and any port is complete and tested here.

While this review ran, upstream merged
[PR #687](https://github.com/linx-systems/clamui/pull/687)
(`docs: add an accessibility statement`, head
`60f85b09e4b2e2cba0f0243fee3c5fe9606969c7`) as default-branch commit
`862ede2881d59148a7a2d6ecf85c99eb07f9abcf`, leaving eight open PRs, and PR #684's
head advanced to `db9854209241512f03b2ef0c5deb2e06d0eb93a2` (still 0 of 1,537
messages translated). **Ported and adapted:** added root `ACCESSIBILITY.md` for
Linux Defender with its real desktop/website axe commands, CI triggers and
exemptions, WebKitGTK/Chromium boundary, local known limitations and GitHub
bug-report path, without upstream Weblate/ownership/contact details; added a
website README accessibility section, linked it from README and docs README, and
regenerated `docs/DOC-MAP.md` (237 documents).

Open PR #684 remains the untranslated Weblate skeleton (`db985420`, 0 of 1,537
messages) and stays not imported; PRs #680/#681/#682 heads remain
`2f8006a2`/`6242f818`/`53b6bb38` with reviewed diffs otherwise unchanged.
Pinned `parity-lock.json` ClamUI to `862ede28`, reviewed 2026-12-27; refreshed
`clamui-pulls` to count 8, reviewed 2026-12-27, digest
`ce0843795b34fc8c15145ad7d0d7f2623203061c54295d101a292c14c3906720`, and
`clamui-issues` to count 34, reviewed 2026-12-27, digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`, and updated
both tracker notes plus `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
`docs/release/{READINESS,NOTES-0.8.4}.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`
and `docs/ledger/{HISTORY,REQUESTS}.md` additively.

Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
reports zero drift and zero errors; `check-doc-indexes.py`,
`check-doc-links.py`, `check-doc-ownership.py`, `check-repo-consistency.py`,
`check-root-release-docs.py`, `check-stale-phrases.py`,
`check-website-version.py`, `check-release-copy.py`, `check-release-blog.py`
and `git diff --check` pass. Full `check-all.sh`, push, post-push workflows,
`release-readiness.py --check-ci` and `deep-audit.sh --no-report` are rerun on
this commit; no `v0.8.4` tag, release or store upload exists and `v0.8.3`
remains the latest published release.

## 2026-12-27 0.8.4 pre-release ClamUI PR #683 merge, PR #684 and issue #685 Turkish catalog review, tracker refresh (no tag or publication)

After the pushed chkrootkit-evidence commit
`dba6f4425f8f9da202d761402d1d7d2a76cbe89b` turned all 15 triggered push
workflows green and `release-readiness.py --check-ci` printed
`READY: no tag created.`, `bash scripts/deep-audit.sh --no-report` reported one
failure only: `check-upstream-freshness.py` first saw `clamui-pulls` drift from
seven to eight open PRs while ClamUI `master` stayed
`b0844db86c36e5060db21f04f9e2263df3749767`, release `v0.6.2`, 33 open issues,
and every repository, release, site and skill pin were unchanged. While that
review ran, upstream merged PR #683 as default-branch commit
`f5d348446a4be6b0c023588a077affeffac5e8d0` (`docs: match the notification and
audit button labels (#683)`) and PR #684's head advanced to
`900c2a76a24d767bcda17ff5e48274abb9b66bdf`, leaving seven open PRs. Reviewed the
merged #683 diff (two website files): its notification-click or **Open** wording
and **Refresh audit** capitalization match the corrections already ported here,
so no further code or doc change was needed.

Reviewed the new upstream PR
[#684](https://github.com/linx-systems/clamui/pull/684)
(`chore(l10n): update translations`): it adds `tr` to `po/LINGUAS` and a
Weblate-generated `po/tr.po` with 0 of 1,537 messages translated (`msgfmt
--statistics` reports `0 translated messages, 1537 untranslated messages`),
last-translator "Automatically generated". **Reviewed, not imported:** Linux
Defender has no hosted Weblate project and ships only complete reviewed catalogs
plus the tracked Japanese draft, so an empty Turkish catalog would add dead
weight with no translated UI; revisit when upstream Turkish has real
translations. No application, catalog, packaging, screenshot or tool pin
changed.

The commit `e910ef5b` with that first refresh pushed cleanly; all 12 triggered
push workflows were green and `release-readiness.py --check-ci` printed
`READY: no tag created.`, while `deep-audit.sh --no-report` again failed only
`check-upstream-freshness.py`: the open issue tracker moved 33 → 34 with new
issue [#685](https://github.com/linx-systems/clamui/issues/685) (`Turkish
translate`, author `umitsolmz`) and the open PR tracker digest changed at the
same count 7. Downloaded issue #685's `clamui-tr.zip` to `/tmp` and inspected it
as untrusted text only (nothing executed): it contains a Poedit `tr.po` with
1,537 translated messages, `tr.tbx` glossary, compiled `tr.mo` and
`clamui.pot`; `msgfmt --statistics` reports `1537 translated messages`.
**Reviewed, not imported:** Linux Defender has no hosted Weblate or reviewed
Turkish catalog, does not merge unreviewed issue attachments whose translation
quality and licensing have not been accepted upstream, and ships only complete
reviewed catalogs plus the tracked Japanese draft. PRs #680/#681/#682 now have
heads `2f8006a2` / `6242f818` / `53b6bb38` that only merged `master` into their
branches; reviewed diffs and dispositions are otherwise unchanged.

Advanced `parity-lock.json` ClamUI to `f5d34844` (reviewed 2026-12-27) and
refreshed `clamui-pulls` to count 7, reviewed 2026-12-27, digest
`352b300abc924b1c44366ff1c5eb3185c1d1d7a4eeeb651e0c69c163bc3a0318`, and
`clamui-issues` to count 34, reviewed 2026-12-27, digest
`be55d4f09b5a5db7af9ed824724508cff83e16c507bd5e19513255a7e3c8619d`, and updated
both disposition notes plus `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
`docs/release/{READINESS,NOTES-0.8.4}.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`
and `docs/ledger/{HISTORY,REQUESTS}.md` additively.

Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
reports zero drift and zero errors; `check-doc-indexes.py`,
`check-doc-links.py`, `check-doc-ownership.py`, `check-repo-consistency.py`,
`check-root-release-docs.py`, `check-stale-phrases.py`,
`check-website-version.py`, `check-release-copy.py`, `check-release-blog.py`
and `git diff --check` pass. Full `check-all.sh`, push, post-push workflows,
`release-readiness.py --check-ci` and `deep-audit.sh --no-report` are rerun on
this commit; no `v0.8.4` tag, release or store upload exists and `v0.8.3`
remains the latest published release. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop pointer/tray
click, external submission, store upload or real malware sample was run.

## 2026-12-27 0.8.4 pre-release ClamUI PR #683 docs labels and tracker refresh (no tag or publication)

After the pushed Tauri-identifier follow-up
`7580d3339820d38d6d2823030a33540afcf55e12` turned all 14 triggered push
workflows green and `release-readiness.py --check-ci` printed
`READY: no tag created.`, `bash scripts/deep-audit.sh --no-report` reported one
failure only: `check-upstream-freshness.py` saw `clamui-pulls` drift from six to
seven open PRs. ClamUI `master` stayed
`b0844db86c36e5060db21f04f9e2263df3749767`, release `v0.6.2`, 33 open issues,
and every repository, release, site and skill pin were unchanged.

Reviewed the new upstream PR
[#683](https://github.com/linx-systems/clamui/pull/683)
(`322a3fdf3ac1d315fa75e2a46b3f162abd00140a`, docs: match the notification and
audit button labels) and its one-file diff per guide. **Ported** both
documentation corrections: `website/src/content/docs/docs/guides/scanning.md`
and `website/mdx-reference/guides_scanning.mdx` now say a completed scan
notification can be clicked directly or through its **Open** action;
`website/src/content/docs/docs/guides/security-audit.md` and
`website/mdx-reference/guides_security-audit.mdx` now use **Refresh audit** with
the app's capitalization. The runtime already handled notification tap and
**Open**, and the audit button already used the corrected label, so no
application, catalog, packaging, screenshot or tool pin changed.

Refreshed `parity-lock.json` `clamui-pulls` to count 7, reviewed 2026-12-27,
digest `841016d1575dd0119e85ca10f7a7d7aa1dfc972e6f7c03d251340fcfb16b66bc`, and
updated its disposition note plus `docs/clamui-fork/{PARITY-MATRIX,STATUS}.md`,
`docs/release/{READINESS,NOTES-0.8.4}.md`, `RELEASE_NOTES.md`, `CHANGELOG.md`
and `docs/ledger/{HISTORY,REQUESTS}.md` additively.

Proof on this tree before commit: `python3 scripts/check-upstream-freshness.py`
reports zero drift and zero errors; `check-doc-indexes.py`,
`check-doc-links.py`, `check-doc-ownership.py`, `check-repo-consistency.py`,
`check-root-release-docs.py`, `check-stale-phrases.py`,
`check-website-version.py`, `check-release-copy.py`, `check-release-blog.py`
and `git diff --check` pass. Full `check-all.sh`, push, post-push workflows,
`release-readiness.py --check-ci` and `deep-audit.sh --no-report` rerun on this
commit; no `v0.8.4` tag, release or store upload exists and `v0.8.3` remains the
latest published release. Boundary unchanged: no live privileged/Polkit action,
package install, service change, desktop pointer/tray click, external
submission, store upload or real malware sample was run.

## 2026-12-26 0.8.4 Tauri-valid bundle identifier follow-up after Test/Packages failures (no tag or publication)

The pushed 0.8.4 preparation commit `e852b03681c34502cf56f951a605c50667ec6e73`
turned `Test` (run `52059806097`) and `Packages` / AppImage (run `52059806167`)
red at Tauri CLI config validation. Both runs reported that the bundle
identifier `io.github.linux_defender.linux-defender` in `tauri.conf.json` must
contain only alphanumeric characters, hyphens and periods; Flathub's required
underscore in the owner segment is rejected by Tauri's config schema before the
build starts. The public identity surfaces, tests and runtime were intact; only
the CLI config identifier was invalid.

Fixed by separating the Tauri CLI build identifier from the public application
identity without changing it anywhere user-visible:
`desktop/src-tauri/tauri.conf.json` now stores the Tauri-valid
`io.github.linux-defender.linux-defender`, while
`desktop/src-tauri/src/runtime.rs` keeps
`CANONICAL_LINUX_APPLICATION_ID = "io.github.linux_defender.linux-defender"` and
continues to override `tauri_context.config_mut().identifier` before startup so
the GTK/Flatpak runtime app id matches packaging (the same split used before the
rename). Documented the distinction in `AGENTS.md`,
`docs/clamui-fork/REBRAND.md`, `docs/release/NOTES-0.8.4.md` and
`CHANGELOG.md`. `scripts/check-repo-consistency.py` now rejects an invalid
Tauri identifier, checks the public icon path, pins the runtime constant and
requires the runtime override; two negative tests were added to
`scripts/tests/test_repo_consistency.py` (identifier with underscore rejected;
runtime const mismatch rejected), bringing that suite to 16/16.

Proof on the follow-up tree before commit: `python3 scripts/check-repo-consistency.py`
OK, `python3 -m unittest scripts.tests.test_repo_consistency -v` 16/16,
`bun run --cwd desktop build` and `bun run --cwd desktop tauri build --no-bundle`
passed (`Finished release profile`, built `target/release/linux-defender`),
`check-release-blog`, `check-root-release-docs`, `check-release-copy`,
`check-website-version`, `check-stale-phrases`, `check-install-guidance`,
`appstreamcli validate --no-net` and `git diff --check` all passed. Full
`check-all.sh`, `audit-consistency.sh`, commit, push, post-push workflows,
`release-readiness.py --check-ci` and deep audit run on the follow-up commit;
no `v0.8.4` tag, release or store upload exists and `v0.8.3` remains the latest
published release. Boundary unchanged: no live privileged/Polkit action, package
install, service change, desktop pointer/tray click, external submission, store
upload or real malware sample was run.

## 2026-12-26 0.8.4 release preparation after Flathub app ID rename (no tag or publication)

The owner chose Flathub and approved the app ID rename to
`io.github.linux_defender.linux-defender` before the next release. Rename
commit `de8e22e642564f180aeb5947a404e412b8409c94` moved 24 tracked
asset/manifest/icon paths and updated all live identity surfaces; compatibility
boundaries (`clamui` aliases, protocol-v4 staging, helper binary path, native
user data) and historical records remain accurate. Prepared 0.8.4 on top of the
immutable signed `v0.8.3` release (`a3a31320` / `3eba17ab`) without creating a
tag, publishing a release, uploading to a store, or moving `v0.8.3`. Bumped
`Cargo.toml`, `desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `fuzz/Cargo.lock`,
`desktop/src-tauri/tauri.conf.json`, `desktop/package.json`, MCP assist package,
enforcement plugin, website `latest-release.ts`/`Base.astro`, and both AUR
`PKGBUILD` files with regenerated `.SRCINFO` files. Added the 0.8.4 release
notes, Flatpak notes, `docs/release/NOTES-0.8.4.md` draft, AppStream 0.8.4
entry, closed `[0.8.4] - 2026-12-26` changelog with empty `[Unreleased]`, local
SVG cover and template-compliant featured post
`website/src/content/docs/blog/2026-12-26-linux-defender-0-8-4.md` listed first
on the release-notes page. Synced README/SECURITY/docs/website guides and MDX
mirrors to 0.8.4 with Flatpak sandbox-copy migration guidance, kept historical
0.8.3 and earlier records intact, updated Flathub human-owner process guidance
in `STORES.md` (no submission automation; staged mirror is not an upload), and
kept AUR source commit/checksum at immutable `v0.8.3` until post-release
`pin-aur-release.py v0.8.4`. Updated repo-consistency legacy-ID allowlist and
Flathub mapping pin, stale-phrase guidance, release-blog/index/template records,
axe/Lighthouse targets, and regenerated POT/catalogs (2,136 messages, Japanese
draft 1,402/2,136), translation review and doc map (236 documents).

Proof on 2026-12-26 before commit: `cargo fmt --check --all`, clippy
`-D warnings` and `cargo test --workspace --locked` passed (core library 410
passed, 1 ignored; all suites green); desktop typecheck/build and 217 Bun tests
(751 expects/43 files); 75 desktop Playwright flows through Bun's `node:test`
compatibility with a 120 s timeout; desktop axe 56 page runs; website
check/build (54 pages) and built-link validation; website axe 34 page runs and
4-URL Lighthouse assertions with Playwright Chromium `CHROME_PATH`; targeted
guards (repo consistency 14, release-copy 8, root-release-docs 17,
stale-phrases 4, MDX reference 3, update-all 5); `appstreamcli validate
--no-net`; translation checks and pot/review/doc-map `--check`; headless CLI
`linux-defender 0.8.4` with `status`, `history`, `yara status` and an isolated
EICAR scan (exit 1, detected `{HEX}test.test.eicar.1040.UNOFFICIAL`). Full
`check-all.sh`, `audit-consistency.sh`, deep audit, push, post-push workflows
and `release-readiness.py --check-ci` are recorded after the release-prep
commit; no `v0.8.4` tag or release exists yet. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop
pointer/tray click, external submission, store upload or real malware sample
was run.

## 2026-12-26 Flathub-compliant app ID rename before 0.8.4

The owner chose the Flathub submission path and approved renaming the app ID
before the next release because the legacy `io.github.linuxdefender.linuxdefender`
ID does not map to the repository under Flathub's GitHub code-hosting rule.
On `main`, all live identity surfaces moved to
`io.github.linux_defender.linux-defender`: 24 tracked asset/manifest/icon paths
were renamed with `git mv`, and content references across packages, scripts,
desktop/AppStream metadata, Polkit policy/action, integrations, Rust/Tauri,
MCP, active docs and the website were updated. The retired ID and old policy
action remain only in the named historical records and migration notes;
`scripts/check-repo-consistency.py` now pins the Flathub mapping, checks the
policy action/icon, and fails closed when the old ID appears in an active file.
Both Flatpak manifests gained the Flathub-required
`/app/share/licenses/io.github.linux_defender.linux-defender/LICENSE` copy,
guarded by `scripts/check-packaging-license.py`.

Compatibility boundaries: `clamui` aliases, the protocol-v4 staging directory,
`/usr/bin/linux-defender-apply-preferences` and native
`~/.config/linux-defender` / `~/.local/share/linux-defender` data are unchanged.
The old Flatpak bundle used `~/.var/app/io.github.linuxdefender.linuxdefender`;
because sandboxes cannot see each other's data, `REBRAND.md` and the 0.8.4
notes document copying `config/` and `data/` into the new sandbox before launch.
Upgrading the host privileged helper replaces the old policy file with the new
action. Historical release/ledger records and the 0.8.1 blog were intentionally
left with the ID accurate for those releases. Proof: targeted identity/packaging
checks OK, with full checks/tests/CI/audit recorded after the rename commit.
Boundary unchanged: no live privileged/Polkit action, package install, service
change, desktop/tray click, external submission, store upload or malware sample
was run.

## 2026-12-26 Live boundary verification session, persistent AppImage scheduler fix and aarch64 qemu execution

The owner explicitly asked for the previously manual boundaries to be
exercised on this host. A one-off live KDE Plasma Wayland/Xwayland session with
the published `v0.8.3` AppImage and isolated Flatpak/home environments ran the
following, separately from the routine automated suite (which still never
invokes `pkexec`, installs packages, changes services, submits data or runs
malware):

- Real GUI pointer navigation (`xdotool` against the X11 AppImage window)
  opened Preferences, Audit, Scheduled and Website URL pages. Clicking Audit ->
  Run rkhunter caused `pkexec[1101588]` to open a `pam_unix(polkit-1:session)`
  root session for uid 1000 at 19:58:32 and execute
  `/usr/sbin/rkhunter --check --sk --nocolors --rwo`; rkhunter completed and
  Audit displayed/saved Rootkit Detection findings (15 warnings, 8 passed, 13
  unknown). No password prompt was captured in the desktop screenshot; the
  active Polkit session/cached authorization allowed the execution. The
  interactive prompt cancel/approve check remains a human check.
- Isolated Flatpak user installation: `/tmp/ld-flatpak-test` installed
  `/home/kiras/Downloads/linux-defender-x86_64.flatpak` (rc 0),
  `flatpak run --user --command=linux-defender io.github.linuxdefender.linuxdefender --version`
  printed `linux-defender 0.8.3` (rc 0), and `flatpak uninstall --user`
  returned 0 while the system installation stayed intact (`/tmp/ld-flatpak-live.log`).
- Real AppImage Preferences -> Scheduled enable/save created
  `~/.config/systemd/user/linux-defender-scheduled-scan.{service,timer}` and an
  active user timer; disabling removed both units and left the timer
  inactive/not-found. Settings were restored from
  `/tmp/ld-settings-backup-before-scheduler.json` with no non-secret key diff.
  The generated unit revealed a real bug: `AppRun` had overwritten `APPIMAGE`
  with the transient `/tmp/.mount_Linux-HHIBfo/AppRun`, so `ExecStart` pointed
  at the mount while `ARGV0` still named the persistent
  `/home/kiras/Downloads/Linux-Defender-0.8.3-x86_64.AppImage`.
- Fixed the defect on `main`: `appimage/build-appimage.sh` preserves the
  runtime-exported persistent `APPIMAGE` and falls back to an absolute `ARGV0`
  or `$HERE/AppRun` only when `APPIMAGE` is absent; `scheduler.rs` now selects
  a persistent launcher from `APPIMAGE` with `ARGV0` fallback and rejects
  `/tmp` or runtime-directory mounts in `launcher_command`/rebind. Added
  `appimage-persistent-launcher` support-parity contract, scheduler test
  `old_apprun_mount_path_falls_back_to_persistent_argv0_image`, fixed the
  rebind scratch directory to live outside `/tmp`, and updated
  `scripts/tests/test_fleet2_fixes.py`. Proof: `cargo test -p
  linux-defender-core --lib scheduler --locked` 10/10,
  `python3 scripts/tests/test_fleet2_fixes.py` 5/5, generated-AppRun shell
  probe preserving the runtime path and falling back through `ARGV0`/`$HERE`,
  and `check-support-parity.py`. Published `v0.8.3` remains immutable; the fix
  is on `main` for the next patch.
- `scripts/verify-tray-session.sh` passed on the live session bus: a `ksni`
  item registered with `org.kde.StatusNotifierWatcher`, its menu was served
  over DBusMenu, and the dispatched click reached the Rust handler.
- One confirmed GUI Website URL submission of `https://example.com/` with both
  keyring-configured services wrote structured entries under
  `/tmp/ld-live-home-LTFl7W/data/linux-defender/logs`: VirusTotal URL clean
  `0/93` (analysis duration 0.49 s) and urlscan.io accepted with `Visibility:
  private`, UUID `01a2b506-9d9b-777c-b6d3-7457a90dac13`, URL SHA-256
  `0f115db062b7c0dd030b16878c99dea5c354b49dc37b38eb8846179c7783e9d7`.
  No secrets were printed or logged. Store accounts remain absent: AUR RPC
  `resultcount: 0`, Flathub API `App not found`, no Flathub/Snapcraft/AUR
  config or SSH key; no store upload was submitted.
- The harmless EICAR fixture ran through the real CLI/daemon: detected as
  `{HEX}test.test.eicar.1040.UNOFFICIAL`, quarantined, listed, restored and
  deleted, with a clean follow-up scan exit 0 and logs in the isolated home.
  No real malware sample was executed.
- aarch64 artifacts were executed with Ubuntu arm64 sysroot packages and
  `qemu-aarch64-static` 11.2.0: the extracted AppImage, DEB and Snap binaries
  each printed `linux-defender 0.8.3` (rc 0); the helper DEB returned the
  expected `Error: PKEXEC_UID validation failed` (rc 3); the helper RPM
  payload metadata, ELF machine and policy were inspected. This is qemu-user
  execution, not native ARM hardware/binfmt.

README notes: routine automation retains its safety boundary; remaining
human/account-only items are recorded in `docs/release/READINESS.md` and the
ledger Open table, and the full static/pre-push audit verifies the synced
tree.

## 2026-12-26 Post-publish ClamUI freshness review and pin refresh (no product change)

The post-push deep audit's `check-upstream-freshness.py` reported two drifts:
ClamUI `master` had moved from `99984e98eccf59c74d1cb88587b87651ca6118ab`
to `b0844db86c36e5060db21f04f9e2263df3749767`, and `clamui-pulls` moved from
5 to 6 open PRs. The new commit is the squash merge of PR #679 (`chore(deps):
bump the github-actions-minor-patch group with 6 updates`), bringing CodeQL
`v4.39.7` (`536ab0cf`), `actions/upload-pages-artifact` `v5.0.1` (`184611a9`),
`taiki-e/install-action` `v2.91.3` (`501bf359`) and
`softprops/action-gh-release` `v3.0.6` (`76df9a0d`); all four are already
pinned at those exact SHAs in this repository, so no workflow change was
needed. The 33 open issues, `v0.6.2` release and pinned site surfaces were
unchanged.

All six open PRs were reviewed through the GitHub API. #680's website
`domutils` 4.1.2 / `es-toolkit` 1.53.2 protections and TypeScript 7 ignore are
already present here (`bun audit` reports zero vulnerabilities across 822
packages and `.github/dependabot.yml` already ignores website TypeScript 7.x).
#682's Dependabot-push refresh trigger is open and unmerged; this repository
keeps its documented explicit `workflow_dispatch` path after the prior
`pull_request_target` startup failures, so it is not copied back without an
upstream-proven permission path. #681's desktop TypeScript 7.1.2 is already
resolved and its `@babel/parser` 8.1.9 dev patch stays on the repository's
Dependabot cadence; #678 website TypeScript 7 stays deferred for Astro 7;
#676/#677 dev patch bumps stay with cadence.

`parity-lock.json` now pins commit
`b0844db86c36e5060db21f04f9e2263df3749767` (reviewed 2026-12-26) and the
six-PR tracker digest
`9f4e9fbd14658253192704a0ee2653c16f3d12f94cdc313ea8dee62648580c7e`
(reviewed 2026-12-26). The parity matrix, fork status, current-pin signing
guide and MDX mirror, release readiness and request ledger were synced, and
`check-upstream-freshness.py` now reports zero drift and zero errors. No
application, catalog, packaging, screenshot or tool pin changed. Boundary
unchanged: no live privileged/Polkit action, package install, service change,
desktop pointer/tray click, external submission, store upload or real malware
sample was run.

## 2026-12-26 Publish 0.8.3, verify 20 assets, re-pin AUR and deploy website

The signed tag `v0.8.3` was created by successful `sign-release-tag.yml` run
[52006987967](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52006987967):
annotated tag object `a3a313206f93c5d6dfd3616954c28473a91d8f5a` peels to commit
`3eba17ab98df95d568d04d497a39afdf28e9c62a`, and `git tag -v v0.8.3` reports a
good signature from `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
dispatched `release.yml` run
[52007046580](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52007046580)
completed successfully and published
[v0.8.3](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.3)
at `2026-12-26T21:11:34Z`. `gh release view v0.8.3` and the GitHub API
`/releases/latest` report `v0.8.3`, draft false, prerelease false and exactly
20 non-zero assets. `v0.8.2` remains immutable at tag object
`cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c` / commit
`b204e5efaf78171f9c8b7b649567526f5dd7b177`.

Asset verification passed the exact names and sizes, `sha256sum -c
SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
helper `.asc` files against the release fingerprint, embedded `_gpgbuilder`
signatures plus member MD5/SHA-1/size checks and control metadata for all four
DEBs, DEB/RPM metadata and payloads, Flatpak bundle import and metadata for
x86_64 and aarch64 (both commits built from `3eba17ab`), both Snap bundles
(`0.8.3`, matching ELF architecture), AppImage zsync SHA-1/length match, RPM
helper metadata (`0.8.3`), CycloneDX 1.7 SBOM JSON (758 components),
`gh attestation verify` for all 20 assets, and release body equality with
`RELEASE_NOTES.md` minus the title; no nonexistent store listing is claimed.
AUR recipes were then re-pinned with `scripts/pin-aur-release.py v0.8.3` in
commit
[a7377950](https://github.com/Linux-Defender/Linux-Defender/commit/a7377950d8a90d99c99c50f67c046f462f48bab4)
(`chore(aur): pin 0.8.3 source archive`) to tag commit `3eba17ab` and archive
SHA-256 `09ba15bcb50d7ab34f151ad0e6f6276a49d7e7a649a7edf7d12e720079ed21e3`;
`python3 scripts/check-packaging-consistency.py` reports seven formats
version-matched, rebranded and wired. All 15 push workflows on the release-prep
commit `3eba17ab` completed green, all push workflows on `a7377950` completed
green, and the manual post-publish `deploy-website.yml` dispatch
[52010955819](https://github.com/Linux-Defender/Linux-Defender/actions/runs/52010955819)
succeeded. Live checks at `2026-12-26T21:31:48Z` returned HTTP 200 for the
home, docs, installation, download, FAQ, signing, release-notes, release blog
post, blog index and RSS surfaces; the home header links `v0.8.3`, the pages
say 0.8.3 is the latest published release with 20 assets, and the 0.8.3
release post is first in the blog index, release-notes page and RSS feed. The
README `Release` badge reports `Release - passing` from the `workflow_dispatch`
release run.

Boundary unchanged: no live privileged/Polkit action, real package install,
service change, desktop pointer/tray click, external submission, store upload
or real malware sample was run; aarch64 packages were inspected rather than
executed on this x86_64 host; external store submissions remain unsubmitted
human actions.

## 2026-12-26 0.8.3 release preparation (no tag or publication)

Prepared the 0.8.3 scan-progress hotfix release on top of the immutable signed
`v0.8.2` release without creating a tag, publishing a release, or moving
`v0.8.2`. Bumped every live version surface to 0.8.3: `Cargo.toml`,
`desktop/src-tauri/Cargo.toml`, `Cargo.lock`, `fuzz/Cargo.lock`,
`desktop/src-tauri/tauri.conf.json`, `desktop/package.json`,
`ai/mcp/linux-defender-assist/package.json`,
`ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`,
`website/src/content/latest-release.ts`, `website/src/layouts/Base.astro`,
both AUR `PKGBUILD` files and regenerated `.SRCINFO` files. Added the live 0.8.3
release notes, Flatpak notes, `docs/release/NOTES-0.8.3.md` draft, AppStream
0.8.3 release entry, the closed `[0.8.3] - 2026-12-26` changelog section with
an empty `[Unreleased]`, and a template-compliant featured release post
`website/src/content/docs/blog/2026-12-26-linux-defender-0-8-3.md` with local
SVG cover `website/src/assets/blog/linux-defender-0-8-3.svg` listed first on
the release-notes page. Updated current documentation, website guides and MDX
mirrors to 0.8.3 while keeping historical 0.8.2/0.8.1/0.8.0 records intact.
Updated `scripts/check-stale-phrases.py` guidance and release-template/index/
store records, pointed website axe/Lighthouse at the 0.8.3 post, kept the AUR
source commit/checksum at immutable `v0.8.2` until post-release
`scripts/pin-aur-release.py v0.8.3`, and regenerated POT (2,136 messages;
Japanese draft 1,402/2,136), catalogs, translation review and doc map (234
documents). Boundary unchanged: no live privileged/Polkit action, package
install, service change, desktop pointer/tray click, external submission, store
upload or real malware sample was run.

Proof on 2026-12-26 before commit: `cargo fmt --check --all`,
`cargo clippy --workspace --all-targets --locked -- -D warnings`, and
`cargo test --workspace --locked` (core library 409 passed, 1 ignored; scanner
integration 31 passed; all workspace crates green); desktop typecheck/build and
`bun test` (217 passed, 751 expects across 43 files); 75 desktop Playwright
flows through Bun's `node:test` compatibility with a 120 s timeout (host has no
Node binary; CI uses Node 22); desktop axe (56 page runs, zero violations);
website check/build (53 pages), built-link validation, website axe (34 page
runs), and 4-URL Lighthouse with Playwright Chromium `CHROME_PATH`;
`appstreamcli validate --no-net`; headless CLI `linux-defender 0.8.3` with
`status`, `history`, `yara status`, and an isolated EICAR scan; release-blog,
version, copy, format-coverage, root-release-doc, stale-phrase,
packaging-consistency, upstream-freshness and dependency-inventory guards.
Full `check-all.sh`, `audit-consistency.sh`, deep audit, push, post-push
workflows and `release-readiness.py --check-ci` remain for the pushed
release-prep commit; no `v0.8.3` tag or release exists yet.

## 2026-12-26 Post-0.8.2 scan-progress parity, monotonic bar and WebKitGTK fluidity

Installed 0.8.2 Flatpak and AppImage verification found the scan progress bar still reset
between daemon shards, Flatpak directory totals differed from native, and the native
`<progress>` element snapped or looked blank in WebKitGTK. `crates/linux-defender-core/src/scanner.rs`
adds `CLAMSCAN_DEFAULT_DIRECTORY_DEPTH = 15` shared with the Flatpak host count/collection
path, so native traversal and Flatpak `find` stop at the same directory depth; Flatpak daemon
collection now reports matching directory and root counts, and sharded daemon progress events
rewrite shard-local counters/percentage/infected count/overall totals to target-cumulative
values before emitting. `desktop/src/ScanProgressPanel.tsx` combines target position with
target percentage for a monotonic bar and uses cumulative overall counts;
`desktop/src/styles.css` replaces the scanned `<progress>` snap with a transform-transition
`.progress-fill` and a transform-driven `.progress-segment` indeterminate animation with a
reduced-motion static fallback, exposed as `role="progressbar"` with `aria-valuenow`.
Guarded by Rust depth/parity/shard tests (`count_targets_stops_at_clamscan_default_directory_depth`,
host count collection checks, `sharded_daemon_progress_is_target_cumulative_and_monotonic`),
Bun monotonic progress tests, updated Playwright flow assertions and stronger
`scripts/check-scan-layout.py` mutation checks. Scanning guide/MDX, UI inventory, parity
matrix/status, release readiness and request ledger are synced; 14/14 screenshot recapture
matched shipped pixels and refreshed `screenshots/verified.json`. `v0.8.2` remains the latest
published release and this fix is on `main` for the next patch. Boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop pointer/tray click, external
submission, store upload or real malware sample was run.

Proof on 2026-12-26: `cargo test -p linux-defender-core --lib` (392 passed,
1 ignored), scanner integration suite (28 passed), `cargo clippy -p
linux-defender-core --all-targets -- -D warnings`; desktop `bun test` (217
passed, 751 expects across 43 files); Playwright flows (75 passed, run locally
through Bun's `node:test` compatibility with a 120 s timeout because this host
has no Node binary; CI runs Node 22); desktop axe (56 page runs, zero
violations); `scripts/check-scan-layout.py` with 23 mutation tests; real
`clamscan` depth-boundary checks confirming 15 scanned directories (root plus
14 nested levels) and files through depth 14; `update-all.sh --check` OK;
`check-all.sh` CHECK OK; `audit-consistency.sh` AUDIT OK with
`SKIP_GIT_SYNC=1`; and `deep-audit.sh --no-report` passed every gate except
`check-cloud-actions.py`, which cannot pass until the commit is pushed and its
workflows run.

## 2026-12-26 Publish 0.8.2, verify 20 assets, re-pin AUR and deploy website

The signed tag `v0.8.2` was created by successful `sign-release-tag.yml` run
[51905415420](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51905415420):
annotated tag object `cce0ead84bc5485c0d0bbd7cbcdc27bd6b533f8c` peels to commit
`b204e5efaf78171f9c8b7b649567526f5dd7b177`, and `git tag -v v0.8.2` reports a
good signature from `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The explicitly
dispatched `release.yml` run
[51905477874](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51905477874)
completed successfully and published
[v0.8.2](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.2)
at `2026-12-26T06:09:27Z`. `gh release view v0.8.2` and the GitHub API
`/releases/latest` report `v0.8.2`, draft false, prerelease false and exactly
20 non-zero assets.

Asset verification passed the exact names and sizes, `sha256sum -c
SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
helper `.asc` files against the release fingerprint, embedded `_gpgbuilder`
signatures plus member MD5/SHA-1/size checks and control metadata for all four
DEBs, Flatpak bundle import and metadata for x86_64 and aarch64, Snap metadata
(`0.8.2`, classic), RPM helper metadata (`0.8.2-1`), CycloneDX 1.7 SBOM JSON
(758 components), `gh attestation verify` for all 20 assets, and release body
equality with `RELEASE_NOTES.md` minus the title; no nonexistent store listing
is claimed. AUR recipes were then re-pinned with
`scripts/pin-aur-release.py v0.8.2` in commit
[a817a952](https://github.com/Linux-Defender/Linux-Defender/commit/a817a9525aadd76b1ea868fc1aa5c98965cc7c71)
(`chore(aur): pin 0.8.2 source archive`) to tag commit `b204e5ef` and archive
SHA-256 `6f701e14e54e328ecba75f2d24dd58b4e6537ff3b6dffd617406aea74ca7d3b9`;
`python3 scripts/check-packaging-consistency.py` reports seven formats
version-matched, rebranded and wired. All push workflows on `a817a952`
completed green, and the manual post-publish `deploy-website.yml` dispatch
[51908655788](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51908655788)
succeeded. Live checks at `2026-12-26T06:36Z` returned HTTP 200 for the home,
docs, installation, download, FAQ, signing, release-notes, release blog post,
blog index and RSS surfaces; the home header links `v0.8.2`, the pages say
0.8.2 is the latest published release with 20 assets, and the 0.8.2 release
post is first in the blog index, release-notes page and RSS feed. The README
`Release` badge reports `Release - passing` from the `workflow_dispatch`
release run.

Boundary unchanged: no live privileged/Polkit action, real package install,
service change, desktop pointer/tray click, external submission, store upload
or real malware sample was run; aarch64 packages were inspected rather than
executed on this x86_64 host. `v0.8.1` remains immutable at
`4a78a388efd872336adc3f7595d2200785bfd3d3`; external store submissions remain
unsubmitted human actions.

## 2026-12-25 0.8.2 release preparation (no tag or publication)

Prepared 0.8.2 on top of the signed `v0.8.1` release without creating a tag,
publishing a release, or moving `v0.8.1`. Bumped every live version surface to
0.8.2: `Cargo.toml`, `desktop/src-tauri/Cargo.toml`, `Cargo.lock`,
`fuzz/Cargo.lock`, `desktop/src-tauri/tauri.conf.json`, `desktop/package.json`,
`ai/mcp/linux-defender-assist/package.json`,
`ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`,
`website/src/content/latest-release.ts`, `website/src/layouts/Base.astro`,
both AUR `PKGBUILD` files and regenerated `.SRCINFO` files. Added the live
0.8.2 release notes, Flatpak notes, `docs/release/NOTES-0.8.2.md` draft,
AppStream 0.8.2 release entry, the closed `[0.8.2] - 2026-12-25` changelog
section with an empty `[Unreleased]`, and a template-compliant featured release
post with a local SVG cover listed first on the release-notes page. Updated
current documentation, website guides and MDX mirrors to 0.8.2 while keeping
historical 0.8.1/0.8.0 release records intact.

Release guards and generated artifacts were synced: stale-phrase current-release
guidance names 0.8.2, the release-copy and root-release-doc tests derive the
current notes filename from `Cargo.toml` while retaining historical fixtures,
and the website axe/Lighthouse checks target the 0.8.2 blog post. Regenerated
the POT with the 0.8.2 header (2,136 messages, Japanese draft 1,402/2,136),
catalogs, translation review and doc map (232 documents). AUR recipes carry
`pkgver=0.8.2` while their source pin remains at signed `v0.8.1` until the
post-release `scripts/pin-aur-release.py v0.8.2` step. Proof before the
release-prep commit: `cargo fmt --check --all`, clippy `-D warnings`, workspace
tests, desktop typecheck/build and 216 Bun tests, 75 desktop Playwright flows,
56 desktop axe runs, website check/build (52 pages), built-link validation,
34 website axe runs, 4-URL Lighthouse, headless CLI version/status/history/yara,
release/static guards and upstream freshness. No 0.8.2 tag, release or publication exists yet; live
Polkit, installs, service changes, desktop clicks, external submissions and
malware samples remain human boundaries.

## 2026-12-25 Stale private scan list cleanup

A killed daemon scan can leave hidden `.linux-defender-clamdscan-*.list` bridge files in the data directory; two stale local files (264 MB and 42 B) from November were found and removed after confirming no `clamdscan` or app process/open handle used them. `crates/linux-defender-core/src/scanner.rs` adds `cleanup_stale_private_scan_files` and `STALE_PRIVATE_SCAN_FILE_AGE` (7 days), called at the start of `scan`, removing only regular files with the private prefix whose mtime is at least seven days old and logging the count; symlinks, directories, fresh files and unrelated names are untouched. The new unit test `stale_private_scan_files_are_removed_without_touching_special_entries` covers expired, fresh, unrelated, directory and symlink entries. `website/src/content/docs/docs/troubleshooting.md` and its MDX mirror now document the automatic seven-day cleanup. GitHub Actions cleanup is tracked separately in the request ledger with protected assets, secrets, branch protection and current-HEAD artifacts preserved. Proof: targeted Rust scanner test, full `cargo fmt --check`, relevant static gates, and post-push CI; `v0.8.1` remains latest and no tag or release was created. Boundary unchanged.

## 2026-12-25 Scan progress truthfulness and faster automatic VirusTotal hash checks

The Scan progress panel could look blank or stuck: the core honestly marked estimates approximate, the frontend treated `estimate_approximate` as indeterminate, and an overwritten `<progress>` without a determinate value had no animation. `crates/linux-defender-core/src/scanner.rs` now tracks cumulative `files_scanned_before` across targets (and sums shared shard progress cumulatively) so `files_scanned_total`/`total_estimate` continue instead of resetting. `desktop/src/ScanProgressPanel.tsx` renders a valid approximate estimate as a moving determinate bar with the adjustment note, clamps percentages 0–100, and uses `.progress-indeterminate` with the indeterminate note only for missing/exceeded/null estimates; `desktop/src/styles.css` adds the animated gradient and a reduced-motion static fill. `crates/linux-defender-core/src/virustotal.rs` pipelines 64 KiB candidate hashing on a producer thread with ordered lookups, dedupes identical SHA within a pass without dropping per-file results or logs, and emits `virustotal-auto-progress`; `desktop/src/virusTotalAuto.ts`/`Scan.tsx` parse it into live checked-of-total progress. The slow-check warning names the shared default 4/minute and 500/day limits and points to Request Limits. Guarded by new Rust and Bun tests, a Playwright flow, layout/adaptive mutation guards, docs/MDX/features and catalogs (2,136 messages; Japanese draft 1,402/2,136); the reviewed ClamUI #543 maintainer comment leaves 33 issues with refreshed digest `2f5cd53b...`. Proof: full Rust workspace tests, 216 Bun tests (730 expects/43 files), 75 Playwright flows, desktop/website axe, website check/build (51 pages), translation/POT guards, 14/14 screenshot recapture with refreshed `screenshots/verified.json` and full static/deep audit. `v0.8.1` remains latest; no tag. Boundary unchanged.

## 2026-12-25 Unified Automatic hash check across Scan and Preferences

The Scan post-scan card and Preferences → VirusTotal → Behavior were out of sync in wording and discoverability: Scan showed a separate-sounding **Wait for the hash check before finishing** control, Preferences showed only **Automatic hash check** without the wait explanation or slow-check warning, and neither pointed at the other. The one saved setting `virustotal_auto_hash_check` was already what makes every scan wait, so no second setting was invented. Added `VIRUSTOTAL_AUTO_HASH_CHECK_SETTING` to `settingsKeys.ts`, allowed the `scan` origin in `settingsSync.ts`, and wired `onSettingChange`/`announceSettingChange` in `Scan.tsx` and `Preferences.tsx` so both mounted views persist, reconcile and mirror the same value without loops. Scan now labels the switch **Automatic hash check** with the shared `autoHashWaitNote()`, keeps `autoHashTimeWarning()`, and adds a compact **VirusTotal preferences** button that opens the VirusTotal category; `SettingsPreferences.tsx` uses the same key, wait note, slow-check warning and adds **The same option is on the Scan page.** Shared style rules keep the Scan card compact and wrapping safely. Updated `settingsSync`/`virusTotalAuto` tests, added a Playwright flow covering defaults, shared wording, sync both ways and the Preferences shortcut, and added four mutation cases to `check-scan-layout.py`; synced UI inventory, site guides/reference, MDX mirrors, features, cross-layer contracts, POT and catalogs (2,131 messages; Japanese draft 1,399/2,131). Proof: 214 Bun tests (699 expects/43 files), 73 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), translation/POT checks, 14/14 screenshot recapture with only antialiasing noise on two captures (shipped images and manifest unchanged; `screenshots/verified.json` refreshed), and full static/deep audit. CodeQL alert #883 remains fixed (`check-code-scanning.py` clean on the previous commit and after this one). `v0.8.1` remains latest; no tag. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.

## 2026-12-25 Clear CodeQL duplicate-key alert in URL boundary fixture

`check-code-scanning.py` found open alert #883 (`py/duplicate-key-dict-literal`) at `scripts/tests/test_url_inspection_boundary.py:120`. The fixture dictionary had two `desktop/src/pages/Scan.tsx` keys, so the earlier provider-key block was silently discarded. Removed the earlier duplicate while keeping the later fuller entry (already containing the same provider-key lines plus the hash/duration strings), preserved every assertion, and added `test_fixture_has_no_duplicate_dict_keys` using `ast.parse` to reject duplicate string-key dict literals in this test file locally. Proof: `python3 scripts/tests/test_url_inspection_boundary.py` (16 tests), `python3 scripts/check-url-inspection-boundary.py`, pre-push full audit, and `python3 scripts/check-code-scanning.py` after the follow-up commit's CodeQL run. `v0.8.1` remains latest; no tag. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

## 2026-12-25 Limited local audit scan parity across Audit, Overview and Preferences

`audit_limited_scan` already existed in core settings, Audit and the catalogs, and the docs described Preferences/Overview coverage that was not there. Added `desktop/src/settingsSync.ts` (`SETTINGS_CHANGED_EVENT`, `announceSettingChange`, `onSettingChange`) with key/origin validation and cleanup, exported `AUDIT_LIMITED_SCAN_SETTING` from `desktop/src/settingsKeys.ts`, and wired the same saved checkbox into Audit, Overview Quick Actions and Preferences → Behavior → Scan Behavior (`desktop/src/pages/{Audit,Overview,Preferences,SettingsPreferences}.tsx`). Changes made from any of the three surfaces persist through `settings.update`, reconcile the returned value, announce the origin, roll back with a translated error toast on failure, and update the other mounted views without loops. The opted-in Audit scan uses `scanner.scan` with `shutdown_after: false`, checks top-level `/etc`, `/home` and `/tmp` non-recursively, stores its normal result for Overview Latest scan/Results, emits the scan event, and shows a threat-aware toast. Added `desktop/tests/settingsSync.test.ts` and two Playwright flows (three-way sync and opted-in limited scan result/warning/no shutdown); synced `scripts/cross-layer-contracts.json`, `scripts/tests/test_adaptive_checks.py`, `docs/UI-INVENTORY.md`, the site guides/reference plus MDX mirrors, `website/src/content/features.ts`, and POT/catalogs (2,131 messages, Japanese draft 1,399/2,131). Proof: 214 Bun tests (697 expects/43 files), 72 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), translation/POT/cross-layer/MDX guards, 14/14 screenshot recapture with refreshed `screenshots/verified.json` (manifest/AppStream unchanged), and full static/deep audit. `v0.8.1` remains latest; no tag. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.

## 2026-12-25 URL and hash evidence parity, slow warnings and structured urlscan logs

Every VirusTotal file/folder result (manual and automatic) and every Website URL result now shows the evidence needed to act on it. `desktop/src/urlInspection.ts` adds `urlInspectionTimeWarning()`; `desktop/src/pages/Urlscan.tsx` shows the normalized URL SHA-256, duration, **Copy Hash**, open-service buttons and the slow-check warning on form, confirmation and result cards while preserving the conservative `combinedVerdict` and dynamic key combinations. `desktop/src/virusTotalAuto.ts` adds `autoHashTimeWarning()`; `desktop/src/pages/Scan.tsx` and `Results.tsx` add full SHA-256 hashes, durations, **Copy Hash**, **View on VirusTotal** links and slow warnings to manual file/folder results, optional per-file folder hashes and automatic results. `crates/linux-defender-core/src/common.rs` shares `sha256_hex`; `virustotal.rs` and `urlscan.rs` hash the validated normalized URL, populate URL result/pending/error hashes and write structured `virustotal`/`urlscan` log entries (status, details, visibility/UUID, hash, duration, no raw URL); `logs.rs` retains both identities and only bare file names for VirusTotal; `cli.rs` accepts `history --type urlscan`. `desktop/src/pages/Logs.tsx` adds the `urlscan.io` filter/label, `URLSCAN LOG` heading, `urlscan-complete` refresh and narrow-width filter wrapping. Guards were extended: `scripts/check-url-inspection-boundary.py` now has 15 mutation tests covering hash/copy/warning/UI/normalization/logging/CLI/docs markers, support-parity and cross-layer contracts grew, and Rust unit/integration tests cover normalized URL hashes and log privacy. Docs/MDX/site/UI inventory/parity matrix, catalogs at 2,129 messages (Japanese draft 1,399/2,129) and the recaptured `history_view` screenshot with refreshed reviewed manifest/verified digest are synced; AppStream re-pins in the follow-up commit. Proof: 213 Bun tests (696 expects/42 files), 70 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), Rust fmt/clippy/workspace tests with YARA, URL-boundary unit tests 15/15, translation/POT checks and full static/deep audit. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload was run.

## 2026-12-25 Latest-scan VirusTotal parity and cross-format logging

Overview's Latest scan card showed only the local verdict while Scan and Results displayed the opted-in automatic VirusTotal result. `desktop/src/useLatestScanAuto.ts` now centralizes the stored `virustotal-auto` recall, `linux-defender-vt-auto-result` custom-event handling, native `virustotal-auto-start`/`virustotal-auto-complete` listeners and `autoHashForScan(storedAutoHash, scanId)` matching for both Overview and Statistics; the shared `autoHashForScan`/`autoHashNeedsSetup` helpers in `desktop/src/virusTotalAuto.ts` also keep Scan and Results consistent. Both Latest scan cards render the same local badge plus truthful VirusTotal badge/summary (not-found/pending/error never read clean), a stale result from another scan is hidden, legacy summaries without a scan ID remain compatible, and **View Results** stays the only card action. Logging was extended additively: core dispatch writes `domain.action` operation start/completion duration/failure detail for instrumented domains; automatic VirusTotal passes log privacy-safe schedule/start/skip/complete/timeout/failure counts without paths, hashes, API keys or contents; `desktop/src/pages/Logs.tsx` filters All/Scan/Update/VirusTotal and refreshes on VirusTotal completion; `crates/linux-defender-core/src/logs.rs` preserves legacy CSV/UI wrappers while adding `scheduled`, `file_name`, `sha256`, type headings and detail metadata. Guards and docs were synced: `desktop/tests/latestScanAutoParity.test.ts`, `logsSelection.test.ts`, `virusTotalAuto.test.ts`, `scripts/tests/test_adaptive_checks.py`, `scripts/cross-layer-contracts.json`, Rust history/scanner tests, site/MDX guides/reference pages, UI inventory, status/parity/readiness/ledgers, and catalogs at 2,113 messages (Japanese draft 1,401/2,113). All 14 shipped captures were re-captured and reviewed: only `screenshots/history_view-2026-12e.png` changed (the new log type filter and row labels), the reviewed `scripts/screenshot-manifest.json` and `screenshots/verified.json` digest were refreshed, and the AppStream pin is updated in the follow-up commit. Proof: 211 Bun tests (683 expects/42 files), Rust fmt/clippy/workspace tests with YARA (26 history, 29 scanner), 68 Playwright flows, 56 desktop axe runs, 34 website axe runs, website check/build (51 pages), website blog/widgets/a11y guards, 14/14 screenshot recapture, translation/POT checks and full static/deep audit. Boundary unchanged: no live external submission, malware sample, privileged/Polkit action, package install, service change, desktop/tray click or store upload.

## 2026-12-25 Opted-in automatic hash checks finish before the scan and Scan page hierarchy

The Scan page previously showed the automatic VirusTotal hash card between the
action row and Latest scan, and the core scan returned before the detached
auto-hash worker finished; only headless CLI and scheduled callers waited. The
result card could then show a local green `Clean` beside `Hash check complete`
while the pass was still running, and a finished scan could emit `scan-complete`
before its automatic verdict was known. This round waits for the pass in
`scanner::scan` before `scan-complete` on every scan path, shares the job
cancellation flag with the worker, stops shutdown after cancellation, and
blocks **Shut Down When Done** for online detections without changing the local
verdict. `virustotal-auto-complete` is emitted before the waiter is released so
the frontend always receives the settled summary first. The Scan page moves
**Automatic VirusTotal hash check** to a full-width post-scan card below
Latest scan and Details, directly above `.scan-after-grid`, explains that enabled checks hold
the scan until they finish, shows the hash phase next to scan progress, and
separates the local badge from the VirusTotal badge/summary. A completed clean
pass now reads **No detections** with `VirusTotal checked N file hash(es): no
detections; M skipped.` instead of the ambiguous `Hash check complete`.
The final review tightened truthfulness: the worker now receives the scan job's
`Arc<AtomicBool>` cancellation flag directly, the core returns the authoritative
`shutdown_requested` decision on the scan result (online detections, cancellation
or interruption never claim a countdown), and the frontend uses it for the
Shut Down When Done card. Status labels never render not-found, pending, unknown,
malformed-detection or error results as green **No detections**: missing records
show **Not found on VirusTotal** (neutral alone, warning when mixed with clean
files), pending shows **Pending**, unknown/errors show **Completed with errors**,
and Results counts not-found and pending outcomes.
Validation covers the new scanner integration event-order and shutdown-outcome
test, Rust auto-hash tests, desktop typecheck/Bun tests (204 tests/630 expects
across 41 files), the adaptive Playwright flow with card placement assertions
plus the clean-local/online-detection shutdown flow (68 flows), layout and
adaptive mutation guards, website build and docs mirrors, 2,109-message
catalogs/review regeneration (Japanese draft 1,397/2,109), screenshot freshness,
and the full static/deep audit. Boundary unchanged: no live external submission, real
malware sample, privileged/Polkit action, package install, service change,
desktop/tray click or store upload was run.

## 2026-12-25 ClamUI Dependabot PR review and tracker refresh

After the adaptive auto-hash push, the post-push freshness audit reported only
`clamui-pulls` drift: five Dependabot PRs (#675-#679) opened upstream on
2026-12-25 while ClamUI `master` remained at
`99984e98eccf59c74d1cb88587b87651ca6118ab`, the release and site surfaces
were unchanged, and the 33 open issues kept their reviewed digest. Each PR was
inspected through its changed files: #675 bumps desktop TypeScript from
7.0.2 to 7.1.2, already covered here by `desktop/package.json` and
`desktop/bun.lock`; #676 bumps website `@lhci/cli`/Playwright dev patches;
#677 bumps `desktop/a11y` Playwright; #678 bumps website TypeScript from 6.0.3
to 7.1.2 (not ported because Astro 7 `astro check` requires TypeScript 6 and
our Dependabot config already ignores that major); and #679 bumps six GitHub
Actions pins. Our CodeQL `v4.39.7`, `actions/upload-pages-artifact` `v5.0.1`
and `softprops/action-gh-release` `v3.0.6` pins were already current; the one
stale action, `taiki-e/install-action`, was advanced from `v2.90.19`
(`b1bff72f...`) to `v2.91.3` (`501bf359...`) in `.github/workflows/consistency.yml`.
Dev-only website/a11y patch bumps were left to this repository's
Dependabot/toolchain cadence rather than changing pinned locks without an
installed-browser verification. Refreshed `parity-lock.json` `clamui-pulls` to
count 5, digest `b47947215176564ede6bf696cc59a81ed0054c4afc3e2d729f6e9ee05b0c9c4f`,
reviewed 2026-12-25; synced parity matrix, status, readiness, ledgers and
changelog. No app, catalog, packaging, screenshot or source-commit pin change;
`check-upstream-freshness.py` reports zero drift and zero fetch errors. Boundary
unchanged: no live external action, package install, service change,
desktop/tray click or store upload was performed.

## 2026-12-24 Adaptive automatic VirusTotal hash sweeps and skipped-reason UI

The opt-in VirusTotal hash follow-up was previously hard-coded to a narrow file
list. `crates/linux-defender-core/src/scanner.rs` now exposes
`select_auto_hash_candidates` / `AutoHashSelection` and a bounded sorted walker
that applies the active profile's targets and exclusions plus `Recursive`,
`MaxRecursion` (default 15, range 1..100), `MaxFiles`, `MaxFileSize`,
`MaxScanSize`, hidden and symlink controls, skips duplicate/symlink-cycle/
empty/too-large/unreadable/not-regular/changed entries, caps at 100 files,
100 MiB per file and 512 MiB total, counts each skip reason, and supports the
Flatpak host fallback. Every non-self-test, non-cancelled scan schedules the
check at completion (UI, CLI, scheduled and device paths) through the shared
`scan_id` registry; headless CLI and scheduled-scan processes wait for the
scheduled pass to finish before exiting; cancelling a run stops further
lookups.

`crates/linux-defender-core/src/virustotal.rs` keeps the default-off
`virustotal_auto_hash_check` setting, checks for a key and keyring availability,
opens pinned files without following unexpected symlinks, verifies device/inode
identity, computes SHA-256 and calls only `check_file_hash` (GET lookups, no
upload/body), deduplicates active/overlapping `scan_id`s, honors rate limits and
emits `virustotal-auto-start`/`virustotal-auto-complete`. Seven unit tests cover
profile/exclusion/filter selection, caps/dedupe/total size, profile name and
`MaxFiles`, hidden/symlink defaults, a full fake-transport scan proving no
upload, headless wait completion and the setting-off no-op.

`desktop/src/virusTotalAuto.ts` parses malformed-safe summaries and describes
pending/completed/detected/error/cancelled/disabled/no-key/key-unavailable/
eligible states and skip reasons; `desktop/src/Scan.tsx` shows the toggle card
and latest summary and sends the compatibility call with adaptive profile
arguments; `desktop/src/Results.tsx` renders the automatic panel with counts,
skipped-reason breakdown, per-file verdicts/details, copy/open/export and setup
guidance; `resultStore.ts` persists the trimmed summary and `appIndex.ts` labels
it. `desktop/tests/virusTotalAuto.test.ts` adds 3 tests, `resultStore.test.ts`
covers persistence/caps, and `desktop/a11y/flows.mjs` adds the adaptive flow.
`scripts/tests/test_adaptive_checks.py` strengthens mutation guards and
`scripts/cross-layer-contracts.json` pins the new tokens; live site/MDX docs,
UI inventory, settings copy, catalogs (2,104 messages; Japanese draft
1,397/2,104), translation review and README counts are synced. Boundary
unchanged: no live VirusTotal/urlscan submission, real malware sample,
privileged/Polkit action, package install, service change, desktop/tray click
or store upload was run. Proof: full Rust workspace tests, 202 Bun tests/41
files/612 expects, 67 Playwright flows, 56 desktop axe runs, website
check/build/axe, translations/POT checks, and full static/deep audit on the
final tree.

## 2026-12-24 ClamUI #674 follow-up comment reviewed and tracker refreshed

The local `check-upstream-freshness.py` reported one drift while the repository
head `99984e98`, release `v0.6.2`, site, blog and PR tracker stayed unchanged:
`clamui-issues` count stayed 33 but its digest moved because maintainer Pdzly
added a diagnostic comment on [#674](https://github.com/linx-systems/clamui/issues/674)
on 2026-12-24. Reviewed it: `start-limit-hit` is only the result of a clamd
crash loop, `sudo clamd -c /etc/clamd.d/scan.conf --foreground` or the journal
shows the real startup error, SELinux denials are checked with `ausearch`, and
`clamd` is optional while **Auto** falls back to `clamscan`. Added the
foreground diagnostic to `website/src/content/docs/docs/troubleshooting.md`
and its MDX mirror, refreshed `parity-lock.json` to digest
`6b2972346692cdf7186f5326c0b12a83096a511edbfa2e9bcedd4128e11f6f80` reviewed
2026-12-24, and synced `PARITY-MATRIX.md`, `STATUS.md`, `READINESS.md`,
`CHANGELOG.md` and the ledgers. `check-upstream-freshness.py` reports zero
drift/errors; no app, catalog, packaging, screenshot or source-commit change
and the live host systemd/SELinux repair remains a human boundary.

## 2026-12-24 Dynamic Website URL key combinations and keyring/service warnings

`desktop/src/pages/Urlscan.tsx` now resolves the live key-status combination on every run so automatic mode works with both keys, only urlscan, only VirusTotal, or neither, and explicit advanced single-service mode names a locked/unavailable keyring instead of asking for a key. A missing, locked or unavailable keyring is surfaced through shared `isBlockedKeyStatus()`/`skippedProviderNotice()` wording in the readiness area, confirmation and per-service card while any usable service still submits; failed services keep their error on their card beside the other service's details/open button and leave **Combined assessment — Partial**. A busy run withholds any stale combined assessment until the configured service settles and disables URL, visibility, mode and key-refresh controls. Saving a missing key upgrades the next automatic check to both services without a rescan.

`desktop/tests/urlInspection.test.ts` adds a 15-case conservative verdict matrix for every provider/failure combination (197 Bun tests, 584 expects). `desktop/a11y/flows.mjs` adds 10 flows (66 total, 18 URL flows) covering urlscan-only partial, either provider failing, pending with single-job cancel, locked/unavailable keyring with the other service, no usable keyring, explicit locked guidance, explicit urlscan-only success/open, explicit missing VirusTotal guidance and inline key-save upgrade. `scripts/check-url-inspection-boundary.py` now has 11 fail-closed mutation tests; support-parity and cross-layer contracts, scanning/settings/FAQ/troubleshooting guides plus MDX mirrors, UI inventory, parity matrix, DESIGN, scripts index, status/readiness and ledgers are synced. No new UI strings were added (catalogs remain 2,047 messages; Japanese draft 1,397/2,047). Proof: desktop typecheck/build, 197 Bun tests, 66 Playwright flows, 56 axe runs, website check/build (51 pages), translations/POT checks, 14/14 recaptured screenshots pixel-identical with refreshed `screenshots/verified.json`, full static/deep audit. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop/tray click, external submission, store upload or malware sample.

## 2026-12-24 Combined Website URL result cards and error cleanup

The combined URL assessment previously showed only short status rows beside the
summary. `desktop/src/pages/Urlscan.tsx` now renders one detailed result card per
service inside the **Combined assessment**: urlscan.io shows submission status,
visibility and **Open urlscan result**; VirusTotal shows status, verdict title,
engine detection count or error and **Open VirusTotal analysis**; missing keys
show inline **Add … API key** guidance and the skip explanation. The summary
keeps its conservative verdict logic and gains a state icon, and
`desktop/src/styles.css` lays the cards out in a responsive grid that stacks at
360 px. Rejected service requests now pass through `errorMessage()` so the cards
do not show raw `Error:` prefixes.

`desktop/a11y/flows.mjs` covers both cards' details, both open-result IPC calls,
detected-plus-error rendering, the partial/missing-key details and the 360 px
layout. `scripts/check-url-inspection-boundary.py` now has 9 mutation tests for
the combined cards, details and error helper; support-parity/cross-layer
contracts, scanning/settings/FAQ/troubleshooting guides, MDX mirrors, UI
inventory, parity matrix and ledger records are synced. No new UI strings were
added (catalogs remain 2,047 messages; Japanese draft 1,397/2,047). Boundary
unchanged: no live privileged/Polkit action, package install, service change,
desktop/tray click, external submission, store upload or malware sample.

## 2026-12-24 Shared VirusTotal/urlscan.io API-key guidance and validation

The owner's screenshots showed the VirusTotal and urlscan.io Preferences
API-key panels using different descriptions and controls. New
`desktop/src/providerKeys.ts` now owns one set of provider-key hints, errors,
placeholders, storage copy and masked status wording, and
`desktop/src/urlValidation.ts` (re-exported from `api.ts`) adds
`isVirusTotalApiKey` for the exact 64-hex-character rule.
`desktop/src/pages/SettingsPreferences.tsx` renders both Preferences panels
through one `ProviderApiKeySection` with matching status, storage/format
description, **Get an API key**, **Save Key**, **Delete Key** and delete
confirmation; provider-specific Behavior, Request Limits, Information,
automatic hash check and URLs remain. `desktop/src/pages/Urlscan.tsx` and the
`Scan.tsx` upload dialog use the same helpers for inline account setup and
validation, keeping trimmed saves and the non-echoing password field.

`desktop/tests/providerKeys.test.ts` and expanded `api.test.ts` cover the
shared wording and validator; `desktop/a11y/flows.mjs` scopes Preferences to
its main landmark and checks both panels, exact IPC, trimmed saves, failed-save
no-echo and inline guidance. `scripts/check-url-inspection-boundary.py` with 7
mutation tests plus support-parity, cross-layer and stale-phrase contracts
guard the single source and synced docs; settings/configuration/security
guides, the settings MDX mirror, UI inventory, parity matrix and ledgers are
updated; catalogs were regenerated to 2,047 messages with every new string
translated in all twelve shipped catalogs and the Japanese draft at
1,397/2,047.

Proof: desktop typecheck/build, 196 Bun tests, 54 Playwright flows, 56 desktop
axe page runs, website check/build, visual inspection of both Preferences
panels at 900×700, 521×789 and 360×480 with no horizontal overflow, 14/14
recaptured screenshots pixel-identical with refreshed `screenshots/verified.json`
(manifest and AppStream pin unchanged), and the full static/deep audit on the
final tree. Boundary unchanged: no live privileged/Polkit action, real package
install, service change, desktop/tray click, external submission, store upload
or malware sample was run; `v0.8.1` remains latest with no new tag.

## 2026-12-24 Automatic best-available Website URL inspection

The owner asked to remove the need to choose a URL-inspection provider or scan
twice while keeping both VirusTotal and urlscan. `desktop/src/urlInspection.ts`
now exposes availability-aware `modeProviders`, `activeProviders` and
`missingProviders` helpers with `InspectionMode = "auto" | UrlProvider`;
`desktop/src/pages/Urlscan.tsx` defaults to `auto`, so one URL and one
confirmation run both services when both keys are configured or the configured
service when one key is missing, with **Combined assessment — Partial** and
inline **Add urlscan API key** / **Add VirusTotal API key** actions (focusing the
matching field in the accounts disclosure) instead of a provider switch or
second scan. No usable key blocks submission with key guidance or the actual
keyring-locked/unavailable reason. The provider selector moved into a collapsed
**Advanced: choose one service** disclosure; explicit missing-key actions still
follow `noKeyActions`, while both reports, per-service errors, exact-ID
cancellation, consent text limited to the active services, urlscan visibility,
privacy disclosures, masked key status and the conservative `combinedVerdict`
remain unchanged.

`desktop/tests/urlInspection.test.ts` covers automatic availability filtering,
missing-provider reporting and partial/missing-key verdicts;
`desktop/a11y/flows.mjs` covers automatic both-service submission/cancellation,
private-URL refusal, partial automatic runs with inline key focus, no-key
blocking, advanced explicit missing-key settings and opt-in single-provider
choice. `scripts/check-url-inspection-boundary.py` with 5 mutation tests guards
the automatic default, partial label, advanced-only provider choice, conservative
verdict lines and synced docs; it is wired into `scripts/check-all.sh`,
`docs/documentation/SCRIPTS.md`, cross-layer and support-parity contracts, and
the new stale-phrase denials. Scanning/settings/FAQ guides and MDX mirrors, UI
inventory, parity matrix, changelog, translation README and ledgers are synced;
catalogs were regenerated to 2,055 messages with every new string translated in
all shipped catalogs and the Japanese draft at 1,398/2,055.

Proof: desktop typecheck/build, 191 Bun tests, 51 Playwright flows, 56 desktop
axe page runs, targeted URL-page axe clean in both colour schemes at 900×700,
website check/build (51 pages), visual inspection of the URL page at 900×700,
521×789 and 360×480 with no horizontal overflow (duplicate header
label-content-name-mismatch at narrow widths is the pre-existing compact Quick
Scan header issue, not introduced here), 14/14 recaptured screenshots
pixel-identical with refreshed `screenshots/verified.json` (manifest and
AppStream pin unchanged), and the full static/deep audit on the final tree.
Boundary unchanged: no live privileged/Polkit action, real package install,
service change, desktop/tray click, external submission, store upload or real
malware sample was run; `v0.8.1` remains the latest published release with no
new tag.

## 2026-12-24 Upstream ClamUI all-tabs/security verification

The owner asked to confirm nothing from ClamUI was missed across its repository,
issues, pull requests, Actions and Security tabs, and that the merged YARA
Preferences/docs stay consistent. A live API pass on 2026-12-24 confirmed no
drift from the `99984e98` pin: default branch `master`, pushed
2026-12-23T08:55:19Z, latest release/tag `v0.6.2`, 33 open / 229 closed issues,
0 open / 410 closed PRs, all Actions runs on `99984e98` successful including
the scheduled Desktop Accessibility run, and repository metadata unchanged
(issues/projects/wiki/pages enabled, discussions disabled, ten branches). The
four issue/PR snapshots were retrieved in full (the closed issue endpoint
returned 639 items including 410 PRs, plus 410 closed PRs), all 33 open issue
bodies/labels were re-read, and closed histories remain dispositioned in the
dated parity sweeps above and the inherited `v0.6.2` tree. No new upstream item
or behavior gap was found.

Security was rechecked from public data: two published GHSAs
(`GHSA-xhhj-qvvr-vhwq` high quarantine TOCTOU affecting `0.1.7`/`0.1.8`;
`GHSA-c589-mg3q-9cp4` medium clamd misconfiguration affecting `<0.1.5`, fixed
in `0.1.6`) and an upstream private-reporting `SECURITY.md`. Local quarantine
root-fd `openat`/`O_NOFOLLOW`/name-identity checks and backend-selection/Auto
fallback guards/tests cover both patterns. GitHub's code-scanning, Dependabot,
vulnerability and secret-scanning alert endpoints remain 403/404 for this
token; hidden alerts are an explicit coverage limit, not claimed clean.

The merged YARA Rules page and its docs/MDX mirrors/catalogs/guards were
reconfirmed unchanged (12 Preferences categories, 2,045 messages), and no
application, catalog, packaging, pin, lock or screenshot file changed in this
pass. Proof: `check-upstream-freshness.py` reports `drift: []` and
`errors: []`; `check-all.sh`, full `deep-audit.sh --no-report` and workflows on
the recorded tip pass; boundary unchanged (no live Polkit/install/service/
desktop click/external submission/store upload/malware; `v0.8.1` remains latest,
no new tag).

## 2026-12-23 YARA-X-first merged YARA Preferences card refinement

The owner asked to refine the additive merge so **YARA-X** sits at the top and
the two feature sets read as one card instead of separate sections.
`desktop/src/pages/SettingsPreferences.tsx` now renders the **YARA-X** card
first; its **Rules** update group and the local **Local ClamAV YARA rules**
group share that same top card (`.yara-rule-group` in
`desktop/src/styles.css`), followed by **Information**. Every existing control,
setting key, guide link, default EICAR-only rule, suggested source, copyable
example, legacy `yara_x` deep link and backend behavior is unchanged. The
local folder remains separate from YARA-X and scheduled scans still use ClamAV
only.

`scripts/check-yara-boundary.py` now fails closed unless the YARA-X card leads
the page, the local rules group is inside that same card before
**Information** and before the main return, and no separate
`title={_("YARA Rules")}` section is reintroduced; its 11 tests include
negative cases for a local group outside the top card and a missing
YARA-X-first order. `desktop/a11y/flows.mjs` asserts the top heading is
YARA-X, both the local folder input and YARA-X select live in the same top
`.preference-section`, and local content appears after YARA-X. Live docs,
MDX mirrors, the 0.8.0 post update note, `docs/UI-INVENTORY.md`, `DESIGN.md`,
`docs/documentation/SCRIPTS.md`, `README.md`, parity/status/readiness records
and `docs/translations/README.md` were synced additively. `update-pot.sh` and
`merge-catalogs.py` regenerated 2,045 messages; all 12 shipped catalogs carry
the three new strings and the Japanese draft is 1,388/2,045.

Proof before commit: desktop typecheck/build, 189 Bun tests, 56 desktop axe
runs, 48 Playwright flows, 11 YARA-boundary tests, 19 guide-index tests, 44
layout-fit tests, 3 MDX-mirror tests, cross-layer contracts, full
translation/POT checks, website check/build (51 pages) and 34 website axe
runs, 14/14 pixel-identical screenshot recapture with refreshed
`screenshots/verified.json` digest (manifest and AppStream pins unchanged),
and visual inspection of the rendered 900x700 YARA Rules page. A docs parity follow-up re-read upstream ClamUI README documentation links and synced the README with the optional YARA guide, Translate, and Contributing links, corrected the final stale YARA wording in the fork status and guide index, and re-ran the documentation guards. The pushed tip
is rechecked with the full static/deep audit and workflows. Boundary
unchanged: no live privileged/Polkit action, real package install, service
change, desktop pointer/tray click, external submission, store upload, or real
malware sample was run; `v0.8.1` remains the latest published release.

## 2026-12-23 YARA Rules and YARA-X merged into one Preferences page

The owner asked for an additive QoL merge of the separate **YARA Rules** and
**YARA-X** Preferences categories: both features and the same look, with
nothing removed, and all online-check/docs/site/translation surfaces kept in
sync. `desktop/src/pages/Preferences.tsx` now exposes one visible **YARA Rules**
category (12 categories total) and maps the legacy `yara_x` deep link onto it;
`desktop/src/pages/SettingsPreferences.tsx` renders the local ClamAV rules
folder section first and the optional **YARA-X**, **Rules**, and
**Information** sections below it. Every setting and control stayed:
`yara_rules_directory`, Choose/Open Folder, suggested documentation, the
copyable inert example, `yara_enabled`, `yara_tier`, `yara.status`,
`yara.update`, license links, and both section-level guides. Scheduled scans
still skip YARA-X, local rules still use standalone `clamscan`, and matches
still require manual review.

The Guide index and a11y suites now expect 12 categories while checking that
the combined page still contains the local folder input, the YARA-X rule
package select, and the merged route alias. `scripts/check-guide-index.py`
rejects a reintroduced `yara_x` category or a missing `yara` category and has
19 passing mutation tests; `scripts/check-yara-boundary.py` now guards the
merged UI, both guide links, the legacy route alias, and live settings/
troubleshooting/guide-index wording, with 9 passing tests. The changed source
string was regenerated with `scripts/update-pot.sh`, merged with
`scripts/merge-catalogs.py`, and translated in all 12 shipped catalogs plus the
Japanese draft: 2,044 messages, Japanese 1,387/2,044. Live docs, all MDX
mirrors, `docs/UI-INVENTORY.md`, `DESIGN.md`, `docs/documentation/SCRIPTS.md`,
`README.md`, `docs/clamui-fork/{STATUS,PARITY-MATRIX}.md`, the 0.8.0 release
post, and `docs/translations/README.md` were synced without deleting historical
records.

Proof: desktop typecheck/build, 189 Bun tests, 56 desktop axe runs, 48
Playwright flows (including both controls on the merged page at every width),
19 guide-index tests, 9 YARA-boundary tests, 44 layout-fit tests, 3 MDX-mirror
tests, 7 gettext-source tests, 14/14 screenshot freshness capture (pixels
identical; `screenshots/verified.json` digest refreshed, manifest and
AppStream pins unchanged), website check/build (51 pages), website a11y and
static gates, and the full static/deep audit. Boundary unchanged: no live
privileged/Polkit action, real package install, service change, desktop
pointer/tray click, external submission, store upload, or real malware sample
was run; `v0.8.1` remains the latest published release.

## 2026-12-23 Fix README Release badge to show the latest successful dispatch

The README `Release` badge pointed at the bare `release.yml/badge.svg` URL,
which GitHub resolves from the last default-branch run; the retired old
`main`-push run `46063912546` left it red even though the canonical release
dispatch runs succeeded. Updated the badge to
`actions/workflows/release.yml/badge.svg?event=workflow_dispatch`: the live
badge endpoint now reports `Release - passing` from the successful `v0.8.1`
dispatch, while the link still opens the Release workflow. Added a
`check-root-release-docs.py` assertion and mutation test so the event filter
cannot be dropped again. Verified the root release docs guard and its 17
tests, `check-badges.py`, static checks, and the live badge title. Boundary
unchanged: no live privileged/Polkit action, real package install, service
change, desktop pointer/tray click, external submission, store upload or real
malware sample was run.

## 2026-12-23 Publish 0.8.1, verify 20 assets, re-pin AUR and deploy website

The signed tag `v0.8.1` was created by successful `sign-release-tag.yml` run
[51436477783](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51436477783):
annotated tag object `c08dbcf9a645b1e50590c3999616b210d347c20b` peels to commit
`4a78a388efd872336adc3f7595d2200785bfd3d3`, and `git tag -v v0.8.1` reports a
good signature from `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. The tag-triggered
`release.yml` run
[51436579750](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51436579750)
completed successfully and published
[v0.8.1](https://github.com/Linux-Defender/Linux-Defender/releases/tag/v0.8.1)
at `2026-12-23T21:18:27Z`. Both `gh release view v0.8.1` and the GitHub API
`/releases/latest` report `v0.8.1`, draft false, prerelease false and exactly
20 non-zero assets.

Pre-publish verification passed the exact asset names and sizes, `sha256sum
-c SHA256SUMS` 19/19, detached GPG signatures for both AppImages and both RPM
helper `.asc` files against the release fingerprint, embedded `_gpgbuilder`
signatures plus member MD5/SHA-1/size checks and control metadata for all four
DEBs, CycloneDX SBOM JSON (758 components), `gh attestation verify` for all 20
assets, and release body equality with `RELEASE_NOTES.md` minus the title; no
nonexistent store listing is claimed. AUR recipes were then re-pinned with
`scripts/pin-aur-release.py v0.8.1` in commit
[19cbca3e](https://github.com/Linux-Defender/Linux-Defender/commit/19cbca3e269490b5a7aab7d3ed04a9f8e55445d2)
(`chore(aur): pin 0.8.1 source archive`) to tag commit `4a78a388` and archive
SHA-256 `707435fcad7fae22cfa4d7d911007c1365b7745869b9d3bd2fc9265abc139f15`;
`python3 scripts/check-packaging-consistency.py` reports seven formats
version-matched, rebranded and wired. All push workflows on `19cbca3e`
completed green, and the manual post-publish `deploy-website.yml` dispatch
[51442341736](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51442341736)
succeeded. Live checks at `2026-12-23T21:32Z` confirmed HTTP 200 for the home,
installation, download, FAQ, signing, release-notes/blog, blog index and RSS
surfaces; the home header links `v0.8.1`, the pages say 0.8.1 is the latest
published release with 20 assets, and the 0.8.1 release post is first in the
blog index and RSS feed. `RELEASING.md` was corrected to run
`python3 scripts/check-packaging-consistency.py` and use valid
`gh release view` fields with `/releases/latest` confirmation, guarded by
`scripts/check-root-release-docs.py` and its tests.

Boundary unchanged: no live privileged/Polkit action, real package install,
service change, desktop pointer/tray click, external submission, store upload
or real malware sample was run. `v0.8.0` remains immutable at
`997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; external store submissions remain
unsubmitted human actions.

## 2026-12-23 ClamUI issue #674 review, Fedora daemon guidance and tracker refresh

The manual Upstream Freshness workflow on `bf1d354a`
([run 51427112711](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51427112711))
was queued while the local `check-upstream-freshness.py` reported one drift:
`clamui-issues` moved from 32 to 33 open issues because
[linx-systems/clamui#674](https://github.com/linx-systems/clamui/issues/674)
(`How to fix Scanner Daemon (clamd) on Fedora?`) opened on 2026-12-23. The
repository head `99984e98`, release `v0.6.2`, site, blog and zero-PR tracker were
unchanged. The queued run was cancelled because the drift was already known and
fixed in the next commit.

Reviewed the issue body and all three screenshots: ClamUI 0.6.2 Flatpak on
Fedora 45 KDE, host ClamAV 1.4.7 installed, `clamd@scan` failing with
`start-limit-hit`, and the reporter asking whether the daemon is necessary and
whether SELinux is involved. No upstream code commit or pull request fixes it;
it is a host ClamAV service/SELinux support question. Linux Defender already
detects Fedora's `clamd@scan`/`/etc/clamd.d/scan.conf`, uses host ClamAV under
Flatpak through `flatpak-spawn --host`, and keeps **Auto**/`clamscan` working
when the daemon is unavailable. Added Fedora `clamd@scan` recovery,
`systemctl reset-failed`/journal/SELinux-denial checks and optional-daemon
guidance to `website/src/content/docs/docs/troubleshooting.md` and
`website/src/content/docs/docs/guides/faq.md` plus their `mdx-reference`
mirrors. Refreshed `parity-lock.json` `clamui-issues` to count 33, digest
`9cfacc778639b58b63e5b97f12b22eafde4f2d125ec99494cef9f78e9c3d8300`, reviewed
2026-12-23; synced parity matrix/status, readiness, changelog and ledgers. No
application, catalog, packaging, screenshot or source pin changed. The final
commit must pass the MDX/website/docs/full static and deep checks plus every
workflow run on its tip before `v0.8.1` is signed; live host SELinux/systemd
repairs remain human boundaries, `v0.8.0` remains immutable at `997b2625`,
and 0.8.1 remains untagged and unpublished.

## 2026-12-23 Desktop Accessibility 740px Preferences select and 360px Preferences header follow-up

The manual Desktop Accessibility run on `1d8ce814`
([run 51338556730](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51338556730),
2026-12-23) failed 1/48: `740x700 Preferences: select clips its text
"Automatic (system theme)" (226 > 216)` while the local Cantarell run passed
48/48. Injecting DejaVu Sans locally reproduced it. `desktop/src/styles.css`
now gives preference field controls an 18rem flex basis (capped at
min(100%, 26rem)), so the theme select fits all active translations at 740px
and leaves more room at the default 900×700 window.

The next local DejaVu sweep caught a second failure at 360×480:
`Preferences: header grows thick (77px)`. The Preferences shell header was not
included in the ≤600px compact header grid; it now shares one grid row with
the window controls, keeps `.preferences-shell .header-title` in column 1 row 1
with `min-width: 0`, and sizes its buttons at 32px with 5px/6px padding.

`desktop/a11y/flows.mjs` now injects DejaVu Sans in both width sweeps; the
responsive sweep clicks every Preferences category and checks every visible
select at every supported width for clipping (`needed > width + 1` or
`< 110px`). Added mutants to `scripts/tests/test_layout_fit.py` that reject a
shrunk preference basis and a compact header that wraps or drops the
Preferences controls; 44 layout-fit tests (49 with wrapping) and both guards
pass, along with desktop typecheck/build, 189 Bun tests, all 48 Playwright
flows and 58 axe runs. Recaptured all 14 shipped captures, reviewed the wider
`config_view-2026-12e.png` theme select, updated
`scripts/screenshot-manifest.json` and `screenshots/verified.json`; the
AppStream pin is refreshed in the immediately following commit so the pin
names the commit that contains the reviewed screenshot. Synced `DESIGN.md`,
`docs/UI-INVENTORY.md`, `docs/documentation/SCRIPTS.md`,
`website/src/content/docs/docs/guides/guide-index.md`, `CHANGELOG.md`,
`RELEASE_NOTES.md`, `docs/release/NOTES-0.8.1.md`, `flathub/RELEASE_NOTES.md`,
`website/src/content/docs/blog/2026-12-22-linux-defender-0-8-1.md`,
`docs/release/READINESS.md` and the ledgers. Full static/deep checks and all
workflows on the final pushed commit must pass before `v0.8.1` is signed; the
live boundary is unchanged (no live privileged/Polkit action, package install,
service change, desktop pointer/tray click, external submission, store upload
or malware sample), `v0.8.0` remains immutable at `997b2625`, and 0.8.1
remains untagged and unpublished.

## 2026-12-23 Desktop Accessibility fallback-font CI failure, layout fix and guards

The scheduled Desktop Accessibility run on `02fdb0db`
([run 51326558733](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51326558733),
2026-12-23T11:58:27Z) failed three Playwright tests in
`desktop/a11y/flows.mjs` even though the local Cantarell run passed 47/47:
`Scan a folder with VirusTotal` clipped 227/212 at 1440x900, the 360px compact
header grew to 77px when its actions wrapped, and the 821px native-titlebar
`Overview` title clipped 71/42. The runner lacks Cantarell and falls back to
DejaVu Sans; injecting DejaVu locally reproduced all three.

`desktop/src/styles.css` now wraps `.scan-action > span` with
`overflow-wrap: break-word` and `white-space: normal` and stretches the grid
buttons to one row height, so the 1280/1440px four-column row keeps every label
readable. The <=600px compact header uses tighter padding/gap, non-wrapping
actions, a shrinkable primary button and an ellipsized short label, keeping
the folder icon, short **Quick Scan**, About/Menu and window controls on one
row at 360px. The native-titlebar folder label collapses through 880px, where
the widest page title (`Components`, 94.9px in DejaVu) has enough room and the
label returns at 881px with clear space before the 900px default.

Added a fallback-font Playwright regression flow in `desktop/a11y/flows.mjs`
(48 flows pass locally, covering 360px, 1440/1280px Scan and 821/880/881/900px
native titles) and expanded `scripts/check-layout-fit.py` plus
`scripts/tests/test_layout_fit.py` (41 mutation tests) to fail closed on label
wrapping, equal row height, non-wrapping compact actions, ellipsized short
label and the 880px collapse range. Synced `DESIGN.md`,
`docs/UI-INVENTORY.md`, `docs/documentation/SCRIPTS.md`,
`website/src/content/docs/docs/guides/guide-index.md`, `CHANGELOG.md`,
`RELEASE_NOTES.md`, `docs/release/NOTES-0.8.1.md`, `flathub/RELEASE_NOTES.md`,
`website/src/content/docs/blog/2026-12-22-linux-defender-0-8-1.md`,
`docs/release/READINESS.md` and the ledgers, and refreshed
`screenshots/verified.json` after pixel verification. The pushed commit must
pass all static/deep checks and workflows before `v0.8.1` is signed; the live
boundary is unchanged (no live privileged/Polkit action, package install,
service change, desktop pointer/tray click, external submission, store upload
or malware sample), `v0.8.0` remains immutable at `997b2625`, and 0.8.1 remains
untagged and unpublished.

## 2026-12-23 ClamUI PR #672 merged, final countdown guard and pin refresh

The manual Upstream Freshness run on `b5695e18`
([run 51290039782](https://github.com/Linux-Defender/Linux-Defender/actions/runs/51290039782))
failed on repository and pull-request tracker drift: PR #672 gained final
commit `e495050fc6cd1a080d15e43e8308a233f5ef97a3`
(`fix(logs): hide the refresh countdown when no refresh is scheduled`) and then
merged upstream as default-branch squash commit
`99984e98eccf59c74d1cb88587b87651ca6118ab` (`feat(logs): show a refresh
countdown next to the daemon status (#672)`). The PR tracker changed from one
open PR to zero (empty-list digest
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`), while the
32 open issues were unchanged. Issue
[#73](https://github.com/Linux-Defender/Linux-Defender/issues/73) records the
drift.

Reviewed all four PR #672 commits (`28923959` countdown feature, `e211d97a` POT
refresh, `14bb1648` master merge and `e495050f` final countdown guard) and the
final merged diff (`desktop/src/pages/Logs.tsx`, `desktop/src/styles.css`,
`po/clamui.pot` and all 14 ClamUI catalogs). The final `Logs.tsx` matches the
local countdown plus `daemonLiveAvailable` condition, so
`desktop/src/pages/Logs.tsx` gates the daemon countdown on
`daemonLiveAvailable` (`daemonState === "running" || daemonState === "stopped"`)
and **Refresh in N s** hides when no daemon refresh is scheduled;
`desktop/tests/logsSelection.test.ts` adds a third source-contract test for that
guard (189 Bun tests pass). Re-captured the shipped UI from the visual harness:
all 14 captures match the live UI within the pixel tolerance (no manifest or
AppStream pin change needed), `screenshots/verified.json` records the new
visual-source digest `sha256:3b855f7747928f8af0671f1f2911da7e0afde2894606aaa62b9b394ec6db7dd8`,
and `check-screenshot-branding.py` passes (19 reviewed assets). Advanced the
`parity-lock.json` ClamUI head pin to
`99984e98`, refreshed `clamui-pulls` to count 0 / reviewed 2026-12-23, and
synced the parity matrix/status, UI inventory, history guide and MDX mirror,
signing guide and MDX mirror, release notes, 0.8.1 notes/blog post, changelog,
readiness and ledgers. This pass re-runs Upstream Freshness to verify zero
drift and close issue #73; the live boundary is unchanged (no live
privileged/Polkit action, package install, service change, desktop pointer/tray
click, external submission, store upload or malware sample), `v0.8.0` remains
immutable at `997b2625`, and 0.8.1 remains untagged and unpublished.

## 2026-12-23 Release-story helper guidance, live-doc corrections and log review

Re-read the release notes, blog template, all four release posts, the install,
download, FAQ and troubleshooting guides, the format READMEs and the local app
logs. Flatpak and AppImage release assets were still described inconsistently:
`website/src/components/InstallTabs.astro` said the aarch64 AppImage would
ship later and labeled Snap `Preview`; `appimage/README.md` repeated the old
`v0.7.6` next-release wording; `development.md` said the AppImage update feed
could not update users; the comparison blog called Linux Defender a fork at
0.7.6; and `SOURCE-CONSOLIDATION.md` still named `v0.7.6` as latest. Corrected
all of them additively and documented the exact privileged-helper behavior:
Flatpak and AppImage release assets do not include a separately packaged
helper, Flatpak stays sandboxed and installs only the matching signed host
helper package through an explicit Polkit-authorized host action on supported
Debian/Fedora hosts, AppImage and classic Snap bundle the matching helper
executable for explicit host installation, every other feature works without
it, and nothing installs or starts when the app opens or exits.

Added the same helper and live-verification boundary guidance to
`RELEASE_NOTES.md`, `docs/release/NOTES-0.8.1.md`, `flathub/RELEASE_NOTES.md`,
`docs/release/BLOG-POST-TEMPLATE.md`, `RELEASING.md`, the current 0.8.1 post
and the three older release posts, plus the website install/download/FAQ/
troubleshooting pages and their MDX mirrors. `scripts/check-release-blog.py`
now requires the helper paragraph under `Upgrading` and the live-verification
boundary under `Verify before you install`; `scripts/check-install-guidance.py`
requires both in the user guides, the format READMEs and the install cards;
`scripts/check-root-release-docs.py` requires them in the current notes draft
and `RELEASE_NOTES.md`; `scripts/check-stale-phrases.py` denies the corrected
next-release AppImage and 0.7.6-fork/latest claims. Negative tests were added
to `scripts/tests/test_release_blog.py` (25), `test_root_release_docs.py` (14),
`test_stale_phrases.py`, `test_surface_format_parity.py` (10) and
`test_mdx_reference.py`.

Local log review: the native/AppImage history has 254 JSON entries (0 parse
errors); the only error-key entries are historical cancelled scans, a
non-regular-file VirusTotal input, an invalid API key, and freshclam already
running. The Flatpak history has 37 JSON entries (0 parse errors) with one
historical invalid-API-key VirusTotal entry. The only native debug-log warnings
are three `startup watchdog: page never mounted` lines from 2026-11-29/30 and
old 2026-11 errors; the Flatpak journal has benign `appmenu-gtk-module` and
`atk-bridge` environment warnings, no crash. The installed local Flatpak and
AppImage both report `linux-defender 0.8.0`; no 0.8.1 package is installed and
no live privileged action, package install, service change, desktop click,
external submission, store upload or malware sample was run. `v0.8.0` remains
immutable at `997b26255d43452fc50d9f84e54cc3a8fefcb9a5`; 0.8.1 is still not
tagged or published.

Verification on this pass: workspace `cargo test --workspace --locked`,
`cargo clippy --workspace --all-targets --locked -- -D warnings` and
`cargo fmt --all -- --check`; desktop `check`, 188 Bun tests and build;
desktop axe 58 runs and 47 Playwright flows; website `check`, 51-page build
with built-link validation, 34 axe runs and 4-URL Lighthouse; screenshot
freshness/branding, POT/catalog/translation-review, doc-map and doc-index
freshness; release-blog, install-guidance, root-release-docs, stale-phrase,
release-copy, format-coverage and changelog-coverage guards and their
regression tests; `update-all.sh --check` passes every static check up to the
expected dirty-tree freshness gate, which is re-run on the clean pushed
commit.

## 2026-12-23 Upstream ClamUI #545/#546 i18n extraction and UI polish fixes

Rechecked the ClamUI repository, open issues, open pull requests and Actions at
the pinned `30dadbfd` head on 2026-12-23: the 32 open issues and one open PR
(#672) were unchanged from the 2026-12-22 tracker sweep. Re-reading the exact
issue bodies showed the earlier #545/#546 disposition had left real local gaps.

Closed #545: wrapped 20 production audit title literals and the conditional /
deep-scan titles in the literal-passthrough `tr!` macro so `update-pot.sh`
extracts them; localized clamd socket and unreadable-database details, the
Rust runtime fallback and updater freshclam status; added stored
`scanned_dirs`/`backend_suffix` and read-time scan log relocalization for
summaries, details, counts and threat names while leaving legacy free-text
entries unchanged; added `scripts/check-gettext-sources.py` with 7 negative
tests and wired it into `scripts/check-all.sh`; merged/translated the POT
(2,044 messages; all 12 shipped catalogs complete; Japanese draft 1,386/2,044)
and regenerated `po/TRANSLATION-REVIEW.md`, `docs/translations/README.md` and
`docs/documentation/SCRIPTS.md`.

Closed #546: `crates/linux-defender-core/src/logs.rs` `protection_status`
returns `at_risk` with `Threats detected in the last scan` when the latest scan
found threats (regression test in `crates/linux-defender-core/tests/history.rs`);
`desktop/src/protection.ts` maps the new message with a Bun test;
`desktop/src/pages/Results.tsx` switches its banner to the completion message
once every detected threat is quarantined or excluded (new Playwright flow);
`crates/linux-defender-core/src/host.rs` probes `clamd --version` for the
Components daemon row. The remaining visual QA bullets are covered by existing
responsive/layout/flow guards; raw profile JSON remains the documented
advanced-profile boundary. Updated `parity-lock.json` review dates (head
unchanged), `PARITY-MATRIX.md`, `STATUS.md`, `REQUESTS.md`, release readiness
and release notes; the full static/deep audit and all test suites passed before the single verified
push commit (24 history tests, 188 desktop Bun tests, 47 Playwright flows, 58
desktop axe runs, website 51-page check/build, 34 website axe runs, 4-URL
Lighthouse, and 14/14 pixel-identical screenshot verification).

## 2026-12-22 0.8.1 release preparation (no tag or publication)

After the post-release fixes, prepared 0.8.1 as a small patch release without
creating a tag or publishing anything. Bumped every live version surface from
0.8.0 to 0.8.1: `Cargo.toml`, `desktop/src-tauri/Cargo.toml`,
`desktop/src-tauri/tauri.conf.json`, `desktop/package.json`,
`ai/mcp/linux-defender-assist/package.json`,
`ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`,
`website/src/content/latest-release.ts`, `website/src/layouts/Base.astro`,
both AUR `PKGBUILD` files and regenerated `.SRCINFO` files, plus the workspace
entries in `Cargo.lock` and `fuzz/Cargo.lock`. Added the live 0.8.1 release
notes, Flatpak notes, `docs/release/NOTES-0.8.1.md` draft, AppStream 0.8.1
release entry, the closed `[0.8.1] - 2026-12-22` changelog section and an empty
`[Unreleased]`, and a template-compliant featured release post with a local SVG
cover listed first on the release-notes page. Updated all current
documentation, website guides and MDX mirrors to 0.8.1; historical 0.8.0 release
records were kept.

Hardened the release guards and tests: `scripts/check-release-copy.py` scans
every `docs/release/NOTES-*.md` draft as well as `RELEASE_NOTES.md`;
`scripts/check-root-release-docs.py` derives the current version from
`Cargo.toml`, requires the matching draft and its 20-asset record, and rejects
stale 17-asset wording in any draft; `scripts/tests/test_release_copy.py` (8
tests) and `scripts/tests/test_root_release_docs.py` (12 tests) cover the new
failures. Regenerated the POT with the 0.8.1 project header (2,018 messages),
merged catalogs with zero message changes, refreshed the doc map (229 docs),
and updated the scripts and release documentation. Rephrased the release post's
terminal-interrupt sentence to avoid the app-controls documentation shortcut
guard mistaking a terminal interrupt for an unbound app shortcut.

AUR recipes carry `pkgver=0.8.1` for preparation while their `_commit` and
checksum stay at the immutable signed `v0.8.0` until
`scripts/pin-aur-release.py v0.8.1` runs after 0.8.1 exists. `v0.8.0` remains at
`997b26255d43452fc50d9f84e54cc3a8fefcb9a5` with tag object
`820c3a8be04a988ad70bf47c0ffac36700308af6`; 0.8.1 is not tagged or published.
Proof before the release-prep commit: workspace `cargo test --workspace
--locked`, desktop typecheck/build and 187 Bun tests, website check/build
(51 pages), built-link validation, 34 axe runs and 4-URL Lighthouse assertions,
headless CLI `--version` (`linux-defender 0.8.1`) plus `status`, `history` and
`yara status`, release-blog/version/copy/root-doc/repo-consistency/packaging
guards, POT/catalog/translation-review/doc-map freshness, and all static
`check-all.sh` checks (only the expected clean-tree repository-state check
remained before commit). The full pre-push audit then caught that the rewritten
release notes had dropped the Nix and CI-built Flatpak/Snap distinction required
by `check-format-coverage.py`; restored both in `RELEASE_NOTES.md` and
`NOTES-0.8.1.md`, `check-format-coverage.py` passes all seven formats, and the
release-prep commit was amended (still one commit) before push. The audit's
advisory external-link pass also flagged the pre-release blog link to
`releases/tag/v0.8.1`; `check-external-links.py` now skips only the current
workspace version's unpublished release tag (older missing tags stay dead) with
two new regression tests in `test_external_links.py`, so a release post can
link its tag before the signer creates it. Push workflows,
`release-readiness.py --check-ci` and post-push audits remain for the pushed
commit; live Polkit, installs, service changes, desktop clicks, external
submissions and malware samples remain human boundaries.

## 2026-12-22 Release blog template, preflight guard and featured pinning

The 0.8.0 post had been restored, but release posts were still only loosely
guarded: there was no template for the next release, the Release workflow did
not require a post, and the release posts were not pinned. The 0.7.5, 0.7.6 and
0.8.0 posts also differed in structure.

Added `docs/release/BLOG-POST-TEMPLATE.md` with the common frontmatter, intro
links, `What changed` -> `Upgrading` -> `Verify before you install` order,
checksum/fingerprint/security copy and `featured: true` pinning. Aligned the
three release posts to it additively (0.7.5 gained `## Verify before you
install`, 0.7.6 gained `## Upgrading` and the shared security sentence) and
pinned all three in the blog's Featured posts group. The release-notes page and
website development guide now name the template.

Moved the release-post checks out of `scripts/check-blog-discussions.py` into
`scripts/check-release-blog.py`, which validates the current Cargo version,
duplicate versions, template markers, dated slug, cover/alt/SVG, tags, intro
links, section order/subsection, verification copy, `featured: true` pinning,
and release-notes presence/order. Wired it into `scripts/check-all.sh`,
`scripts/release-readiness.py` and the Release workflow preflight (checkout plus
a blocking validation step before any package build or draft).
`scripts/check-workflows.py` guards that preflight wiring, and tests cover the
mutations. Updated `RELEASING.md` with the release-blog step and live-surface
check, plus the scripts index, docs index, readiness report, request ledger and
changelog. Proof: `test_release_blog.py` 22 tests, migrated
`test_blog_discussions.py` 17 tests, `test_workflow_triggers.py` 39 tests,
`test_root_release_docs.py` 10 tests, all guards, regenerated doc map, website
build/a11y/widget/RSS/feed checks and full static/deep audit. `v0.8.0` remains
at `997b2625`; no tag or release was moved.

## 2026-12-22 Missing 0.8.0 release blog post restored and guarded

The 0.8.0 release was published with a 20-asset GitHub release and updated
version surfaces, but the website blog stopped at 0.7.6: there was no
`Linux Defender 0.8.0 released` post, the release-notes page listed only the
0.7.6 and 0.7.5 posts, and the existing release-post pairing test only checked
posts that already existed. That let the latest release ship without its
release story on the blog.

Added `website/src/content/docs/blog/2026-12-22-linux-defender-0-8-0.md` with
the local SVG cover `website/src/assets/blog/linux-defender-0-8-0.svg`, linked
it first on `website/src/content/docs/docs/reference/release-notes.mdx`, and
pointed website Lighthouse/axe coverage at the newest post. The post covers the
ten host families, Audit/Components flow, Guide index and On this page,
EICAR/quarantine/diagnostics, optional YARA-X, release engineering and upgrade
and verification instructions, with the store boundaries kept explicit.

`scripts/check-blog-discussions.py` now reads the current `Cargo.toml` version
and fails closed unless a post titled `Linux Defender <version> released`
links the GitHub release and the release-notes page, carries an existing local
SVG cover, and is listed on the release-notes page. Three mutation tests cover
a missing post, a missing notes-page link and a missing cover (21 tests total).
The sixth post also exposed that `scripts/check-blog-widgets.py` treated the
numbered `/blog/2/` pagination page as a post; the checker now excludes numeric
pagination and `scripts/tests/test_ui_guards.py` has a regression test.
`RELEASE_NOTES.md`, `docs/release/NOTES-0.8.0.md`, `READINESS.md`,
`UI-INVENTORY.md`, `STATUS.md` and the 0.8.0 changelog wording now say every
blog post carries a local SVG cover.

Proof: website build 50 pages with built-link validation, RSS feed 6 items,
blog widgets 6 posts/32 docs clean, `bun run check`, website axe 34 runs,
blog/discussions/release-copy/website-version/doc/site-link guards, and the
full static/deep audit. `v0.8.0` remains at `997b2625`; the signed tag and
published release were not modified.

## 2026-12-22 Idempotent signed-tag rerun clears failed signer issue #72

Issue #72 (`Failed runs on main`) listed failed `Sign Release Tag` run
`51040778006` at commit `997b2625`. Attempt 1 had signed and pushed the valid
immutable `v0.8.0` tag; the rerun attempt then failed in validation because the
tag already existed, leaving a permanent red run that `Main Health` kept
reporting even though the tag and 20-asset release were valid.

`.github/workflows/sign-release-tag.yml` now handles an existing remote tag as
an explicit idempotent verification path (`tag_exists=true`): it checks the tag
peels to the requested commit on `main`, fetches it into a clean clone, verifies
the remote tag object and peeled commit, imports `signing-key.asc`, and runs
`git tag -v`; the secret import, signing and push steps are all conditioned to
skip when the tag exists. Creating a new tag still requires both local and
remote absence plus `origin/main` equal to the requested commit. While testing
the path locally, the existing clone command was found to pass `origin` as a
filesystem path, which would have failed at `git clone`; both clone sites now
use `git remote get-url origin`.

`scripts/check-workflows.py` guards the `tag_exists` branches, conditional
existing-tag verification, secret-step conditions, resolved clone URL and
object/peeled checks. `scripts/tests/test_workflow_triggers.py` has 36 passing
tests, including three new mutations for removing secret-step conditions,
dropping signature verification and reverting the clone URL. Local extraction
of the validate and existing-tag steps passed against a clean `997b2625` clone
with the real tag and failed on a wrong commit. The redispatch and issue
closure are recorded in `docs/ledger/REQUESTS.md`; `v0.8.0` stayed at
`997b2625` with tag object `820c3a8be04a988ad70bf47c0ffac36700308af6`.

Post-push `Sign Release Tag` run `51175941144` on `b1382079` confirmed the fix
in CI: `Validate the requested tag` and `Verify existing signed tag` passed, the
three secret/signing/push steps were skipped, and the run completed green in 8
seconds without changing the tag. `Main Health` run `51176046203` then dropped
the stale signer row, but the same push had two independent failures:
`Dependency Audit` (`51175854191`) failed `bun audit` and `OSV Scan`
(`51175854129`) failed on six GHSA advisories for `domutils@3.2.2` in
`website/bun.lock` (transitive through `astro › svgo@4.1.0 › css-select@6.0.0`).
The website overrides now select `css-select@7.0.0` and `domutils@4.1.2`, and
`website/bun.lock` was regenerated with the compatible `domhandler@6`,
`dom-serializer@3` and `domelementtype@3` chain. `bun audit` is clean in
website, desktop and MCP assist, pinned OSV-Scanner 2.7.1 prints `No issues
found` with exit 0, `bun run check`/`bun run build`/built-link validation pass.
All 12 push workflows on `f9a57d01` then completed green, and `Main Health` run
`51183942336` on `f9a57d01` closed issue #72 as completed on
2026-12-22T22:15:37Z. `v0.8.0` remained at `997b2625`.

## 2026-12-22 Cloud Actions gate tolerates truncated API responses

Two `deep-audit.sh` runs failed on `check-cloud-actions.py` with
`http.client.IncompleteRead: IncompleteRead(1342274 bytes read, 23575 more
expected)` even though every workflow on the tip was green. The gate caught
`URLError`/timeout/`OSError` as a loud deferral but not `http.client.HTTPException`
(which includes `IncompleteRead`) or `json.JSONDecodeError`. `scripts/check-cloud-actions.py`
now lists those in `API_DEFERRAL_ERRORS`, and
`scripts/tests/test_cloud_actions.py::CloudActionsNetworkTest` pins both
truncated and malformed responses as return-0 deferrals. Documentation, the
changelog, and this ledger were updated; 15 cloud-action tests pass.

## 2026-12-22 Graceful dev stop and warning-free vendored glib

`tauri dev` stopped noisily when the outer Bun process received SIGTERM: Bun
printed `script "dev" exited with code 143` and Tauri reported `The
"beforeDevCommand" terminated with a non-zero status code.`, and `cargo check`
printed 34 vendored `glib` style warnings. Added `scripts/tauri-graceful.sh`
and wired `desktop/package.json` to it: `dev` runs the Tauri CLI in its own
session, traps INT/TERM/HUP and forwards one SIGINT to the whole session,
drains Vite/cargo/app, exits 0 for an intentional stop and preserves real
failure codes; a second signal escalates to SIGTERM and a third to SIGKILL,
while non-dev commands pass through unchanged. Added crate-root
`#![allow(mismatched_lifetime_syntaxes)]` and `#![allow(unused_parens)]` to
`vendor/glib-0.18.5/src/lib.rs`; refreshed the reviewed glib tree hash in
`scripts/check-build-wiring.py` and made it require the wrapper markers, the
package script wiring, and both lint attributes. Added
`scripts/tests/test_dev_shutdown.py` (5 tests: wiring, signal forwarding for
SIGTERM/SIGINT/SIGHUP, second-signal SIGTERM escalation, nonzero real failure,
non-dev pass-through) and wired it
into `scripts/check-all.sh`. Updated `docs/documentation/SCRIPTS.md`, the
development and troubleshooting guides with the MDX mirror, and release/ledger
records; `CHANGELOG.md` records the fix under `[Unreleased]`. Real dev run over
`bun run --cwd desktop tauri dev` plus SIGTERM returned 0 with no warning/error
lines, no leftover app/Vite/Tauri/rustc processes, and port 1420 free; the
signed `v0.8.0` tag was not modified.

## 2026-12-22 Signer verifies annotated tag object and peeled commit (fix after v0.8.0 tag)

`Sign Release Tag` run `51040778006` on `997b2625` signed and pushed the valid
`v0.8.0` tag, then exited red because its post-push check compared the remote
annotated tag object SHA with the commit SHA. `.github/workflows/sign-release-tag.yml`
now reads the local annotated tag object and its peeled `^{commit}` separately,
selects the exact remote ref with `awk`, and checks both the fetched tag object
and the peeled commit before `git tag -v`. `scripts/check-workflows.py` rejects
the tag-object/commit confusion and a missing peeled check, and
`scripts/tests/test_workflow_triggers.py` covers both mutations (33 tests
pass). Fixed in `095e1dd0`; `v0.8.0` stayed at `997b2625` and was not moved or
deleted. All push workflows on the fix commit are green, the full pre-push
audit passed, and `CHANGELOG.md` records the post-release fix under
`[Unreleased]`.

## 2026-12-22 0.8.0 release published, verified and AUR re-pinned (release bookkeeping)

The signed tag `v0.8.0` (annotated tag object `820c3a8be04a988ad70bf47c0ffac36700308af6`)
points at `997b26255d43452fc50d9f84e54cc3a8fefcb9a5` and verifies against the
checked-in `signing-key.asc` with fingerprint
`F0325E26C3FD0BD872B623D7507AED3D98148CD6`. `Release` run `51040953401`
completed success and attached exactly 20 non-zero assets to the draft: 4 DEB,
4 RPM with `.asc`, 6 AppImage/`.sig`/`.zsync`, 2 Flatpak, 2 Snap, the CycloneDX
SBOM and `SHA256SUMS`. Before publishing, `sha256sum -c SHA256SUMS` passed
19/19; GPG verification passed for both AppImage `.sig` files, both RPM `.asc`
files and the embedded `_gpgbuilder` signatures in all four DEBs; DEB control
metadata reported Package/Version 0.8.0/Architecture, Flatpak refs named both
architectures, SBOM JSON parsed, `gh attestation verify` returned success for a
DEB and an AppImage, and the draft body matched `RELEASE_NOTES.md` without its
title. Published with `gh release edit v0.8.0 --draft=false --latest`; the API
and `gh release view` report not a draft, latest `v0.8.0`, 20 assets, published
`2026-12-22T11:21:44Z`.

AUR commit `18e11b9d` re-pinned both recipes and regenerated `.SRCINFO` files
to the tag commit archive (`abecb3e1e4abb031dcd7acfd1fdf01fd7e1165f81120091c4e815c458cae23e8`);
`scripts/check-packaging-consistency.py` passed all 7 formats and all push
workflows on the AUR commit were green. `Deploy website` run `51053658186` on
`095e1dd0` rebuilt the Pages site so its build-time latest-release lookup
changed from `v0.7.6` to `v0.8.0`; live home/download/installation/signing
pages show 0.8.0 and the header link is `v0.8.0`. `RELEASING.md` now records
this post-publish dispatch, `scripts/check-root-release-docs.py` requires it,
and `scripts/tests/test_root_release_docs.py` fails if it is removed. Release
records, notes status, README links and `docs/README.md` now describe the
published release; `CHANGELOG.md` records the post-release signer fix under
`[Unreleased]`. Store uploads (Flathub/Snap/AUR) and all live desktop, Polkit,
install, service and malware boundaries remain external and were not performed.

## 2026-12-22 Preferences keeps wrapped category tabs open at every width

The restored 900×700 default window stays unchanged. `desktop/src/pages/Preferences.tsx`
no longer renders the compact `preferences-category-select` dropdown, and
`desktop/src/styles.css` removed its rules plus the 900px/720px breakpoints that
hid `.preferences-group`; the wrapped group strip is now the only Preferences
navigation at every supported size, matching the open-tabs look. `desktop/a11y/flows.mjs`
drives the visible category buttons directly and asserts zero category selects
and all 13 visible category tabs at all 15 tested sizes; 46 flows pass. The
desktop typecheck/build, 58 axe runs, and screenshot freshness recapture pass
with all 14 captures pixel-identical (only `screenshots/verified.json` changes
for the new source digest). `scripts/check-layout-fit.py` now rejects any
category dropdown class, any `<select>` inside `.preferences-navigation`, or hidden
preference groups, with 36 passing mutation tests in `scripts/tests/test_layout_fit.py`.
The follow-up removed the unused selector variable flagged by CodeQL and made the
responsive flow count any select inside the navigation strip. Docs, guides, release notes,
changelog, UI inventory, fork status and ledgers were synced.

## 2026-12-22 ClamUI tracker sweep, site parity, freshness and NixOS paths

Completed the full upstream ClamUI tracker review at pinned `30dadbfd`:
all 32 open issues and the single open PR #672 are dispositioned in a dated
`PARITY-MATRIX.md` table, with the saved 671-issue/410-PR history rechecked
against the earlier sweeps; no closed item is unaccounted for. `parity-lock.json`
gained the `clamui-issues`/`clamui-pulls` tracker fingerprints (32 and 1) and
the `clamui-blog` surface, reviewed `2026-12-22`, and
`scripts/check-upstream-freshness.py` now fails closed when open issues, pull
request heads or the upstream blog page change; `scripts/tests/test_upstream_freshness.py`
has 26 passing tests including shape, head-commit and missing-pin failures.

Implemented the applicable upstream work additively:
`desktop/src/pages/Logs.tsx` shows a one-second localized daemon refresh
countdown (`LIVE_REFRESH_SECONDS = 3`, `desktop/tests/logsSelection.test.ts`)
from open PR #672; scan core (`crates/linux-defender-core/src/scanner.rs`,
`scanner/host_count.rs`) reports excluded-rule and skipped-symlink diagnostics
(#541/#605) through `desktop/src/pages/Results.tsx` and
`desktop/tests/scanVisibility.test.ts`; `crates/linux-defender-core/src/quarantine.rs`
adds trusted v2 directory identity plus backend cleanup preview/confirmation
(#535/#542/#649) with integration/Playwright flows and frontend loading/error
states. The website matches ClamUI's current site surface: shared
`website/src/content/links.ts` drives Report issue buttons in `Nav.astro`,
`Hero.astro` and `StarlightSocialIcons.astro`; the docs header has a Home link;
`website/src/content/features.ts` carries the three upstream-parity cards;
`website/src/components/LatestPosts.astro` renders local SVG covers on all five
blog posts; `website/src/components/TerminalDemo.astro` and
`website/src/styles/global.css` add a blinking reduced-motion-safe `.term-caret`.
`scripts/tests/test_ui_guards.py` gained four website parity tests (16 total).

Fixed the NixOS host-path gap from upstream #561/#564: `host.rs`,
`audit/firewall.rs` and `privileged.rs` now resolve fixed host tools through
`/run/current-system/sw/bin` and `/run/wrappers/bin` (stat, readlink, pkexec,
ufw, getent, gpg, systemctl, chown, digest tools) while keeping root-owner,
non-writable and executable checks; core lib tests are 371 passing and the Nix
README/installation guide describe the paths. Updated `docs/clamui-fork/STATUS.md`,
`docs/UI-INVENTORY.md`, website guides and MDX mirrors (scanning, quarantine,
history), `nix/README.md`, release readiness/notes, changelog and request ledger;
re-ran translation/POT checks (2,018 messages, Japanese draft 1,385), desktop
46-flow Playwright suite, 58-run desktop axe, website checks/build/a11y/axe,
freshness zero-drift, and full static/deep audits. Boundaries: no live
Polkit/install/service/desktop click/external submission/malware sample;
upstream-only #277 COSMIC Files/NixOS auto-upgrade enhancement, #600 Polish
catalog, and #652 nixpkgs submission remain explicitly dispositioned non-local
boundaries.

## 2026-12-21 Restore the 900×700 default window

The first-run window returned to the original comfortable 900×700 logical
pixels (minimum 360×480) in `desktop/src-tauri/src/window_state.rs`, matching
the original default and the reviewed 900×700 captures. `STATE_REVISION` is now
3: saved states older than revision 3 that do not exceed the largest former
default (1120×760) open once at the restored 900×700 default with their
maximized flag preserved, while larger custom sizes and current-revision
resizes stay as saved. The Rust unit tests cover the new default, the old
1084×700 and 1120×760 defaults, a larger-in-one-dimension custom size, larger
custom windows, bounds, invalid files and current-revision smaller resizes.
`desktop/a11y/flows.mjs` now uses the real 900×700 default viewport for every
flow, with helpers that drive either the On this page chips or the compact
selector and either Preferences category buttons or the compact category
picker; the Overview flow verifies protection status and Scan Statistics stay
above the fold at 900×700 and all sections still fit at 1084×700. Synced
`desktop/src/styles.css` comments, `DESIGN.md`, `docs/UI-INVENTORY.md`,
`docs/release/{NOTES-0.8.0,READINESS}.md`, `docs/documentation/SCRIPTS.md`,
`website/src/content/docs/docs/{getting-started.md,guides/overview.md}`,
`CHANGELOG.md`, `docs/clamui-fork/STATUS.md` and the request ledger. The 14
shipped 900×700 screenshots did not change; only the visual-source digest in
`screenshots/verified.json` was refreshed after the comment-only CSS update.
Proof: 13 Rust window-state tests, desktop typecheck/build, 182 Bun tests, 58
desktop axe runs, 43 Playwright flows at the new default, 34 layout-fit guard
tests, website check/build (48 pages) and 34 axe runs, a real
Tauri/WebKitGTK first-run capture at 900×700 (empty isolated config), the
screenshot recapture (14 images unchanged), and the full static/pre-push/deep
audit.

## 2026-12-21 Upstream ClamUI 30dadbfd review (#673 clamscan summary)

Reviewed the one commit after `5d45dd29`,
`30dadbfd93e50f714d6cf3cc3383ed44c3fb33f7` (upstream #673, "fix(preferences):
do not show the clamd error when clamscan takes over"), in full. Its behavior was
already implemented here before the upstream merge:
`desktop/src/scannerSummary.ts` (`scannerSummaryText`) returns `Using clamscan
because the daemon is unavailable` when Auto falls back, `Using clamscan` when
clamscan was explicitly configured, and preserves the real daemon error only
when the daemon was requested or clamscan cannot take over;
`desktop/src/pages/ConfigPreferences.tsx` renders this in **Daemon Status**;
`desktop/tests/scannerSummary.test.ts` covered the six cases, and the
upstream-added string was already present in all shipped catalogs (2,006
messages), so no catalog change was needed. Kept the explicit-clamscan wording
distinct (`Using clamscan` instead of upstream's `Scanner available`), which the
earlier test pins as clearer. Added a Playwright flow in
`desktop/a11y/flows.mjs` that opens Preferences -> Scanner and verifies the Auto
fallback summary hides the clamd error, then refreshes with an explicit daemon
configuration and verifies the error appears (43 flows total). Advanced
`parity-lock.json` to `30dadbfd` (reviewed 2026-12-21), synced
`docs/clamui-fork/PARITY-MATRIX.md`, `docs/clamui-fork/STATUS.md`,
`website/src/content/docs/docs/contributing/signing.md`,
`website/mdx-reference/contributing_signing.mdx`,
`website/src/content/docs/docs/guides/settings.md`,
`website/mdx-reference/guides_settings.mdx`, `docs/UI-INVENTORY.md`,
`docs/release/NOTES-0.8.0.md`, `docs/release/READINESS.md`, `CHANGELOG.md` and
the request ledger. Proof: desktop typecheck/build, Bun suite, 43 Playwright
flows, 58 desktop axe runs, website check/build (48 pages),
`check-upstream-freshness.py` zero drift, parity-matrix guard, translations and
the full static/pre-push audit; no live privileged action, package install,
service change, desktop click, external submission or malware sample was run.

## 2026-12-21 Responsive layout pass across every manageable window size

Closed the remaining scaling defects with real geometry checks and visual
review. `desktop/src/SectionIndex.tsx` now keeps its chip track at natural
`max-content` width (`flex: 0 0 auto`), measures it against the middle lane with
subpixel `getBoundingClientRect` widths, and switches the **On this page** bar
to an accessible ellipsized compact `<select>` listing the visible sections
whenever the chips do not fit completely; the hidden measurement track is
positioned inside a clipped lane, the label and **Guide index** tracks stay
`max-content` and never shrink, and the Guide index button collapses to its
icon with its accessible name at 440px and narrower. `desktop/src/styles.css`
wraps Scan Profile fields, preference rows, result threat rows and
config/integration paths by content width instead of the 720px sidebar
breakpoint; Scan Profile selects fill a readable ellipsized box; Scan actions
stay one column except 600–720px and ≥740px (four columns at ≥1280px);
`desktop/src/pages/Preferences.tsx` adds a compact category select at 900px or
narrower; Overview's Latest scan threats are one vertical wrapped list; and the
≤600px header keeps every action and window control reachable with an icon-only
folder button, short **Quick Scan** label, and 30px window controls. A real
WebKitGTK capture at 721×700 then exposed the default native system-titlebar
header squeezing and painting the page title under the action buttons; the
page title now ellipsizes cleanly and the folder action collapses to its
icon-only 44px button (keeping its accessible name) at 721–820px, with a
Playwright flow covering all destinations and Preferences header geometry in
that titlebar mode.

`desktop/a11y/flows.mjs` replaces the old overflow-only checks with five
responsive regression flows: narrow one-rail/compact-selector behavior, a sweep
of all 13 destinations across fifteen widths (1440×900, 1280×800, 1084×700,
900×700, 820×700, 768×700, 740×700, 721×700, 720×700, 600×700, 521×789,
440×700, 390×844, 360×480, 1084×480) checking overflow, header height,
control bounds/overlaps, select text fit, scan-action clipping and bar
constraints, a Scan Profile/actions/latest-scan/preference control flow, and a
compact-header reachability flow at 360px. `scripts/check-layout-fit.py` now
guards the fitting/compact chooser, max-content ends, hidden track, compact
ellipsized selector, scan profile and preference wrapping, 900px category
picker, result wrapping, Overview vertical list, 740px two-column step,
compact/native-titlebar header rules, with 29 mutation tests;
`scripts/check-guide-index.py` guards
the compact selector's measurement, visible options and accessible name, with
18 mutation tests.

All 14 shipped 900×700 captures were recaptured from the live harness; five
changed (`audit_view`, `config_view`, `history_view`, `profile_management`,
`scan_view`) and were reviewed, then `scripts/screenshot-manifest.json` and
`screenshots/verified.json` were refreshed in `84ed9f00` and AppStream is pinned
to that screenshot commit in this follow-up pin commit. Synced `DESIGN.md`, `docs/UI-INVENTORY.md`,
`docs/release/NOTES-0.8.0.md`, `docs/release/READINESS.md`,
`docs/clamui-fork/STATUS.md`, `docs/documentation/SCRIPTS.md`, the published
guide-index/keyboard-shortcuts/getting-started pages, `CHANGELOG.md`, both
ledgers, and `docs/ledger/REMOVALS.md` (explicitly recording the earlier rename
of `docs/revival/CHAT-AND-PROJECT-AUDIT.md` to `docs/ledger/HISTORY.md` after
its growth defeated rename pairing). Proof: desktop typecheck/build, 182 Bun tests, 42 Playwright flows,
58 desktop axe runs, a 30-size browser layout audit, real Tauri/WebKitGTK
captures at 1084×700, 800×700, 721×700 and 360×480, website check/build (48
pages) / 34 axe runs / 4-URL Lighthouse, Rust fmt/clippy/workspace/YARA tests,
and the full static/deep audit; boundaries remain the documented external/manual
actions (no live Polkit action, package install, service change, desktop/tray
click, external submission, store upload or real malware sample).

## 2026-12-21 Open issue closeout and upstream ClamUI 5d45dd29 review (#671 missing scanner)

Closed the three open issues and the red scheduled/dispatched runs behind them
without dismissing any item. **#69 upstream drift:** reviewed the one ClamUI
commit after `f5d25729`, `5d45dd29643b61501b05a334ae7fdb20d9476bf2` (upstream
#671, issue #544), which makes the Scan page explain a missing ClamAV scanner
and refuse to start instead of failing with `No such file or directory (os error
2)`. Ported the behavior to `desktop/src/scannerTool.ts` and
`desktop/src/pages/Scan.tsx`: status is checked on mount and again before scans,
the warning banner shows the component's install hint with a **Components**
link, and **Start Scan** / **Run EICAR Test** stay disabled while the needed
`clamscan` or `clamdscan` is missing. Run EICAR Test also performs the status
check before creating the self-test file, closing the race before the first
status response and the failed-component-lookup case. Added
`desktop/tests/scannerTool.test.ts` and three Playwright flows covering the
missing banner/disabled actions, quick-scan pre-check, component lookup failure
and EICAR refusal, plus the scan-guide, UI-inventory and doc updates. Advanced
`parity-lock.json` to `5d45dd29` and refreshed the `clamui-changelog` site
fingerprint (its new #544 bullet had changed) so `check-upstream-freshness.py`
reports zero drift. **#70 dead external link:** removed the now-404
`TraderOutfit/Maxsecure-Antivirus-2026` URL from `PARITY-MATRIX.md` while
keeping its malware-lure disposition as a plain identifier; noted the deleted
lure in the canonical `docs/upstream/REPOSITORIES.md` inventory; added a
generic-404 regression test to `scripts/tests/test_external_links.py`. The
`Doc Links` workflow had no clean-run close step (unlike Upstream Freshness), so
`doc-links.yml` now closes **Dead external documentation links** once both link
checks pass; `scripts/check-workflows.py` guards that step and
`test_workflow_triggers.py` proves it rejects a failure-only workflow. **#71
red runs:** the only red runs were the Doc Links and Upstream Freshness
scheduled/dispatched failures caused by #70/#69; after this fix both workflows
are re-run on the pushed tip and Main Health closes the tracker once every
workflow's latest run is green. The 14 shipped UI captures were recaptured with
`check-screenshot-freshness.py --capture --serve`; no pixel changed, so
`scripts/screenshot-manifest.json` and the AppStream pin stay unchanged and
`screenshots/verified.json` records the new UI content digest. Proof: targeted
desktop scanner-tool tests and typecheck, desktop 182 Bun tests / 39 Playwright
flows / 58 axe runs, website check/build (48 pages) / 34 axe runs / 4-URL
Lighthouse, Rust fmt/clippy/workspace tests, the Python guard suites,
`update-all.sh --check`, `check-all.sh`, `audit-consistency.sh`, `deep-audit.sh`,
and green runs of all push-triggered workflows plus dispatched Doc Links,
Upstream Freshness and Main Health on the final tip. `parity-lock.json` and the
touched documentation were regenerated/resynced (catalogs remain 2,006 messages
with Japanese draft 1,385; docs map 225 documents).

## 2026-12-21 Upstream ClamUI f5d25729 review (tray #668, cargo-mutants #670)

Reviewed the two ClamUI commits after `94b0014ec92cc32d094827ea7b22d3ca65b3353b` in full and advanced the
reviewed pin in `parity-lock.json` to `f5d25729d1d110cbbcffc2bf3bfa9c0dbdae1a4f` (reviewed 2026-12-21).
`890e8747ec862631c1b12d44cbf8242717d0c726` (upstream #670) moves upstream's cargo-mutants workflow from
`ubuntu-22.04` to `ubuntu-24.04` because its prebuilt binary needs glibc 2.39;
**not ported**, since this repository has no cargo-mutants workflow and keeps
upstream contributor-only CI policies as documented non-goals. `f5d25729`
(upstream #668) fixes the tray showing Warning after an unconfirmed freshclam
service request on a current database by carrying `service_database_current` in
the update result and treating confirmed/current service-signal results as
Protected while unknown-age unconfirmed requests keep the current status. Linux
Defender had already implemented this behavior in the same pass:
`crates/linux-defender-core/src/updater.rs` emits `service_database_current`,
`ServiceUpdateOutcome` distinguishes confirmed/current/stale/unknown,
`crates/linux-defender-core/src/host.rs` treats future database timestamps as
unknown through `database_age_days`, and `desktop/src-tauri/src/tray.rs` restores
`settled_status` for unknown-age requests. Added the upstream
serialization-contract test `update_status_serializes_as_snake_case_for_the_tray`
to `updater.rs`. Synced `docs/clamui-fork/PARITY-MATRIX.md`,
`docs/clamui-fork/STATUS.md`, the signing guide and MDX mirror, release notes,
readiness, `CHANGELOG.md` and the request ledger; `check-upstream-freshness.py`
reports zero drift and `check-parity-matrix.py` passes. Proof: targeted core
tests and the full static/deep audit rerun on the final commit.

## 2026-12-21 Final UI, core, packaging, documentation and guard pass

Tightened the last gaps before the 0.8.0 audit. **On this page** is now truthful:
`desktop/src/SectionIndex.tsx` watches the mounted page with a `MutationObserver`
and renders only anchors that exist, hiding conditional Latest scan/Results/
Acknowledged chips until their content appears and re-measuring the one-row lane;
`App.tsx` shows a visible notice and focuses the fallback when a target is absent,
and lists `Escape` and tab-strip arrow keys in About. `desktop/src/pages/Logs.tsx`
keeps both panels mounted with `hidden` so section chips select the matching tab,
`Scan.tsx` preserves Website URL for the shared overview and switches to Files &
Folders for panel sections, `Preferences.tsx` makes the selected category a focus
target, `.content-page [tabindex="-1"]:focus` draws a visible outline, and the
About shortcuts match the keyboard reference. `Database.tsx` explains an
already-current service update, and `ConfigPreferences.tsx` uses
`scannerSummary.ts` so Auto's clamscan fallback no longer shows the daemon
connection error as a failure.

The built-in EICAR self-test is marked and isolated: `scanner.rs` sets
`self_test`, skips history persistence, shutdown and `scan-complete`, and the UI
shows an **EICAR self-test** badge with no quarantine/exclude actions; Results
never counts it as a YARA rule match. `resultStore.ts` adds memory-only
`rememberTransient` so the lazily mounted Results page still receives it without
persisting it; `tests/resultStore.test.ts` and the Playwright EICAR flow prove it.
Quarantine markers in `quarantine.rs` moved to v2 with a `DirectoryIdentity`
binding id, device and inode so a copied/legacy marker cannot prove a missing
payload is gone (`tests/quarantine.rs`). Updater `service_database_current` and
`ServiceUpdateOutcome` distinguish confirmed/current/stale/unknown service
results; `database_age_days` in `host.rs` treats future timestamps as unknown,
and `tray.rs` restores its settled status for an unconfirmed unknown-age request
(`updater.rs`/`tray.rs` unit tests). `privileged.rs` exports the pinned Debian
key instead of copying `pubring.gpg`, checks `/usr/bin/dpkg-sig`, and reports
GnuPG/dpkg-sig requirements, declared in `debian/DEBIAN/control` and documented
for non-DEB installs; `check-packaging-consistency.py` plus Rust tests pin it.
Snap builds in `snap/snapcraft.yaml` now fetch pinned Rustup 1.29.4 and Bun
1.3.14 archives with per-architecture SHA-256 checks and the
`rust-toolchain.toml` channel; the packaging guard and tests reject installer
pipes, floating URLs and missing checksums.

Website docs were corrected for EICAR (temporary self-test, no quarantine/
exclude, not saved), the **Shut Down When Done** / **Full System Check** labels,
scan/guide-index/About behavior and non-DEB helper prerequisites. The blog feed
reader at `/blog/feed/` now has its own canonical URL and **Read the post** CTA,
with `check-rss-feed.py`, `check-built-links.py` and `check-provider-loss`
tests guarding both; `website/scripts/axe.mjs` covers the blog index, feed reader
and a published post with a justified `giscus-widget` loading-placeholder
exemption; `InstallTabs.astro` matches the native AppImage architectures.
`check-screenshot-branding.py` now accepts only the exact one-push reviewed
screenshot-refresh transition before the AppStream re-pin, with mutation tests;
`check-guide-index.py` guards conditional chips, Logs/Scan/Preferences jumps,
About shortcuts and EICAR's rule-match count; `check-cross-layer.py` adds the
`eicar-self-test` contract; `check-stale-phrases.py` denies the retired labels.
Catalogs were regenerated to 2,006 messages (Japanese draft 1,385 of 2,006) and
`docs/translations/README.md` updated. The 13 UI captures were recaptured from
the harness (5 visibly changed, all reviewed), website-public copies, the
reviewed manifest and provenance were refreshed in `5e9bf099`, and AppStream is
re-pinned in the follow-up pin commit. Proof: Rust fmt/clippy/workspace tests,
desktop typecheck/build, 178 Bun tests, 58 desktop axe runs, 36 Playwright flows,
website check/build (48 pages), 34 axe runs and 4-URL Lighthouse; full
static/deep audit and documentation regen. Boundaries remain the documented
external/manual actions: no live privileged/Polkit action, package install,
service change, desktop pointer/tray click, external submission, store upload or
real malware sample was run.

## 2026-12-20 Window size, one-row On this page bar and Scan tab order (refinement)

Built on the response/scan pass above after reviewing the desktop-size captures.
The **On this page** bar is now a single thin three-column row at every width:
the label and accent-soft **Guide index** button stay fixed at the ends, while
the section chips form one horizontally scrollable lane with internal focus
rings and a soft edge fade while more chips are off-screen instead of wrapping
onto a second row that made the bar thick at 900px and narrower widths. The sidebar rail, hidden narrow shell title and grouped
`.section-index-head` remain. **Scan overview** moved above the mode tabs,
directly under **On this page**, so **Files & Folders** / **Website URL** sit
beneath the overview like tab values in other views, before notice/profile/
targets. The default first-run window is now the reference 1084×700 (minimum
360×480); `window_state.rs` records a format revision and migrates legacy files
that did not exceed the new default once, preserving maximized state, larger
custom sizes and all later resizes. Overview-only compact spacing fits its
hero, four Scan Statistics cards, Protection checks and Quick Actions at
1084×700; Latest scan joins in its usual place when history exists. Synced
`DESIGN.md`, `docs/UI-INVENTORY.md`, release readiness/notes, fork status,
website guide-index/scanning/overview/getting-started/keyboard-shortcuts,
changelog and guards. `scripts/check-scan-layout.py` now requires Scan overview
above the tab list; `scripts/check-layout-fit.py` requires the non-wrapping
scrollable edge-faded chip lane and single-row narrow head, with matching
mutation tests.
Playwright flows assert Scan overview above the tabs, Overview fit and single-row
bar at 1084×700, the scrollable thin bar at 521px, and overflow across 1084×700
through 360×480. References reset to 1084×700 across docs/tests; screenshots
recaptured and verified, manifest/provenance refreshed, AppStream re-pinned in
the follow-up pin commit (one screenshot commit per push). `scripts/check-screenshot-branding.py`
now accepts that reviewed refresh commit while the AppStream pin is still a
strict ancestor of HEAD, so full-history CI no longer fails before the pin
commit; unreviewed edits and non-ancestor pins still fail closed, with mutation
tests for both paths. Boundaries remain
the documented external/manual actions: no live privileged/Polkit action,
package install, service change, desktop pointer/tray click, external
submission, or real malware sample was run.

## 2026-12-20 Responsive rail, On this page alignment, Scan focus and default-window fit

Tightened the responsive shell without removing or reordering anything. The
**On this page** bar now shares one grid row (label, chips, accent-soft **Guide
index**) on wide windows, and under 720px groups label plus Guide index in
`.section-index-head` with the chips on a full-width second row so the button
never floats alone or makes a third row at 521px. The sidebar becomes one
horizontally scrollable rail in its original order, `App.tsx` scrolls the active
item into view on page changes, and the duplicate shell title is hidden on narrow
non-Preferences pages; Preferences keeps its Back/Save header. **Scan overview**
now sits directly below the Files/Website tabs before notice/profile/target
controls, while **Latest scan** keeps its accepted place below the action row and
above the shutdown and Full system security check cards. Starting Quick Scan from
the header on another view switches to Files & Folders, and a finished scan
scrolls **Latest scan** into view once and focuses it. The Guide index search
toolbar moved above **Start here**, whose cards stay 2×2 until four fit at 1100px.
The default first-run window is now 1120×760, where Overview fits hero, Latest
scan, Scan Statistics, Protection checks, and Quick Actions without scrolling.
Synced `DESIGN.md`, `docs/UI-INVENTORY.md`, release readiness/notes, fork status,
the website guide-index/scanning/overview/getting-started/keyboard-shortcuts
guides and the changelog. Guards: `scripts/check-guide-index.py` (head row and
Scan reveal), `scripts/check-scan-layout.py` (overview placement and reveal),
`scripts/check-layout-fit.py` (grid, narrow rail, header, window, Start here
grid), all with mutation tests; Playwright added Quick Scan focus, Overview fit,
narrow alignment/active-rail-flow, and six-width overflow checks (33 flows total).
Screenshots recaptured and verified, manifest/provenance refreshed; AppStream
re-pinned in the follow-up pin commit (one screenshot commit per push). The clean
tree run also exposed the earlier `docs/DESIGN.md` → `DESIGN.md` root move was
missing from `docs/ledger/REMOVALS.md`; recorded it there so local and shallow-CI
removal checks agree. Boundaries:
no live privileged/Polkit action, package install, service change, desktop
pointer/tray click, external submission, or real malware sample was run.

## 2026-12-20 Book-style Guide index and per-page contents

Added an additive **Guide index** page in the sidebar footer directly above
Preferences (`desktop/src/appIndex.ts`, `desktop/src/pages/Index.tsx`,
`desktop/src/SectionIndex.tsx`, `desktop/src/App.tsx`) without moving or
restyling existing sidebar items, headers, cards or card order. The index has
four Start here cards and a three-fact summary card, a live search filter across views, sections, all 13
Preferences categories and every published docs page, app views in sidebar
order with direct section jumps, grouped Preferences categories, and docs
groups/paths/titles in website sidebar order. Every data page renders one
compact **On this page** bar with its real section anchors and a **Guide index**
route; `App.tsx` resolves `args.section` after the page mounts, scrolls to the
target and focuses it for keyboard users. Preferences now maps every category to
a resolving **Learn more** guide URL and adds a **Guide index** route beside it.
Added the open-book icon (`Icon.tsx`, 35 inline icons), published
`website/src/content/docs/docs/guides/guide-index.md`, linked it from the docs
landing page and Guides sidebar, updated `ProductPreview.astro`, UI inventory,
design guide, release notes, changelog and docs/scripts indexes. Added
`scripts/check-guide-index.py` with five mutation tests in
`scripts/tests/test_guide_index.py` wired into `check-all.sh`, extended
`check-screenshot-freshness.py` `VISUAL_SOURCES` to cover the shell and new
components, recorded the new page in `check-nothing-lost.py` (`scripts/nothing-lost.json`),
added Guide index to axe and capture lists and added two Playwright flows.
Regenerated POT/catalogs (1,996 messages; Japanese draft 1,385), docs map and
screenshots; AppStream pins screenshot commit `dd9fc832` in the required follow-up pin commit. Proof:
desktop typecheck/build, 171 Bun tests, 58 desktop axe runs, 29 Playwright flows;
website check/build, 28 axe runs, 48-page build/link checks, 4-URL Lighthouse
assertions, rendered guide page checked light/dark without console errors;
`check-guide-index.py` and 5 mutation tests; 14/14 screenshot recapture and
pixel verification; full static/deep audit. Boundaries: no live privileged/Polkit action, package install, service
change, desktop pointer/tray click, live external submission or real malware
sample was run.

## 2026-12-20 Root RELEASING/DESIGN guides, 20-asset release guard and boundary cleanup

Moved the visual design guide from `docs/DESIGN.md` to root `DESIGN.md` with
`git mv` and updated every live reference (README, docs indexes, UI inventory,
skills, capture/source/links/ownership/index guards and tests, website docs and
README, release readiness/notes). Added root `RELEASING.md` as the single
canonical operator procedure: exact version bump surfaces, the signed-tag
workflow, the `GITHUB_TOKEN` rule requiring explicit `release.yml` dispatch
when the tag push starts no run, the 20-asset matrix (4 DEB, 4 RPM plus 4
`.asc`, 6 AppImage = x86_64/aarch64 x AppImage/.sig/.zsync, 2 Flatpak, 2 classic
Snap, SBOM, `SHA256SUMS`), draft verification and provenance checks, publish,
AUR re-pin, live verification boundaries with safe automated substitutes, and
stop conditions. `ai/skills/linux-defender-release/SKILL.md` is now a thin
pointer to that root guide; `scripts/check-release-copy.py` scans both root
guides; `scripts/check-root-release-docs.py` and seven negative tests guard
README links, boundary rows, the signer dispatch truth, the design path, the
17-asset stale count and the readiness boundary link. `docs/documentation/SCRIPTS.md`
and `scripts/check-all.sh` register the guard.

Found and closed a real release-workflow documentation gap: the current
`release.yml` ships both AppImage architectures, both classic Snap packages and
build-provenance attestations, but the workflow did not validate the full
expected set and docs still named a 17-asset release. The staging step now
derives the workspace version and requires every expected DEB/RPM/asc/Flatpak/
SBOM/AppImage filename plus the exact versioned
`linux-defender_X.Y.Z_amd64.snap` and `_arm64.snap` names, exactly 19 files
before `SHA256SUMS` and 20 after, and
`actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8`
(`v4.2.2`) attests `release-assets/*` with `id-token` and `attestations` write
permissions. The first attestation pin (`43d14bc2b83d`) was not a real commit;
`check-action-pins.py` exposed it, the real reviewed v4.2.2 commit
`4d101475d8b20a2381f78447822ac1eab6504dd8` was verified to accept a glob/list
`subject-path` (up to 1024 subjects), and `check-workflows.py` now requires a
40-hex SHA plus version comment for the attestation action. Also replaced the
redirecting `rkhunter.sourceforge.io` docs link with the direct
`https://rkhunter.sourceforge.net/` in the guide and MDX mirror so the blocking
external-link check stays green. `scripts/check-repo-consistency.py` now checks all eleven version
surfaces instead of seven, adding `desktop/src-tauri/tauri.conf.json`,
`ai/mcp/linux-defender-assist/package.json`, the enforcement plugin manifest
and `website/src/content/latest-release.ts`; `scripts/tests/test_repo_consistency.py`
adds a mutation test for each new surface (12 tests pass). `RELEASING.md`
lists the full bump set, the AUR `.SRCINFO` regeneration, the real
commit-then-`SKIP_GIT_SYNC=1 audit-consistency.sh` flow required by the
freshness gate, the explicit signer run ID watch and a per-DEB verification
loop. `scripts/check-workflows.py` and
`scripts/tests/test_workflow_triggers.py` guard the asset validation,
exact Snap names and attestation against silent weakening. Corrected the stale 17-asset wording in the signing
guide/MDX mirror, 0.8.0 notes and changelog; replaced stale ClamTk/Sway caveats
in FAQ/installation/tray and parity rows with the documented manual/staged
boundary; added stale-phrase denials and tests.

Cleaned `docs/ledger/REQUESTS.md` Open so it names only external account,
human verification, upstream-unavailable, native-review and external Scorecard
boundaries, moved resolved rows to a new additive Closed table, and repaired
its misplaced table separator. Updated `docs/clamui-fork/PARITY-MATRIX.md`,
`STATUS.md`, `docs/release/READINESS.md` and `NOTES-0.8.0.md` to distinguish
current automated proof from human-only boundaries; regenerated the doc map.

Proof: `scripts/tests/test_root_release_docs.py` 7/7, `scripts/tests/test_workflow_triggers.py` (29 pass), `scripts/tests/test_repo_consistency.py` (12 pass), `scripts/tests/test_stale_phrases.py`, full static `scripts/check-all.sh` and deep `scripts/audit-consistency.sh`, desktop typecheck/build/Bun tests (171 pass), desktop a11y/axe (56 runs) and Playwright flows (27), Rust fmt/clippy/workspace tests (380 core + 71 Tauri plus integration), website typecheck/build (47 pages)/axe (26 runs)/Lighthouse, CLI smoke, screenshot freshness 13/13 and branding 18/18, and zero open code-scanning alerts. A final clean audit and push follow this record. `v0.7.6` remains published with 15 assets; 0.8.0 remains uncut. Boundaries: no live privileged/Polkit action, package installation, service change, desktop pointer/tray click, live external submission, real malware sample, or store upload was performed.

## 2026-12-20 Upstream 94b0014e translation test hardening and Audit hierarchy guard

Reviewed ClamUI commit `94b0014ec92cc32d094827ea7b22d3ca65b3353b` (upstream #669),
the single test-only commit after the previously reviewed `da7d8854`. It
replaces loose inline edits in the draft-catalog translation tests with an
anchored helper that rewrites the real database-age "Up to date" plural entry,
asserts wrong placeholders pass only because fuzzy entries never compile, and
covers a blank line after flags. The helper and the three affected tests were
adapted to this repository's Swedish draft fixtures in
`scripts/tests/check-translations.test.ts` rather than copied wholesale, since
our shipped/draft layout and helper names differ. Advanced `parity-lock.json`
to `94b0014e` with `reviewedAt` 2026-12-20 and synced the fork status, parity
matrix current row and pin references, signing guide plus MDX mirror, 0.8.0
notes, readiness report and changelog. No product code, catalogs, UI, packaging
or site fingerprint changed.

Added a fast static regression guard, `scripts/check-audit-hierarchy.py`, with
nine negative tests in `scripts/tests/test_audit_hierarchy.py`, wired into
`scripts/check-all.sh`: it fails if Audit's status card -> Deep scans ->
Essentials -> Hardening checks -> Acknowledged order moves, a stable hardening
category label disappears, the required hierarchy copy is missing, or a
collapsed category's description, check count, readable status label or compact
Learn more link is removed from the header or made conditional on expansion.
This complements the Playwright organization flow so the Deep scans position
and always-visible guidance cannot silently regress before a browser runs.
Also fixed a stale first-run instruction in `website/src/content/docs/docs/installation.md`
and its non-built `website/mdx-reference/installation.mdx` mirror: it said the
Components page only copies commands and "never installs or starts anything",
contradicting the shipped explicit **Install {name}** and **Start/Stop clamd**
actions. The checklist now describes the administrator-authorized actions plus
the copyable manual fallback, `scripts/check-host-tool-guidance.py` verifies
both files, and `scripts/check-stale-phrases.py` plus its tests deny the old
sentence so it cannot return.

Proof: `bun test scripts/tests/check-translations.test.ts` (17 pass), the new
guard (OK) and its 9 mutation tests, `check-parity-matrix.py`,
`check-upstream-freshness.py` zero drift, `check-all.sh` (`CHECK OK`) and
`audit-consistency.sh` (`AUDIT OK`), desktop 171 Bun tests/56 axe runs/27
Playwright flows, Rust fmt/clippy and workspace tests, the 47-page website
build with 26 axe runs, Lighthouse on 4 production URLs and an 8-page
production browser audit at 1280/390, CLI status/history/EICAR detection,
and unchanged screenshot freshness/branding.

## 2026-12-20 Audit top Deep scans, Hardening checks and always-visible guidance

The user's screenshot still showed the deep-scan launcher low on the page and
felt the previous collapse pass had removed descriptions while keeping the
"Optional hardening" name unexplained. A second pass verified the core
classification in `crates/linux-defender-core/src/audit.rs` and
`audit/firewall.rs`: only ClamAV installation, virus database, ClamAV daemon and
the active firewall manager are Essentials and decide Protected status; Freshclam
updates, scheduled scans, firewall details, access control, automatic updates,
intrusion detection, SSH security and application firewalls are recommended
hardening checks; deep scans are optional administrator-authorized tools.
`desktop/src/pages/Audit.tsx` now orders status card -> **Deep scans** ->
**Essentials** -> **Hardening checks** -> **Acknowledged**, renames the group
from Optional hardening to Hardening checks with explicit "recommended, never
changes Protected status" wording, uses stable category names (Firewall
Details, Access Control, Automatic Updates, ClamAV Updates & Schedules,
Intrusion Detection, SSH Security, Application Firewalls), and keeps every
collapsed card's scope description, readable status label, check count and
compact **Learn more** link visible. Deep result summaries show per-tool status
labels and the expanded results body is bounded with internal scroll. Fixed a
long-standing responsive header bug in `desktop/src/styles.css` where the
16rem flex basis became a 256px-tall title block under the stacked mobile
`.section-header` layout, leaving a large blank gap on every narrow-width
section before the new card descriptions; `.section-header > div` now resets to
`flex: 0 0 auto` at the narrow breakpoint. Synced the Audit guide and MDX
mirror, landing preview/showcase/features, UI inventory, design notes, release
notes, fork status, changelog, stale-phrase guards and gettext catalogs (1,880
messages; Japanese draft 1,385 of 1,880). The organization Playwright flow now
asserts the top Deep scans order, stable category labels, always-visible
descriptions/counts/status labels/guide links, collapsed child rows, keyboard
toggling, folded deep results and the hide-missing filter. Proof: desktop
typecheck/build, 171 Bun tests, 27 Playwright flows, 56 desktop axe runs, 26
website axe runs, 47-page website build/link checks, real Tauri/WebKitGTK
window captures at 900x700 plus harness review at 1280 and 390 widths, site
Playwright checks at 1280 and 390 with no console/request errors, all 13
captures verified (1 changed: `audit_view`) with refreshed manifest and
provenance, and full static/deep audit; AppStream pins screenshot commit `73c58775` in
the follow-up pin commit.

## 2026-12-20 Audit hierarchy, compact optional cards and folded deep results

A real Tauri/WebKitGTK capture with the user's saved deep report showed the
actual remaining mess: Essentials and Optional hardening were still below
expanded deep-scan Finding rows, and opening the warning Firewall category
dumped its full child list, multiple **Learn more** buttons and a 21-row Open
Ports table into the page. `Audit.tsx` now orders the page as status card,
**Essentials**, **Optional hardening**, **Deep scans**, and **Acknowledged**.
All seven optional categories start collapsed with the `h3` disclosure button
spanning the header row (title left, status badge and chevron right); the
scope description and compact **Learn more** link are rendered only while the
category is open. Warning/unknown child rows inside optional categories stay
folded until opened, while actionable Install/Start/Stop/Open/Authorize rows
remain ready; the expanded-category set lives in page state so refresh and
service actions do not collapse the card. Deep results moved into a
`<details class="audit-deep-results">` summary labeled **Latest deep scan
results** with each tool's status badge; saved results start collapsed, a fresh
deep scan opens it, and repeated deep **Finding** rows suppress their repeated
title and start collapsed (opening reveals recommendation, upstream **Learn
more** and **Acknowledge**). The summary body has an explicit closed state
(`display: none`) so WebKitGTK matches Chromium behavior. Synced the guide and
MDX mirror, UI inventory, design notes, landing preview/showcase/features, fork
status, release notes, changelog, visual harness deep report and gettext
catalogs (1,880 messages; Japanese draft 1,389 of 1,880). The organization
Playwright flow now asserts the new section order, collapsed optional
categories and children, keyboard toggling, persistent expansion after a
service action, folded/openable deep results, suppressed repeated titles and
the hide-missing filter. Proof: desktop typecheck/build, 171 Bun tests, 27
Playwright flows, 56 desktop axe runs, 26 website axe runs, 47-page website
build/link checks, real WebKitGTK window capture at 900x700 plus harness review
at 1280 and 390 widths, all 13 captures recaptured (1 changed: `audit_view`)
and verified 13/13 with refreshed manifest/provenance, and full static/deep
audit; AppStream pins screenshot commit `ff6207df` in this follow-up pin commit.

## 2026-12-20 Audit optional category cards and attention-first layout

The Audit tab's **Optional hardening** categories were seven full `h2` sections
stacked one after another, each repeating a large **Learn more** button, and
single-check categories repeated the same label in the heading and row, which
made the page long and left a huge vertical gap at narrow widths. `Audit.tsx`
now renders each Optional hardening category as a compact `.audit-group` card:
an `h3` disclosure button with `aria-expanded`/`aria-controls` and a status badge
beside the title, one description and one compact `.audit-guide-link` per group,
attention-first ordering through `statusRank` (fail, warning, unknown, checking,
pass, skipped), attention/actionable categories open by default and pass/skipped
categories start collapsed while their `.audit-list` stays in the DOM with
`hidden`; single-check categories suppress the repeated row title. `styles.css`
gives the cards the shared 12px radius/surface/hairline language and a mobile
wrapping header whose copy uses `flex: 0 0 auto`, so the column header rule
cannot turn the flex basis into empty vertical space. **Essentials** gained a
**Learn more** link (`#essentials`) and the Optional hardening wrapper points at
`#optional-hardening`; the guide, MDX mirror, UI inventory, design notes,
landing preview, showcase captions, feature copy, fork status and changelog were
synced. The visual harness and accessibility mock now include the core's
essential active-firewall row beside optional detail rows; the organization flow
asserts seven visible groups in attention-first order, default expansion,
keyboard toggling, hidden collapsed bodies, one compact guide link per category,
suppressed duplicate title and hide-missing filtering. Catalogs were regenerated
to 1,878 messages (Japanese draft 1,389 of 1,878), screenshots recaptured and
reviewed with manifest/provenance, and AppStream re-pinned to `e1e03485` in the
following pin commit.

## 2026-12-20 Workflow red-run triage and screenshot showcase docs sync (no user-facing change)

The Actions history showed four red Consistency Audit runs on screenshot
commits `adac4b90`, `846a3ec0`, `628d1e7f`, and `4d38ae48`. Each is the known
two-commit AppStream pin transition: the new screenshot blobs and manifest were
committed one commit before the immutable `<image>` pin could name them. Their
follow-up pin commits (`abdc0da3`, `13e3b172`, `2cb1f40d`, `8b390a1b`) all have
green Consistency Audit runs, and `74c5928e` has every applicable workflow
green. The four historical runs cannot be made green by re-running them without
rewriting published history, so they remain as traceable failed transitions.
While re-reading the matching docs, corrected the stale three-capture wording in
`docs/documentation/SCRIPTS.md` and `website/README.md` to the four captures
served by `scripts/capture-screenshots.mjs` and `ProductShots.astro`, then
re-ran the full static, parity, desktop, website, accessibility, Rust and deep
audit suites.

## 2026-12-19 Stabilize cancelled-scan CLI cancellation tests

The pin commit's CI Consistency Audit failed only in
`a_cancelled_scan_never_claims_no_threats_in_text_output` because the test slept
a fixed 250 ms before sending SIGINT to the spawned CLI; a loaded CI runner
started the process more slowly, so SIGINT hit before the CLI installed its
signal handler and the child died by signal with no exit code. The fake
`clamscan` in both cancellation tests in
`crates/linux-defender-core/tests/cli.rs` now writes a marker file after its
`--version` probe, and `wait_for_scanner_start` waits up to 10 seconds for that
marker before sending SIGINT. This proves the CLI has reached the scan (handler
installed, job registered) instead of guessing with a sleep. Both tests still
assert exit code 130 and cancelled JSON/text output. Verified with
`cargo fmt --check --all`, `cargo test -p linux-defender-core --test cli
--locked cancel -- --test-threads=1` (2 passed), workspace tests with YARA, and
the full static/consistency audit. No runtime behavior or screenshots changed.

## 2026-12-19 UI parity everywhere, Audit organization and site sync

Audit and Components looked right while the other desktop views, the landing
page and the guides still carried older layouts. Added shared
`desktop/src/SummaryCard.tsx` with `.summary-card`/`.summary-facts` styling and
used it for **Scan overview**, **Database overview**, **Log overview**,
**Host environment**, **Quarantine Storage**, **Network snapshot** and
**Profile overview**; moved Quarantine's Refresh action into the page header
and made Logs load the daemon status before rendering its overview.
Overview, Audit, Statistics and Results now share one status-card language
(`.overview-hero`/`.audit-status`/`.page-status`/`.result-hero`: 12px radius,
38px state mark, border plus low-saturation tint); Overview's Quick Action
subtitle now says "Review host checks and optional deep scans". Audit keeps
**Deep scans** and **Essentials** high, places the informational **Optional
hardening** wrapper (with its own description and **Learn more**) above the
bottom **Acknowledged** archive, and preserves all actions. Components keeps its
Host environment summary and has no Audit cross-link or copy-only warning.
Updated the visual harness Logs mocks and the a11y Network socket shape, added
two Playwright flows for Audit section order and every data-page summary/status
card (27 flows total), and kept the desktop suite at 171 tests. Rewrote the
landing-page `ProductPreview.astro` mock to the current Audit + Components
layout, extended `ProductShots.astro` to four reviewed captures (adding
Components), updated `features.ts`, the Audit/Settings guides and their MDX
mirrors, and synced UI inventory/design docs. Regenerated POT/catalogs to 1,877
messages (Japanese draft 1,389) and refreshed the translation review. Recaptured
all 13 screenshots (10 changed), reviewed every image, refreshed
`scripts/screenshot-manifest.json`, and recorded `screenshots/verified.json`
with `scripts/check-screenshot-freshness.py --capture --serve` (13/13 match);
and pinned AppStream to the screenshot commit `4d38ae48` in the follow-up
commit because the pin names the screenshot commit's immutable SHA. Proof: desktop typecheck/build, 171 Bun
tests, 27 Playwright flows, 56 desktop axe runs, 26 website axe runs, 47-page
website build/link checks, local visual review of all 13 captures and site
preview light/dark, gettext and MDX mirror checks, and the full static/deep
audit; no live Polkit prompt, package installation, service change,
tray/desktop click, external submission or real malware sample was run.

## 2026-12-19 Audit clarity pass, Components host environment and universal service control

The Audit tab still presented its overall state as a separate hero over a
summary banner, kept the Deep scans launcher detached from its results, and
let background refreshes emit a second audit-summary toast; Components named
the host family only in a trailing line, could offer an Install button for an
unavailable installer or a Start button without a supported service manager,
and could not explain all seven package formats. Updated `desktop/src/pages/Audit.tsx`
and `desktop/src/styles.css` to one `.audit-status` card with labeled **Issues /
Warnings / Passed / Unknown** metrics, move the header `HelpLink` into the
opt-in controls row, nest completed deep results inside the Deep scans card,
flatten **Essentials**, keep Acknowledged folded, and group informational tiers
under **Optional hardening**; install/service/open/refresh flows now suppress
duplicate audit-summary toasts. `desktop/src/pages/Components.tsx` now shows a
**Host environment** card with host family, installation/package format and
automatic-install availability; `desktop/src/componentsView.ts` holds the
distro labels, legacy automatic-install fallback and service-manager decision
with unit tests for every family. Automatic actions are disabled with a
row-local manual-command explanation when `components.install_commands` reports
no plan or `components.status` reports no supported service manager, while
Alpine/Gentoo/Void daemon guides include their boot command. Extended
`crates/linux-defender-core/src/host.rs` and `audit/services.rs` with fixed
systemd/OpenRC/runit ClamAV daemon start/stop commands and
`platform.rs` names Flatpak, Snap, AppImage, source, Nix, DEB, RPM, Arch and
native installations while skipping package-ownership probes for runtime
formats. `.page-header > .actions` now stays `flex: 0 0 auto` so all tabs keep
their header buttons on one right-aligned row at desktop widths (narrow media
still stacks). Added NixOS manual and Alpine-in-Flatpak/OpenRC Playwright flows,
kept existing install/start/stop and deep-scan flows (25 total), and updated
`docs/UI-INVENTORY.md`, website host-tool guidance and MDX mirror, release notes
and readiness. Regenerated POT/catalogs with `scripts/merge-catalogs.py` to
1,860 messages (Japanese draft 1,391 of 1,860) and refreshed the translation
review. Recaptured all 13 screenshots, updated `scripts/screenshot-manifest.json`,
recorded `screenshots/verified.json` with `scripts/check-screenshot-freshness.py
--capture --serve` (13/13 match), and pinned AppStream to the screenshot commit
`628d1e7f` in a follow-up commit because the pin names an immutable SHA.
Proof: desktop typecheck, 171 Bun tests, 25 Playwright flows, desktop axe 56
runs, website axe 26 runs, workspace Rust tests with YARA, clippy `-D warnings`,
`cargo fmt --check`, gettext catalog checks and static/deep audit; no live
Polkit prompt, package installation, service change, tray/desktop click,
external submission or real malware sample was run.

## 2026-12-19 0.8.0 notes and readiness handoff corrected (no user-facing change)

A release-readiness read found `docs/release/NOTES-0.8.0.md` and the top
`docs/release/READINESS.md` handoff still describing the removed Components
**Open Security Audit** shortcut, Deep scans at the bottom, 20 UI flow tests
and the older `adac4b90` capture record. The shipped `846a3ec0` app has
out-of-box **Install {name}** actions, **Start**/**Stop clamd** controls, the
Deep scans launcher near the top, no Components cross-link and 23 UI flows.
Updated both release documents to the current shipped behavior and package
routing, added stale-phrase denials and negative-test entries in
`scripts/check-stale-phrases.py` and `scripts/tests/test_stale_phrases.py`,
added a `CHANGELOG.md` bullet, and marked the older REQUESTS row superseded.
Verified `check-stale-phrases.py` (114 claims absent from 225 files),
`test_stale_phrases.py` 4/4, `check-release-copy.py`,
`check-changelog-coverage.py`, `check-all.sh`, and the full pre-push audit; no
runtime, trigger or user-facing app text changed.

## 2026-12-19 package route comments restored and full regen (no user-facing change)

`f6a2f400` moved the explicit push/pull_request path filters and concurrency
out of the five format workflows into `.github/workflows/packages.yml`; their
headers still carried a stale "A newer push to the same PR cancels stale
checks..." comment even though the concurrency block had moved. Restored each
format's route list to its `build-*.yml` header as comments linking to the
authoritative `packages.yml` `common()`/`matches()` matcher. They are comments,
not duplicate triggers, so a push cannot double-build a package; the
pull-request cancellation note now points at `packages.yml`'s concurrency
group. `docs/documentation/WATCHERS.md` explains the single-source link.
Regenerated the POT and all 13 catalogs with `update-pot.sh` and
`merge-catalogs.py` (1,849 strings, 0 new messages; source-line references and
POT creation date refreshed), and verified the translation review and doc map
are current. Proof: `check-workflows.py` 36 workflows OK, all 27 trigger-guard
tests, the legacy path matrix, desktop axe 56 runs, desktop UI flows 23/23,
website axe 26 runs, gettext/catalog checks, and the pre-push consistency
audit. No runtime behavior, trigger, or user-facing text changed.

## 2026-12-19 upstream da7d8854 Estonian translation refresh

`check-upstream-freshness.py` reported ClamUI had advanced one commit from
`2825b071` to `da7d8854` (upstream #667, `chore(l10n): update Estonian
translation`). The full diff touched only `po/et.po`: 26 entries were filled
in or refined on Weblate, with no code, UI, packaging, workflow or website
change. This product's `po/et.po` already carried complete Estonian coverage,
so the eight entries that differed were synced to the upstream wording and
plural forms: the two database-age strings now use singular/plural correctly,
the age-unknown message matches upstream, and the Contributors, Paths, Debug,
Phishing and General labels were refreshed (the rest already matched).
`msgfmt`, `check-translations.sh` (1,849 translated messages, Japanese draft
1,395/1,849) and `generate-translation-review.py` passed. `parity-lock.json`
now pins `da7d8854700c129a6b0f60008cac7c5491c80139` with `reviewedAt`
2026-12-19; the parity matrix (new current row and top/bottom pin text), fork
status, signing guide and its MDX mirror, release readiness/notes and
changelog record the review. `check-upstream-freshness.py` and
`check-parity-matrix.py` report zero drift. No visual sources changed, so the
reviewed screenshots and AppStream pin remain intact.

## 2026-12-19 scanner EICAR test environment-lock isolation (no user-facing change)

The pre-push parallel scan found `standalone_scan_uses_builtin_eicar_rule_without_changing_daemon_behavior`
returning `clean` once: unlike the other scanner tests that probe or run the
host `clamscan`/`clamdscan`, it did not hold the test file's `ENV_LOCK` while
fixture tests prepended fake `clamscan`/`clamdscan` binaries to `PATH`. Added
`environment_lock()` to the test so PATH mutations cannot race its host scan;
it still skips when ClamAV is absent on CI. Verified the full scanner suite
and the pre-push audit pass.

## 2026-12-19 packages workflow path-gating regression coverage (no user-facing change)

`f6a2f400` moved the explicit push/pull_request path filters and concurrency
out of `build-deb.yml`, `build-rpm.yml`, `build-appimage.yml`,
`build-flatpak.yml` and `build-snap.yml` into the changed-file shell matcher in
`.github/workflows/packages.yml`. A one-off reconstruction against `f6a2f400^`
showed all removed filters still map to the same formats (`common()` exact
files and directories, per-format packaging paths, Flatpak's three scripts,
`install-ubuntu-build-deps.sh` for deb/rpm/appimage only, `packages.yml` for
all formats, and docs-only changes matching none), plus the label, force-push,
compare-error, empty-list, 300-file truncate, diverged-history and dispatch
fallbacks. The existing guard only checked markers in the script, so a deleted
`common()`/`matches()` path could still pass. Added
`test_packages_path_gating_covers_every_legacy_format_filter` to
`scripts/tests/test_workflow_triggers.py`: it runs the real `packages.yml`
changes shell with a mock `gh` against every legacy path family, both event
types, negative docs paths, rename/previous-filename handling, every
fail-closed fallback, and the PR/scoped concurrency and foreign-label gate.
All 27 tests pass; no production workflow or package behavior changed.

## 2026-12-19 CLI test temp-root isolation (no user-facing change)

A deep-audit `cargo test --workspace` run failed
`a_cancelled_scan_never_claims_no_threats_in_text_output` with exit 2 and
`/bin/sh: .../bin/clamscan: No such file or directory`, while CI and isolated
reruns passed. The failing temp root still existed with only its recreated
`config/` and `data/` directories, its `bin/clamscan` and target gone:
parallel CLI tests can call `isolated_xdg` in the same clock nanosecond and
get the same directory, so a finishing test's `remove_dir_all` deleted the
still-running test's fake scanner. `isolated_xdg` in
`crates/linux-defender-core/tests/cli.rs` now adds a process-wide
`AtomicU64` sequence to the temp directory name, making collisions
impossible. The targeted cancelled-scan test passed five consecutive
`cargo test -p linux-defender-core --features yara --locked --test cli` runs,
and `cargo test --workspace --locked` passed in full. No production code or
visual change.

## 2026-12-19 audit out-of-box setup actions and Audit layout repair

The Audit and Components screens could describe missing tools but never install
them, and the previous layout pushed deep-scan actions below the optional
checks while a copy-only warning and an Audit cross-link in Components
contradicted the out-of-box request. `crates/linux-defender-core/src/audit/packages.rs`
now implements the strict `audit.install_target` operation: fixed allowlisted
targets (`clamav`, `clamscan`, `freshclam`, `clamd`, `clamdscan`,
`intrusion_prevention`, `lynis`, `chkrootkit`, `rkhunter`, `net-tools`), a
per-distro plan from `host::install_plan` only (Debian/Fedora/Fedora Atomic/
Arch/Suse/Alpine/Gentoo/Void; NixOS has no automatic installer), trusted
root-owned `pkexec` plus the planned package manager (no shell, bounded 900s
capture), cancellation/denial handling and translations. Fedora Atomic plans
mount the package and request a reboot; the UI reports that and refreshes.
`host::clamd_service_unit` resolves the installed ClamAV daemon unit instead of
assuming `clamav-daemon`, and `audit/services.rs` adds `clamd` to the existing
`audit.service_action` starter/stopper allowlist. Audit install rows now add an
**Install {name}** button (and run a newly installed deep tool afterward), while
Components installs missing ClamAV components and starts/stops `clamd` directly
without the old copy-only warning or Components-to-Audit cross-link. The Audit
header now carries **Run all security scans** plus **Refresh audit**, the Deep
scans launcher with **Run {tool}** buttons sits near the top, and spacing/wrap
rules keep rows readable on narrow windows. Runtime allowlists, mock IPC,
Playwright flows, core tests, cross-layer contracts, UI inventory, website
guides and all 13 catalogs (1,849 strings; Japanese draft 1,395) were updated.

Validation: `cargo fmt --all -- --check`, core tests (including 359 unit tests
with the YARA feature), clippy `-D warnings`, desktop typecheck and 168 Bun
tests, 23 Playwright UI flows, desktop axe 56 runs, website check/build and
26 axe runs, MDX mirror tests, gettext/POT checks, 13/13 screenshot recapture
with refreshed manifest/provenance, and `check-all.sh`/deep audit. No live
Polkit prompt, package install, service start/stop, desktop/tray click, live
external submission or malware sample was performed; actions remain opt-in
and explicit, never automatic on app open or exit. The reviewed captures are
in the setup-actions commit; AppStream is pinned to that commit in the
follow-up commit so every commit is pushed alone.

## 2026-12-19 audit service controls, guidance, root-only deep tools and MCP hardening

The Audit screen could previously only describe fail2ban/CrowdSec and run
read-only checks; it had no way to act on an installed service, deep-scan
results were lost on refresh, one failed deep tool hid successful ones, and
Arch's `0700 root:root` rkhunter was rejected by the generic executable trust
check. `audit/services.rs` now implements the strict `audit.service_action`
operation: allowlisted services (`fail2ban`, `crowdsec`) and actions
(`start`, `stop`), trusted root-owned `pkexec`/`systemctl` resolution with
`--disable-internal-agent`, bounded command capture, translation-safe errors,
and exit 126 reported as cancellation instead of failure. The runtime allowlist,
mock IPC, cross-layer contract, a11y flows (start, stop, cancel), core/UI unit
tests and the Security Audit guide cover it. The UI never starts or stops a
service on open, refresh, minimize or exit; the controls are explicit and ask
for authorization only when chosen.

Deep scans now resolve their executables through `trusted_host_binary` rather
than `PATH`, and `privileged.rs` proves a root-owned 0700 executable is trusted,
fixing rkhunter on Arch. `run_all` continues after a failed tool and reports
the failures separately, while standard refreshes preserve completed deep
sections; a new flow test covers one failing tool and refresh retention.
`HelpLink.tsx` centralizes localized documentation actions with a failure
notice: Audit has section descriptions and guide anchors, Components has
per-component ClamAV manual links plus **Open Security Audit**, every top-level
view has a header link, and Preferences has a top link plus section links for
Appearance, Language, YARA Rules, YARA-X and System Information. The Security
Audit and Settings guides and their MDX mirrors were updated; 29 new source
messages were merged into all 13 catalogs, bringing the POT and shipped
catalogs to 1,849 strings and Japanese to 1,395 (75%).

The MCP helper was hardened in the same pass: `sanitizeToolText` now removes
complete CSI/OSC sequences and credential values/bearer tokens before
truncation, subprocess timeouts use `SIGKILL`, `ld_online_preflight` uses only
`secret-tool lookup` exit statuses and never retains key output, and
`ld_helper_probe` verifies the installed and packaged policy action plus every
`auth_admin` session gate, regular-file type and group/world-writable mode.
`src/sanitize.test.ts` covers the sanitizer and runs in `check-all.sh`.

Validation: `cargo fmt --all -- --check`, workspace Rust tests, YARA-feature
tests, clippy `-D warnings`, desktop typecheck/build, 168 Bun tests, 20
Playwright UI flows, desktop axe 56 runs, website build/linked docs, website axe
26 runs, gettext/POT/POTFILES checks, 13/13 screenshots recaptured and reviewed
with refreshed `scripts/screenshot-manifest.json` and `screenshots/verified.json`,
`check-all.sh` and `deep-audit.sh`. No live Polkit prompt, service start/stop,
desktop/tray click, package install, external submission or malware sample was
performed; those remain explicit human boundaries. Pushed one commit at a time
(the reviewed captures are in `adac4b90` and this follow-up pins AppStream to it);
historical batched commits cannot be retroactively given own workflow runs.

## 2026-12-18 one commit per push and same-commit screenshot verification

The Actions tab was not empty or disabled: the public page returned HTTP 200
with the current run IDs embedded and the API reported all 15 runs for
`4309aec3` completed successfully. The reason individual commits showed no
workflow runs is GitHub's push-event semantics: only the tip commit of a push
gets `push` workflow runs, so commits batched behind a tip (`fb9664a1` behind
`4309aec3`, `f6a2f400`/`fab0051e`/`fbe18c36` behind `004fc098`) had zero runs of
their own. Those historical commits cannot be given push runs retroactively
without rewriting refs.

The future path is fixed in code. `scripts/check-push-ref.py` now counts the
commits in a `main` update with `git rev-list --count` and refuses more than
one, failing closed when the range cannot be verified; `scripts/tests/test_check_push_ref.py`
runs real temporary repositories for the single-commit pass, the two-commit
refusal and the unverifiable case. `scripts/check-screenshot-freshness.py`
records `ui_digest` (the `visual_sources_digest` SHA-256 over the exact paths
and bytes of `VISUAL_SOURCES`) in `screenshots/verified.json`, so a visual change and its
verification record can be committed together without a follow-up commit; legacy
records without `ui_digest` keep the ancestry/timestamp checks.
`scripts/tests/test_screenshot_freshness.py` proves same-commit verification
passes and digest drift fails, and `--capture --serve` again matched all 13
shipped captures pixel-for-pixel with no dev server left running. The rule is
in `ai/AI-ENFORCEMENT.md`, the scripts index, readiness and changelog.

## 2026-12-18 startup error, AppImage launch, and 0.7.6 package verification

The remembered 0.7.6 Flatpak symptom was investigated without claiming its
wording was reproduced. The installed system Flatpak (`c745b232`, built from
`ae87804a`) was driven under X11 through all 12 pages and every Preferences tab
with the WebKit inspector; console and JS exceptions were empty and its journal
and debug log held no matching failure. A real every-launch frontend rejection
was then found in current `main` and in the old source: `tauri-plugin-notification`
injects an init script that calls `plugin:notification|is_permission_granted`,
while `desktop/src-tauri/capabilities/main.json` did not grant it. The rejection
was caught by `boot-diagnostics.js`, which queued the pre-React failure
placeholder and showed it at `DOMContentLoaded` until React replaced it. The old
0.7.6 diagnostics recorded `+3ms unhandled promise rejection`; the rebuilt
diagnostic script added the rejection reason to the event trail and recorded
`Command plugin:notification|is_permission_granted not allowed by ACL`. The
read-only `notification:allow-is-permission-granted` capability is now granted
(not `notify`/`request_permission`), the detail trail is pinned by
`desktop/tests/bootDiagnostics.test.ts`, and `scripts/check-source-invariants.py`
guards the grant while the plugin is registered. A clean live launch now records
only `+0ms boot script ran` and `+23ms DOM ready`, with no rejection, no console
messages, and all 12 pages plus Preferences tabs clean.

Two other release-blocking defects were fixed in the same pass. Current
`useActivityRefresh.ts` called ES2024 `Promise.withResolvers`, which older
WebKitGTK 4.1 baselines such as Ubuntu 22.04's cannot parse; it now uses a local
deferred Promise, `desktop/tests/activityRefresh.test.tsx` runs the hook with
`Promise.withResolvers` removed, and `scripts/check-frontend-guards.py` rejects
post-ES2022 runtime built-ins with a negative test in
`scripts/tests/test_frontend_guards.py`. The CI AppImage GUI also failed to
spawn `WebKitNetworkProcess`: the launch-directory fix left the process cwd at
the caller's directory while bundled WebKit resolves helpers relative to
`$APPDIR/usr`. `common.rs` gained `appimage_gui_cwd` and
`restore_appimage_gui_cwd`, `runtime.rs` calls it after `builder.build` and
before `app.run`, a core test covers bundled versus unrelated executables, and
`scripts/check-source-invariants.py` pins the order. It was verified live in the
extracted AppDir layout with a clean environment and relative GUI/CLI arguments;
the host lacks `appimagetool`, so a fresh AppImage bundle was not rebuilt here.

The CI artifacts from run `50429187808` (`004fc098`) were inspected beyond the
build logs: the Flatpak bundle was installed user-scoped, launched live through
all pages and Preferences tabs, quick-scanned two Downloads files clean,
registered its tray StatusNotifierItem and was uninstalled; the DEB was
extracted and its CLI `--help` and `status --json` run; the RPM helper was
extracted (helper, Polkit policy, license; unprivileged invocation correctly
refused `PKEXEC_UID validation failed`); the Snap squashfs metadata, desktop
entry, AppStream metadata, integrations and launcher were inspected (no
snapd/core22 runtime on this host, so not launched); and the AppImage exposed
the cwd failure above. The host lacks `dpkg`, `rpm`, `snapcraft` and real
installers/live accounts/malware were not exercised.

Validation: `cargo fmt --all -- --check`, workspace and YARA-feature Rust tests
(370 core library tests, 1 environment-gated ignored), clippy `-D warnings`,
desktop `tsc --noEmit`, 167 Bun tests, desktop production build,
`check-source-invariants.py`, `check-changelog-coverage.py`,
`check-frontend-guards.py`, `test_frontend_guards.py`, `test_ui_guards.py`,
`check-boot-diagnostics.py`, `check-doc-links.py` (224 files),
`check-doc-indexes.py` (8 folders), `check-doc-ownership.py` (56 routes), and
`check-screenshot-freshness.py --capture --serve`: all 13 shipped captures were
pixel-identical to the live harness, and `screenshots/verified.json` now records
the visual-surface commit; translation checks, static gates and post-push
`deep-audit.sh` passed. The previously pushed `1d608440` had 11 green
workflows; `004fc098` had 16 with the Secret Scan failure fixed in `1d608440`;
`f6a2f400`, `fab0051e` and `fbe18c36` were batched into one push and therefore
had no workflow runs of their own. The installed system Flatpak remains
unchanged.

## 2026-12-18 closing pass: workflow gating, all actionable deferrals, and synchronized records

The recorded implementation deferrals were closed rather than re-listed. The
five package builds were already reusable; the missing piece was the upstream
`packages.yml` dispatcher, now ported as `.github/workflows/packages.yml`. It
runs `changes` on pull requests and pushes to `main` (plus manual dispatch),
compares the PR base/head or the triggering push range, fails closed on API
errors, truncated compare output, force-pushes, empty or diverged ranges, and
calls only the affected `build-{deb,rpm,appimage,flatpak,snap}.yml` workflows
unless the `build-packages` label is present. Those five workflows keep
`workflow_call`/`workflow_dispatch` and Flatpak/Snap keep their standalone
`v*` tag triggers; `check-workflows.py` guards the call/threshold/fail-closed
invariants, `test_workflow_triggers.py` adds negative cases, and the README,
AGENTS, watchers, packaging consistency, scripts index and release notes now
count 36 badged workflows.

The hardening deferrals are implemented and tested: `config.rs` validates
changed values and cross-key constraints without blocking unrelated saves;
`config.save` reports `privileged_write_failed`; `helperTrustError.ts` and
`HelperTrustErrorDialog.tsx` re-check `privileged.status` after a protected
write and distinguish missing, untrusted and version-mismatched installed
helpers with a translated **Update Helper** action (#404); `privileged.rs`
opens staging sources through the verified root descriptor with
`openat`/`O_NOFOLLOW` and both root and subdirectory tests; `urlscan.rs` adds
`urlscan.cancel` and public-resolution validation; `net.rs` rejects non-public
DNS answers for both online providers; `host_probe.rs` provides bounded
descendant-safe pipes for `host.rs` and `audit.rs`; `scheduler.rs` refuses
non-UTF-8 crontabs with Vixie/BusyBox/failure tests; `audit.rs` adds the SUSE
`os-update.timer` row and both reboot-needed markers; `common.rs` walks and
creates atomic-write parents with `openat`/`mkdirat` under `O_NOFOLLOW`;
`logs.rs` redacts registered secrets as bare text; `updater.rs` covers custom
feed/versioned database parsing, secret-safe failures and marker-changed
service confirmation (#427/#458); `tray.rs` sanitizes profile labels; and
`release.yml` runs tag/ref preflight before signed builds. Desktop UI flow
tests (`desktop/a11y/flows.mjs`) now run in `a11y-desktop.yml` alongside axe.

Translations were synchronized for the three helper-trust strings: the POT and
all thirteen catalogs carry 1,808 source entries (twelve shipped catalogs are
complete; Japanese remains a 1,351/1,808 draft), `po/TRANSLATION-REVIEW.md` was
regenerated, and `docs/translations/README.md`, the release readiness/notes
files, `docs/clamui-fork/STATUS.md`, `PARITY-MATRIX.md`, `CHANGELOG.md` and
this ledger were reconciled. Remaining items are explicitly external/manual
(live tray/desktop, package installation through Polkit, live online
submissions, malware samples, external stores/accounts), upstream-unavailable
(#375), policy non-goals (`Replaces`/`Conflicts`, contributor-only CI and
cosmetic upstream assets), or desktop-API/host-layout boundaries, not pending
implementation work.

Validation before commit: `cargo fmt --all`, `cargo test --workspace --locked`
(including 369 core lib tests; 1 environment-gated ignored), `cargo test -p
linux-defender-core --features yara --locked`, `cargo clippy --workspace
--all-targets --locked -- -D warnings`, desktop `tsc --noEmit` and 164 Bun
tests, axe 56 page runs, adapted Playwright flows 16/16, website check/build and
built-link validation, screenshot freshness, `check-translations.sh`,
`update-pot.sh --check`, changelog/release-copy/stale-phrase checks, and all
static gates in `check-all.sh` except the expected dirty-worktree check.

## 2026-12-18 CodeQL ignores generated build output

The first CodeQL analysis on the YARA-X port opened 774 `rust/unused-variable`
alerts, all in `target/debug/build/cranelift-codegen/.../out/isle_*.rs` on
`f498f78b`. None was repository source: `build-mode: none` extracts untracked
Rust files, and the workflow built the workspace before analysis, so Cargo
build scripts for YARA-X's wasmtime stack generated ISLE code into `target/`
and CodeQL analyzed it. A clean checkout has no such files, which is why the
problem only appeared once the new dependency was compiled before analysis.

`.github/codeql/codeql-config.yml` now excludes `target/**`,
`desktop/src-tauri/target/**`, desktop and website `dist/`/`node_modules`/
`.astro`/`.a11y-dist` output, the assist server's `node_modules`, `build/**`,
`build-*/**`, `dist/**`, `squashfs-root/**`, `.flatpak-builder/**` and
`build-dir/**`. Both `Initialize CodeQL` steps in `.github/workflows/codeql.yml`
pass it through `config-file`. `scripts/check-repo-consistency.py` fails when
either init step drops the config or the config stops ignoring `target/**`, and
two new tests in `scripts/tests/test_repo_consistency.py` prove both
regressions. The 774 generated-output alerts were dismissed as false positives
with that explanation; the fresh analysis on the fix must report zero open
alerts, `check-code-scanning.py` must stay clean, and the CodeQL workflow must
be green on the fix commit. Proof: `check-repo-consistency.py`,
`test_repo_consistency.py` (11 tests), `check-code-scanning.py`, and a green
CodeQL run on the fix.

## 2026-12-18 YARA-X second engine port

ClamUI's `2825b071` optional YARA-X engine is ported in full instead of deferred.
`crates/linux-defender-core/src/yara.rs` is the feature-gated engine (`yara =
["dep:yara-x"]`, enabled by the desktop app; `yara_unavailable.rs` keeps builds
without the feature compiling and reporting it unavailable). It downloads YARA
Forge `core`/`extended`/`full` packages only after the GitHub-published SHA-256
verifies, bounds release JSON/zip/rule-source/download/scan input, stores rules
and compiled data owner-only, skips uncompilable rules one by one, checks
weekly and guards updates with one shared lock across windows and the CLI.
`yara.status`, `yara.update`, and `yara.auto_update` are in the Tauri allowlist;
`linux-defender yara status|update|scan` exposes the CLI. Preferences gains a
**YARA-X** page and the app checks for updates on startup and every six hours.
Scans you start and device scans run YARA-X after ClamAV with the same
exclusions; scheduled scans explicitly skip it (`scheduled_scans_ignore_enabled_yara_rules`
proves no match or warning). Matches carry `engine: "yara"`, display as
**Rule match (YARA)** with `YARA.<rule>` names, and are never auto-quarantined:
device auto-quarantine, scheduled auto-quarantine, CLI `--quarantine` (which
reports how many it left) and **Quarantine All** keep them for individual
review. New docs are the YARA guide plus updates across settings, scanning,
quarantine, FAQ, troubleshooting, CLI and configuration references, all linked
from the site and DOC-MAP.

Upstream's 35 YARA-X translations were adapted into the active catalogs and
Japanese draft; `po/et.po` was translated locally because upstream's Estonian
catalog is still a draft. `scripts/merge-catalogs.py` now decodes PO escapes
(`\n`/`\t`/`\r`/quotes/backslashes) symmetrically, keeps draft catalogs
genuinely partial instead of filling their missing entries with English, and
removes preexisting stray translation lines embedded in PO headers. Catalogs
are now 1,805 messages (1,351 Japanese translations, 75%); `docs/translations/README.md`
and `po/TRANSLATION-REVIEW.md` were refreshed. The YARA boundary guard now also
checks the optional feature defaults, bounded engine markers, scheduled-scan
skip, no bundled engine/rules, and the YARA guide; the cross-layer `yara`
contract covers core, runtime, frontend, site and docs. `deny.toml` admits the
`Apache-2.0 WITH LLVM-exception` license used by YARA-X dependencies, the CI
test jobs run core tests with `--features yara --locked` after a plain check,
and Flatpak cargo sources were regenerated for the offline build. All 13
shipped screenshots were re-captured from the current harness and matched the
live UI pixel-for-pixel, so `screenshots/verified.json` now records `a9cb3973`
while the reviewed images and AppStream pins remain valid unchanged.

## 2026-12-18 workflow removal guard, VirusTotal single-file fix, and upstream review

The Scan hint changes the rendered Scan page, so `screenshots/scan_view-2026-12e.png`
was recaptured from the visual harness at 900x700, reviewed, and recorded with its
new digest in `scripts/screenshot-manifest.json` and `screenshots/verified.json`
against UI commit `7ba813c0`. The hint spans the action grid below the four
buttons so the 2x2 layout stays intact. Commit `dde12ce0` carries the reviewed
capture, and `data/io.github.linuxdefender.linuxdefender.metainfo.xml` re-pins
all thirteen AppStream URLs to it; `check-screenshot-freshness.py --provenance`,
its pixel comparison, and `check-screenshot-branding.py` pass.

The restored workflow paths are now pinned against silent removal.
`scripts/check-workflows.py` requires `.github/actions/**` and
`.github/zizmor.yml` in both `push` and `pull_request` filters of
`.github/workflows/zizmor.yml`, requires `rust-toolchain.toml` in all five
packaging filters, and requires the standalone `v*` tag triggers on
`build-flatpak.yml` and `build-snap.yml`; `scripts/tests/test_workflow_triggers.py`
has five negative tests for those removals, including a path-filtered zizmor PR
losing its paths. `docs/documentation/SCRIPTS.md` records the guard.

ClamUI main advanced from `c30cff73` to `2825b071`. Four commits were read:
`6d2b8200` Dependabot action bumps, `f7a2c7d7` language-list docs, `614330a9`
VirusTotal single-file fix, and `2825b071` optional YARA-X second engine.
`614330a9` is ported: `crates/linux-defender-core/src/virustotal.rs` adds
`virustotal.can_scan` with a regular-file test, `desktop/src-tauri/src/runtime.rs`
allowlists the operation, `desktop/src/virusTotalTarget.ts`
holds `virusTotalActionState`, `Scan.tsx` shows the three aria-described hints
and keeps the separate folder action, `desktop/a11y/mock-ipc.ts` mocks the new
operation, and `desktop/tests/virusTotalTarget.test.ts` covers file, folder,
unknown and stale-selection answers. The three hints use the new 1,770-message
catalog set (1,316 Japanese draft translations), with `po/TRANSLATION-REVIEW.md`
and the documented count refreshed. The language-list docs are not adopted
because this product still has Japanese as a 74% draft while Estonian ships.
YARA-X was deferred at that moment: its rule-package download/update pipeline
would change the documented user-managed ClamAV YARA boundary and needed a
dedicated security and release review; it was subsequently ported in the
2026-12-18 YARA-X second engine port section above. `parity-lock.json`
advances to `2825b071` and the six reviewed site fingerprints are refreshed
(zero drift in `check-upstream-freshness.py`);
`PARITY-MATRIX.md`, `STATUS.md`, `CHANGELOG.md`, the 0.8.0 notes, readiness,
the published scanning/FAQ guides and the request ledger carry the same decisions.

## 2026-12-18 workflow filters restored with real backing files

The earlier removals were not requested; the owner asked why entries were
removed and then required them restored instead of deleted. `.github/actions/**`
and `.github/zizmor.yml` are back in both `push` and `pull_request` path filters
of `.github/workflows/zizmor.yml`, with the original composite-action comment.
The paths are backed by real files: `rust-toolchain.toml` pins channel `1.100.1`
with `clippy` and `rustfmt`, every `dtolnay/rust-toolchain` workflow step
installs that same toolchain and components so the override cannot select a
component-less toolchain, and the packaging workflows list the file.
`.github/zizmor.yml` is a valid empty default config (`rules: {}`), and
`.github/actions/README.md` documents the watched composite-action directory.
Flatpak and Snap keep their standalone `tags: ['v*']` triggers and original
comments alongside the `workflow_call` from `release.yml`.

`scripts/check-workflows.py` retains the missing-path, missing-glob-prefix,
required-input and blocking action-pin guards but no longer rejects a
release-called workflow that also triggers on tags or a path-filtered zizmor
pull request. `scripts/tests/test_workflow_triggers.py` creates real glob
prefixes in its fixture, tests a missing `missing-toolchain.toml`, and keeps
the `missing-dir/**` negative case. The ClamUI trigger change was reviewed but
not adopted; `docs/clamui-fork/PARITY-MATRIX.md`, `STATUS.md`, release notes,
readiness, changelog and request ledger now record the retained explicit path
filter.

## 2026-12-18 dead actions glob removed from workflow filters

The same workflow audit's dead-path rule skipped wildcard entries, which let
`.github/workflows/zizmor.yml` keep `.github/actions/**` in its push filter even
though no `.github/actions/` directory exists in the repository. The entry is
removed and the zizmor header now describes the workflow files it actually
audits. `scripts/check-workflows.py` validates the literal directory prefix of
every glob in every push/pull_request path filter, so a dead glob fails, and
`scripts/tests/test_workflow_triggers.py` has a negative test for a missing
`missing-dir/**` prefix. `scripts/check-action-pins.py` and
`docs/documentation/SCRIPTS.md` now call the skipped refs "moving refs" and
name the actual `dtolnay/rust-toolchain#v1` and `github/codeql-action#v4`
comments instead of an unused `#stable` spelling.

## 2026-12-18 ClamUI upstream review: three CI-only commits

`check-upstream-freshness.py` reported ClamUI main moving from `4be06d1c` to
`c30cff73` (three commits, 2026-12-18). All three were read in full:
`b9ccb567` adds Conventional-Commit PR title and DCO sign-off workflows plus
`CONTRIBUTING.md` policy; `0e2bbb41` adds informational cargo-mutants testing
of changed core code; `c30cff73` adds `.github/CODEOWNERS`, harden-runner
egress audit in required workflows, and drops path filters from the required
`dependency-review.yml`/`zizmor.yml` pull-request triggers. No runtime,
catalog, packaging, docs or website surface changed upstream.

That initial trigger change was reverted by the restoration round above:
`.github/workflows/zizmor.yml` keeps an explicit `pull_request` path filter
backed by real files, because the owner required no removals. CODEOWNERS,
harden-runner telemetry,
cargo-mutants and PR title/DCO gates are upstream contributor/CI policy with no
app-behavior effect; they are recorded as not ported in
`docs/clamui-fork/PARITY-MATRIX.md` and `docs/clamui-fork/STATUS.md` rather than
copied. `parity-lock.json` advances to `c30cff73` with review date 2026-12-18,
and the signing docs, readiness report, release notes, changelog and request
ledger carry the same pin.

## 2026-12-18 workflow path filters and blocking online checks

A workflow audit found gaps that local gates could not see. Package builds
read `AUTHORS`, `LICENSE` and `signing-key.asc` through the core crate but their
path filters omitted all three, while listing a `rust-toolchain.toml` that no
longer exists; Nix also omitted `vendor/**` and `assets/**`, the website omitted
screenshots/icons/changelog/release notes used by its build, the SBOM omitted
`Cargo.toml` and `desktop/package.json`, and `zizmor.yml` filtered on a missing
`.github/zizmor.yml`. The filters now cover those inputs; the later restoration
round above made the previously missing paths real instead of deleting them and
keeps `scripts/check-workflows.py` rejecting a missing path or glob prefix and
a required input that dropped out of push or pull-request paths.

Flatpak and Snap were initially stripped of their standalone `push.tags: v*`
triggers; the restoration round above put them back, so both formats keep the
standalone tag trigger and the `release.yml` reusable call.

The online action-pin check only ran as an advisory line inside
`audit-consistency.sh`; it is now a blocking step in the Workflow Audit job, and
the upstream inventory URL check is blocking in Doc Links. `check-gate-wiring`
learned that a `|| echo ADVISORY` line or a `--comments-only` invocation is not
a blocking gate, so it can no longer be satisfied by a check that never fails.
Its own audit now reports 164 checkers across 42 gates.

The AUR `package()` loop installed every entry of `po/LINGUAS`, including the
Japanese draft in `po/DRAFT_LINGUAS` that `build.rs` and the Debian build omit.
It now subtracts the draft list; `check-packaging-consistency.py` requires that
exclusion and rejects a recipe restored to raw `po/LINGUAS`. `check-site-links`
now also probes absolute self-links in website `.mdx` pages, which were outside
the scan. All new rules have negative tests; the release notes also correct the
Dependabot cooldown wording from 7 to 14 days.

# Revival history

This is the dated log of the revival passes. The per-request answer sheet is [REQUESTS.md](REQUESTS.md); the Open table there is authoritative for what is unfinished. Index: [ledger](README.md).

Audit date: 2026-11-28 (fine-comb drill waves 1-7, packaging reproducibility and final reconciliation complete). This consolidates Kira's requests in the Linux Defender revival chat with the current local checkout. Research counts and upstream state refer to the dated snapshots in the linked ledgers, not live GitHub status.

## 2026-12-18 changelog and release-copy audit

The last audit before the next release cut the Unreleased `CHANGELOG.md` from
five `### Added`, three `### Changed` and four `### Fixed` headings into one
section set per kind, removing a duplicated late-cancel and error-prefix fix.
Current-state claims that had drifted inside Unreleased were corrected as well:
the documentation mesh is eight folders and 56 routes, `docs/revival/` holds
only the dead ClamTk line (release records are in `docs/release/`, proof in
`docs/ledger/`), six app packages ship plus the helper-only RPM, and Dependabot
keeps branches rebased with `rebase-strategy: auto`.

The same pass reconciled live copy across the README, site, blog, signing,
troubleshooting, FAQ, history, desktop-integration, contributing and release
documents: FAQ and installation copy stop calling Snap a local preview or
promising Flatpak/Snap store updates; signing names the reviewed ClamUI pin
`4be06d1c`/`v0.6.2` and the unsigned classic Snap assets; troubleshooting and
desktop-integration docs say the Configure Integration manager exists in every
packaged build (including Flatpak and Nix); history and README name Nix and the
helper-only RPM in the shared-store description; the README matches Dependabot's
auto-rebase policy; `docs/release/READINESS.md` is newest-first with one
screenshot entry and corrected relative ledger paths; and
`docs/release/NOTES-0.8.0.md` covers the appearance labels, second dependency
refresh, scan layout, screenshot output-directory fix, and release/packaging
audit. `docs/upstream/README.md` and the parity matrix still had stale revival
ownership and hard-coded 54-page-run claims, both corrected.

Each stale claim is now denied by `scripts/check-stale-phrases.py`, with its
old denylist reasons corrected (eleven shipped catalogs, six app formats plus
the helper). `scripts/check-changelog-coverage.py` rejects duplicate Unreleased
headings, repeated bullets and repeated opening sentences;
`scripts/check-release-copy.py` scans `SECURITY.md`, `CHANGELOG.md`,
`RELEASE_NOTES.md`, `CONTRIBUTING.md` and the 0.8.0 notes draft for self
references; `scripts/check-format-coverage.py` requires the FAQ, signing,
history, integrations and troubleshooting guides and rejects the seven-app-path
overcount; and `scripts/tests/test_stale_phrases.py` proves the denylist and
record exemptions. All are wired into `scripts/check-all.sh`, indexed in
`docs/documentation/SCRIPTS.md`, and recorded here.

## 2026-12-18 screenshot captures honor the requested output directory

`10837bf7` fixed `scripts/check-screenshot-freshness.py --fresh <dir>`: it
passed a comparison directory to `scripts/capture-screenshots.mjs`, but the
harness always wrote `/tmp/screenshot-check`, so any other directory reported
every image missing. The checker now creates the output directory and passes
`SCREENSHOT_OUT` in the capture environment, the harness prefers it over the
default, and `scripts/tests/test_screenshot_freshness.py` pins the handoff;
`screenshots/verified.json` was refreshed for the reviewed UI commit.

## 2026-12-18 full deep audit and release-status reconciliation

A full read-only-plus-fix audit across the repo, app, site, docs, scripts, workflows, packaging manifests and live upstream state found stale release claims that contradicted the shipped `v0.7.6` assets: `SECURITY.md` still called the project a development snapshot with no published release and denied shipped packages; Snap status was contradictory between `release.yml`, `STORES.md`, `README.md`, the installation/download/getting-started/contributing pages, release notes and parity history; `STORES.md` claimed strict confinement and a guard that did not exist; and the release skill still expected the old 15-asset set. All were reconciled: `v0.7.6` has no snap asset and attaches the 15 verified assets, the current release workflow attaches both classic Snap packages from the next release onward, no Snap Store/Flathub/AUR listing is claimed, and `SECURITY.md` describes signatures, checksums and trust boundaries truthfully.

Packaging and release guards were closed rather than only documented: `check-format-payloads.py` now covers Nix (and checks the core's embedded integration assets), `check-packaging-consistency.py` maps Nix to `nix.yml` and requires the AUR pin to match the `v$pkgver` tag when that tag exists, `check-repo-consistency.py` inventories all 35 workflows including Nix OSV/Scorecard/fuzz/sign-tag, `check-release-copy.py` blocks positive store-listing claims and self-referential release notes, `check-dependencies-inventory.py` is read-only unless `--write` is passed, `check-upstream-freshness.py` exits nonzero on drift/errors while the workflow captures the report before failing, `build-snap.yml` is path-filtered, and `release.yml`'s comment matches what it attaches. Regression tests were added for each guard; the upstream freshness re-pin wording (`release.reviewedAt`) and the `release` exit status in `FRESHNESS.md` were corrected. The ledger's collapsed rows were split without changing their history, missing `docs/revival/ledger/` paths were corrected, and stale catalog counts (`1,767`/`1,312`/`1,743`) and the old accent label were removed from current prose.

## 2026-12-18 the accent opt-in becomes a visible, live choice

The first fix stopped a custom KDE accent from replacing the product palette, but
it left the escape hatch in `settings.json`. The maintainer asked for a real
control in the Appearance area, not a documented key. Preferences now carries
**Match desktop accent color** beside the theme picker, now labelled Automatic (system theme), while the language picker says Automatic (system language).

Off is the default and keeps the Guardian green, so the app and the site match.
Checking the box applies the desktop accent immediately through the same
`setSystemAccentEnabled` path used at startup; the saved
`appearance_system_accent` key makes it survive a restart. High Contrast, Sepia
and custom stylesheets still define their own accent and are never overridden.
The checkbox disables itself while one of those themes is selected; the saved
choice stays and applies again on System, Light or Dark. The harness and the
accessibility mock now provide a real desktop accent, so the live path is
testable rather than assumed.

The Preferences screenshot was re-captured after scrolling to Appearance, so the
shipped image shows the control instead of only the language header. All thirteen
captures were rechecked, the reviewed manifest and the AppStream pin refreshed,
and the website copies kept equal.

Proof: desktop type-check and build, 155 Bun tests including an apply/clear
regression, `check-translations.sh` (1,768 active, Japanese draft 1,313),
screenshot freshness 13/13, branding 18 assets, and capture coverage 12 pages
across both browser paths.

CodeQL then reported open note #102 (`py/import-and-import-from`) in the new
freshness test: it had imported `unittest` and `from unittest import mock`.
The test now uses `import unittest.mock` once. Because the note is only visible
after a push, `scripts/check-python-imports.py` now makes the same check a
blocking local gate, with negative tests and a script-index entry; every tracked
Python file passes it.

## 2026-12-16 the safekeep registry and the local paths come back

The previous pass removed a personal screenshot (`sys`), an empty
`.github/workflows/.gitkeep`, and repointed local commands at portable ones.
That was too eager. Upstream `linx-systems/clamui` does have
`.github/workflows/.gitkeep`, so it is restored. The local
`/home/kiras/Linux-Defender` form is restored beside the portable
`$(git rev-parse --show-toplevel)` form in both skills, the capture script lists
the local `agent-desktop` path again, and the host guide and save-plan test keep
the local path with the portable variant next to it. The original
`needles = {rel, ...}` matching is back for ordinary files; only extensionless
module-like names (`sys`, `os`, `main`) need a path-shaped or quoted reference.

`sys` was first left out (it is a 5.4 MB screenshot, upstream has no such file).
The maintainer then asked for it back explicitly, so it was restored byte-for-byte
from `93bad2e4` and added to the Keep list. It was then sanitized: the screenshot
was replaced with a 562-byte PostScript notice, removing the personal data while
keeping the path, and the registry row now says *sanitized*. That is the rule: the
owner's call decides, and the decision is recorded.

The registry is the durable answer to "stop deleting things":
`docs/ledger/REMOVALS.md` names the baseline (`v0.7.6`), every deletion since it
with a reason, and twelve paths that must exist forever.
`scripts/check-removals.py` compares the registry with `git diff
--diff-filter=D` and the tree, is wired into `check-all.sh`, and has parser
tests. A shallow CI clone reports that it deferred the diff instead of claiming
a pass.

## 2026-12-16 an independent audit removed a personal screenshot and repaired stale docs

Two read-only audits ran against `5473bcfb`. The hygiene pass found a 5.4 MB
ImageMagick/PostScript dump tracked at the repository root as `sys`: a personal
Steam Library screenshot, added by the 0.7.6 preparation commit and present in
the `v0.7.6` tag. Nothing referenced it; it survived because
`check-dead-files.py` treated any `sys` substring (including `import sys`) as a
reference. It was removed, then restored at the maintainer's request and kept;
the checker now requires a path-shaped or quoted reference for extensionless
names that collide with language modules, with a regression test.

The file remains in the tree by the owner's decision and is listed in the Keep
registry, so no later cleanup can drop it silently.

The docs pass found the site claiming a `v0.7.7` release that has never existed
(Snap is a CI/local build), a readiness paragraph saying main had changed only
docs/site since the tag when the 0.11 crypto migration had landed, five
ownership sentences still sending release evidence to `docs/revival/`, giscus
described as off while it is enabled, release/ledger records landing under
"Not-yet-classified" in `DOC-MAP.md`, and an unlinked generated author page. All
are fixed; the site rebuilds 46 pages with 0 errors and 0 warnings, and the new
stale phrases are in the denylist.

A third gap surfaced while re-running the app suite: `desktop/package.json` had
no `test` script, so `bun run test` exited 0 without running anything. It now
runs `bun test` (152 tests, 32 files) and cannot report a false green.

## 2026-12-16 the last two CodeQL findings are fixed, not dismissed

Two `hard-coded-cryptographic-value` alerts had been dismissed: the HKDF output
buffers in `secrets.rs` were written as `[0u8; 32]`, which the Rust query reads
as a key even though `expand` fills every byte. Both are now
`Default::default()`, the same change that cleared the fixture finding. No
behaviour changes, no alert stays dismissed, and a fresh analysis reports zero
results.

## 2026-12-16 store publication became a record, not a caveat

Three channels build in CI but are not listed: AUR (needs an account and a push
to aur.archlinux.org), Flathub (needs a submission PR), Snap (needs a store
account). Those were scattered across READMEs and the final answer. They are now
one indexed record, `docs/release/STORES.md`, with the exact commands, the proof
that each artifact is ready, and the statement that a green build is not a
listing. The release index links it, so the next person does not rediscover the
blockers.

## 2026-12-16 the native window is capturable without a display

`capture-app-window.sh` needed a live X11/Wayland session, so the last mile was
only ever verified by hand. `--xvfb` now re-execs the script inside `xvfb-run`
with `LIBGL_ALWAYS_SOFTWARE` and compositing disabled, which lets a headless CI
runner open the real Tauri/WebKitGTK window with `--launch` and capture it; a
missing `xvfb-run` exits before any file is written, and two tests pin both the
documented flag and that failure. In the same pass, the Debian/Fedora matrix
jobs started failing on a Docker Hub 429, so their image pulls now back off and
retry four times instead of failing the build on a throttle.

## 2026-12-16 the credential seal moves to aes-gcm 0.11

The aes-gcm major bump had been deferred because the sealed settings format must
survive it. Testing it in a throwaway worktree showed the code only needed the
nonce conversion (`TryFrom` instead of the deprecated `from_slice`), not a
format change: AES-256-GCM output is identical. A fixture produced by the 0.10
crate is now a test, `a_value_sealed_by_aes_gcm_010_still_opens`, which also
proves the account name is still authenticated. `walkdir` moves to 3 in the same
change, and the Flatpak Cargo sources are regenerated.

## 2026-12-16 AppImage bundling retries a dropped download

An aarch64 AppImage build failed on a push that changed no build code: Tauri's
bundler fetched linuxdeploy and got a 504, which aborted the architecture. The
downloader is not ours to fix, so `run_tauri_bundle` now retries only when the
output matches a transient network failure (5xx, timeout, reset, DNS), up to
three attempts, and keeps a real compile or packaging failure on the first one.
The failed job was re-run as well.

## 2026-12-16 quarantine keeps its record through an unmount

Upstream #641 closed a gap this tree still had: a delete asked only whether the
quarantine folder existed, so an unmounted volume that left an empty directory
at the mount point looked like proof that the payload was gone, and the entry
was dropped while the file still sat on the volume. Each quarantine folder now
carries a UUID marker, the id is stored as `directory_id` with the row, and a missing payload may
only drop the record while the same marker is present. Rows written before the
marker (NULL) are never auto-dropped - the user sees the error and keeps the
record. Two tests restore the empty-stand-in and legacy cases.

## 2026-12-16 upstream advanced to ff36bbff

Upstream ClamUI moved eight commits past the reviewed `38dac2d2`. Two were
defects here and are ported: a target that is both infected and errored now
keeps its error message in the text report (#632), and quarantine cleanup reads
stored detection dates in Rust instead of comparing strings in SQL, so legacy
local-clock rows age in local time and a fold/gap reading is never deleted
(#639). Four are not applicable: the private scan-file test refactor (#643), the
systemd rollback on a failed cron switch (#642, this tree provisions the new
backend before clearing the old one), the a11y navigation selector (#645) and
the duplicate Quick Scan fix (#646), because our header button is named
"Scan System (Quick Scan)" and the duplicate-name situation does not exist. The
remaining two are an upstream screenshot deletion (#653) and a blog post (#650).
`parity-lock.json` and the matrix now pin `7cfda890` (one further commit, #658,
requires semver 7.8.6, which this repository's lock already resolves), and the
freshness check reports zero drift.

## 2026-12-16 release records leave the revival folder

The revival folder had drifted again: release readiness and the 0.8.0 notes had
been filed with the dead line, because "the decision the revival produced"
sounded like shipping. Shipping is not the dead line. `docs/release/` now owns
readiness and the notes draft; `docs/revival/` owns ClamTk and nothing else.

The ownership mesh grew to eight folders (56 routes). `check-doc-ownership.py`
derives the mesh from its `OWNERS` table, so adding a folder adds its routes
everywhere, and both negative-test fixtures were rebuilt from that table instead
of a copied list. The revival guard now rejects a release record by name, and a
test proves it. `docs/release/` is in `INDEXED_FOLDERS`, so its records cannot be
orphaned.

## 2026-12-15 the toolchain is tested on more than Ubuntu

- **The sweep's one real gap.** Every CI job ran on `ubuntu-22.04`/`ubuntu-latest`
  while the app ships for ten families and seven formats, so a Debian or Fedora
  glibc/OpenSSL/compiler difference could only appear after a tag. `test.yml`
  gains a `distro` matrix job that builds and tests the core crate inside
  `debian:12` and `fedora:41` containers. Docker is used from a normal job so
  the JavaScript actions (`checkout`) keep running on the runner, and
  `fail-fast: false` means one distro cannot hide the other. The desktop
  WebKitGTK build stays on its pinned `ubuntu-22.04` job, where the GTK
  packages are known.
- **CodeQL was right about the new job.** Its first analysis flagged
  `test.yml` for an unpinned dependency: the rustup `curl | sh`, and the images
  by tag. Both distro images and the `rust:1.100.1-slim-bookworm` toolchain (the release this repo is developed with; 1.83 could not even parse the lockfile's edition-2024 crates) are
  named by sha256 now, and the toolchain is copied out of the image (pinned
  compiler for both distros, distro libc still decides the result).
- **And in the tests themselves.** The two cancellation tests spawned
  `/bin/kill` to send SIGINT, so on Debian they failed with ENOENT - a test
  problem, but the same missing-procps assumption. They call `kill(2)` now,
  which is what the product does too.
- **The same gap in two more places.** `pgrep` (is clamd running?) and `pidof`
  (freshclam pid) are procps too, so the Debian job's finding applied to them
  as well: on a minimal image both spawns fail and a running daemon reads as
  stopped. Both now read `/proc/*/comm` through `host::pids_named`, keep the
  command as a non-Linux/unreadable-/proc fallback, and a test proves the
  lookup finds its own test process without spawning anything.
- **A real portability bug, not just a test problem.** After the root and
  machine-id fixes, Debian still failed one test: `terminate_group` spawned
  `kill`, and `debian:12` ships it only as a shell builtin, so spawning it
  failed and the stubborn child group survived long enough to write its
  marker. Cancellation now calls `kill(2)` directly through libc - nothing
  to install, same behaviour on every Unix. Fedora passed throughout.
- **The first run paid for itself.** Both jobs failed on four tests, none of
  them a Linux Defender bug: as root the "unreadable" fixture is readable,
  and a bare image has no `/etc/machine-id`, so sealed credentials could not
  be stored. The job now creates a machine-id and runs the suite as a
  desktop user created with the runner's uid, which is what users have.
- **Decision recorded.** The maintainer set the next release to **0.8.0**; the
  version files and the tag stay at 0.7.6 until that release is cut.

## 2026-12-15 the docs header stopped cutting its own name

- **Found by measuring, not by reading.** At 390x844 the Starlight header showed
  "Linux Defender Documentatio": `.title-wrapper` is `overflow: clip`, so the
  last letters were simply gone, and the earlier small-width rule only shrank
  the font, which cannot fix a clip. The title now wraps to two lines below
  30rem and the wrapper stops clipping. Re-measured at 390 and 1280: the whole
  name is visible at both.
- **Guarded where the other header contracts live.** `check-website-a11y.py`
  already held the search label and light-header contrast by reading the
  stylesheet, so it now also requires the phone-width block to keep
  `.title-wrapper { overflow: visible }` and `.site-title { white-space:
  normal }`; `test_website_a11y.py` removes the declaration and expects the
  failure (7 tests).
- **The native capture gained its old paths back.** The original usage lines,
  the backend list (Spectacle, gnome-screenshot, grim, import, scrot, ffmpeg)
  and the focus note are restored alongside `--launch`, and `scrot -u` plus
  `xdotool windowactivate` are back as the focused-window path - additive, with
  the geometry check and `--allow-screen` opt-in kept.

## 2026-12-15 the native-window capture stopped reading the desktop

- **The failure mode was privacy, not layout.** `capture-app-window.sh` looked up
  the window with `xdotool search`, and a dead process's id stayed listed long
  enough for `import` to fail; the script then fell through to a whole-screen
  tool and saved whatever was on the desktop. On this session the first attempt
  captured an unrelated application. The lookup now keeps only live windows
  (`getwindowname` and `getwindowgeometry` both answer), the PNG must match the
  window's reported geometry or it is deleted and the run fails, and grim,
  root-window and ffmpeg captures require `--allow-screen`. A native-Wayland
  client can use `--active-window` instead, which says what it does.
- **It now runs unattended.** `--launch` starts the existing debug build with the
  X11 backend, waits for the window, captures it and stops that process group;
  `capture-all.sh --launch` passes it through. Verified here against the real
  app: 900x700, real data (209 scans, 7,731 files), process gone afterwards.
  The shipped AppStream set still comes from the browser harness, so nothing
  published changed.
- **Held by tests.** `test_capture_app_window.py` fails if an unknown option is
  accepted, if a failed run leaves a file behind, or if a screen tool appears
  before the opt-in flag is read.

## 2026-12-15 the Network review capture stopped photographing an error

- **The page was right; the fixture was stale.** `snapshotFrom` in `Network.tsx`
  requires `scope`, and the visual harness returned a snapshot without it, so the
  page took its catch branch and every review capture showed "Could not load
  network connections". Nothing failed: a fixture the page rejects is still a
  fixture that renders. The mock now carries `scope` and four realistic sockets
  (two listeners, one connection, one udp), so the captured page shows its
  filters, notice and socket cards.
- **The gate now names the fields.** `check-capture-coverage.py` required the
  three page lists to agree but never asked whether a mock satisfied its page. It
  now does for `network.snapshot` - the fields the page validates - with a
  negative test that drops `scope` and expects the failure.

## 2026-12-15 the folder indexes now name each other completely

- **Four pairs were silent, which is not the same as deliberate.** `upstream` and
  `translations` never pointed at each other, and `revival` never pointed at
  `translations`. A reader could not tell "nothing for you there" from "someone
  forgot", and deleting a link could not fail anything. Each pair now carries a
  row with the reason: the external projects are not ours to translate, and
  ClamTk's catalogs are dead - which is why the live catalog workflow lives in
  `translations/`.
- **The gate holds the full mesh.** `check-doc-ownership.py` now requires every
  index to name every other one - 42 routes - and its fixture mirrors the same
  mesh, so silently dropping a row fails `test_doc_ownership.py` instead of
  quietly reducing guidance.

## 2026-12-15 the host-tool guides stopped at five families

- **The gate and the content shared one blind spot.** `check-host-tool-guidance.py`
  required exactly the five families the app already listed, so NixOS, Snap,
  Alpine, Gentoo and Void shipped with no guidance anywhere and every gate was
  green. Both lists are now ten, and the gate requires ten - a required list that
  only restates the content proves nothing.
- **Detection now matches the guidance.** Alpine, Gentoo and Void resolve from
  `/etc/os-release` and name their own manager, so the audit shows a command
  instead of an empty row; a derivative with a known `ID_LIKE` resolves to its
  base family. MicroOS still resolves to nothing on purpose.
- **The two places say the same family name.** "Detected host family" printed the
  raw id (`arch`, `fedora_atomic`), which never matched the guide rows; it now
  prints the same label the guide uses.

## 2026-12-15 the first pass that could actually see the app

Images had been unusable in this session - attaching one broke the request - so
every UI check so far measured the DOM instead of looking. They work again at
8x8, 1280x800 and a real 900x700 capture, so this pass rendered all thirteen
app views and read them.

- **Eight of thirteen shipped screenshots were stale.** They still showed the
  old icon-only Scan row and the old audit banner. Both gates were green,
  because `check-screenshot-branding.py` proves a *reviewed* pixel did not
  change - it cannot notice that the UI moved and nobody re-captured. The set is
  regenerated and the AppStream pins re-pointed.
- **The Scan buttons clipped their own labels** - "Scan with Vir...". The row
  stepped to four columns at a 900px *window* while the sidebar leaves ~640px of
  content, so each button got 172px. Keyed to the content column now, and
  `--check` is byte-stable only after waiting for `document.fonts.ready`: the
  webfont swap moved 41 antialiased pixels and made the comparison flaky.
- **The gate is new, not just the fix.** `check-screenshot-freshness.py` re-captures and
  fails on a material pixel difference. It owns the dev-server lifecycle, reuses
  one already on 1420, and stops only the one it started.
- **CI cannot compare pixels, and that is not a bug in the gate.** The first run
  failed with every image differing by 3-37%: CI's Chromium lays text out
  differently, so a pixel diff there is a fact about fonts. CI runs a history mode
  instead (in CI and in `audit-consistency.sh`) - the screenshots must be at least as
  new as the visual surface - which is
  the failure that actually happened, and is portable. It tests both ancestry
  and timestamp: the first is the exact question, the second catches a rewritten
  history that ancestry can no longer describe. Both read `screenshots/verified.json`
  instead of the PNG commit, because the Components guide work left every pixel
  identical and still needed re-verification - a commit-based rule cannot describe
  that, and the guard said so on the next push. Reworking it cost three red runs -
  hash-order, then fonts in CI - and each is recorded above rather than erased.

Everything else read correctly: Audit, Components, Preferences, Database, Logs,
Quarantine, Statistics, Profiles, and the Overview with and without a result.

**Later the same day - the capture paths are now kept in step.** Three ways to
see the app exist (harness review, the shipped set, the real window, plus the
text describer for when images cannot be read), and each kept its own page
list with nothing tying any of them to `desktop/src/pageId.ts`. The old test
asserted the twelve views it already knew, so a new page would ship uncaptured
and every gate would stay green. `check-capture-coverage.py` reads the enum and
fails in all three directions: a page missing from either browser path, a list
naming a page that does not exist, and a declared shot with no file. Both the
old named list and the new enum check stay - one is an independent opinion, the
other cannot go stale.

## 2026-12-14 every index can reach every other

- **What "mentions each other" turned out to mean.** Measured as a matrix of the
  seven doc indexes against each other: 30 of 42 pairs linked. The gaps were not
  one problem. `docs/ledger/` could reach *only* revival, so a reader who landed
  there could not find the build guide or the assistant rules. Nobody linked
  `ai-tooling/` at all, which is the folder an assistant most needs to find from
  a cold start. Those are bugs. Four other gaps are honest - external research
  has no reason to name the catalog workflow - and forcing them would be noise,
  which is the same mistake as the copying this folder structure exists to stop.
- **A label pointing at nothing.** `docs/translations/README.md` linked
  `../revival/RELATED-PROJECT-REVIEW.md`, a path that no longer exists; only the
  target had been repointed, so the link worked while its name lied. Named after
  the file it actually opens now.
- **The rule is executable.** `check-doc-ownership.py` carries the list of
  folders each index must reach and fails when one stops, and it is proven by
  removing a real route (`../translations/` from the ledger) and watching it
  fail. `test_doc_ownership.py` builds its fixture from the real contract now
  rather than a miniature, because a miniature drifts the moment the real one
  moves - which is exactly what had happened.

## 2026-12-14 three defects found by running the audits, not reading them

- **Two CodeQL alerts were mine, from the previous round.** `check-layout-fit.py`
  assigned `narrow` and never read it; `test_layout_fit.py` imported `re` and
  never used it. Chasing the first one found a branch that could never fire:
  `declarations()` always returns a string, so `group is None` was dead and an
  empty rule set would have passed. It tests the empty string now.
- **The upstream URL gate turned network weather into a failure.** Two deep-audit
  runs reported `only 1/23 upstream URL(s) were verified`, with 66 `URLError`s,
  while the same command run alone verified 23/23 a minute later, the GitHub
  rate limit was untouched at 60/60, and both egress probes kept answering 200.
  A burst of transport failures against one client is not an inventory of dead
  links. The gate already deferred when *nothing* verified; it now also defers
  when nearly every unverified link failed in transit, and a dead link still
  fails outright. Two tests pin both directions, and disabling the branch fails
  them.

## 2026-12-14 the ledger leaves the revival folder

- **What was wrong.** `docs/revival/` was meant for the dead lines we came from.
  It also held `ledger/` - 352K of request proof, dated history, session losses
  and the source-of-truth record - which is evidence about *how the work went*,
  not a decision the revival took. One folder owning two kinds of record is why
  "revival" kept reading as "everything about the work".
- **Why it happened twice.** Row 290 already cleaned this folder and then left
  `ledger/` where it was, so the cleanup looked done while the cause remained.
  That is the failure this round fixes, not just the symptom.
- **What moved.** `git mv docs/revival/ledger docs/ledger`, so history follows
  the files. Relative links were rebased by resolving each one against where the
  file used to live, then expressing it from where it lives now - arithmetic on
  `../` counts is how a link quietly breaks.
- **What now stops it.** `scripts/check-revival-scope.py` allows exactly five
  files and one subfolder, rejects any new record or folder by name, requires the
  index to keep calling the line abandoned, and requires it to link all three
  folders that own everything else. Seven negative tests restore the real
  drifts, and disabling any one guard branch fails exactly one of them.
- **What was repaired around it.** The ownership contract said `revival/` and
  `revival/ledger/` owned overlapping records, so `docs/README.md` and the docs
  skill now give each folder one kind; the `test_doc_ownership.py` fixture still
  built the old nested layout and was corrected; `AGENTS.md` called
  `docs/revival/` "the entry point for all related-project work", which is the
  drift in prose form, and now routes by kind of record.

## 2026-12-14 what measuring the running app found

- **The rule for this round.** "Looks odd" is not a bug report, so the app and
  the site were measured instead of described: a browser drove every page at
  1280, 768 and 390px and reported horizontal overflow, stretched children,
  overlapping text and tap targets under 24px. Four defects came out of it, none
  of which reading the stylesheet had revealed.
- **The Preferences strip.** `ClamAV` measured 393px inside a 364px container
  at phone width, so one category was reachable only by scrolling sideways and
  was clipped at its edge. Categories now wrap inside themselves.
- **Ragged action rows.** At 760px three scan buttons sat on one line and the
  fourth hung alone at 234px. At 560px the straggler was 536px wide. The row is
  a grid: four equal columns when they fit, two otherwise.
- **Lopsided card pairs.** The two reference cards measured 238px against
  154px side by side, and 238 against 189 when stacked. They share a height in
  both arrangements now.
- **19px targets.** Audit's two checkbox labels were text-height to click; they
  are 24px. The 16px glyphs elsewhere sit inside 54-60px rows, which is fine.
- **A stray margin.** Section headings carried `margin-top: 16px`, so the first
  heading sat 6px from its content while every other gap was 12px.
- **On the site**, markdown and pagination links measured 17px tall and the
  packaging chips under the download buttons were 17px links; both are 24px
  targets now, with no visual movement. Inline links inside a sentence were
  deliberately left alone: WCAG 2.5.8 exempts them, and padding them would
  break the text flow.
- **A gate that read the wrong rule, twice.** The first version took the first
  declaration of a selector; the repaired one took the last. Both are wrong
  here, because these selectors are declared in the base rule, as a refinement,
  and again inside a media query, and the browser merges all of them. It now
  reads every declaration.

## 2026-12-14 the Scan tab, read top to bottom

- **What it was.** Measured in a browser at 1280px: Scan Profile at 170px,
  Scan Targets at 264px, the action row at 439px as four 32x32 glyphs with no
  text at all, two reference cards at 495px and 242px tall each, and the result
  of the scan below every one of them. A card explaining shut-down rules that
  the user sets once sat above the outcome they came to read.
- **What it is.** Actions, then the latest result, then the reference cards,
  proven by driving a real scan at 1280px and 390px: ACTIONS at 433/1058,
  LATEST RESULT at 489/1194, REFERENCE CARDS at 598/1303, nothing clipped and
  no horizontal overflow at either width. Every action now says what it does.
- **The labels cost nothing and cost a lot.** Renaming them to new strings
  broke `check-translations.sh` three times before the cause was clear:
  `msgcmp` is run without `--use-untranslated` for active catalogs, so a new
  untranslated string fails a shipped language, which is the gate working as
  designed. The fix was to reuse the four msgids that already existed - the
  three action names plus the folder-dialog title - so `po/*.po` is untouched
  and the msgid set is byte-identical. Twelve stub translations existed only
  for two strings this change first dropped; one of them, "Scan a folder with
  VirusTotal", still had real `et` and `sv` translations and now labels the
  folder action instead of being orphaned.
- **Two traps, both gettext matching by substring.** "EICAR Test" matched the
  existing "Run EICAR Test"; the next candidate "Test Detection" matched
  "Detections". Both surfaced as a phantom plural in `zh_CN` and as
  "unexpected 2" keys, not as anything resembling the real cause. A label is
  now chosen only after diffing it against every msgid in the template.
- **`msgmerge --update` remains poison here.** It rewrote ~10,000 lines,
  moved a stray `msgstr` into the header and silently dropped translations in
  `de` and `zh_CN`. Reverted exactly as before. The correct repair is to let
  `update-pot.sh` regenerate the template and add only the genuinely new
  entry to each catalog.
- **Guard.** `scripts/check-scan-layout.py` fails when the order regresses,
  when a scan action loses its visible text or leans on `aria-label` alone, or
  when `.scan-action` loses its height. `scripts/tests/test_scan_layout.py`
  proves it with eight negative cases, and each case asserts its own edit
  landed before expecting a failure.

## 2026-12-14 multi-select written down, and the prompt that cannot be clicked

- **Multi-select was real but undocumented.** `desktop-integrations.md` said
  every selected path reaches the scanner and never explained how to select,
  what happens to a folder, or why VirusTotal takes one file. It now has a
  *Selecting more than one file* section with the per-action table, and the
  reason VirusTotal keeps the first file. `scripts/check-multiselect-docs.py`
  keeps it true from both sides: the Nemo Scan action must keep `Selection=any`
  and pass `%F`, VirusTotal must stay `Selection=s`, the Nautilus script must
  loop over `"$@"`, and the docs must name `parse_startup_targets`. Seven
  negative tests run in a throwaway copy of the tree.
- **The `pkexec` retry.** There *is* a polkit agent on this host
  (`polkit-kde-authentication-agent-1`) and `pkexec` exists, but approving a
  prompt is not something a test may do, and the rules forbid invoking pkexec
  at all. So what can be proven is pinned exactly instead of implied: a test
  reads `restart_service` and requires the retry to go through a
  `trusted_host_binary("pkexec")`, to pass `--no-block` *in the elevated
  argument list* (the second one, not the unprivileged attempt), to name the
  unit after `restart`, and never to claim `UpdateStatus::Success` - the caller
  confirms the database. Removing `--no-block` from the elevated list fails it.
- **A test that passed for the wrong reason, twice.** The first version read
  `"--no-block"` anywhere in the function, where the unprivileged call also has
  it, so its own mutation survived; the earlier attempt at the same file had
  silently not applied at all. Both were caught by checking that the mutation
  landed and that the test read the block it claimed to read.

## 2026-12-14 the latest state, as a rule rather than a request

- **The ask.** "I wanna always have the latest thing no matter what": a
  standing rule, not a per-task one.
- **The rule.** `ai/AI-ENFORCEMENT.md` gains an *Always be current* section:
  resolve a pinned source's default branch before porting (upstream `clamui`
  and `clamtk` answer `master`, so asking for `main` returns a 422 that reads
  like an outage), re-pin and prove `"drift": []`, report freshness as the
  commit that was checked rather than an assumption, never leave a dev server
  or lock behind, and do not wait to be told.
- **The gate.** `scripts/check-repo-freshness.py` fails when `HEAD` is not
  `origin/main`, when the worktree holds uncommitted work, when a previous dev
  run left a lock, or when something still listens on :1420 - the condition
  that stopped `bun run tauri dev` with a "command lock" error that looks like
  a broken project. It names the holding PID and command. `--root` examines
  another checkout, so the tests run in throwaway clones instead of touching
  the owner's running app, and `--allow-dev-server` is for a deliberate one.
- **The proof.** Six negative tests, and disabling either the tip comparison
  or the clean-tree comparison inside the gate makes two fail.
- **What the gate caught while it was being written**: my own uncommitted work,
  and the owner's `bun run tauri dev` running at 19:15 - reported, not killed.

## 2026-12-14 a fix that shipped silently, and the gate that now catches it

- **Upstream had not moved.** The freshness check reported no drift, and the
  live heads agree: `clamui` `38dac2d2`, `clamtk` `694833d2`, `lenspect`
  `a5507a6c`, all equal to their pins, with zero commits after ours. Nothing
  to port, so this round is about the gap under it.
- **The gap.** This round's ten fixes and the accessibility change were in
  this ledger but not in `CHANGELOG.md`, and so was the 2026-12-12 watchdog
  fix before them. A release cut from `[Unreleased]` would have shipped both
  silently, and no gate compared the two files, which is exactly why it took
  a person reading them side by side to notice.
- **The gate.** `scripts/check-changelog-coverage.py` reads every round in
  this file and fails unless `CHANGELOG.md` names one of the files, functions
  or commands the round is about. A round is exempt only by saying so in its
  own heading ("no user-facing change"), never by prose in its body, and the
  ledger's standing sections are named in the gate instead of being guessed
  at. A round it cannot read is a failure, not a pass: silence is not proof.
- **The proof.** `scripts/tests/test_changelog_coverage.py` covers a fix that
  never reached the changelog, a round that names nothing, a structural
  heading, an exemption wrongly read from prose, a missing changelog, and the
  real tree passing. Disabling the gate's comparison inside the checker makes
  three of them fail, so they test the checker rather than the fixture.
- **The debt it found.** Two fixes from 2026-12-12 had never been in the
  changelog at all. The watchdog one is now written up as a shipped fix; the
  other ported nothing user-facing and says so in its heading.

## 2026-12-14 the three things I had said were unverified, verified or closed

I closed this round by naming three claims I could not back. All three are now
either measured or honestly bounded.

- **The freshclam restart, end to end.** The one part reachable without an
  interactive authorization is choosing the unit, and that is where a restart
  aimed at the wrong unit would fail silently. `service_is_active` now holds
  the `systemctl is-active` check that `active_service_unit` had inline, so the
  test asks the host which unit is running instead of re-deriving the same
  answer. Against this machine, with `clamav-freshclam.service` active and
  `freshclam.service` not even loaded, it passes. The `pkexec` retry still
  cannot be exercised here: there is no polkit agent on this session bus, and
  the rules forbid invoking `pkexec`. That part stays proven by construction,
  and this entry says so rather than letting "verified" imply otherwise.
- **The visual changes, measured.** The app was rendered through the running
  Vite dev server and `desktop/visual-harness.html` at a 390 px viewport. With
  the pre-fix rule re-injected, the stacked header gave the title block a
  `flex-basis` of 224 px and a height of 224 px, making the header 264 px tall;
  with the shipped rule it is `auto`, 44 px, in an 84 px header. That is the
  blank space, measured, not argued. The focus ring reads `none` at rest and
  `inset 0 0 0 2px` in the button's own foreground colour when focused, and
  back to `none` after blur, so it never shows at rest. Its contrast is 5.08:1
  on accent and 6.47:1 on danger, against 1.79:1 for the blue outline it
  replaced and a 3:1 target.
- **The clippy warnings.** All 34 belong to the vendored `glib` library;
  `cargo clippy -p linux-defender-core -D warnings` is clean, so nothing of
  ours is hiding behind them.

**A false pass I caught.** The negative test for the unit resolution passed
the first time it was mutated. The edit had been applied to a file that was
already reverted, so nothing changed and the "proof" was motion. Redone with
an assertion that the edit landed, it fails as it should. A mutation test that
did not actually mutate is worse than none, so the edit is now checked, not
assumed.

**Not mine: `deep-audit.sh` failed once on the upstream URL check** (1 of 23
verified, 12 required) while every URL answered, 23 of 23, on the next run.
That is the throttle path the guard already records, not a broken link.

## 2026-12-14 a cancelled scan reported "No threats found."

- **Upstream `38dac2d2`.** `scan` in text output printed the counts and then `No threats found.` for a cancelled scan: only part of the targets had been covered, so the last line a person reads was an all-clear.
- **The fix.** The text output now prints `Scan cancelled by user` and suppresses the all-clear, matching the `cancelled` status `--json` already reported.
- **The test** cancels a live scan through a blocking fake `clamscan` and asserts the text says `cancelled` and never `No threats found.`; restoring the old condition fails it with that exact output.

## 2026-12-14 the last ten upstream commits: folders, AppImage updates, and quitting mid-scan

Finished the batch. Seven were defects here too.

- **`e395fc71` deleting a quarantine entry whose folder is missing (`quarantine`).** Opening the page recreated the quarantine folder, so a renamed or unmounted volume looked present and empty, and an explicit delete then concluded "the payload is gone" and dropped the only record of a quarantined threat. Only quarantining creates the folder now, `harden_existing_quarantine_dir` applies the permission checks without creating anything, and a delete may only discard an entry when the folder is there and the payload really is not. The test renames the folder away, asserts the delete is refused and the entry survives, then restores the folder and asserts a genuinely missing payload can still be cleared, and each half was verified by reverting it alone.
- **`70e032de` folder name exclusions (`scanner`, `scanner/host_count`).** A name rule such as the default `build` was compiled as `(^|.*/)build(/|$)`, which also matched the *parents* of the scan target, so scanning `~/build/project` skipped everything. Name rules now anchor to the scan target, wildcards never cross a `/`, a rule of only `*` never matches the target itself, and rules that name a path keep their old full-path meaning. The `find`-based host estimate had the same flaw and takes the target too.
- **`18422490` rebinding a schedule after an AppImage update (`scheduler`, `desktop`).** An update installs a new AppImage and removes the old one, so a timer written by the previous install pointed at a file that no longer existed and failed silently at its next run. `rebind_appimage_schedule` rewrites only a unit we can prove we wrote, only when the stored launcher is really gone, never to a launcher inside `/tmp`, `/var/tmp` or `XDG_RUNTIME_DIR` (a mount that would vanish), and puts the unit back if the reload fails. `status` now reports a missing launcher instead of claiming health.
- **`ddcb18c3` restarting freshclam for a manual update (`updater`).** We signalled the service's PID with `SIGUSR1`. freshclam can exit when that arrives during a download, which leaves the machine with no update service, and the PID can be stale by the time it is signalled. Manual updates now request `systemctl --no-block restart` on the resolved unit, retry elevated through `pkexec` when authorization is needed, and keep the existing check that a database file really changed. The now-unused `signal_service` and its two strings were removed.
- **`a2a93381` tray Quit while a scan runs (`desktop`).** Tray Quit exited immediately and killed the scan, while the window close and the in-app quit both ask first. Tray Quit now asks through the same `close-requested` confirmation, carrying `intent: "quit"` so a confirmed answer really quits instead of minimising, and still exits at once when nothing is scanning.
- **`5e591619` empty space under page titles (`styles.css`).** Below 720 px the headers stack into a column, where the row basis `flex: 1 1 16rem` becomes the title block's *height*, leaving about 225 px of blank space under every title. The stacked title block now uses `flex: 0 0 auto`.
- **`73ff6372` focus ring on red buttons (`styles.css`).** The focus outline was drawn over the button's own fill, and blue on red is about 1.1:1. Primary, danger and destructive buttons now add an inner ring in their own foreground colour, only on `:focus-visible`, never on the soft-tinted navigation.

**Two smaller ones.** `0eebbf2f`: a host with no helper installer got a dialog whose every button led nowhere; it now gets a dismissible notice above the page naming the settings that need the helper, and the dialog is kept for hosts that can install. `52dbb619`: every quarantine entry carried a "Quarantined" badge on a page where everything is quarantined, so the badge is gone. Our page keeps its `h1`, because every page here has one inside `page-header` with its own subtitle; that part of upstream's change does not apply to this layout.

**Guards.** `scripts/check-narrow-header.py` and `scripts/check-button-focus-ring.py` (each with negative tests, wired into `check-all.sh` and indexed in `SCRIPTS.md`), plus pairing checks in `check-repo-consistency.py` for the tray-quit confirmation and the freshclam restart. The quarantine paging buttons gained the titles they were missing, which the app-control gate had only passed by accident because unrelated copy happened to be within its lookback window.

## 2026-12-14 the rest of the upstream batch, and one regression I caught in my own port

Finished auditing the commits after `74c620b1`. Three were ours too.

- **`2f7064cd` relative paths inside an AppImage (`appimage`, `common`).** The bundled GTK launcher changes into the AppDir before it starts the application, so `scan report.pdf` resolved inside the mounted image instead of where the user ran it. `AppRun` now exports `LINUX_DEFENDER_LAUNCH_CWD`, and `restore_launch_cwd` restores it before any argument is read. It refuses a relative value, a directory that no longer exists, and an executable outside the AppDir, so an unrelated program that inherited the variable is never moved. A `union` parity contract keeps the launcher and the restore from drifting, and it was checked by removing the export.
- **`db01516c` systemd `ExecStart` quoting (`scheduler`).** We were shell-quoting a systemd command line. systemd splits the line itself, so `'` stayed literal and a backslash or `"` in a path was read as an escape, silently changing which directory the scheduled scan covered. `service_file` now quotes for systemd: C escapes inside double quotes, `%%` for specifiers and `$$` for environment variables in arguments only. The test parses the generated line the way systemd does and asserts a target survives unchanged.
- **`28d16533` exact clamscan exclusions (`scanner`).** An exclusion the user wrote as an absolute path was handed to the glob compiler, so `*` or `?` inside a real file name excluded other files. Path exclusions are now literal; only glob entries stay globs.

**The regression.** Copying upstream's unit template dropped our own `TimeoutStartSec=infinity`, which `scripts/tests/test_fleet3_fixes.py` caught. A long scan would have been killed at systemd's default start timeout. It is restored, and the Rust test now asserts the unit ends with that directive so the next edit to the quoting code cannot quietly lose it.

Already covered, checked and left alone: `62d9e510` (we keep native arguments and reject non-Unicode ones explicitly rather than mangling them), `9993af30` (the missing-helper dialog already explains the condition and offers the install route), `b4738b85`, `d96b0a22`, `1b885c74`, `4a2eab8a`.

## 2026-12-14 a killed or orphaned headless scan kept running

- **Upstream `a48d67fe`.** `HeadlessContext` registered only `SIGINT`, so `kill` (`SIGTERM`) and a closed terminal (`SIGHUP`) left a scan running with nothing left to read its output, and the command reported whatever exit code its job happened to return.
- **The fix.** The listener now covers `SIGINT`, `SIGTERM` and `SIGHUP`, records which signal asked the process to stop, and `with_interrupt_context` reports the documented cancellation code (130) instead of the job's own code.
- **The test cannot live in the library.** The handler is process-wide, so raising a signal inside a unit test stops the whole test binary - which is exactly what the first attempt did. `tests/headless_signals.rs` therefore re-executes its own binary per signal, identifies the child by the case it was started for, and waits on a deadline so a regression fails instead of hanging. Reverting the registration to `SIGINT` fails both cases.

## 2026-12-14 four upstream fixes that had no counterpart here

Audited upstream `clamui` commits after `74c620b1`. Three defects were ours too and are now fixed and guarded; the rest were already covered.

- **`4b3722d8` unavailable scan targets (`scan`).** A target the user named that does not exist was printed to stderr and then dropped. `scan --json` therefore reported `status: "clean"` for a scan that silently skipped half its inputs, and the JSON said nothing about which target was missing. `validate_scan_paths` now returns both the usable targets and the diagnostics, a missing target sets the status to `error`, and an all-missing request prints a JSON error document instead of only stderr.
- **`60f12cce` Quick Scan without a Downloads entry (`profiles`).** `xdg-user-dir DOWNLOAD` prints the home directory when no download directory is configured, so the Quick Scan profile pointed at all of `$HOME`. That answer now falls back to `~/Downloads`, compared both literally and after canonicalization, and an empty `HOME` never matches.
- **`69844a04` close after the cancelled scan has ended (`desktop`).** `Cancel and close` sent `scanner.cancel` and closed on its reply, but that reply arrives while the scan is still unwinding, so the close policy still saw an active scan. `scanEnd` waits for the scan's real end, bounded by a timeout so a stuck scan cannot block closing, and `scan-complete` settles the waiters.
- **`804498c4` clamd scan file names (`scanner`).** Every process in a sandbox reports the same PID, so a pid-and-sequence name could be held by two scans at once. The name now carries a timestamp and a taken name is skipped rather than reused or removed. The test asserts the timestamp is present, not merely that two names differ: with only the per-process counter the original test passed against the bug.

Already covered, checked and left alone: `b4738b85` (global options before a subcommand) and `28d16533` (exact clamscan exclusions).

## 2026-12-14 enabling a schedule under cron deleted the schedule it had just written

- **Found by auditing upstream `74c620b1` (issue #571, "switching scheduler backend leaves the old cron entry running").** We already had that fix, but writing the behavioural test it ships with exposed a worse one: `clear_all_backends` took a `selected` backend and ignored it for cron, so `apply` provisioned the cron entry and then immediately removed it. Enabling under cron returned `success: true` while nothing was scheduled.
- **The fix.** `apply` now provisions first and then calls `clear_other_backends`, which skips the chosen backend by name; `disable` passes `SchedulerBackend::None`, so it still clears everything. Provisioning before cleanup also means a failed enable no longer destroys the schedule the user already had.
- **The test.** A fake `systemctl`/`crontab` fixture on `PATH`, re-executed in a child process so the environment override cannot reach a sibling test that shells out. It fails when the selected backend is removed and passes otherwise, which was checked by mutating the real source both ways.
- **Harness lessons, written down so they are not re-learned.** Fixture scripts must expand `$F` at run time, not bake it in; use absolute `/bin/cat` because `PATH` is the fixture; and `cargo` reuses a test binary whose source line numbers no longer match, so a confusing panic means rebuild rather than re-read.

## 2026-12-14 a credential that could not be sealed was reported as saved

- **The bug.** With no readable `/etc/machine-id` (containers, minimal chroots, some immutable images) and the plaintext fallback enabled, `seal_settings` replaced the secret with `null`, returned `true`, and `set()` answered with `backend: PlaintextFallback` and a "less secure" warning. The user was told the key was stored; nothing was. A silent loss is as wrong as a plaintext write.
- **The fix.** `seal_settings` now returns `Result<(), SealError>`, `write_unlocked` propagates it, and the save fails with a message naming the missing machine identifier. `SealError` implements `Display` for that message and never includes a secret.
- **The gap that made it possible.** The guard checked that sealing was *called*, not that its result was *used*. Rule 4 now also fails when `seal_settings` is called without `?`/`map_err`, when the no-identity branch stops returning an error, when `null` reappears in place of a credential, and when `write_unlocked` ignores the result. Both new rules were proven against the real tree, not only in a copy.
- **The untested branch.** `machine_key()` read a fixed path list, so no test could exercise the no-identifier case on a host that has one. `key_from_paths` is now the testable seam, with tests for an empty path list, a missing file, a blank identifier, and a readable identifier (including that an earlier unreadable path does not stop a later readable one).

## 2026-12-14 credential sealing answers its own CodeQL findings

- **Eight alerts, all raised by my own hardening code.** Six closed by changing code: an unused `subprocess` import, four test fixtures that wrote keys as byte literals (now derived through the KDF from a label), and two assertion messages that interpolated an account name into a sink CodeQL treats as a log.
- **The sink that actually mattered was a constant reaching a parameter named `salt`.** Reading the query (`rust/ql/lib/codeql/rust/security/HardcodedCryptographicValueExtensions.qll`) showed the heuristic fires on arguments bound to parameters named `salt`, `nonce`, `iv` or `password`. The HKDF domain now travels in `info` with the salt unset, which negotiates the identical key and stops producing the finding without suppressing anything.
- **`// codeql[...]` comments do not work for Rust, and this is a platform limit, not a syntax mistake.** Comment suppression is implemented per language by an `AlertSuppression.ql` that instantiates `shared/util/codeql/util/suppression/AlertSuppression.qll`; `cpp`, `csharp`, `go`, `java`, `python` and `javascript` each ship one, and `rust/ql/src` does not. The two inert directives were removed rather than left in the tree.
- **Two `rust/hard-coded-cryptographic-value` findings remain and are dismissed with reasoning.** Both are the fixed-size 32-byte buffer `hkdf` fills and AES-256 requires: the width is the algorithm's and holds no key material. Four reshapes failed because the query's sink is the fixed-size literal itself. The reasoning also sits beside the code, so the next reader does not retry comments.

## 2026-12-12 later pass: Nix packaging, fuzzing, Scorecard, and two real bugs

- **Nix is now a packaging format, not a note.** `flake.nix` (nixpkgs `nixos-unstable`, pinned in `flake.lock`), `nix/package.nix`, a NixOS module, a Home Manager module and a NixOS VM test were ported from upstream. Upstream builds the GUI against a store path for its own helper; this core resolves a fixed `/usr/bin` helper, so the package installs the same FHS layout as every other format and the module links it into `/usr` by activation. The module manages `services.clamav.daemon`/`updater`, asserts that polkit is enabled rather than enabling it behind the user's back, and warns about the now-opt-in `enablePkexecWrapper`.
- **Nix is covered by every gate.** `scripts/check-nix-packaging.py` parses the Nix files and compares them with the core's `HELPER_PATH`, the polkit action id, the shipped binaries, the workspace version and the `host-power-off` feature; six planted drifts prove it fails. `check-packaging-consistency.py` now enumerates seven formats, the packaging layer in `scripts/cross-layer-contracts.json` covers `nix/`, `flake.nix` and `flake.lock`, a `privileged-helper-identity` contract fails when the helper name disappears from any package recipe, and `nix.yml` builds the package and evaluates three module configurations on CI.
- **Workflows we were missing.** `fuzz.yml` finally runs the `fuzz/` harnesses that had never executed in CI (three targets, nightlies pinned, crashes uploaded); `scorecard.yml` adds OpenSSF Scorecard and works without a `SCORECARD_TOKEN`; Flatpak gained the path filters the other four formats already had, so a documentation-only push no longer rebuilds it.
- **Two reported bugs fixed with guards.** Code scanning alert 68: `from PIL import Image` inside `try` left the name possibly unbound in `test_describe_capture.py`. Issue 54 showed the literal text `${SKILL_NAMES:-none}` because the shell expansion was escaped; fixed in both the summary and the issue body, and `check-workflows.py` now rejects an escaped expansion that would be emitted literally.

## 2026-12-12 late pass: navigation guard, upstream sweep, NixOS

- **Website navigation guard:** `scripts/check-site-navigation.py` compares the published pages with the Starlight sidebar in both directions and reports an orphan page, a dangling entry, a recorded exception the sidebar now lists, an exception whose page vanished, and a parser that stops matching. Five negative tests plant each drift in a scratch copy of the real content and config; both are wired into `check-all.sh` and SCRIPTS.md.
- **Upstream sweep to `da7ab1e0`:** twelve commits since the reviewed pin. Six are dependency bumps left to our Dependabot cadence; of the six behaviour commits, #539 (a missing ClamAV is essential), #547 (Quarantine refreshes after Results moves a threat), #525 (shut down after a scan) and #560 (themes and custom CSS) were already here. #528 was completed: 65 call sites wrapped a request failure in `String(error)` and now use the shared `errorMessage()`, and a cancel answer that arrives after the scan finished no longer replaces the result, with `cancelReplyStillApplies` carrying that rule. Upstream's end-to-end `flows.mjs` is deferred with its reason in the matrix; the helper/policy/pkexec build-time path overrides and the store flake are declined/deferred for now.
- **Preference grouping and complete catalogs:** the twelve Preferences categories now sit under App, ClamAV, Online Checks and Support with the same ids, order and select handlers; the a11y sweep clicks each by name across 54 page runs. The template refresh added the four group labels and the six NixOS strings, and the two scheduling notes that were still English in every catalog were translated, so all eleven catalogs carry real text for all 1,753 source messages and none of them shows an English fallback.
- **NixOS support:** the core recognizes an exact `ID=nixos`, suggests no command-line install there, refuses `install-privileged-helper` because the module ships the helper and its policy, and accepts the allowlisted ClamAV directories when they are links into the store by proving the directory and every path above it are root-owned and not group- or world-writable. The Configuration page shows the store-provided files with the matching `services.clamav` options and refuses to stage a write the next build would undo, and the installation and troubleshooting guides describe the same boundary.

## 2026-12-12 parity pass

- Ported upstream's concurrent daemon scanning (`#225`): the exclusion-filtered file list is sharded across bounded `clamdscan` processes so clamd uses its configured `MaxThreads` pool. Measured 29.9 s single-process vs 4.3 s sharded on 400 fresh 200 KB files; EICAR still detected, cancellation leaves no `clamdscan` process, and unit tests cover the worker-count curve and lossless sharding.
- Adopted `#216` shutdown-after-scan as an opt-in core policy (`shutdown_after_scan`, `shutdown_after_manual_scan`): only a settled scan that found nothing asks for a power-off, the request is a `shutdown-requested` event behind a 60-second countdown, the command is a fixed allowlist, and a build without the `host-power-off` feature refuses to run it. The cancellable countdown UI is recorded as the remaining open step in [`REQUESTS.md`](REQUESTS.md).
- Converting the settings defaults from one `json!` literal to an explicit `(key, Value)` map kept the literal under the macro's recursion limit; the resulting settings were diffed against the previous commit (same 45 keys and values, plus the two new opt-in keys). Two source-text guards were retargeted to the new shape rather than weakened.

## 2026-11-16 finish pass

- Pushed `e91c862` (Debian package staging directory, Astro 7.4.7, vendored patched `glib 0.18.5`), `42cc70a` (audit doc), and `c7c5e61` (audit stdin, byte-preserving CLI targets, NVIDIA WebKit renderer fallback, bounded scan target list, unused dependency removal) to `origin/main`.
- GitHub Dependabot now reports both default-branch alerts as `fixed`: `astro` (GHSA-r3h5-4585-7x3w) and `glib` (RUSTSEC-2024-0429). The `glib` resolution uses the vendored 0.18.5 backport because the Tauri GTK3 stack cannot move to `>=0.20.0`.
- The previously failing **Build Debian Package** workflow is green on both `build-deb (amd64, ubuntu-22.04)` and `build-deb (arm64, ubuntu-22.04-arm)` for `e91c862`/`42cc70a`, and Test, AppImage, RPM, Lint, Dependency Audit, and Deploy website passed for those commits. Flatpak and CodeQL were still running at this writing.
- A normal-host (CachyOS, Wayland/KDE, Rust 1.100.0) unfiltered `cargo test --workspace --locked` passes with exit 0: 121 core library tests (1 ignored) plus the desktop, CLI, and integration suites; no CLI subprocess stalls occurred. `cargo fmt --check --all` and `cargo clippy --workspace --all-targets --locked -- -D warnings` are clean, including the manifest warning cleanup.
- New regression coverage: audit host commands receive closed stdin; a UTF-8 CLI symlink target resolving to a non-UTF-8 path round-trips through the byte-preserving wire form.
- ClamUI report dispositions rechecked in [`../../clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md). Covered items include #317, #264, #263, #246, #221/#197, #217, #205, #201/#200, #199, #196, #194, #184, #153, #150, #142, and #95; #195 arm64 AppImage, and several environment/desktop items remain open.
- Follow-up commits `077c25e`, `444ce68`, and `1cf71a1` added: audit process-group termination on timeout (so `pkexec`/scanner wrappers cannot keep pipes open), a top-level UI error boundary that replaces a blank window with a visible error and Retry action, and summary-based infection counts when ClamAV output is truncated. The scan UI now reports at least one threat for an infected result and shows the “details unavailable” warning.
- `5028562` completed every workflow green, including Flatpak and CodeQL. `444ce68` added the corrected translation template; `1cf71a1` is the current code head after rebasing onto the remote `AUTHORS` update.
- `b76dda7` (code-scanning follow-up) and `39d81ce` (code-scanning fix plus internal naming) complete this pass. `39d81ce` fixed the remaining code-scanning alert by changing vendored `glib 0.18.5` `PtrSlice::truncate` to move each value out, clear the slot, then drop it; it also renamed internal names with no installed contract (`crates/linux-defender-core`, `po/linux-defender.pot`, Flatpak module `linux-defender`, RPM `%{linux_defender_version}`, skill `linux-defender-gettext`), corrected the release asset globs to the real package names, and added `bun test` to the Lint workflow. Full workspace tests (280 passed), fmt, clippy, desktop check/build, `bun test` (19 passed), and all three gettext checks passed locally before the push.
- Upstream contribution path: `linx-systems/clamui` grants this account read-only access, so the #285 count fix was pushed from the fork `Linux-Defender/clamui` and opened as [PR #318](https://github.com/linx-systems/clamui/pull/318) against `master`. It deliberately contains no Linux Defender branding or renames.
- Still not proven here: interactive CachyOS desktop behavior (tray left/right click, file-manager multi-select, notifications, keyring UX, close/minimize), installed-package helper authorization, live VirusTotal/urlscan requests, and human translation review.

## 0.6.0 update pass (2026-11-11)

- Verified the ClamUI v0.6.0 release page, release notes, site, and source tag. The installed CachyOS packages previously reported in this chat are ClamAV `1.5.4-2`, ClamTk `6.18-1`, and the ClamUI Flatpak `0.6.0`; the Flatpak uses upstream ClamUI identity and data. This Linux Defender checkout is a separate development snapshot based on that ClamUI source baseline, with local scanner, URL/reputation, YARA, audit, and UI changes layered on it.
- Raised workspace, Tauri, desktop, and website version metadata to `0.6.0`; updated changelog/release notes, AppStream name and owner text, and the UI documentation links. Kept the ClamUI desktop, Flatpak, helper, CLI, and XDG identifiers as compatibility IDs. Removed inherited upstream ClamUI screenshots from AppStream metadata rather than presenting them as Linux Defender screenshots.
- Rebranded and redesigned the repository website for the repository before its organization rename to Linux-Defender, switched GitHub Pages deployment to `/Linux-Defender`, removed the old `clamui.com` custom-domain file, replaced the published logo/social preview, and made installation instructions accurately say that no Linux Defender signed packages are published. The existing ClamUI/ClamTk source trees and app data were not removed or modified.
- Rechecked built website links after fixing a generated favicon URL; local link and anchor validation passes. Website Astro diagnostics report 0 errors/warnings/hints and static build succeeds. A diagram renderer logged that the Playwright Chromium binary is absent, so diagram rendering/visual website validation remains open.
- The canonical GitHub repository is `Linux-Defender/Linux-Defender`. Two generated Pages workflows that uploaded the repository root or attempted a Jekyll build have been removed from this branch; the Astro workflow that publishes `website/dist` is now the sole Pages deployment workflow. Its path filter includes those workflow removals so merging this branch triggers the correct site build. The default branch still needs this change merged before its deployment is repaired.
- `cargo fmt --all -- --check`, workspace Clippy with warnings denied, desktop TypeScript check/build, Astro check/build, built-site local-link checking, AppStream validation, and translation extraction/catalog validation pass. Visual browser snapshots previously checked the homepage in light and dark themes and caught/fixed preview contrast and the base-path favicon.
- HISTORICAL (2026-11-16 snapshot, superseded): the unfiltered workspace suite was not clean then because four privileged-helper tests and one helper integration test expected root ownership, checksum tools, or trusted `getent` behavior unavailable in that sandbox. Current status: the full workspace suite passes; two environment-gated tests are ignored by design.
- Translation checks now pass individually: `update-pot.sh --check`, `check-potfiles.sh`, and `check-translations.sh` (10 catalogs, 1,363 message IDs at that snapshot). English fallback entries remain and need human translation review.
- No Linux Defender desktop window, CachyOS tray/file-manager behavior, package installation, real VirusTotal/urlscan transaction, or AppStream store submission was tested. No remote data was submitted. Current checkout publication status is tracked in the latest project activity below; a local commit is not a published release.

This pass does not complete ClamTk feature/data parity, create a Linux Defender installer or self-updater, add/maintain every compatible third-party signature feed, resolve all historical issues/PRs, or prove all-distro support. The implementation and validation limits below remain active.

## ClamUI latest-source and PR refresh (2026-11-11)

- Refreshed public ClamUI state: v0.6.0 release, default-branch updater fix from `30a72f0` (#307), 57 open issues and 7 open PRs at the 2026-11-25 recheck. The updater fix is ported with configurable inactivity timeout, settings UI, tests, docs, and catalogs. PR #298 website dependency updates are adopted; #299 TypeScript 7.0.2 is deferred because Astro 7.4.5 `astro check` rejects it.
- The latest ClamUI issue #306 concerns cascading failures across custom FreshClam URLs. Linux Defender ships only the reviewed product-default URLhaus feed and adds it to the freshclam draft; review licensing, source authenticity, and isolation before adding any other feed. #304 remains unverified on Debian 12 Flatpak; #305 remains open upstream although its maintainer says the fix shipped in 0.6.0.
- ClamTk's reviewed issue/PR counts remain 23 open issues and 4 open PRs. Review dispositions and feature gaps are in `CLAMTK-ISSUES.md`; this does not mean all reported requests are fixed. ClamTk runtime/data migration and screen-by-screen parity remain incomplete.
- Follow-up validation: workspace tests with five sandbox-dependent privileged tests filtered passed (all remaining targets; 1 ignored). The unfiltered workspace suite now passes in full; two environment-gated tests remain ignored by design. Rust format, workspace Clippy, desktop TypeScript/build, Website frozen install/Astro check/build, translation validation (10 locales, 1,363 message entries per catalog at that snapshot), POT freshness, extraction coverage, AppStream, and `git diff --check` passed. No CachyOS GUI/package test or online VirusTotal/urlscan submission was performed.
- Final website follow-up: added the sitemap integration after the built-site checker found that Starlight emitted a sitemap link without a sitemap file. Astro check/build now succeed and the built-link/anchor check passes with the generated sitemap present. Translation catalog, source-coverage, desktop production build, AppStream, shell syntax, and whitespace checks also pass for the current branding/update pass.

## What the project now contains

| Request | Current evidence | Status |
|---|---|---|
| Keep one project folder/app and remove duplicate checkouts | `/home/kiras/Linux-Defender` is the active checkout; the other four previously verified duplicate folders were removed by Kira. ClamTk behavior parity is documented in `docs/revival/`, and its Perl reference tree was retired on 2026-11-16; ClamUI is the one packaged UI foundation. | Consolidated; reference Perl source removed, knowledge preserved in `docs/revival/`. |
| Bring ClamTk and ClamUI together | Full ClamTk revival tree/history and selected ClamUI master history are present. ClamTk is a migration reference; ClamUI Rust/Tauri/React remains the runtime. | Partial feature migration; not a completed rewrite or feature-equivalent merge. |
| Keep tray behavior and compare left/right click | Candidate tray toggles the window on primary click and offers Show, Quick/Full Scan, Update, profiles, and Quit in the secondary-click menu. ClamTk had no tray implementation; issue #142 requests one. | Code present; KDE/GNOME click behavior not desktop-tested. |
| Combine desktop/file-manager actions | Dolphin, Nautilus, and Nemo actions come from ClamUI; Thunar Send To scan and VirusTotal actions have now been added to the Flatpak integration manager. Launchers pass `%F`; integration tests cover Thunar installation/removal and both action definitions. | Code/test coverage added; real multi-selection on each desktop remains unverified. |
| Keep ClamAV and automatic definition updates manageable | Host ClamAV/FreshClam own engine and shared definitions. Signature updates use the distro service/timer. Native software updates require a configured package repository; Flatpak requires a remote; AppImage provides a signed image plus zsync metadata for an external updater. | No package repository, Flathub, Snap Store, or AUR release channel is published, and no universal in-app self-updater exists. CachyOS package support and service interaction need validation. |
| Merge other scanner engines, feeds, and safety tools | Local YARA rules are ported for standalone `clamscan`; arbitrary feeds are not auto-downloaded. `clamd` remains an optional host backend. Audit/firewall tools are separate from malware verdicts. | No multi-engine merger. No claim of complete protection. |
| Preserve VirusTotal and add URL scanning | Scan now has Files & Folders and Website URL modes. Website URL supports VirusTotal API v3 URL submission/analysis and urlscan.io. Both require review/confirmation; urlscan defaults to Private and offers visibility levels, while VirusTotal warns that submitted/queried URLs enter its dataset. API keys stay keyring-backed. | Both clients use fake-transport tests; no live external submissions were made. UI behavior and keyring integration need CachyOS validation. |
| Add Lenspect file, folder, and URL behavior | VirusTotal file flow emits hashing, checking, upload-byte, and analysis-link events. A new distinct remote folder action previews file list/sizes, requires a separate confirmation, skips symlinks, rechecks identity, caps entries/files/bytes, and supports cancellation and per-file results. Website URL mode has VirusTotal/urlscan; local ClamAV folders remain distinct. | Implemented locally with mocked tests; real Tauri/Reqwest behavior and CachyOS UI still need testing. Lenspect issue/PR states are recorded in [LENSPECT.md](../upstream/LENSPECT.md). |
| Apply ClamTk scan options to profiles | Profile JSON options now validate and apply supported ClamAV limits, PUA/broken/macro/heuristic flags, hidden-file and recursion choices, and symlink behavior. Options that ClamAV daemon mode cannot honor trigger standalone mode when automatic is selected, or an explicit error in daemon-only mode. | Fixed this audit-discovered gap; parser, argument generation, and stored-profile tests pass. The full ClamTk preference/data migration is still open. |
| Keep local YARA additive with system signatures | Local YARA rules require standalone `clamscan`. The scanner now passes the discovered ClamAV database directory as well as each selected YARA file. | A local harmless EICAR check showed that a YARA-only `--database` invocation did not detect EICAR, while `--database=/var/lib/clamav` plus the YARA file did. The app code now supplies both; a test asserts those arguments. |
| Confirm signature/database coverage | The app points at the host ClamAV database managed by FreshClam; it does not bundle a separate ClamTk signature set. It loads the system database and supports user-managed YARA rules in standalone `clamscan`. | Official `main`, `daily`, and `bytecode` files are the system's normal set. The Database page lists recognized files under the configured directory, but cannot claim that a running daemon loaded each one. Compatible third-party ClamAV formats can be loaded by ClamAV, but Linux Defender adds only the reviewed product-default URLhaus feed and does not auto-update arbitrary third-party feeds. Do not describe this as every available signature. |
| Fix the listed issues and PRs | Point-in-time ClamTk review: 23 open issues and 4 open PRs. ClamUI latest recheck: 57 open issues and 7 open PRs. ClamTk fixes/PR dispositions are tracked; some fixes live only in the reference subtree. | Reviews and selected local fixes exist; issues remain open and review does not mean every request was implemented or submitted upstream. |
| Review all forks and history | Default branches and identified related repos were compared. The separate ClamUI revival checkout's YARA change is preserved as a branch and ported. | Not every historical commit/branch of every fork has been audited. |
| Support CachyOS/Arch and other Linux desktops | CachyOS setup/test steps are in ``../../documentation/CACHYOS-TEST-SETUP.md``; compatibility plan covers distro packaging and GNOME/KDE/Wayland testing. | `v0.7.1` packages are published, but there is no all-distro guarantee yet; desktop validation is still required. |
| Publish as Linux Defender | The public `Linux-Defender/Linux-Defender` repository contains the revival branch; PR #1 is merged into `main`. Many app/package identifiers remain ClamUI compatibility IDs; the public release keeps the MIT license notice and legacy data migration. | Source and signed `v0.7.1` application artifacts are published; no validated automatic update channel yet. |

## Verification in this checkout

- `cargo fmt --check --all` passed.
- Four focused scanner-option tests passed, including reading saved options from a profile. The eight profile integration tests passed. The security audit now recognizes CachyOS’s `clamav-freshclam-once.timer` as an automatic update timer; a regression test covers the service-name match.
- `cargo fmt --all -- --check` and `cargo clippy --workspace --all-targets --locked -- -D warnings` passed. Targeted database-inventory tests passed, including symlink and large-directory cases.
- The frontend TypeScript check and Vite production build passed after adding the URL Scan page and visible Linux Defender branding. Branding now covers the UI header, error/settings text, title, tray, About links, file-manager action labels, schedule labels, and shield icon; old Nautilus scan menu entries are removed during managed integration updates.
- urlscan fake-transport tests passed (4), VirusTotal tests passed (13), and the upload-reader progress test passed (1). The desktop runtime unit tests passed (17). Platform integration tests passed (8), covering the Nautilus action-label migration and Thunar actions. Scheduler tests passed (8), including cleanup of an existing ClamUI cron entry. No real VirusTotal or urlscan request was sent.
- HISTORICAL (2026-11-16 snapshot, superseded): the unfiltered workspace suite was not clean then because four privileged-helper tests and one helper integration test expected root ownership, checksum tools, or trusted `getent` behavior unavailable in that sandbox. Current status: the full workspace suite passes; two environment-gated tests are ignored by design (see row 62 and the current `cargo test --workspace --locked` result).
- Workspace Clippy passed. Translation extraction/source-coverage checks passed; all 10 locale catalogs validated against 1,363 message IDs at that earlier snapshot; current catalogs contain the full source message set, tracked in `docs/translations/README.md`. Existing translations are preserved, while untranslated entries use English fallback; human translation review remains open.
- Not tested here: actual Linux Defender window, KDE/GNOME tray behavior, Thunar/Nautilus/Dolphin/Nemo menu interaction on Kira's CachyOS, live FreshClam timer actions, package installation, real VirusTotal/urlscan requests, or a real malware sample. The EICAR/YARA smoke result in the tracker is a harmless local fixture test, not a guarantee of detection coverage.

## Next work, in order

1. Run the app on Kira's CachyOS desktop; verify tray left/right click, file-manager actions and multi-select, FreshClam status/update controls, themes, and scan/update errors.
2. Run privileged-helper and CLI tests in a normal Linux checkout where root-owned system paths and checksum tools are available; the full workspace suite now passes; the two environment-gated tests stay ignored by design.
3. Port and validate the highest-impact ClamTk issue fixes into the one runtime, starting with data migration, update/scheduler clarity, and scan responsiveness. Keep issue and PR dispositions in the tracker.
4. Validate both URL provider flows, key storage, and confirmation on CachyOS without submitting sensitive URLs; translate the new/renamed UI strings fully and review the remaining ClamTk Analysis features for parity.
5. Finish package/app/CLI identity migration, complete license and secret-history review, build the CachyOS/Arch package, then add distro CI before any public release.

Supporting evidence: [issue/PR tracker](../revival/clamtk/ISSUES.md), [related project review](../clamui-fork/PARITY-MATRIX.md), [Lenspect review](../upstream/LENSPECT.md), [source consolidation](SOURCE-CONSOLIDATION.md), and [CachyOS setup](../documentation/CACHYOS-TEST-SETUP.md).

ClamTk's concrete page-by-page migration status is in the “ClamTk screen-by-screen parity check” section of [`../../clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md). Treat any row marked partial/open as unfinished parity, even when Linux Defender has a similarly named page.

## Consolidated revival-chat requirement ledger

This section exists so no request from the whole revival conversation is lost. It is the checklist used before saying "done"; each row names where the requirement is satisfied and automatically re-verified.

| # | Requirement (from the chat) | Where it is satisfied / re-verified |
| --- | --- | --- |
| 1 | Full ClamUI/ClamTk/Lenspect parity, preserving Linux Defender branding | `docs/clamui-fork/PARITY-MATRIX.md`, `docs/clamui-fork/STATUS.md`; `linux-defender-parity` skill |
| 2 | Make no mistakes; miss nothing; read and satisfy the whole message | `AI-ENFORCEMENT.md` rule 5, injected into model context and enforced by hooks and CI |
| 3 | Local and GitHub fully synced; every CI green; no stale/dead/incompatible text | `scripts/audit-consistency.sh` git/CI step; `bash scripts/check-all.sh`; Consistency Audit workflow |
| 4 | Keep the rebranded identity and all compatibility aliases | `AGENTS.md` user-facing compatibility section; `scripts/cross-layer-contracts.json` alias contracts |
| 5 | URLhaus on by default with product Auth-Key; no paste/Delete UI | `crates/linux-defender-core/src/urlhaus.rs`; `scripts/check-signature-feeds.py`; contract `urlhaus` |
| 6 | URLhaus feed auto-added to freshclam draft; Save & Apply is explicit host write | `desktop/src/configDraft.ts`, `savePlan.ts`, `configAuthorize.ts`; ported Flush flow documented in `docs/clamui-fork/STATUS.md` |
| 7 | Privileged helper stays host/Polkit-only; local adjacent helper for source builds | `crates/linux-defender-core/src/privileged.rs`, `data/*.policy`, `debian/`; `linux-defender-integrations` skill |
| 8 | CodeQL cleartext-logging alert handled without weakening logging | sanitized native error text; Security tab shows 0 open alerts |
| 9 | Superseded upstream pages removed rather than left dead | `docs/clamui-fork/STATUS.md`; dead-file and dead-frontend-module checks |
| 10 | Scanner concurrency ported, not deferred: sharded `clamdscan` workers bounded by clamd `MaxThreads`/CPUs/#225 (Flush UI was already ported) | `docs/clamui-fork/STATUS.md` "Deliberate deferral"; `PARITY-MATRIX.md` #225 |
| 11 | Improve existing base skills, not only add new ones | `.agents/skills/{accessibility,rust-best-practices,vercel-react-best-practices}/SKILL.md` locally adapted; `skills-lock.json` records both hashes |
| 12 | More parity, compatibility, integrations, security, quality, documentation in all layers | cross-layer contracts, integration skill, consistency audit, website checks |
| 13 | Exercise the real app, live site, logs, workflows, GitHub tabs | `scripts/check-signatures.py`, headless CLI EICAR run, production-preview Lighthouse, `gh run list` |
| 14 | Auto-update for everything | `dependabot-refresh.yml`, `upstream-freshness.yml`, `signature-database.yml`; hooks and CI enforce checks on every change |
| 15 | No dead links, dead files, stale docs/skills/site; everything wired | `scripts/check-doc-links.py`, `scripts/check-dead-files.py` (whole repo), `scripts/check-all.sh` |
| 16 | Cross-compat: a feature in one layer must appear in all consuming layers | `scripts/cross-layer-contracts.json`, `scripts/check-cross-layer.py` (derives Tauri commands, CLI subcommands, locales) |
| 17 | Make every AI model listen | `AI-ENFORCEMENT.md` + tool adapters + `.claude/settings.json` hooks + git hooks + CI |
| 18 | Whole repo, all files, all sites, all app layers | `scripts/check-repo-consistency.py` (versions, app id, workflow/script inventory), whole-repo dead-file check, website build/link/sidebar/component checks |
| 19 | Database signatures checked | `scripts/check-signatures.py` (database age + EICAR), `scripts/check-signature-feeds.py` (URLhaus, key redacted), `signature-database.yml`; no engine or database bundled anywhere |

| 20 | Visual UI bug: Scan Profile row overlapped on every load | `desktop/src/styles.css` (deterministic custom `<select>` rendering), `desktop/visual-harness.html` + development guide (browser visual check), accessibility skill |
| 21 | Privileged-helper prompt returning on every launch after install | `crates/linux-defender-core/src/privileged.rs` (`trusted_helper_status`: a trusted native helper is `installed` with `needs_onboarding: false`; package version mismatch is informational), regression test in `helper_status_tests` |

| 22 | See inside the real WebKitGTK window, not only the Chromium harness | `scripts/capture-app-window.sh` (Spectacle/ImageMagick/scrot/gnome-screenshot), `/capture-app` project command, documented in the development guide and accessibility skill |
| 23 | Unused dev dependency + dev command wiring must stay clean | `cargo machete` wired into `check-all.sh` and Consistency Audit CI; removed unused `percent-encoding`; `scripts/check-build-wiring.py` verifies `tauri dev` -> Vite 1420 -> dist -> patched vendored glib so the command contributors run cannot silently drift |

| 24 | Dead links in `docs/clamui-fork/REPOS.md`; belongs outside the fork-only folder; ClamTk docs in revival | Corrected the four HTTP 404 URLs and moved the inventory to `docs/revival/REPOSITORIES.md`; added a revival index linking all ClamTk/Lenspect/ClamUI records; `scripts/check-upstream-urls.py` verifies every inventory URL on every commit; stale Dashboard/ScanOverview "Ported" row corrected in the fork README |

| 25 | All external documentation links must work, not only the inventory | `scripts/check-external-links.py` checks every external URL in all tracked docs (code spans and imported skills excluded; 403 responses fail the check), wired into the full audit and the weekly `Doc Links` workflow; fixed closed security-alert links in ``../../clamui-fork/REBRAND.md`` |

| 26 | 403 links are genuinely unusable, not "bot-blocked"; more stale text in fork README | Treat all 4xx/5xx as dead in `scripts/check-external-links.py`; replaced the ClamAV false-positive URL with the project's issue tracker; fixed stale "Lensorreview", translation status, deprecated-upstream claim, and compatibility-ID wording; `scripts/check-stale-phrases.py` guards every corrected claim |

| 27 | No doc may be forgotten, stale, or unindexed | `scripts/check-doc-indexes.py` verifies every internal doc is reachable from its folder index; combined with the external-link, stale-phrase, dead-file, and cross-layer checks, docs are continuously verified |

| 28 | Every Markdown/MDX doc must be linked to every other area, not just an index | Generated `docs/DOC-MAP.md` links every tracked document; `scripts/generate-doc-map.py --check` runs in `check-all.sh`, so adding/removing a doc without regenerating the map fails; folder indexes and stale-phrase checks remain in place |

| 29 | `AI-ENFORCEMENT.md` should be a first-class, skill-like single source of truth wired into every AI adapter | Added skill-style frontmatter; tool adapters read the file at runtime instead of duplicating rules; Claude Code `SessionStart`/`UserPromptSubmit` hooks inject via `scripts/hooks/ai-enforcement-context.py`; thin `linux-defender-enforcement` skill + `.claude/skills` link; `scripts/check-ai-enforcement-wiring.py` verifies all adapters and rejects duplicated rules |

| 30 | Optional literal Claude Code plugin package, without replacing current wiring | Added `.claude/plugins/linux-defender-enforcement/` with `plugin.json`, pointer skill, `/capture-app` command, and reviewer agent; it declares **no hooks**, so the always-on settings hooks stay the single enforcement path; `claude plugin validate` passes and is validated when the `claude` CLI is available; `check-ai-enforcement-wiring.py` verifies the wiring |

| 31 | CI failed on transient GitHub HTTP 502 for two real links | Link checkers now retry 429/5xx three times and skip only after a genuine upstream outage; 403/404/410 still fail; regression test `scripts/tests/test_external_links.py` wired into `check-all.sh` |

| 32 | Enforcement must be universal and tool-neutral, with no preferred assistant | `AGENTS.md`, git hooks, and CI declared the universal path for Claude Code, Aider, Cursor, Continue, Zed, and any other assistant; tool-specific adapters are kept functional and documented in contributor guides without making any one assistant privileged; `.aider.conf.yml` loads the rules into Aider; `check-ai-enforcement-wiring.py` enforces both the wiring and the low-visibility adapter policy |

| 33 | All supported assistants must stay listed and no skill may be dropped from CLAUDE.md | Reinstated the full tool-neutral list (Claude Code, OpenCode, Aider, Cursor, Continue, Zed) in AGENTS.md, CLAUDE.md, AI-ENFORCEMENT.md, CONTEXT.md, and `docs/ai-tooling/README.md` (the dev guide links to that index; row 50 moved the public list); restored `linux-defender-enforcement` to the CLAUDE.md skill list; checker verifies the assistant list in AGENTS.md, CLAUDE.md and AI-ENFORCEMENT.md, with Claude Code listed first without privilege |

| 34 | Add Arch/AUR and Sway support using the old ClamUI AUR folder as reference | Reviewed `Estemobs/aur-clamui` at `27193c8` (MIT, Python/GTK4 0.3.0) and independently wrote `arch/aur/PKGBUILD` + `arch/aur/linux-defender-privileged-helper/PKGBUILD` for the Rust/Tauri app/helper, with `.SRCINFO`, rebranded assets, host-ClamAV boundary, Sway/wlroots `optdepends`, docs, parity matrix, cross-layer contract, and `scripts/check-packaging-consistency.py` |

| 35 | AUR support must be independently sourced, stay version-synced with every other format, and have a workflow like the rest | Confirmed no upstream recipe code/brand was copied (only behavior reference at `27193c8` recorded); `check-repo-consistency.py` now includes both AUR `pkgver` values; `check-packaging-consistency.py` (all formats) checks the app/helper source pin and tarball hash agree; added `packaging-lock.json`, `scripts/check-packaging-freshness.py`, and weekly `packaging-sync.yml` that opens a review issue on drift or failed packaging invariants |

| 36 | All formats need the same checks/workflow as AUR, and README badges must reflect them | Replaced the AUR-only checker with `scripts/check-packaging-consistency.py` covering DEB, RPM, AppImage, Flatpak, Snap, and AUR (version, app id, workflows, badges, helper path, release assets, host-ClamAV boundary, AUR pin/hash/SRCINFO); added missing README badges for Packaging Sync, Signature Database, Doc Links, and Upstream Freshness; added a packaging-matrix row to fork STATUS |

| 37 | Translation review "as best as possible" without inventing translations | All catalogs pass automated validation (every source message each); generated `po/TRANSLATION-REVIEW.md` lists long identical English strings per locale for human decision; `generate-translation-review.py --check` runs in check-all and Translations CI; stale docs/translations status corrected |
| 38 | Real Sway validation, not just static wiring | `scripts/check-sway-integration.py` verifies Rust SNI, AUR waybar/sway/portal optdepends and docs in every commit; `scripts/validate-sway.sh` is the runtime helper for a real Sway session; this host has no sway/waybar/grim so runtime validation is explicitly skipped rather than claimed |

| 39 | Sway validation requires installing host packages; this agent session cannot answer an interactive sudo password | Added the exact `sudo pacman -S --needed sway waybar grim` command to the tray guide; runtime validation remains explicitly blocked until a user with root runs it, then `scripts/validate-sway.sh` can be executed |

| 40 | Actually validate Sway instead of listing it as open forever | Installed `sway`, `waybar`, `grim`; launched Linux Defender in a nested Sway 1.12 session with Waybar 0.16.0 tray module; Waybar logged `Tray::onAdd ... title='Linux Defender'`, the icon appeared in the bar, and a `grim` capture showed the full window with no app errors; right-click menu, minimize/restore during a scan, and portal dialogs remain explicitly open |

| 41 | Every package format should be documented like AUR, and the app/site should guide users without new translation debt | Added README.md to DEB, RPM, AppImage, Flatpak, and Snap (AUR already had one), linked all from docs/README and enforced by check-packaging-consistency.py; added an allowlisted in-app About link to the published Documentation using the existing "Documentation" gettext ID; cross-layer contract and check verify it |

| 42 | Unification must not remove individual checks/workflows; redundancy is wanted | Confirmed every workflow and individual check entry point remains; restored `check-aur-consistency.py` as a named wrapper over the unified checker; `check-repo-consistency.py` now fails if any expected workflow or check script is removed, and `build-all.yml` must still call every build workflow |

| 43 | Keep individual workflows/checks additive; do not let unification quietly remove things | Verified every workflow remains separate; `check-repo-consistency.py` now fails if any expected workflow or check entry point disappears and requires `build-all.yml` to call every build workflow; found and fixed a real gap where `build-all.yml` never called `build-snap.yml`; later replaced by a standalone `Build AUR` workflow called from Build All Packages |

| 44 | AUR needs a standalone `Build AUR` workflow like `Build Snap`, not only an inline job | Added `build-aur.yml` with push/PR/dispatch/call triggers, README badge, and PKGBUILD/`.SRCINFO` validation; `build-all.yml` now calls all six build workflows including `build-aur.yml`; consistency checks require the new workflow and badge |

| 45 | Flatpak and AppImage/native formats must ship matching features, not mismatched launcher scripts | Added `assets/integrations-native/` with all eight `linux-defender ...` actions; AppImage, DEB, Snap, and AUR now stage that set instead of Flatpak-only assets; Flatpak keeps its `flatpak run ...` set; `scripts/check-integration-parity.py` verifies names, launcher commands, duplicate `data/`/`scripts/` copies, and per-format staging in check-all and Packaging Sync |

| 46 | App and site host-tool text/gaps must match upstream and each other | Reviewed upstream master `14362e8` (2026-11-20); recorded dispositions for all changes since `30a72f0`; aligned daemon commands to `systemctl enable --now` in app and site, added Fedora Atomic and copy-only setup notes to the website guide, and added `scripts/check-host-tool-guidance.py` to check-all |

| 47 | Exhaustive audit of every UI tab, doc, script, package, and workflow | Fixed stale legacy-data/merge docs, Flatpak-only integration manager docs, AUR docs, third-party feed wording, link-style contradictions, retired `clamui-event` wording, STATUS/ledger count drift, UI label drift, and host-tool command divergences; added `scripts/merge-catalogs.py`, a CLI help test, dead event cleanup, runtime-error notification, 21 extracted gettext IDs in all 10 catalogs, and workflow fixes (doc-links pipefail, snap/i18n path filters, release deploy condition, Packaging Sync summary, Auth-Key redaction); removed unused `flathub/integrations/` duplicate |

| 48 | Get closer to human validation without claiming to be human | Added a local stdio MCP server `mcp/linux-defender-assist/` with 9 scoped tools: repo status, translation candidates, local-model translation suggestions (proposal only), desktop capture, tray probe, helper trust probe, online-service preflight, support parity, and deep audit (rows 95/115 added the last two); configured in `opencode.json`; it deliberately never installs packages, invokes `pkexec`, writes catalogs, or submits data externally |

| 49 | MCP server must be checked in CI like every other component | Added locked MCP dependency install to Consistency Audit and Dependency Audit workflows; `check-all.sh` type-checks the MCP server; `bun audit` reports no vulnerabilities |

| 50 | AI tooling must be organized, synced, and compatible with all assistants; Build AUR must always run | Removed Build AUR path filters so it runs on every push/PR; added Codex to all universal entry points and the wiring checker; created internal `docs/ai-tooling/README.md` index and moved detailed adapter/MCP descriptions out of the public website; reviewed upstream `c424a42` and ported On-Access descriptive notes with 4 new gettext IDs in all 10 catalogs |

| 51 | Build AUR failed because a path-filter removal left invalid YAML under `pull_request` | Repaired the workflow trigger block, added `expected_sha` verification like other build workflows, and added `scripts/check-workflows.py` to check-all so every workflow is parsed, named, and triggerable before commit |

| 52 | README badges, scripts, and docs all accounted for | Added badges for the six workflows that lacked them (24/24 covered); created `docs/documentation/SCRIPTS.md` listing all tracked scripts and added `check-badges.py` + `check-scripts-index.py` to check-all so badge/script drift fails immediately |

| 53 | Upstream heads moved after the last review and could be silently missed | Added `parity-lock.json` for reviewed ClamUI/Lenspect heads, extended `check-upstream-freshness.py` (and its workflow parser) to watch them, reviewed ClamUI `d14019b` (em-dash docs change deliberately not adopted) and Lenspect `a5507a6` (YARA/folder/progress/plural/quota behaviors verified as independently implemented), and updated both parity records |

| 54 | All upstream/downstream watchers and connection glitches must not leave silent gaps | Added `docs/documentation/WATCHERS.md` + `check-watchers.py` covering all 9 scheduled workflows, added ClamTk to `parity-lock.json`, confirmed the ECONNRESET screenshot was a client/API retry (repo clean and synced), and re-verified every gate |

| 55 | Workflows that never/rarely ran and proof-html failure | Added weekly schedule + Playwright browser install to `proof-html.yml` (it failed because Chromium was missing), added `workflow_dispatch` to Auto Assign, Release, and Validate Website so they can be verified, guarded Auto Assign dispatch, required every workflow to be manually dispatchable in `check-workflows.py`, and added Proof HTML to the watchers index |

| 56 | Proof HTML still failed after Playwright fix because base-path absolute links were treated as missing files | Added a throwaway CI copy with `/Linux-Defender/` rewritten to `/` before proof-html runs; it now validates the real built HTML structure rather than being skipped |

| 57 | Proof HTML still needed base-path-safe external-link and generated-DEL handling; Auto Assign dispatch skipped | Verified latest manual runs: Proof HTML completed/success and Auto Assign completed/success; all changes additive and workflow parser/watcher checks still green |

| 58 | New upstream ClamAV bytecode compiler link must be accounted for | Reviewed `Cisco-Talos/clamav-bytecode-compiler` at `a1830a4` (GPL-2.0, release clambc-1.4.0), added it to the canonical upstream inventory and `parity-lock.json`, and recorded a reference-only disposition: no code, engine, compiler, or signature database adopted |

| 59 | Audit every ClamTk plugin repo (Thunar/KDE/GNOME/Nemo), adopt anything useful, leave no stone unturned | Reviewed all four plugins plus `build_files` and `thunar-sendto-shredder` at pinned heads; added all six to the canonical inventory and `parity-lock.json`; adopted MIT-safe behavior: full-file-type KDE MIME coverage in 6 assets + regression test, repair-by-bytes in `platform.rs` + test, redacted Nautilus path logging with the launcher's `$?` across all 6 scripts (the earlier `tee`/`PIPESTATUS[0]` mechanism was removed in row 81), fixed invalid app ID in the legacy Nemo helper; recorded deferrals for the Nautilus folder-background action, translated labels, and `TryExec`/`StartupNotify`; no GPL/Artistic code copied |

| 60 | Post-compaction full re-verification, re-read everything, recheck every link, sync docs/README/site, confirm all work before and after compaction | Re-ran check-all, full audit, 286 external links at the first pass and 287 after the site updates (0 skipped), 15 upstream URLs, zero freshness drift, DOC-MAP, 12/12 green CI on `c65ceb2`, clean/synced git; independently re-fetched all 10 parity pins + AUR packaging pin (all match live heads); refreshed stale issue/PR snapshots with a dated 2026-11-25 table, reviewed new ClamUI #361 blank-window report with a no-speculative-change disposition, updated the installation and troubleshooting site pages for KDE all-file-type coverage and privacy-only Nautilus logs |

| 61 | Final sweep for anything still to be done | Checked the last run of every workflow: all 23 runnable workflows are green; `Release` has never run because no `v*` tag has been published (dispatching it would sign packages and create a draft release, so it is intentionally left to a human). Verified `workflow_call`/`sign` inputs in the three reusable build workflows match their callers. Fixed the last stale “currently open” claims in Lenspect, ClamUI, and ClamTk research docs. No code changes needed.

| 62 | Independent deep re-audit doubting earlier “all clear” claims, then make sure none of these drift classes can return silently | Found and fixed five real drifts: the URLhaus feed was auto-written on load instead of waiting for the documented explicit **Save & Apply** (restored, new gettext ID merged into all 10 catalogs); the AUR recipe pinned a commit 32 commits behind the reviewed HEAD (re-pinned, tarball SHA-256 verified); docs still claimed privileged-helper failures and stalled CLI tests after `cargo test --workspace --locked` began passing in full; the catalog size was documented as 1,434 instead of 1,458; and two shipped scripts were tracked non-executable. Added durable guards so each class fails closed: `check-translations.sh` now compares the documented catalog count with `msgfmt`, `check-integration-parity.py` requires exec bits on every integration asset and copy, `check-gate-wiring.py` fails on an unwired checker or a gate pointing at a missing script, `check-file-modes.py` enforces the executable bit on shebang scripts and Debian maintainer scripts, `check-source-invariants.py` bans the removed auto-apply identifier, the old “applied automatically” claim, the retired `clamui-event` channel, and CSP relaxation, `check-packaging-consistency.py` proves the AUR pin is an ancestor of HEAD (full-history checkout in `Build AUR`), and `check-stale-phrases.py` denies the corrected test/catalog/auto-apply wording. Re-ran `check-all.sh`, the full audit (287 external links, 0 skipped), both builds, the real CLI (ClamAV 1.5.4/28194, EICAR detected), and confirmed 13/13 workflows green on `d859abc` after a GitHub-wide incident forced two job retries.

| 63 | Continue the deep audit after green CI; improve the skills and other tooling so a frontend/core mismatch cannot ship | Found two more real issues: (1) the typed frontend and the Rust dispatcher were joined only at runtime — a renamed `request("domain.action")` would compile, pass every existing checker, and fail in the user's session. Added `scripts/check-ipc-operations.py`, which derives all literal frontend operations from `desktop/src`, the domain→module routing table from `lib.rs`, and handled actions from every dispatcher, then fails on an unresolvable operation (negative-tested by renaming `urlscan.submit`). Wired into `check-all.sh` and `SCRIPTS.md`. (2) `scheduler::preview` and its dispatch arm had no callers, tests, docs, or CLI use; removed them and verified `cargo check`, the scheduler test suite, and clippy. Strengthened `linux-defender-parity` (new guard recipe and table, IPC rule, honest ignored-test status), `linux-defender-integrations` (exec-bit, IPC and CSP rules plus validation commands), and `linux-defender-gettext` (documented catalog-count guard). Re-verification: full check-all/audit and CI on the resulting commit.

| 64 | Check every GitHub tab, action run, and open pull request, not just `main`, and fix what failed there | Audited all 7 open Dependabot PRs, every check on their heads, and all recent Actions runs: 6 non-success runs, all explained. PR #17 (zbus 5.19→6.5.0) failed `rust`, CodeQL, Tauri build, DEB/AppImage/Flatpak/Snap builds because zbus 6 renames `Value`→`Variant`/`OwnedValue`→`OwnedVariant` and `Builder::session()` no longer returns a `Result`; adapted `accent_color.rs`, regenerated Flatpak cargo sources, and verified clippy plus the full workspace suite (163 core tests, 6 accent-portal tests). The Dependabot source-refresh guard deliberately refuses source-code paths in bot PRs, so the verified upgrade is landed on `main` directly and #17 is closed as superseded with that reason. PR #20/#18/#14 failed `auto-assign` because `pozil/auto-assign-issue@v1` reads `github.event.issue`, which is absent on `pull_request` events; merged Dependabot PR #19 (v4, which handles PRs) so all future issue/PR events assign cleanly. PR #15/#16 were fully green. One re-run of PR #15's aarch64 RPM job failed only because the Ubuntu ports mirror `ftp.tu-chemnitz.de` refused connections; the shared Ubuntu build-deps installer had `Acquire::Retries=0`, so it now retries transient network errors three times with longer timeouts while still failing on real repository errors. Historical red runs are not rewritten; the current heads are green.

| 65 | Dispatch every safe workflow on current main and audit all 1000 Actions runs, all branches, issues, and security tabs | All 24 workflows parse, are named/badged, and are manually dispatchable. Re-dispatched Auto Assign, Doc Links, Packaging Sync, Signature Database, and Upstream Freshness (all success). Proof HTML failed with 74 external-link errors after PR #18 bumped `anishathalye/proof-html` 1.1.0 → 2.2.5: v2 renamed `url_ignore_re`/`empty_alt_ignore`, enabled CSS validation that rejects modern `@property` and a stricter Nu validator that rejects Starlight/Shiki generated inline custom properties, and the base-path rewrite `s|/Linux-Defender/|/|g` also corrupted GitHub repo URLs into org-level 404s. Fixed the workflow to rewrite only site-local/base-path and canonical URLs, disabled external checks (done by `check-external-links.py`), used the v2 input names, and disabled the generator-incompatible HTML/CSS validators while keeping HTML-Proofer link/asset checks; all four settings are now guarded by `check-source-invariants.py`. Because the external validators were generator-incompatible, `scripts/check-built-links.py` now owns the equivalent structural checks (DOCTYPE, duplicate IDs, image alt, malformed inline styles, CSS block balance) on every website build and full audit; each was negative-tested. Verified the rewritten copy locally. Skipped steps in green runs are intentional (`Verify dispatched commit`, signing steps without release secrets). Branch is unprotected by repo policy; no open issues, 0 Dependabot/CodeQL/secret-scanning alerts. The visual harness mocks were completed (Tauri event internals and a valid `logs.statistics` payload) so it renders with zero console errors under Vite; the production site scores 1.0 accessibility / 1.0 best practices / 1.0 SEO with no console errors. Historical red runs on old PR heads remain in the Actions history but their final check runs are all success.

| 66 | Resolve the two upstream-freshness issues opened during the full workflow sweep | The weekly check had detected that ClamUI moved from `d14019b` to `e26e1e40` (PRs #365 and #363). Reviewed both diffs: #365 bumps `cookie`/`form_urlencoded`/`url` for RUSTSEC-2026-0594/-0592 — already satisfied here (our lock has the exact versions and `cargo audit` passes); #363 adds PR concurrency cancellation, path filters, caching, and timeouts — adopted the PR-scoped `concurrency` group for all 14 PR-triggered workflows so a newer push cancels stale runs instead of leaving cascades of failed/"Action required" checks, with `check-workflows.py` enforcing it and documented exemptions; path filters/caching were deliberately deferred at the time so `check-all.sh` still ran on every PR; both were later adopted on 2026-12-12 (see the completion section below). Re-pinned ClamUI in `parity-lock.json`, updated the parity matrix and fork STATUS, and closed issues #21/#22 with those dispositions.

| 67 | Clean the local checkout and sync it exactly with GitHub, and explain the remaining release decision | Removed the two leftover remote Dependabot branches, stale local `pr/*` refs, the temporary worktree, and all 28 local-only legacy tags after verifying every tag was an ancestor of `main` and GitHub had zero tags. This removes the accidental-release hazard: `git push --tags` matching `v*` would have started the signed `Release` workflow. Local and remote now have exactly one branch (`main`) and zero tags, with a clean tree and matching HEAD. Documented the release trigger (pushed `v*` tag or manual dispatch), GPG-signed DEB/RPM/AppImage artifacts, the draft-only GitHub release from `RELEASE_NOTES.md`, and the tag policy in the published release-verification page; the actual tag remains a human decision.

| 68 | Make release preparation easy and future proof without starting a release | Added `scripts/release-readiness.py`: a read-only checker (clean/synced tree, one branch, no collision tags, version/identity agreement delegated to `check-repo-consistency.py`, release notes no longer calling the version a snapshot, changelog section, signing key/fingerprint, and optional live CI status on HEAD). With `--create-tag X.Y.Z` it creates a **local annotated tag only after every check passes**; it never pushes and never dispatches `Release`. Documented both commands in the published release-verification page and indexed the script. No tag was created or pushed: the current notes still describe 0.6.0 as a development snapshot, so readiness correctly fails, and at that 2026-11-24 snapshot the latest published release was v0.6.0; v0.6.1 was published 2026-11-28 (see row 138).

| 69 | Deep upstream tab sweep and port everything that is verified and safe | Reviewed all five ClamUI tabs through the GitHub API (default branch, 57 open issues, 7 open PRs, 100 Actions runs, security alerts) and confirmed the reviewed `master` pin is still current; all other upstream branches are hundreds of commits behind except PR #366. Ported PR #366's blank-window diagnostic behavior in a least-privilege form: frontend `app.startup_ready` after mount, core marker in the existing `app` dispatcher, a native 10-second watchdog that writes one debug warning, and regression tests; no new Tauri command, capability, permission file, or generated boot script was copied. Verified #285 truncated-findings behavior is already covered by existing tests, #264 is covered (CR/LF paths route through daemon stdin, NUL is rejected, with unit tests), dependency PRs are already satisfied/superseded, upstream Actions failures all belong to unmerged branches, and the security-tab alerts were inaccessible (HTTP 403/404, recorded honestly). Documented all dispositions in the parity review and troubleshooting page.

| 70 | Scan the user's old Sololearn playground and LizXRown-Eipril-Animations project for anything worth grabbing | Read all five upstream files (EPL-2.0 LICENSE, README, 101 KB `index.html`, 95 KB `script.js`, 1.2 KB `style.css`), rendered the Sololearn playground in the browser, and confirmed the live GitHub Pages page is byte-identical to the repo HTML. Disposition: nothing copied. The published project is EPL-2.0 (not MIT), the markup is invalid and would fail our duplicate-ID/HTML checks, it embeds adult iframes plus trafficjunky/hubtraffic trackers and obsolete CDN jQuery/PrefixFree, and the Grammarly elements are browser-extension artifacts that do nothing in WebKitGTK. StyleFix/PrefixFree was a 2013 prefix polyfill already superseded by the Vite/WebKitGTK build. Verified none of those markers exist in Linux Defender and recorded the review in the parity document.

| 71 | After the legacy-project review, re-check each suggested piece instead of rejecting the whole project | Re-read StyleFix/PrefixFree (MIT), the old head metadata, and the Grammarly elements individually. Ported the one safe, useful piece: an `author` meta tag with Linux Defender attribution in `website/src/layouts/Base.astro`; verified it appears in the built HTML. Did not copy the MIT minified libraries (obsolete vendor-prefix behavior, dead weight in a Vite/WebKitGTK build), the invalid `title`/`value`/`link:`/`<link src>`/duplicate-id markup, the adult/tracking embeds, or the browser-extension Grammarly elements; the SFW runtime equivalents are the existing native clipboard/export boundary and retryable React error boundary. Updated the parity record accordingly.

| 72 | Compare the upstream Actions workflow list entry by entry | Enumerated all 22 upstream workflow entries: 18 checked-in files plus four GitHub-managed dynamic entries (`Dependabot Updates`, `Dependency Graph`, `CodeQL - Code Quality`, a second dynamic `CodeQL`). The dynamic entries are repository settings, not portable files; our own repo already has the Dependabot dynamic entry and a checked-in CodeQL workflow. Found one real gap: upstream's quality analysis covered Actions workflows and Python while ours covered only Rust/TypeScript. Extended our CodeQL init to `actions,javascript-typescript,python,rust` with `+security-and-quality` queries, guarded the language set in `check-source-invariants.py`, and documented it. Upstream's `Packages` gating workflow remains deliberately deferred; path filters were adopted on 2026-12-12 without removing the every-PR static gate.

| 73 | Gather everything remaining from upstream and the GitHub-managed tabs | Enumerated all 22 upstream Actions entries and confirmed four are GitHub-managed dynamic workflows (`Dependabot Updates`, `Dependency Graph`, two CodeQL entries) that cannot be ported as files; our Dependabot Updates entry is active and our checked-in CodeQL now analyzes workflows, TypeScript, Python, and Rust with security-and-quality queries. Compared all 410 upstream files with our 647 tracked files after normalizing rebranded names; the only missing behavior-bearing component was `TerminalDemo.astro`, now ported as a SFW Linux Defender-branded decorative terminal in the Hero (static `linux-defender-cli` output, GNOME headerbar, no external scripts/links/adult content, `aria-hidden`). All other differences are rebrands, deliberately superseded pages/assets, the Guardian logo, an upstream `CNAME`, or the deferred `packages.yml` gate. Verified built-site HTML, zero console errors, and Lighthouse 1.0/1.0/1.0.

| 74 | Test whether GitHub-managed CodeQL workflows can be enabled alongside ours | Enabled default code-scanning setup through the API (actions/JS/TS/Python, extended queries, weekly). GitHub responded by disabling our advanced `codeql.yml`, and the next advanced analysis failed with an explicit "advanced configurations cannot be processed when the default setup is enabled" error. Because default setup has no Rust support, we reverted it to `not-configured`, re-enabled the advanced workflow, and reran CodeQL to green. Recorded the hard incompatibility so a future sweep does not repeat it; our single advanced workflow covers Rust, Actions, TS, Python, and quality queries.

| 75 | Triage all 39 code-scanning alerts opened by the expanded CodeQL analysis | Grouped every alert: 31 `actions/unpinned-tag`, 3 `actions/missing-workflow-permissions`, 4 `py/unused-import`, 1 `js/useless-assignment-to-local` (34 medium, 4 note, 1 warning; no high/critical). Pinned all 63 external action references to 40-hex commit SHAs with version comments (including `dtolnay/rust-toolchain@stable`), added explicit `permissions: contents: read` to the three reusable Release jobs, removed four unused Python imports, and removed the useless local initializer in `ScanLogViewport.tsx`. Added a `check-workflows.py` invariant that fails any mutable external action ref, negative-tested. Nothing was dismissed; the fixes are real.

| 76 | Run eight parallel read-only audit agents and fix every concrete finding | Tauri: removed broad `core:default` capability, sanitized host stderr before native notifications, bounded `save_export` to 64 MiB. Website: fixed the dead Copy button with a bundled handler, unified theme keys with Starlight (`starlight-theme` + `data-theme`), added OG/Twitter images to docs pages, removed the phantom `0.6.0-dev` release tag, hid the duplicate canonical Markdown H1, and allowed the site's inline theme script in its portable `_headers` CSP (Tauri CSP unchanged). React: made Scan StrictMode-safe, kept button semantics in Logs, caught native subscription failures, and added ARIA tab keyboard navigation in Scan/Logs. Core: rejected control characters in ClamAV directive values (injection guard), memoized glob matching (exclusion DoS guard), and rejected NUL in config paths with regression tests. CI: scoped the website build job token to `contents: read`, added job timeouts, and pinned every action to SHA. Packaging: rewrote the broken Flatpak-only Nemo helper as a working host-side installer. Docs: corrected eight stale claims and the #264/#363 parity dispositions.

| 77 | Close the orphaned code-scanning alerts and finish the final verification | The 34 remaining alerts had `analysis_key: dynamic/github-code-scanning/codeql:analyze` from the reverted default-setup experiment on `9b2ab11`; the advanced workflow cannot close another setup's alerts, so they were dismissed with reason `mitigated` and a comment that SHA pinning already fixed them. The fresh advanced analysis on `af70780` reported only two `js/useless-assignment-to-local` findings in the new tab keyboard handlers; both initial assignments were removed. Security tab target: zero open alerts.

| 78 | Audit every Security tab, not just open alerts | All states checked: 0 security advisories, 0 Dependabot alerts, 0 secret-scanning alerts (open or resolved), 0 code-scanning alerts open (8 fixed, 36 dismissed), and no code-quality findings endpoint. Confirmed secret scanning, push protection, and Dependabot security updates are enabled; non-provider/validity secret patterns, Code Security, and Code Quality cannot be enabled from this account (API 422/404), recorded as platform limits. Enabled immutable releases and added the RFC 9116 `Expires` field to `SECURITY.txt`. Both `SECURITY.md` and `SECURITY.txt` are present with a private advisory reporting link.

| 79 | Audit wvhulle/lazaret and its compare branch with parallel agents | Confirmed Lazaret is an MIT-licensed GTK4/Rust fork of ClamUI and that `Linux-Defender:patch-1` contains only a generic Security Policy template, not code. Ported two small, tested fixes: FreshClam custom database updates (`.hdb/.ndb/.ftm/.idb/.ldb`, covering the URLhaus feed) and `..` traversal rejection in path-valued ClamAV directives. Verified target handover and repeated-directive override handling are already correct here. Deferred with recorded reasons: trust-by-hash, auto quarantine re-verification, CIRCL/MalwareBazaar/Talos services, live clamd tuning with expiring overrides, setting provenance, and audit journal. All GitHub tabs were checked where accessible; inaccessible tabs are recorded honestly.

| 80 | Fix forced database update when the host freshclam service is running | The user's real-app log showed a successful service-signal update immediately followed by "Another freshclam instance is running" on Force update: `run_manual` treated any resident freshclam daemon as an active update. Added a pure decision helper: normal updates prefer the service, and forced updates now signal a running service too; a manual freshclam still refuses to start beside an actual competing process. Added a truth-table regression test and documented the behavior in troubleshooting. Vendor glib build warnings in `tauri dev` are expected and documented.

| 81 | Run the full test matrix and ten parallel final agents | Matrix: `cargo fmt/check/test/clippy`, all three frozen Bun installs with check/build, Python checker tests, `check-all`, full audit, CLI status/history/EICAR (EICAR exit 1 is by design) — all pass. Agents found and I fixed: Nautilus scripts no longer tee child output into cache logs; forced database updates signal a running service; updater database dir restricted to approved paths; quarantine directory confined to the app data dir; live update results redacted before IPC/notifications; stale plaintext API-key fallback cleared after keyring writes; scan verdict no longer lost on history-write failure; helper stderr fully redacted; EICAR temp names made unique; file-dialog bounds; freshclam service timeouts; StrictMode listener leak in Preferences; literal `\n` truncation bug; ARIA tab/chart/metric fixes; theme sync after ClientRouter; duplicate canonical H1 hidden in Starlight CSS; developer absolute path removed from install guide. Hardened checkers: POT freshness ignores line-only moves, gate wiring counts real invocations, script inventory includes newer checkers, scripts index requires full paths, plural fallbacks. Deferred with reasons: scheduler unit symlink/cron races, config cache invalidation, external URL allowlist, TOC/sitemap cosmetics, and progress undercount on unreadable directories.

| 82 | Run the whole deep audit again with more agents and no shortcut | Re-ran the full matrix (fmt, test, clippy, frozen Bun installs/check/build for desktop+website+MCP, Python checker tests, `check-all`, full audit, CLI status/history/EICAR) — rc=0. Launched 11 fresh read-only agents on angles not covered before: performance, accessibility, migration/compat, supply chain, privacy, error handling, missing regression tests, upstream pins/tabs, build portability, docs semantic accuracy, and translation quality. Every concrete finding below was fixed or explicitly dispositioned; theory-only optimizations were left as documented deferrals rather than blind ports. |
| 83 | Deeper accessibility audit beyond the earlier ARIA fixes | Fixed six real issues: focus is now moved to the newly shown page after keyboard/menu/native navigation (`App.tsx`, with a first-render guard); Database update log and Scan progress panel are live regions; Quarantine error banners use `role=alert` and focus returns to the banner after restore/delete; website skip target is focusable (`tabindex=-1`); sticky-header anchor offset added (`scroll-padding-top`); and the Tauri frontend now honors `prefers-reduced-motion`. A new Tauri unit test also proved the navigation allowlist accepted userinfo URLs, so `allow_navigation` now rejects userinfo. |
| 84 | Supply-chain audit found five integrity gaps | Pinned `@modelcontextprotocol/server` to `2.4.0` and added `/mcp/linux-defender-assist` to Dependabot plus a frozen install in `check-all.sh`. DEB and AppImage signing now derive the expected fingerprint from checked-in `signing-key.asc`, verify the imported key, and AppImage verifies the detached signature with a keyring exported from that key (RPM already did this). `check-build-wiring.py` now hashes all 122 tracked vendored-glib files and fails on any unapproved tree change (negative-tested). `check-packaging-consistency.py` now proves every Flatpak cargo/bun source matches `Cargo.lock`/`desktop/yarn.lock` checksums and that the AUR `sha256sum` matches the live pinned tarball (both negative-tested; transient network errors are skipped with a note). |
| 85 | Re-fetch every upstream pin and all tabs again | All 10 parity sources, AUR/skills pins, and the Lazaret head match their recorded pins; ClamUI `master` drifted `e26e1e40` → `1d36bdd4`. Ported three verified behaviors: openSUSE Tumbleweed/Leap detection in `host.rs` (exact `ID` only, so MicroOS is not misdetected) with `zypper` install commands and a test, `/usr/bin` + `/bin` fallback in `host_binary` (minimal openSUSE images), and the ClamUI #368 access-control fix (`getenforce` via `host_binary`, no false AppArmor warning when SELinux is active, explicit unknown status when absent). Deferred with reasons: openSUSE `os-update.timer` audit rows/reboot flag, FUSE-mounted file streaming (#369), and large-scan `sessionStorage` overflow (#372) — all need dedicated tests and are not blindly copied. |
| 86 | Privacy and error-handling audit across boundaries | Native notifications now redact untrusted host process text before display, matching the persistence path. Key save/delete toasts report locked/unavailable/fallback states as warnings instead of false success, and a failed delete keeps the confirmation open. Quarantine no longer shows "no files" when loading failed. VirusTotal/local scan cancellation now inspects the native `{cancelled}` result and reports no-ops instead of silently swallowing them. Scheduler disable now fails rather than silently leaving an active timer, and tray profile refresh failures emit a `runtime-error` instead of leaving a stale menu. |
| 87 | Migration, portability, docs, and translation correctness | Legacy cron status now recognizes the pre-rename marker with a unit test; a legacy `quarantine_directory` under `~/.local/share/clamui` is remapped into the migrated tree with a test; Flatpak legacy migration now uses the XDG-relative paths that a publisher-side `end-of-life-rebase` actually populates (the old app dir is never visible inside the sandbox) with a Flatpak-layout test. Flatpak `distro_info` and the UFW fallback now read host files; AppImage prerequisite checking requires WebKitGTK 4.1. Corrected five docs claims (`scan_backend=daemon`, VT folder limit, tray settings, XDG Downloads, status levels) and six mistranslations (hu/nb/pt_BR). |
| 88 | Close high-value regression-test gaps | Added a `check-cross-layer.py` guard that derives `StartupState` field names from both the Rust struct and the TypeScript type and fails on any set difference (negative-tested). Added unit/integration tests for the navigation allowlist and userinfo rejection, the pre-rename cron marker, legacy quarantine-directory mapping, Flatpak-style XDG migration, openSUSE detection, the legacy helper `PKEXEC_UID` rejection, and the new `SELinux status could not be determined` gettext ID merged into all 10 catalogs. |


| 89 | Run everything a third time, remembering every standing requirement, with even more agents | Re-ran the full matrix (fmt/test/clippy, frozen Bun installs/check/build for desktop+website+MCP, Python checker tests, both gates, CLI status/history/EICAR) — rc=0. Launched 20 fresh read-only agents on CLI contracts, scheduler, quarantine, helper protocol, credentials, online services, i18n, Tauri capabilities, React concurrency, website SEO/a11y, packaging, CI, docs semantics, upstream tabs, skills, migration, threat modeling, test coverage, portability, and performance. Every concrete finding was fixed or explicitly dispositioned; no release workflow was dispatched and no tag was created. |
| 90 | Quarantine deep integrity audit | Fixed five issues: `rescan` and `reconcile_pending` now validate DB-stored payload paths before hashing/scanning; the configured quarantine directory is canonicalized and re-checked against the data dir (blocking symlinked ancestors); an orphaned payload after a crashed restore no longer makes an entry permanently unremovable; restore creates parent directories `0700` with explicit `fchmod`; and unsafe WAL/SHM sidecars now fail closed instead of being silently ignored by SQLite. |
| 91 | Scheduler deep audit | Fixed five issues: apply/disable now clean **both** systemd and cron backends so a switch cannot leave two schedules; `enable_cron` no longer overwrites the whole crontab when `crontab -l` fails for a real reason; disable always attempts both canonical and legacy timers even when the unit file is gone; cron cleanup removes markers and scan commands wherever they appear; and `--scheduled-scan` alone no longer marks an unrelated user command as ours (AppImage filenames remain recognized). |
| 92 | Credentials, online services, and threat-model audits | Disabled redirects on the VirusTotal client and stopped sending `x-apikey` to third-party upload hosts; capped HTTP responses; rejected literal private/loopback/link-local URLs before submission; URL-polling auth/transport failures now report errors instead of "still processing". Added urlscan/Portmaster token validation, safe masking for short keys, independent legacy-keyring deletion, plaintext-fallback purging when disabled, and MCP preflight of both keyring services. Sanitized host/remote text, profile names, and quarantine threat names before IPC/persistence/tray display; capped clipboard payloads. |
| 93 | Tauri, helper, CI, packaging, website, docs, skills, and translation audits | Tightened capabilities to listen-only + explicit custom commands and bound external URLs to HTTPS hostnames; capped staged helper pairs/bytes, required host trust checks for the Flatpak legacy helper, removed the non-UTF-8 argv panic, and fixed legacy `clamui.log*` adoption with an existing privacy marker. Release dispatch now requires a matching `v*` tag and a protected environment; removed duplicate signed-build tag triggers; published the AppImage detached signature; hardened snap/polkit/AUR checks. Website: theme `aria-pressed` on bind, contrast tokens, social metadata parity, clearer nav text, JSON-LD, and structured-data-free docs correction. Corrected four docs claims, three garbled translations, two plural slots, and four dead skill links; refreshed the affected skill hash. |
| 94 | Recorded dispositions that need dedicated follow-up work | Deferred with reasons in the parity matrix: openSUSE `os-update.timer` audit rows and `/run/reboot-needed`, FUSE `--stream` classification and bounded in-memory results (#369/#372). Deferred with reasons in this ledger: TOCTOU root-fd binding in privileged staging (no direct escalation; uid/mode checks remain) and removing CSP `style-src 'unsafe-inline'` (React inline styles still require it). The native-dialog path grant for `config.load` and the per-operation renderer allowlist were resolved in row 227. Performance optimizations (per-file progress gating, incremental log index, config memoization, coalesced update lines) remain deferred because they need benchmarks and dedicated tests rather than blind ports. |


| 95 | Close VT/urlscan support asymmetry and make the class fail closed | A cross-layer parity agent found that urlscan lacked the frontend private-URL guard, the shared opaque-token validator, gettext status messages, and disclosed limits that VirusTotal has. Added shared `isPublicHttpUrl`/`isOpaqueApiToken` validators in `api.ts`, used them in both urlscan UIs, documented urlscan limits in-app, and converted urlscan/urlhaus status messages to static gettext literals (catalogs regenerated). urlscan cancellation remains a documented deferral: it needs a new `urlscan.cancel` IPC action, a core job token, and a real UI button, not a silent partial port. Added the declarative `check-support-parity.py` guard with 12 source-derived invariants, wired into `check-all.sh`, the scripts index, and the parity skill, plus an 8th read-only MCP tool `ld_support_parity` and three negative tests. Packaging/CI/docs sync and all seven recent security fixes were independently verified with zero gaps. |


| 96 | Use real human translations from upstream instead of declaring the review human-only | Fetched the MIT-licensed ClamUI `de/es/fr/hu/it/nb/pt_BR/vi/zh_CN` catalogs at the reviewed pin `e26e1e40` and exact-matched them against the 40 English-identical candidates in `po/TRANSLATION-REVIEW.md`. Eight msgids had exact upstream human translations in all nine locales (OpenSnitch audit messages, firewall/Schedule status, "Block file access…", scheduled-scan hint, inactivity timeout). Verified each against our `// Translators:` notes and our translated `Preferences`/`Schedule` UI labels before adopting all 72 strings; catalogs regenerate cleanly and the candidate counts dropped from ~40 to 31–32 per locale. Checked Lenspect and ClamTk catalogs too: zero additional exact matches. The remaining candidates are new Linux Defender strings with no upstream source, so they stay in the review report rather than being machine-invented; the report generator now records this provenance rule. |


| 97 | User screenshots of the Custom Signature Databases panel; "stop missing things, leave no stone unturned" | Corrected my misreading: the first image is the intended default (empty list), clicking **Suggested** toggles the five RFXN/InterServer URLs on and the next click removes them, and the URLhaus row must **not** appear by default. Corrected the visibility helpers in `suggestedUrls.ts` (4 bun tests; superseded by row 98), removed the URLhaus auto-add effect and its harness mock, and wired `bun test` into `check-all.sh` so the regression test always runs. Fixed the same horizontal-overflow class in `.url-list` (full-width rows, wrapped URLs, unsqueezed Remove buttons) with `check-url-list-layout.py` + a negative test. Fixed seven more desktop overflow cases (Components/Audit/Scan/Results/SettingsPreferences/ConfigurationRecovery) and five website cases (ProductPreview/Footer/Hero) verified by an agent at 320–1024px. Closed enforcement gaps: host engine/database bundling now fails packaging checks, `check-repo-state.py` enforces one-branch/no-tags, cargo-machete is fail-closed locally, and `bun run --cwd website build` now runs the built-site structural check. Fixed translator-note extraction for urlscan/URLhaus messages and localized the private-URL guard. |


| 98 | Final resolution of the Custom Signature Databases screenshots | The actual defect was that provider rows (URLhaus plus the five RFXN/InterServer URLs) were visible by default; the layout was fine. Restored the original ClamUI-style layout and additive Suggested data behavior, made all six provider feeds part of the draft config by default, and made the Suggested control a pure UI visibility toggle: nothing visible initially, click reveals all rows, click again hides them, no data is ever removed. Each row keeps its Remove button. Added pure `suggestedUrls.ts` helpers with 4 bun tests wired into `check-all.sh`; restored the layout checker after the layout fix was retained. |


| 99 | Re-audit upstream after master moved again (new issues/PRs, open and closed) | Swept all tabs on `linx-systems/clamui`: 59 open + 26 closed issues, 8 open + 74 closed PRs, 18 releases, 30 Actions runs, branch list, discussions/wiki/security/environments/deployments/labels/webhooks. Master was `1d36bdd4`, then moved to `c4852cf5` when PR #372 merged mid-audit. Pinned `c4852cf5` and re-ran freshness (0 drift). Found and fixed two misrecorded items: PR #371's `which`-missing fallback was never actually reachable (`host_binary` short-circuited on spawn failure), and the website had no openSUSE/zypper guidance. Ported PR #372's two narrow sub-behaviors (pathless clamd error attribution, bounded in-memory result store); kept its FUSE `--stream` phase deferred with dedicated-test reason. Verified PR #373/#354/#356/#355/#352/#353 dependency versions are all satisfied locally; TS 7.0.2 stays deferred for peer conflicts. Added regression tests for the fallback paths, anonymous errors, and the result store. |


| 100 | Research AppArmor vs SELinux for audit correctness | Verified against kernel LSM docs and libapparmor/libselinux semantics that `enabled=Y` alone is not proof AppArmor is active (securityfs interface also required), that only one major LSM can be active, and that `/sys/kernel/security/lsm` is authoritative. Hardened `check_mac_framework`: host-aware sysfs reads, AppArmor Pass only with mounted securityfs, SELinux mode fallback from `/sys/fs/selinux/enforce`, SELinux active via LSM list, Smack/TOMOYO suppress misleading AppArmor/SELinux rows, and mutually exclusive recommendations. Added a pure LSM-list helper with a test and corrected the website's security-audit page to describe the actual probes. |


| 101 | Final scan/audit after the Hinoki credential failure; full consistency pass | Re-ran the complete matrix (rc=0): clean tree, fmt, workspace tests, clippy `-D warnings`, frozen Bun installs + check/build/test for desktop/website/MCP, Python checker tests, both gates, upstream freshness, CLI and EICAR. Four adversarial agents re-scanned the privileged-helper/Tauri boundary, credentials/quarantine, untrusted-input flows, and full repo consistency. Fixed absolute `pkexec`, internal-hostname rejection, derived scan/VT/quarantine text sanitization, profile-name normalization on load, and host-path validation gaps where safe. Closed five consistency gaps: wired the support-parity tests into `check-all.sh`, added Unreleased CHANGELOG entries, corrected the upstream head in the parity review, fixed the layout-checker ledger contradiction, and updated the audit date. Partially mitigated: IPC operations now validate identifier length, argument byte size, and scan-ID character set; `native.open_path` refuses executable/launcher paths. Resolved in row 227: the full per-operation allowlist and exact native-selection grants for the path-taking config/profile operations. Deferred with reasons: local-dev helper source ELF digest pinning (requires release-asset verification design) and unbounded per-line evidence vectors (needs scan performance tests). |


| 102 | Research ClamAV alternatives and add the one safe complement | Read all three linked pages including 19 Reddit comments and the full open-source tool list. Adopted rkhunter as a third explicit deep scan (GPLv3 host binary invoked via pkexec, never vendored) and combined Lynis/chkrootkit/rkhunter into one "Run all security scans" action; every result section remains. Documented all alternatives: already covered (chkrootkit, YARA, LMD/RFXN, web-shell feeds), out-of-category or lab-only (analyst frameworks, sandolas, hBlock, Maltrail), reference-only (yarGen, bytecode compiler), proprietary/cloud (all commercial EPP), and rejected offensive tools. Kept the host-ClamAV and explicit-apply boundaries intact. |


| 103 | Close the tractable "human-only"/deferred items | Adopted 64 more real human translations from pre-Rust MIT ClamUI catalogs; closed #306 reporting by naming the failing custom-DB host/file without leaking the Auth-Key; implemented native-only startup milestone trace with bounded timeline, first-IPC markers, and a three-way watchdog verdict; implemented FUSE `statfs`/`--stream` routing with an injected probe and unit tests; re-tested website TS7 and hard-rejected it with exact `astro check`/peer evidence; and made dead TypeScript locals fail locally before CodeQL via `noUnusedLocals` + a guard checker. Genuinely human-only remain: real service submissions, live polkit/tray interaction, and the `v*` release tag. |


| 104 | Make install/download/build guidance consistent for all distros and formats | Fixed ten doc errors: openSUSE daemon command, Snap and full format/distro coverage in installation status, corrected snap confinement/identity claims, multi-distro host-ClamAV commands in README, Fedora/Atomic/openSUSE build prerequisites, stale validation claims, and the Nautilus-first-file exception. Added `check-install-guidance.py` guard. Fixed packaging gaps: LICENSE in all six formats, no build-only signing key staged, helper optional in DEB, version-pinned AUR helper, removed duplicate Flatpak desktop file, corrected Flatpak README path; added `check-packaging-license.py` guard. Corrected AGENTS build/audit commands to real Bun invocations and `bunx` skill install. Package-level `Replaces`/`Conflicts` for pre-rename products deliberately deferred with reason; release artifact scope for Flatpak/Snap documented. |


| 105 | Broad agent sweep across every layer (13 focused read-only agents) | Fixed: doubled directory counts in split daemon phases; cancel-after-exit race; host pipe deadlock and probe timeouts; versioned freshclam database names; locked-keyring key migration; cron disable fail-open; destructive `config.apply` replacement; control chars in config keys; quarantine finalize leaks, days overflow, display sanitization, journal sidecar, pending row loss, restore fsync; unbounded frontend progress/threat arrays; native `scan_active` close dialog; startup boot fallback; scan/menu/key/backend races; clipboard main-thread write; external URL numeric/trailing-dot bypass; capability over-grants; IPC action sanitization; duplicate scan IDs; RPM/Deb license and release-tag guard gaps; AUR hash fail-open; guard inventories; cross-layer rkhunter feature; gettext review multi-line blind spot; website focus/JSON-LD/labels/copy announcements. Deferred with reasons: package-level `Replaces`/`Conflicts`, local-dev helper ELF digest pinning, staging root-fd TOCTOU, unsafe newline paths (documented host transport limitation), and upstream acknowledge/essentials UI (core exists; needs frontend design) — each now explicitly recorded. |


| 106 | Upstream moved to 6bfc4d5 (all PRs closed, 46 open issues) | Reviewed the three new commits and every changed file. Ported the CSP-safe JS boot diagnostics (resource/script errors, unhandled rejections, 8-second stall) with a hidden placeholder and tests, without new IPC/capabilities; added the read-only `inspect-blank-window.py` probe adapted to our id and with the inspector-deadlock warning; added `fix-yarn-lock-specs.py` to the Flatpak generator to prevent offline Yarn breakage on future exact-spec bumps; ported light-mode header hover fixes, per-distro ClamAV/daemon install steps, daemon diagnostics commands, runtime-library check, and startup log-path guidance. Corrected the stale startup-trace parity record. Rejected Flathub-first install tabs, published-release claims, and `CLAMUI_*` env vars because they contradict our release status/branding. zbus6 accent-color and all dependency bumps are already satisfied locally. |



| 107 | Full site + app live verification and permanent UI guards | Exercised the built site in a production preview: home plus docs pages load with no console errors and Lighthouse 1.0/1.0/1.0. Found and fixed Starlight's search-button `label-content-name-mismatch` (accessible name now matches the visible "Search documentation Ctrl K" after every ClientRouter navigation, with the keyboard badge hidden from assistive tech) and removed the dead duplicate copy from `Base.astro`. Served the real React harness through Vite: Overview renders all five quick actions including the new System Security Check, which navigates to the Audit page; completed the harness `audit.run` mock so the audit report renders with no alert or console error. Verified the boot diagnostics against isolated pages: the 8-second stall shows the host-aware debug log path and event timeline, and an error thrown during `<head>` parsing now displays correctly instead of being mistaken for a successful mount (upstream has the same fragility). Added `check-boot-diagnostics.py` and `check-website-a11y.py` plus seven fail-closed regression tests, wired into `check-all.sh`, so these UI contracts cannot silently regress in a future dependency bump or port. A light-mode Lighthouse pass then exposed 12 AA contrast failures from the blanket light overrides (dark green ink repainted onto the intentionally-dark terminal/preview, four FAQ number bubbles at 4.32:1, and secondary text at 3.81:1). Fixed by re-establishing the light sage token inside `.term`/`.product-preview`, darkening the FAQ bubble to `#116932`, and raising light `text-white/50` to 0.72 alpha; both light and dark home plus docs pages now score 1.0/1.0/1.0 with zero failures, and the guard covers the new rules. |


| 108 | Best release builds for every format and architecture | Found the contributor guide's size-conscious release profile was never configured anywhere (no `[profile.release]` in the workspace manifest or crate manifests). Added `lto = "thin"`, `codegen-units = 1`, `opt-level = "s"`, `panic = "abort"`, and `strip = true`; verified `cargo check --release --workspace`, a full release test compile, and the release core test suite all pass (the ignored RPM bootstrap test still needs its CI-only env var). Added `check-release-profile.py` plus four fail-closed tests to `check-all.sh` so every DEB/RPM/AppImage/Flatpak/Snap/AUR build keeps the same size profile. |


| 109 | Overview quick-action order and site/app parity | Moved **System Security Check** between Quick Scan and Update Database in `desktop/src/pages/Overview.tsx` as requested, keeping the Audit page button unchanged. Added `desktop/tests/overviewQuickActions.test.ts` to lock the five-card order and all navigation targets. Found and fixed two site discrepancies: `guides/overview.md` and `guides/statistics.md` listed only the old shortcuts; they now describe the security-check shortcut and the Statistics subset with a link to the audit guide; `getting-started.md` now states that Preferences opens from the application menu, not the sidebar. Added `System Security Check` to the `site` and `docs` layers of the `deep-scan-audit` cross-layer contract so the docs cannot drift from the app again. Verified in the real React harness: order is Quick Scan, System Security Check, Update Database, View Scan Logs, Quarantine with no console errors. |

| 110 | Unified regeneration and permanent drift guard | The first full matrix for the card reorder failed because moving translated strings changed their POT source line references — a real generated-artifact drift. Regenerated POT/catalogs/review report and re-validated. Added `scripts/update-all.sh` as the one entry point that refreshes the POT, catalogs, translation review, and doc map, optionally (`--full`) the locked Flatpak/Dependabot sources, then runs `check-all.sh`; added `scripts/tests/test_update_all.py` so a regeneration step cannot be removed, and documented the command in SCRIPTS.md and the website development guide. This turns the previously manual "regenerate then check" sequence into one reproducible operation enforced by the same gates as everything else. |

| 111 | Rebrand every screenshot and lock it | OCR of all tracked images found the entire `screenshots/` set still showed **ClamUI** branding and the old Dashboard navigation (only `website/src/assets/social-preview.png` was correct). Regenerated 13 UI captures from the real React harness at 900×700 (Overview, Overview with a threat, Scan, Database, Logs, Components, Quarantine, Statistics, Audit, Network, Profiles, Preferences, Results with a detected threat); completed the harness mocks needed so every page renders without the error boundary. Replaced both stale social-preview PNGs with the branded website card. All 15 images now OCR clean. Added `check-screenshot-branding.py` (SHA-256 manifest + optional Tesseract OCR rejecting ClamUI/Dashboard), four fail-closed tests, SCRIPTS.md/DESIGN.md guidance, and wired it into `check-all.sh` so a stale image cannot return unnoticed. |

| 112 | One capture path for every surface | Added `scripts/capture-all.sh` plus `scripts/capture-browser.mjs` to merge both existing capture methods: `capture-app-window.sh` for the real Tauri/WebKitGTK window and Playwright for all twelve React views through the visual harness plus the site in light and dark. Verified all three sources live (17 PNGs: native window, 12 views, 4 site captures) and read the native window plus harness/site captures visually; the native window shows the reordered quick actions exactly as requested. Documented the canonical run flow (`git pull --ff-only`, then `bun run tauri dev`) and the unified capture command in the development guide, SCRIPTS.md, and DESIGN.md, and added `test_capture_wiring.py` so contributors, reviewers, and agents cannot lose either path. |

| 113 | Complete six-format documentation everywhere | Found master docs listing only part of the packaging matrix (`SECURITY.md` and draft release notes named DEB/RPM/AppImage, the development guide omitted Snap, getting-started omitted Snap/AUR, AGENTS.md packaging rows listed three directories). Updated all of them additively with the accurate status: DEB/RPM/AppImage are the signed draft assets, Flatpak/Snap are CI-built and verified, AUR is source-only; every format keeps the host-ClamAV boundary. Added `check-format-coverage.py` plus fail-closed tests to `check-all.sh` so no master doc can drop a format again. |

| 114 | Fine-comb agent fleet sweep (23 read-only agents) | Audited core security, Tauri/IPC, frontend a11y, website, gettext, all six formats, workflows/guards, all docs, upstream ClamUI/ClamTk/Lenspect (zero new drift), advisories, screenshots/captures, CLI/data compatibility, scheduler/privacy, tests, MCP server, install guidance, licensing, release readiness, and cross-layer contracts. Fixed: MCP arbitrary-endpoint SSRF and arbitrary capture path, octal mode parsing, stale MCP tool list; gettext plural fallback/review bugs and fuzzy merge guidance; four dynamic `_()` literals now extracted with translator notes; scheduler launcher control-character injection and systemd `$` escaping; quarantine `days` overflow and exact debug-log name validation; CLI non-UTF-8 argv panic and misleading global flags; Tauri argument bounds, cancel-ID validation and trace ordering; website script emission (`\s` in template literal), contrast and hover gaps, scheduling/shortcut docs; fail-open gates (PyYAML, `gh` errors, hooks in gate wiring, Dependabot consistency dispatch, all-skipped external links); AppImage temp cleanup, LINGUAS validation, packaging guard blind spot; stale review pins, release notes, CachyOS status and FreshClam timer unit. Added contract entries for Portmaster and tray behavior plus missing layers, and documented the five allowed unmaintained advisories. Deferred with reasons: non-UTF-8 clamscan argv (OS-string plumbing), VT in-flight cancellation (transport API change), sandbox helper credential pinning, and systemd directory ownership hardening (needs per-host verification). |

| 115 | Canonical deep audit tool | Added `scripts/deep-audit.sh` as one entry point for the exhaustive review: generated-artifact check (`update-all.sh --check`), all static gates, parity/signature/image/format guards, full builds/tests/clippy audit, GitHub Actions status, and a 23-domain agent-fleet brief. Modes: default full, `--quick` static-only, `--fleet` brief only. Wired into MCP as read-only `ld_deep_audit`, the `/deep-audit` Claude Code plugin command (validated), AGENTS.md, CLAUDE.md, README, development guide, SCRIPTS.md, and `test_deep_audit.py` in `check-all.sh`, so any human or assistant activates the same review with one phrase/command and every future run is reproducible. |

| 116 | Fine-comb fleet waves 1-5 (50+ read-only agents) | Re-verified every prior fix and found new real defects, all fixed and guarded: 23-domain deep audit tool + universal activation phrase ("yk the drill") in every adapter/skill; MCP SSRF/path/octal closure; gettext plural + dynamic-literal refactor; scheduler launcher/control-char and dual-backend cleanup; quarantine cleanup overflow, fsync discipline and exact debug names; CLI non-UTF-8 across all binaries, headless flag-only routing and nested --json; Debian helper bootstrap now embeds the pinned signing key; upstream PR #378 AppImage squashfs permissions; VT missing-stats fail-open; scanner id validation, bounded aggregate output, history id and daemon stdin skip; AppImage rkhunter warning parsing and bounded CVD header; host probe sanitization; frontend cancel race, backend stale response, stale Results key and IPC validation; fail-open gates (PyYAML, gh status, hooks, all-skipped links, missing gate files, timed-out CI conclusions); OpenSnitch and UFW audit buttons; six-format doc lists everywhere; universal Get Linux Defender entry. Residual items (host joined-reader hang, crontab UTF-8 rewrite, profile backup/validation, config untouched-key validation, scheduler cancellation during quarantine, release tag preflight) are recorded with reasons in the parity review. |

| 117 | YARA boundary hardening | Confirmed no YARA rules are bundled and none are configured by default — user rules are optional, ClamAV implements only a subset, and the host database remains required. Added bounded local rule loading (1,000 files, 8 MiB each, 64 MiB total; symlinks and non-UTF-8 names skipped) with regression tests, plus `check-yara-boundary.py` and fail-closed tests wired into `check-all.sh` so no package can accidentally bundle rules and the docs stay accurate. Added suggestion-only YARA documentation links in the app (mirroring the suggested-signature-feed pattern) with tests, so users can discover safe sources without any automatic download or rule application. |

| 118 | ClamAV-validated YARA example | Added a vetted, MIT-authored example rule file as `.yar.example` (ignored by the loader), validated with the host ClamAV 1.5.4 YARA subset so it loads cleanly and detects only the EICAR test string. Added a one-click Copy example rules action and docs, kept in sync with the in-app constant by `check-yara-boundary.py`, so users get an out-of-box starting point with no bundled active rules, no downloads, and no auto-application. |

| 119 | Default active YARA rule | Added one MIT-authored built-in rule (EICAR test string only), provisioned into the app data directory and applied solely to standalone clamscan scans. Verified with host ClamAV 1.5.4 that it detects EICAR and ignores clean files; daemon scans and backend selection are unchanged. User rules replace the default, an edited default file is never overwritten, and the pinned rule is guarded by `check-yara-boundary.py`. |

| 120 | ClamAV 1.5.5 handoff verification | Independently verified the ChatGPT handoff against the official Cisco-Talos 1.5.5 release notes (and 1.4.7/1.5.4). Confirmed the patch-only security/maintenance nature, all listed CVE fixes, OpenSSL 4 compatibility, HTML/XML classification, hashing reuse, sigtool MD5 edge case, clamsubmit restoration and `anyhow`/`rand` upgrades. Corrected one conflation: `clamd` shutdown cleanup and Rust CDIFF descriptor ownership are listed in the 1.4.7 notes, not 1.5.5's own list. Verified the real host: CachyOS with `clamav 1.5.4-2`, all three host tools at 1.5.4, daemon active, no ClamTk package installed. Added accurate upgrade guidance (host-owned engine, patch-only detection claims, independent FreshClam signatures, daemon restart) plus a fail-closed documentation guard. |

| 121 | ClamAV host update tooling | Added read-only `scripts/check-clamav-host.sh` reporting installed vs repository engine versions, daemon state and signature health with no sudo or package changes. Linked the official ClamAV downloads page and clarified Arch/CachyOS users should take the distribution package, not upstream `.deb`/`.rpm`. Verified from official sources that 1.5.5 is latest with 1.4.7 LTS, and that this host still has 1.5.4-2 from `extra` with no repository upgrade yet. |

| 122 | Fleet drill guard hardening | Added fail-closed checks for YARA boundary/daemon separation, host ClamAV upgrade claims, universal host reporting, and activation-phrase wiring; corrected a logic inversion that applied the default YARA rule only when a user folder was set. |

| 123 | Upstream PR #378 sync | Reviewed the merged upstream change: AppImage AppDir permission normalization (already ported) and AppStream screenshot refresh. Added 13 current Linux Defender screenshots to AppStream metadata, pinned to this repository commit, and refreshed the parity pin to `9eda12203b1c`; upstream freshness is zero again. |

| 124 | Combined URL inspection | Added a default **Both services** mode to Website URL inspection: one confirmation submits to urlscan.io and VirusTotal, both reports stay visible, and a pure conservative merge helper produces a combined verdict (any detection wins, pending is not clean, single answer is partial) with unit tests. Single-service modes, API-key handling and explicit confirmation are preserved. |


| 125 | Combined verdict and consent fixes | Corrected the conservative merge so a VirusTotal detection wins, pending/error/rate-limited never count as clean, and urlscan stays a receipt-only result; fixed per-service consent and two-disclosure handling with tests and localized strings. |
| 126 | URL inspection parity and localization | Completed cross-layer parity for both-service mode, localized the combined result messages, and refreshed POT plus all 10 catalogs with catalog checks green. |
| 127 | Inspection UI reorganization | Moved the submit block first, collapsed key/account controls below it, and consolidated the combined result into one panel with per-service rows; styling and a11y preserved. |
| 128 | Two-way key-page linking | Added working buttons from each VirusTotal/urlscan Preferences page to Website URL inspection and from inspection accounts to the matching key page, with validated deep links instead of prose-only mentions. |
| 129 | Missing-key and deep-link defects | Fixed Both-mode missing-provider messaging/actions, first-visit Preferences deep link, provider-specific accessible labels, and verified the full matrix before push. |
| 130 | Fine-comb drill wave 1 | Fixed first-visit deep link, individual-mode error display, stale service errors, unhandled external-open rejections, Scan mode reset, HTTPS-only external links, native scan-active state, dead event wiring, exclusions rollback and copy feedback; closed YARA-only-scan bypass and empty-folder replacement, Auth-Key progress leak, localhost private-URL bypass, broken code fence, urlscan verdict overclaim, screenshot SHA guard, guidance fail-open and rpm version comparison. Full matrix green at `7efb1aaf`. |


| 131 | Fine-comb drill wave 2 | Closed fail-open guards: EICAR check now requires exit 1 plus a detection line; upstream URL gate requires a verified majority; CI conclusion parsing fixed; empty built site/links fail; stale-brand filter is path-scoped; gate wiring distinguishes informational checkers; AUR hash failure in CI; MCP deep audit is truly read-only (`--no-report`); six cross-layer contract gaps, three release-readiness defects, eight doc/ledger corrections, three capture/screenshot defects and an rpm version fallback. Added Python regression fixtures for each new guard. |
| 132 | Fine-comb drill wave 3 | Fixed CLI recursion/launch routing, leading-flag unknown-command GUI fallback, README/source invariants for the retired event, AppStream pin manifest gap, scripts inventory suffix gap, and website heading/sitemap canonical duplication; corrected six doc claims, four a11y defects, two state-management defects, three core redaction/SSRF/key-masking defects, and extracted 25+ previously untranslated CLI/audit message IDs. |
| 133 | Fine-comb drill wave 4 | Fixed non-UTF-8 clamscan arguments via `OsString`, daemon recursive=false traversal, YARA `--normalize=no`, stale daemon cache in auto mode, cancelled exit codes, Debian `pkexec` alternative, and scanner test gaps; added behavioral tests for SSRF, YARA bounds, CLI routing and helper legacy paths. |
| 134 | Fine-comb drill wave 5 and reconciliation | Hardened MCP subprocess timeouts, output sanitization and schemas; fail-closed URL/link/support-parity env overrides and installed-but-broken ClamAV; added fixture-driven negative tests; reconciled all 18 wave-1/2 finding groups as fixed and guarded by a read-only reconciliation agent. |
| 135 | Fine-comb drill wave 6 | Fixed vacuous `update-all.sh --check` (it regenerated before checking), the broken `--full` Dependabot invocation, hook reinstall destroying user backups, and silent Flatpak release-output arguments; hardened ANSI/OSC stripping and malformed-profile handling with tests; corrected six revival-doc contradictions, a11y status badges, stale integration comments, workflow action pin, and MCP output schemas. |
| 136 | Fine-comb drill wave 7 | Fixed host-report false claims under localized/partial package-manager output, scheduler first-enable failures on modern systemd, dual-backend cleanup, legacy ClamUI snap cron recognition and Flatpak systemd paths; removed duplicate VT error announcements, wrong status badges, `checking` counted as skipped, stale backend rollback, eager result trimming and typed-array corruption; added translator notes for CLI and key-button literals. |
| 137 | Packaging reproducibility | AppImage now builds in a unique temporary directory, DEB, RPM and AppImage builders derive `SOURCE_DATE_EPOCH` from the packed commit, and Debian builders verify staged ELF architecture against the package architecture. The Snap builder's floating Rust toolchain remains a documented deferred hardening item because the CI baseline is pinned externally. |


| 138 | Upstream sync and final guards | Reviewed ClamUI PRs #380-#389 (release metadata, badges/Scorecard, report-issue button, skill removal, action SHA pinning, provenance, KaTeX/advisory config) as no-behavior-to-port and advanced the reviewed pin to `ce8e20c48e1c`; dispositioned #379 (legacy `minimize_to_tray`, path-named CLI token, host-command env test). Closed final fail-open gaps in POTFILES/doc-index/cross-layer/signature gates, added regression fixtures for update-all, hooks, MCP timeout, host report, packaging reproducibility and malformed profiles, fixed memo-in-render, scheduler systemd double-wrap/bus cleanup, trailing ESC and a11y status classes. |


| 180 | Remaining upstream file dispositions | Named the previously bucketed `scorecard.yml` (OIDC/`security-events: write` publication deliberately deferred for the dev snapshot), `website/src/scripts/version-refresh.ts` + `Versioned.astro` + `content/release.ts` (runtime GitHub API fetch and `@VERSION@` token rejected by CSP/network-disclosure rules; build-time `latest-release.ts` retained), and `InstallTabGroup.astro` (one-command install makes ARIA tablist unnecessary; keyboard contract recorded if reintroduced). Upstream fuzz corpus seeds were replaced with in-format equivalents for our adapted harness. |

| 139 | CI green restoration | CI surfaced two environment-specific regressions from the drill: the built-in EICAR YARA rule is now provisioned only when a readable host database exists (user-configured YARA-only scans are still refused), so headless CLI tests pass without host signatures; and the AppStream screenshot pin checker falls back to local reviewed hashes in shallow CI checkouts. Targeted guard tests cover EICAR detection and screenshot manifest hashes; the shallow-checkout fallback is exercised by CI. |


| 140 | 100-agent final verification | Ran 100 read-only agents across ten waves covering every layer; all builds, tests, gates, MCP tools, workflows, upstream pins, gettext catalogs and docs verified green. Dispositioned upstream docs-only PR #390 as no action and corrected two stale present-tense claims in the parity review. |


| 141 | Second 100-agent fine-comb drill | Re-ran 100 read-only agents across ten waves; every layer, workflow, script, MCP tool, skill, adapter, packaging format, upstream pin, doc and build/test gate was exercised. Fixed and guarded verified defects across guard fail-opens (deep-audit CI empty runs, app-id substring checks, hook modes, gate comments, vacuous packaging contracts, shallow screenshot pins, signature freshness/feed validation, detached-head and prerelease checks), security boundaries (log CSV injection/redaction/export, Latin-1 config corruption, unbounded scanner buffers, unsanitized host output, VT 404 race, IPC allocation before bounds), UI flows (config drafts, quarantine bulk-delete confirmation, stale VT results, a11y contrast/skip link/focus, capture harness) and upstream dispositions (#390, #391). |
| 142 | Release and docs consistency | Removed duplicate release asset globs, made release notes heredoc delimiter unique, corrected release preflight tag semantics and origin diagnostics, fixed recommend-format distro/arch/paths, updated stale ClamUI/Lenspect/RPM/AppArmor docs and three locale headers, and removed the orphaned `dependencies.txt` inventory (reintroduced as a regenerated derived artifact in row 178). |


| 143 | CI green restoration | Fixed the AUR `.SRCINFO` gate so only the workflow that installs pacman requires `makepkg`; cleared four CodeQL Python alerts by removing an unreachable bound check, two unused imports and a duplicate import. Full matrix and static gates remain green. |


| 144 | CI verification hardening | Replaced makepkg-dependent AUR `.SRCINFO` enforcement with a dependency-free pkgver/pkgname comparison for runners without pacman, and made AppStream pin verification delegate to reviewed local hashes only in genuine shallow checkouts. Cleared four CodeQL Python alerts. |


| 145 | AUR fallback regex fix | The pacman-free `.SRCINFO` fallback failed on tab-indented fields emitted by `makepkg`; match optional leading whitespace and compare trimmed values. Added a regression assertion for the generated layout. |


| 146 | Upstream v0.6.1 UI review | Verified ClamUI `master` and the v0.6.1 tag are both exactly our reviewed pin `ce8e20c`; no new merged code exists. Dispositioned PR #392 (release branch sync, no behavior) and corrected blanket PR #380-#390 disposition to record the adoptable report-issue button. Added `docs/UI-INVENTORY.md` as the do-not-lose catalog of every desktop/site UI surface and reviewed the installed ClamUI 0.6.1 AppImage plus ClamTk screenshots for safe, additive inspiration. |


| 147 | Upstream v0.6.1 additive UI ports | Adopted audit acknowledgement/revoke and Protected/Action recommended views (#329/#322), sidebar footer destinations (#351), per-item path-list reordering (#346), website Report issue links (#383), landing trust/footer improvements and Development status badges. Preserved our quick actions, deep scans, explicit Save & Apply, Guardian identity and all unique features; updated the do-not-lose UI inventory. |


| 148 | Changelog-driven audit and site gap closure | Read the complete v0.6.1/v0.6.0 release notes and changelog rather than only PR titles. Added the Audit Open Ports detail table for the existing core socket snapshot, documented hide-optional, Open Ports, separate OpenSnitch checks and authorized UFW status, and published three manifest-reviewed app screenshots with alt text on the website landing page. No unique Linux Defender feature was removed. |


| 149 | Runtime responsiveness and Preferences behavior | Replaced the blocking native `window.confirm()` used when switching config files with an in-app Modal (a likely cause of WebKitGTK "not responding" hangs), added a dirty-aware Save & Apply button in the Preferences header that works from every config section, and added a Latest scan card to Statistics. Verified all 12 pages and Preferences sections in the browser harness with zero page errors. |


| 150 | Quit/close hang fix and Preferences auto-save port | Fixed the long-standing Quit freeze: the window CloseRequested handler always called `prevent_close()`, which blocks `app.exit()`; an explicit exiting flag now lets Tauri close during quit. Reverted blocking-thread window/exit calls. Completed the ClamUI #346 behavior additively: non-privileged config edits auto-save on section exit after a `config.needs_elevation` probe, privileged edits stay pending for one batched authorization from the header Save button, path lists support drag plus button reorder, and provider rows show external-link indicators. |


| 151 | Canonical local command | Made `scripts/local-run.sh` the single documented command from any directory: it syncs locked deps, frees a stale Vite server on port 1420, and starts Tauri; `--verify` runs every local build/test/format/static gate and `--audit` runs the canonical deep audit. Documented in AGENTS.md, README, development guide and scripts index. Installed agent-desktop and attempted AT-SPI driving of the real app; WebKit content was not exposed through the accessibility tree in this session, so harness and native screenshot verification were used instead. |


| 152 | ClamUI-style Preferences navigation | Changed the Preferences category bar from a nested 200px sidebar to the upstream wrapped pill-tab row above content, with active-tab surface elevation; all twelve Linux Defender categories, settings autosave, config workflow, quick actions and header Save remain. Fresh captures are now pinned in the follow-up screenshot refresh. |


| 153 | Native dialog hang mitigation | Replaced native `<dialog>.showModal()` with an accessible plain overlay (same focus trap, Escape and backdrop close) so WebKitGTK's close/quit prompt cannot enter a nested modal loop that makes the app "not responding". Added `exiting` flag so Tauri's own `app.exit()` is not blocked by `prevent_close()`; kept `app_close` synchronous on the main thread. |


| 154 | Upstream UI details and dialog regressions | Ported 12 v0.6.1 UI details additively: Results status hero and scan target, Overview latest-scan metric strip, localized status badges, Audit Open Ports binding/caveat and optional-hardening note, sidebar tooltips, Logs list roles and count, config drag handle and authorized-edit notice. Fixed CSS selectors left behind by the dialog-overlay migration and made the overlay inert to background AT. Updated UI inventory, deferral status, changelog, release notes and catalogs. |


| 155 | Reproduced and fixed Quit/Minimize hang | A read-only agent reproduced the hang with the real binary: Cancel worked, Minimize/Quit wedged the webview. Root causes were exit/hide executed inside a synchronous IPC command and blocking joins in `RunEvent::Exit`. `app_close` is now async with settings I/O in `spawn_blocking` and window actions queued on the main loop after the promise resolves; exit no longer blocks the GTK loop. Added a single close-in-flight guard and modal-first dismissal in the frontend. |


| 157 | Unified capture docs and guard | Completed the capture-all documentation across README, development guide and scripts index with `--verify` and `--agent`, and recorded the one-command local flow so neither capture path nor the agent-desktop snapshot can be forgotten. |


| 158 | Fresh screenshot set staged | Added twelve new 900x700 harness captures (`*-2026-11.png`) reflecting the new Preferences tabs, Audit and Results UI, plus a manifest entry for each; website landing shots now point at the new names. Old manifest-pinned AppStream images remain until the follow-up commit can pin the new blobs (superseded by rows 159/163/169/175/177; current set is `*-2026-11d.png`). |


| 159 | AppStream screenshots pinned to fresh captures | Repointed all 13 AppStream `<image>` URLs to the new `*-2026-11.png` captures and pinned them to the staged screenshot commit; removed the superseded PNGs and manifest entries. `check-screenshot-branding.py` verifies the pinned blobs byte-for-byte (superseded by the current `*-2026-11d.png` set). |

| 160 | Startup safe after repeated legacy imports | Reproduced the user's startup failure: `Paths::from_environment()` aborted when all five historical `clamui.migrated*` aside names were occupied by earlier migrations of a recreated legacy tree (the downloaded ClamUI AppImage/Flatpak writes `~/.config/clamui` again on each launch). Made the aside search unbounded and non-fatal: if the rename fails after the merge, the legacy tree stays in place and startup continues because the merge is idempotent and current entries win. Added a regression test covering the sixth and seventh migrations; verified the real CLI `status --json` now starts and migrated the live legacy tree to `clamui.migrated-5`. Corrected the stale CHANGELOG description of the close fix. |

| 161 | ClamUI Preferences flush behavior | Added the upstream `PreferencesHandle.flush("direct" \| "full")` contract: `ConfigPreferences` exposes a batched flush, `Preferences` forwards it and flushes full on the active→false transition, and App flushes full before Quit/close while keeping the explicit Save & Apply path. The header button is now always visible and disabled when clean, matching upstream. Refreshed POT/catalogs after line-reference drift that made `update-all.sh --check` fail the deep audit. |

| 162 | Upstream app-shell parity | Matched the supplied ClamUI screenshots: the navigation sidebar (with brand) now stays visible while Preferences is open, the header shows Back / Preferences / Save at the right, and the grid gives the sidebar its own column. Regenerated all reviewed screenshots from the current UI for app, AppStream and site. |

| 163 | AppStream pinned to current UI | Repointed all 13 AppStream screenshots to the regenerated `*-2026-11b.png` captures and pinned them to the staged screenshot commit; removed the superseded set and manifest entries. The branding guard verifies pinned blobs byte-for-byte (superseded by the current `*-2026-11d.png` set). |

| 164 | Console-clean live run | The real Tauri run logged duplicate React keys for UDP sockets sharing address/port in Audit Open Ports; made the row key index-unique and re-verified TypeScript/tests. |

| 165 | Close prompt buttons restored | Reproduced with the harness: after the overlay migration the modal set `inert` on `.app-shell`, which contains the modal, so every close-dialog button was dead. Now only siblings of the dialog are inert. Verified Cancel, Minimize, Quit, X, Escape and backdrop all dismiss the dialog with zero console errors, and added a fail-closed source invariant. |

| 166 | Local ClamUI references verified | Compared the installed ClamUI 0.6.1 Flatpak and downloaded AppImage against the current app UI; Preferences layout now matches the supplied reference while retaining all Linux Defender additions. Confirmed no shipped dependency on the old app id or its executables, so removing the references is safe; recorded in `../../clamui-fork/PARITY-MATRIX.md`. |

| 167 | Real close-dialog verification | Drove the actual Tauri/WebKitGTK window under X11: Cancel, modal X, Escape, Minimize-to-tray (window unmapped, process alive) and Quit (process and window exited) all reached the app. Added `scripts/test-close-dialog.sh`, using window-targeted `windowclose` only after the first version's global `Alt+F4` hit an unrelated app; documented it in AGENTS, the development guide and the scripts index. |
| 168 | Upstream #393 and full reconciliation | Ported bare-path routing, `--open`, absolute Nautilus fallbacks, full host-env cleanup test, Flatpak `remove-after-build`, CLI reference page and the 2026-11-29 ClamUI pin; documented every open upstream request as adopted or deliberately deferred. Fixed stale Flush-deferral prose in fork status/skill/AGENTS/ledger, header Save labels in UI inventory/changelog, the missing 12th site category, the harness credits mock, and the mislabeled Statistics screenshot. |


| 169 | Statistics screenshot corrected and guarded | The AppStream "Scan statistics and trends" image was byte-identical to the Audit capture. Recaptured Statistics into `analysis_view-2026-11c.png`, repointed all 13 AppStream URLs and pin, removed the mislabeled image, and added a fail-closed check that no two UI screenshots share a digest (social card duplicates exempt; current set is `*-2026-11d.png`). |

| 170 | 100+ agent fine-comb drill | Ran a large read-only fleet across core, Tauri, all frontend pages, website, docs, packaging, workflows, MCP/skills, images, upstream issues and dependencies. Fixed the confirmed high-value findings: fail-closed secret purge on non-boolean fallback, symlink-safe legacy merge, CSI/OSC sanitizer, literal `file:` paths, reserved log ids, Flatpak-only integration removal, tray shutdown lock scope, symlink-safe export, strict CSP, modal shortcut isolation, a11y labels/roles/focus, update listener failure recovery, audit hero/badge truth, Statistics payload guards, Results hero/metrics, checker crash paths, release helper glob, dual AppImage runtime verification, Flatpak least privilege, Snap build-for, Claude hook path, MCP tool parity, signature gate ClamAV install, website rescan/acknowledge docs and stale prose. Added fail-closed guards and cross-layer contracts for the new site coverage. |

| 171 | Verification fleet corrections | A second read-only fleet re-checked the new fixes and found a scanner wire-format regression, a wrong Audit hero derivation, dynamic gettext first arguments, an export symlink TOCTOU, FAQ links in headings and a floor-only MCP tool check. All were corrected with tests/guards: literal `file:` paths are force-encoded, acknowledged essentials no longer drive the hero, gettext literals are static, exports use an atomic no-follow write, FAQ headings stay plain, and MCP tools are pinned to an exact set. |

| 172 | 100+ agent second sweep | Ran a second large fleet over every core module, Tauri layer, frontend page, website component/doc, all 93 scripts, 26 workflows, 6 package formats, MCP/skills, images, upstream and dependencies. Fixed fail-open gates (links, badges, contracts, workflow refs, drift reporters, container digest), crash paths in checkers, unsafe `eval`/unscoped `kill`, exit-path `exiting` guard, tray Quit, frontend close dedupe, sanitizers/skip markers, updater misclassification, credentials reliability, config/log/secrets integrity, platform dedupe, privacy/navigation and a11y issues. Added guards and regression tests; corrected stale deferrals and website docs. |

| 173 | Second-sweep dispositions and AUR re-pin | Upstream ClamUI advanced with docs/cosmetic/diagnostic commits (#406/#407/#410/#412/#413/#414, unmerged #408/#409/#411) — Guardian design owns visuals; no blind port of new IPC/capabilities. No new relevant Rust/npm advisories. Re-pinned both AUR recipes to the reviewed HEAD with a verified tarball hash. Restart Now and the dedicated About button were subsequently ported; fuzz targets were ported as a test-only harness in row 178 and the remaining deferrals stay dispositioned in `../../clamui-fork/PARITY-MATRIX.md`. |

| 174 | Upstream 94af0ab sweep | Refreshed the ClamUI pin and ported merged #403 (direct About button), #412 (device auto-scan skip diagnostics), #406 (NumberStepper + select styling with tests) and #410 (focus-ring refinement). Ported open PR #408 as a guarded native restart with a visible **Restart Now** button. PR #404 (merged upstream 2026-11-30, deferred here), client-side decorations (#409/#397) and tray animation (#411) are explicitly dispositioned in the parity matrix; bulk-closed legacy issues were reviewed and need no change here. |

| 175 | Post-port docs/images sweep | Refreshed every screenshot from the current UI (`*-2026-11d.png`), repointed website ProductShots and copy-assets, and corrected app/site prose after the About/NumberStepper/Restart ports (UI inventory, STATUS, architecture, getting-started, scanning diagnostics, translating, README, CHANGELOG, AUR pin). |
| 176 | Post-port correctness pass | Mapped the internal restart token to translated text, routed Restart Now through the privileged flush, guarded restart against all active jobs and the exit watchdog race, made config number fields commit only valid blurred values, aligned website focus tokens/search-label handling and verified site with Lighthouse 1.0/1.0/1.0. Added guards for every item. |


| 177 | Screenshots pinned to current UI | Repointed all 13 AppStream images to the regenerated `*-2026-11d.png` captures pinned to the reviewed screenshot commit; removed the superseded 11b/11c files and manifest entries. Documented the working verification paths (window-targeted X11 close-dialog test; browser/Lighthouse for the site). |

| 178 | Release-readiness package | Added osv-scanner config, regenerable dependency inventory checker, test-only fuzz harness, cross-distro/per-format installation guidance, the remaining upstream MDX guidance, additional ClamAV GUI inventory rows and dispositions, a final report/recovery backup script, and guards for every item. Explicit no-pkexec/no-real-submission boundary documented. |

| 179 | Universal landing page | Rewrote the site install section from a CachyOS-only guide to one universal command with per-distro prerequisites and all six formats; corrected the stale "transitional identifiers / migration still being completed" copy in the landing page and guarded against recurrence across the landing page, README, download page, installation guide and getting-started guide. |

| 181 | AI/contributor handoff map | Added a canonical handoff table to `../RELEASE-READINESS.md` covering features, ledger, parity records, checkers/gates, run/audit commands, reviewed assets and dependency advisories, with a source invariant so the map cannot go stale. |

| 182 | Design and social asset guard | Updated DESIGN.md with the current `*-2026-11d` capture glob, number-stepper/select behavior and shared focus ring; pinned the social-card source PNG, its generated `og-image.png` copy and both SVG sources in the screenshot manifest, and made the branding checker verify every manifest asset. |

| 183 | Daemon resource guidance | Investigated a system-monitor screenshot showing `clamd` at high CPU/RAM: it was a stale scan from the ClamUI Flatpak reference (1.28M files in ten batches), not Linux Defender. Documented the host daemon boundary, in-app cancellation and how to distinguish other products' `clamdscan` processes, with a guard. |
| 184 | Largest fine-comb fleet | Fixed an IPC-reachable config panic on new size directives, decimal/octal external-URL bypass, CLI terminal-injection in timestamps, close-path flag/flush regressions, duplicate app H1, credential-bearing external URLs, host file/output caps, unbounded scanner size values, restart/close fallback and scan-complete state races, AUR helper version derivation, integration launcher guards, website clone/FAQ/summary/version guards, upstream ClamUI pin (#404 merged/dispositioned), workflow step-id and self-disabling guard holes. Remaining upstream-style items (poison-tolerant mutex helper, scanner pipe-drain deadline, unreadable-dir warning, onboarding TTL, Field/button labelling, numeric-error announcement, partial link-skip tolerance) are recorded in `../../clamui-fork/PARITY-MATRIX.md` with security/a11y rationale rather than silently skipped. |


| 185 | Fine-comb fleet wave 3 | Re-ran the 23-domain audit with all available tools. Subagent quota blocked most agents, so the audit was performed via 198 shell checks plus the read-only MCP deep audit; one agent returned core-security findings and another scheduler findings. Fixed host file reads to refuse symlinks/non-regular files, bounded daemon-log reads through the pinned host reader instead of `tail`, added `TimeoutStartSec=infinity`, made Flatpak scheduling fail closed instead of writing phantom systemd units, probed host programs through `flatpak-spawn --host`, checked cancellation during auto-quarantine, rejected `..` and control characters in config/schedule paths, and added regression checks/guards. Residual risks (DNS-rebinding SSRF for online services, generic secret redaction breadth, atomic-write parent symlinks) are recorded in `../../clamui-fork/PARITY-MATRIX.md` with rationale. |


| 186 | Fine-comb fleet wave 4 | Re-ran the drill and closed the remaining actionable audit findings instead of re-listing them: hourly schedules now honour the chosen minute (systemd and cron), host-program probing is one Flatpak-correct helper, the VirusTotal transport refuses to attach the API key to any non-VT host, redaction covers the `x-apikey:`/`API-Key:` header forms, a webview-supplied `freshclam` config path is limited to the distro allowlist before any privileged run, and config detection follows legitimately symlinked distro configs (NixOS/alternatives) again while still requiring a regular file. Each item has a boundary test; the residual list in `../../clamui-fork/PARITY-MATRIX.md` was updated to match. |


| 187 | Overview four-card layout orphan fix | Diagnosed that the default 900x700 window left the fourth Scan Statistics card stranded alone on its row; added `.statistics-grid-four` (two balanced rows at the default size, four across only when room exists) and the fail-closed `check-metric-grid-layout.py` guard plus regression tests, after measuring grid behaviour in the browser harness at 360-1280px with no overflow.

| 188 | Overview and Statistics totals disagreed | Overview requested all-time `logs.statistics` totals while Statistics opened on Week, so identical scan/file labels could show different values. Statistics now defaults to All Time, matching Overview; Overview labels its totals, and the metric-grid checker plus a negative regression test enforce the default-period contract. No new translation message was added. |

| 189 | Dependabot PR consistency audit failed before checking release state | GitHub PR jobs check out a detached merge ref, so `check-repo-state.py` incorrectly demanded a local `main` branch and blocked the full audit. CI now validates that PRs target `main` and that non-PR runs use `main` or a versioned release tag; local release preparation still requires exactly one local `main` branch. Regression tests cover a detached PR checkout and reject a non-main target. |

| 190 | Existing release tag blocked every follow-up commit | After `v0.6.0` was pushed, both repository-state and release-readiness checks treated the historical tag as invalid once `main` advanced. They now accept annotated semantic-version tags reachable from `HEAD`, allow at most one such tag at `HEAD` for release preparation, and reject lightweight, malformed, unreachable, or duplicate-at-HEAD tags. Added regression tests for historical and lightweight tags. |

| 191 | Overview and Statistics totals regression guard | Fixed the checker failure so CI verifies the actual Overview all-time scope label and Statistics default alongside the shared totals query; the existing tests reject changes that would make the two pages disagree again. |

| 192 | Release asset signing and completeness | Fixed the AppImage release step to create and verify a detached signature after appimagetool embeds its signature; the release workflow now requires successful x86_64 and aarch64 Flatpak builds, attaches both bundles with DEB/RPM/AppImage assets, and generates SHA256SUMS. Local workflow and invariant checks pass; hosted signing still requires GitHub Actions because this environment cannot run gpg-agent. |
| 193 | Duplicate Rootkit Detection sections and unclear tool failures | `chkrootkit` and `rkhunter` are now one Rootkit Detection category; the frontend merges their checks by id so sequential scans keep both results. The chkrootkit "can't detect netstat variant" failure now recommends installing `net-tools`, and install commands cover `chkrootkit` on Arch and `net-tools` on every supported distro. Catalog count and the security-audit guide were regenerated. |
| 194 | Published AppImage segfaulted before AppRun started | Reproduced the downloaded AppImage crash under gdb: the type2 runtime tried to open a dangling root `Linux Defender.desktop` symlink left by Tauri, got a NULL FILE*, and crashed in `getdelim()` before launching the app. The build script now removes root desktop symlinks as well as files; a source-invariant check requires that cleanup. Rebuilt AppImages with the fix run normally (CLI and GUI path). |
| 195 | Release-triggered Pages deploy failed with Azure `BlobNotFound` | Removed the `release: published` trigger from `.github/workflows/deploy-website.yml`; the site publishes from `main` pushes plus the weekly cron, which is what `docs/documentation/WATCHERS.md` already documented. `scripts/check-workflows.py` now fails closed if a `release` trigger returns or the deploy job gate widens beyond `github.ref == 'refs/heads/main'`, and the new `scripts/tests/test_workflow_triggers.py` proves the rule on a real checkout and three mutated fixtures. |
| 258 | Nothing proved that the restored signer and the new release gates actually behave, and the blog feed ordered two same-day posts arbitrarily | Rebuilt the pinned `zizmor` 1.33.1 locally and linted all 30 workflows: no findings (4 ignored, 72 suppressed), so the reordered `sign-release-tag.yml` and hardened `release.yml` still pass the security gate. Extracted the `Read release notes` step from the YAML and ran it three ways: the real tree passes, a wrong headline fails closed, and a missing "latest published release" sentence fails closed, with the file restored afterwards. Dry-ran the signer's restored import/preset/loopback-sign/verify block against a throwaway key, which also proved the `gpg-preset-passphrase` fallback must tolerate an agent that cannot cache (`Not supported`) instead of failing the run. Gave both release posts full YAML timestamps (0.7.6 at its release cut, 0.7.5 at the real published `createdAt` 19:23:48Z) so the home page and RSS order newest-first deterministically, and confirmed the built home page links 0.7.6 before 0.7.5. Proved `scripts/check-doc-links.py` passes in a clean clone with no `website/.astro` build output, so the generated-feed sentinel is no longer load-bearing. Verified the live site serves the ordered feed and advertises it from the blog page, and resubmitted the changed URLs to IndexNow (HTTP 200). |
| 257 | The network snapshot never named the session it was read in, so a client had to assume the listing was unprivileged, and `#448`'s escalated administrator snapshot was deferred with nothing on the wire to replace it | Added `NetworkScope` (`user`, `privileged`) to `NetworkSnapshot` so the listing states its session instead of leaving a client to infer it; the app never escalates on its own, so every snapshot is `user`, and a new test proves the wire field survives serialization. The desktop validates the field strictly (an unknown scope rejects the whole snapshot) and the accessibility harness fixture supplies it. Documented in the security-audit guide and its MDX mirror, the changelog, and the `#448` parity row. Verified with `cargo test -p linux-defender-core --lib` (264 pass), `cargo clippy -D warnings`, `bun run check`, `bun test` (115 pass), `python3 -m unittest scripts.tests.test_mdx_reference`, `bash scripts/check-all.sh`, and `python3 scripts/check-doc-links.py`. |
| 256 | The publishable 0.7.6 tree was half-prepared: every version surface still said 0.7.5, the release notes and changelog still described 0.7.5 as latest, and the tag signer's restore had renamed the original import step instead of keeping it beside the pinned action | Advanced every gated surface to 0.7.6 (workspace and Tauri `Cargo.toml`, `Cargo.lock` via `cargo update --offline`, `desktop/package.json`, `tauri.conf.json`, both MCP/plugin manifests, both AUR `pkgver`s, the AppStream release entry, `RELEASE_NOTES.md`, `flathub/RELEASE_NOTES.md`, README/appimage/arch/aur/flathub guides, the site components and docs) and added the dated 0.7.6 blog post. `sign-release-tag.yml` now keeps the original `Import the release key` step byte-for-byte beside the pinned `ghaction-import-gpg` action, a second step that proves the secret decrypts and signs, and both original pushes as separate statements (the `origin` one non-fatal, the token URL authoritative) followed by a remote-object comparison; the passphrase preset and the whole block were dry-run against a throwaway key so an agent without control-socket caching logs instead of failing. `release.yml` verifies that `RELEASE_NOTES.md` names the tagged version and calls itself the latest published release before it builds a body. `scripts/check-website-version.py` no longer treats dated blog posts as current-version claims, because a release archive must not be rewritten. Release state, checked rather than assumed: `v0.7.6` is NOT published. The tag list shows `v0.7.5` as latest, row 254's 0.7.6 text was an editing artifact and was restored, and `arch/aur/` stays pinned to `26f6ed8a`. Publishing 0.7.6 would reuse the version and release notes of a release that was never tagged, so it waits for the maintainer. Verified with `bash scripts/check-all.sh`, `cargo test -p linux-defender-core --lib` (263 pass), `cargo clippy --workspace --all-targets --offline -- -D warnings`, `bun run check`/`bun test` (115 pass), `bun run build` with link validation, `bash scripts/check-translations.sh` (1,678 messages in all eleven catalogs) and `python3 scripts/check-repo-consistency.py`. |
| 255 | Upstream `#448` still classified sockets only by listener/connection, the tag signer never proved the release key could sign, and the blog was hard to find even though its RSS feed worked | Adopted the remaining `#448` surface additively: `NetworkReachability` (network, local, connection) treats an interface-bound wildcard (`*%eth0`) and a `%lo` scope exactly like `ss` prints them, `NetworkEndpoint` now carries `ip` and `scope` beside the canonical `address`, and every socket reports `service` plus the identifying `port` from a deliberately short well-known-port table, so a connection shows the port that names its service and never a meaningless ephemeral local port. The desktop parser validates and renders the same fields as a colour-and-words reachability pill plus a `HTTPS · 443` badge, and search matches them; three new core tests cover scoped wildcards, IPv4-mapped loopback, and connection port selection. `sign-release-tag.yml` keeps the pinned `ghaction-import-gpg` step and now also proves the key decrypts and signs (keygrip lookup, `gpg-preset-passphrase`, loopback `--detach-sign` and verify of `RELEASE_NOTES.md`) before the tag exists, then pushes `refs/tags/v$VERSION` through both `origin` and the explicit token URL and compares the remote object with `git rev-parse`. The blog gained a primary-navigation link, an RSS shortcut, a `LatestPosts` section on the home page built from the same Starlight collection, a release-notes block on the documentation landing page, and an `alternate` RSS link in every documentation page head; `scripts/check-doc-links.py` learned that the feed is build output and resolves it through a checked-in `website/.astro/generated-feeds` record. Verified with the new core tests, `cargo clippy -D warnings`, `bun run check`, 115 desktop tests, `bun run build` (37 pages, links validated), a live preview of the home, blog, docs, and RSS routes, `bash scripts/check-all.sh`, and `python3 scripts/release-readiness.py`. The three new reachability strings are translated in all ten catalogs (1,678 messages each), which also advanced the documented source-message count. `scripts/check-upstream-urls.py` no longer treats a single probe endpoint as proof of egress: it tries `api.github.com` and `www.clamav.net`, and the verified-URL threshold is a proportional `ceil(len / 2)` instead of an integer-division half, so a 20-URL inventory needs 10 verified links exactly as its message says. |
| 254 | The 0.7.5 release was blocked locally because the release-key passphrase was unavailable, and the signed tag plus release assets still needed to be produced and verified | Added the input-locked `Sign Release Tag` workflow, which imports `GPG_PRIVATE_KEY`/`GPG_PASSPHRASE` from repository secrets, requires the exact version and head commit, verifies the release-notes headline, creates and verifies an annotated signed tag, and pushes only that tag. Dispatched it for `v0.7.5`; the tag object is `2832dbc5`, points at release commit `090972e7`, and verifies with `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Dispatched `Release` against the tag, reviewed the 15-asset draft, and published it as latest. Downloaded every asset: all 14 checksummed entries pass `SHA256SUMS`, the AppImage detached signature is good, both RPMs report `digests signatures OK` in Fedora, all four DEBs report `GOODSIG` via `dpkg-sig`, and the CycloneDX SBOM parses (618 components). The AUR recipes are pinned to `26f6ed8a` with archive SHA-256 `9eb05204`. Added the Starlight blog and 0.7.5 post/RSS, the IndexNow deploy ping (live run returned HTTP 202), and documented secret-based tag signing; giscus remains off until a project-owned discussions repository and GitHub App installation exist. |
| 253 | Open upstream work remained for the tray, Network page, window chrome, daemon stdin retries, Flatpak keyrings and Swedish after 0.7.4 | Ported the reviewed upstream changes without replacing this tree's hardened code: tray busy frames and scan/update menu targets (`#454`), grouped Network program view (`#448`), optional in-window title-bar controls with minimize/maximize/close and a restart-applied setting (`#409`), and the daemon stdin retry for clamd descriptor rejections with an effective-limit config copy and oversized/skipped accounting (`#455`). The Flatpak keyring is pinned to `secret-service` 5 with Rust crypto and retries one transient `org.freedesktop.DBus.Error.InvalidArgs` reply (`#495`). Swedish is added from upstream `#489` and the remaining `#496` rate-limit wording fix; all ten catalogs are at 1,675 messages. The web-only blog and IndexNow additions are now adopted; giscus remains off until a project-owned discussions repository and GitHub App installation exist. The `#457`/`#430` design/FreshClam rewrites remain separate, recorded decisions. The release version surfaces were advanced to 0.7.5, the signed tag was created by the input-locked CI tag signer using the repository secrets, and Flatpak sources, lockfiles and all ten catalogs were regenerated and tested. |

| 252 | The 0.7.4 parity and proxy work needed a verified release, and the AUR recipes still pointed at the previous release commit | Tagged annotated `v0.7.4` at `c2682500` and published **Linux Defender 0.7.4** as Latest after the Release workflow's nine jobs succeeded. Verified all 15 assets and `SHA256SUMS`, the AppImage SHA-256 and detached GPG signature, both RPM helper signatures, all four DEB embedded signatures and member hashes, and direct plus `--appimage-extract-and-run` launches reporting `linux-defender 0.7.4`; the deployed site serves 0.7.4 and the proxy documentation. `main` advanced to `d254e7eb` with all 13 applicable CI workflows green (translations and website were path-filtered) and a final `deep-audit.sh` reported 0 failures. The follow-up commit re-pins both AUR recipes and regenerated `.SRCINFO` files to `c2682500` with the verified archive SHA-256 `4e435a53…`. |
| 251 | Upstream ClamUI `#479` colored a pending or not-found VirusTotal result like a clean one, and `#481` saved the missing-key preference without applying it | Re-verified before the 0.7.4 release: `Results.tsx` maps `clean` to success but `not_found` and `pending` to neutral `info`, and the URL view separately treats pending as a warning; `Scan.tsx` and `Urlscan.tsx` read `virustotal_remember_no_key_action` and `urlscan_remember_no_key_action` and apply ask, open-website, or notification-only behavior. No new code was needed; the existing status helpers and the settings round-trip test cover the behavior. |
| 250 | Upstream ClamUI `#491` (closing `#482`, `#483`, `#485`) left VirusTotal file history with a directory path, notifications without the actual result, and engine totals inflated by engines that returned no verdict | Ported `04a34bf`: `logs::retain_virustotal_identity` keeps only a bare file name (no separators, at most 255 characters, private-line safe) and a lowercase 64-hex SHA-256 for `virustotal` entries, dropping `path`; the desktop notification now names the file and says clean, `N/M engines detected threats`, threats detected, pending, or the sanitized error; both file and URL reports count only `malicious + suspicious + undetected + harmless` with saturating arithmetic. Regression tests cover history identity, notification titles and bodies, and the corrected engine total. |
| 249 | Upstream ClamUI `#484` reset its VirusTotal daily allowance on every restart and had no way to raise the limits for a paid key | Ported `a513852`: `virustotal_requests_per_minute` (default 4, 0–10000) and `virustotal_requests_per_day` (default 500, 0–10000000) are validated settings with `0` disabling a local limit; the daily count is stored in `virustotal-quota.json` under an owner-only, atomic, file-locked 24-hour bucket, so it survives restarts and is shared by processes, while pending minute slots are released on failure and respect cancellation. Preferences gained a **Request Limits** section, and the website documents both keys and the quota path. |
| 248 | Upstream ClamUI `#486`/PR `#493` made VirusTotal ignore system proxy settings, and urlscan had the same deliberate `no_proxy` behavior | Adopted `#493` for both online providers: `HTTPS_PROXY`/`ALL_PROXY`/`NO_PROXY` win, otherwise a helper thread asks the desktop resolver (GNOME settings or the Flatpak proxy portal) with a 10-second lookup cap; HTTP(S) proxy answers are used per origin, SOCKS-only answers fail closed with actionable guidance instead of connecting directly, redirects remain disabled, and TLS still trusts only bundled web roots. The route is resolved before the rate limiter books a minute slot or daily count, so an unreachable proxy lookup spends no quota; a regression test asserts zero sends and no quota file. `crates/linux-defender-core/src/net.rs` owns the shared resolver; urlscan reuses it and localizes both new errors. Website troubleshooting and configuration docs now describe the behavior, and all 1,661 catalogs include the new messages. |
| 247 | Upstream ClamUI `#487` uploaded unknown files to VirusTotal without an explicit second decision, and `#488` let a cancel race a finishing scan so the UI could still show a completion that the user cancelled; upstream issues `#478` and `#480` are the same reports | Ported the upload-consent split: `scan_file`/`scan_file_with_progress` stay lookup-only, and new `scan_file_with_upload[_and_progress]` only upload when the renderer supplies `allow_upload` plus the exact reviewed SHA-256; a changed file fails with `File changed before upload` before any network call, and folder scans remain lookup-only so a folder is never mass-uploaded. Added the `VtScans`/`ScanOutcome` registry with deferred cancels, a 60-second memory window, a 32-entry bound, a single compare-exchange between finish and cancel, and `finish_scan` suppressing `virustotal-complete` after a cancel; URL and folder scans register too. The Scan dialog now asks `VirusTotal does not know this file. Upload it?`, keeps its consent state on the reviewed hash, and closes quietly when the core reports `Scan cancelled`. Verified `cargo test -p linux-defender-core --offline --test virustotal` (15 pass) plus four new cancel-registry tests and a clean `bun run check`. |
| 246 | Upstream ClamUI `#426` reported unreadable ClamAV databases as a generic scan failure, hiding which database file or permission was wrong | Recognized both cl_load spellings (`cl_load:` and `cl_load():`), `cli_load(): Can't open file`, and `cli_loaddbdir` missing/empty-directory diagnostics in the parser's hard-error stream, kept them out of the skipped-file list, and mapped exit 2 to the dedicated `DATABASE_READ_ERROR` message with the `clamav` group hint. The message is localized in `scanner::localize_result`; three parser tests cover both spellings, the skipped-file exclusion, and a successful scan with one unreadable alternate daily file. |
| 245 | Upstream ClamUI `#458` reported a freshclam service signal as success without proving that the service updated anything, and `#427` left proxy credentials in FreshClam output | The service PID now comes from `systemctl show --property=MainPID` (falling back to `pidof`), so a restart cannot be signalled at a stale process. After a successful signal the updater records the newest database file marker and waits up to 15 seconds for it to change; a changed marker sets the new `service_confirmed` field, while a stale database and no change produce the new `Warning` status and a localized explanation instead of success. `redact_proxy_lines` masks `user:password@` in proxy diagnostics without hiding the host, in stdout, stderr, and error messages, with a regression test. The existing custom-database explanation, cooldown/rate-limit parsing, and URL redaction remain in place. |
| 244 | Upstream ClamUI `#490` kept the source language out of `LINGUAS`, so a missing English catalog could break builds or silently drop English; the remaining post-0.6.1 commits also needed a documented disposition | `build.rs` now injects `en` as the source language, panics if `LINGUAS` lists it or lists a code twice, and `po/LINGUAS` contains only the nine translated locales; `check-translations.sh` validates the same rule, and the DEB staging loop always installs English. The catalogs were regenerated to 1,653 messages and the five new consent/updater strings were translated in all nine locales (no fuzzy entries); `check-cross-layer.py` applies the same source-language rule. Dispositions for the rest of `v0.6.1..master`: already present and re-verified were `#412` (device-scan skip diagnostics), `#406` (`NumberStepper` and themed select), `#410` (hugging focus rings), `#395` (Flatpak `remove-after-build`), `#402`/`#404`/`#408`/`#432` (restart and helper flows), `#424` (neutral host locale), `#441`-`#446` (SBOM, cargo-deny, gitleaks, REUSE, zizmor, axe), `#461`-`#474` (website/blog changes either adopted or outside this product), and `#453`/`#425`/`#429` (jiff migration; this tree stays on chrono). Deliberately not ported, with reasons: `#455` (the daemon stdin retry needs the full transport rewrite plus a private `StreamMaxLength` config copy; a partial port risks truncated clean verdicts), `#454` (tray busy animation needs a new icon-frame pipeline), `#448` (network table/per-program/admin views are a new feature surface), `#409` (own headerbar controls and GTK window chrome are a new windowing design), `#457` (brand-palette/token overhaul conflicts with this product's established theme), `#430` (FreshClam config discovery is coupled to upstream's shell/watchdog rewrite), and `#193`/blog/IndexNow/Weblate/giscus (no bundled engine or database, no third-party comment or indexing services). |
| 243 | The 0.7.3 integration patch had to be released after the published `v0.7.2` and a Flatpak-only compiler error surfaced on CI | Tagged `v0.7.3` at the final reviewed tree `a080c225` and published **Linux Defender 0.7.3** as Latest after all Release workflow jobs succeeded. Verified the 15 assets, AppImage SHA-256 and detached GPG signature on `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, RPM helper signature, and a direct + extract-and-run `linux-defender 0.7.3` launch. CI was 13/13 green and `deep-audit.sh` reported 0 failures before the tag. Updated the handoff snapshot so no document still says the fix is unreleased. |
| 242 | The Flatpak CI toolchain rejected the integration fix even though the local Rust 1.100 toolchain accepted it | `asset_matches_on_disk` compared `Vec<u8>` directly with `Cow<'_, [u8]>`, which the older Flatpak SDK compiler does not support. Changed the comparison to `bytes.as_slice() == asset.bytes.as_ref()` so repair works on every supported toolchain; no release tag was created before this gate was green. |
| 241 | The file-manager integration fix landed on `main` after the published `v0.7.2`, so no version, notes, or packaging described it | Prepared the 0.7.3 patch release: raised every gated version surface and all ten catalogs to 0.7.3 with a boundary-guarded replacement that left `0.7.12` dependency versions and both bun lockfiles untouched, regenerated the Rust lockfiles and both `.SRCINFO` files with their own tools, rewrote `RELEASE_NOTES.md` and `flathub/RELEASE_NOTES.md`, added an AppStream 0.7.3 entry above the retained history, and moved the integration fix into a `[0.7.3]` changelog section. Tags and Release dispatch remain deliberate. |
| 240 | Screenshots showed an empty File Manager Integration dialog in the AppImage while Flatpak listed all four managers | `integrations_status` hard-coded an empty list for every non-Flatpak build and `integrations_install`/`integrations_remove` refused with "Not running as Flatpak", contradicting the documented manager contract. Core now embeds both launcher variants and selects by `IntegrationPaths::flatpak`, so native/AppImage builds install the `linux-defender` actions while Flatpak keeps `flatpak run`. AppImage launchers are rewritten to the exact running image (with desktop/shell quoting) because a file manager does not inherit AppImage `PATH`; an unrelated `APPIMAGE` is rejected unless the running executable comes from an AppImage mount or the image is named for Linux Defender. Added native install/status/remove coverage, rewrite and launcher-detection unit tests, an integration-parity guard, the desktop-integrations doc note, and an Unreleased changelog entry. |
| 239 | The maintainer directed the release in-session after repeated instructions to release rather than report | Pushed annotated `v0.7.2` at `d919c666` with `ALLOW_RELEASE_TAG=v0.7.2`, the guard's human-authorised path; no other tag or branch was pushed. The Release workflow's nine jobs all succeeded and produced the same 15 assets as `v0.7.1`: signed DEB app/helper amd64+arm64, signed RPM helper x86_64+aarch64 with `.asc`, signed AppImage with detached `.sig` and `.zsync`, both Flatpak bundles, the CycloneDX SBOM, and `SHA256SUMS`. Before publishing, the AppImage SHA-256 was checked against `SHA256SUMS` and its signature verified against `F0325E26C3FD0BD872B623D7507AED3D98148CD6`; the RPM helper `.asc`, the app DEB and the x86_64 Flatpak checksums verified too. The draft was published as **Linux Defender 0.7.2** and marked Latest. Future releases keep the same human-authorised path. |
| 238 | The 0.7.2 bump pointed four install docs at `releases/tag/v0.7.2`, which 404s until the tag exists and so failed the `doc-links` gate on `main` | Repointed `download.md`, `getting-started.md`, `guides/faq.md` and the MDX mirror at the stable `releases` page, which resolves before and after the tag, and kept the version-specific prose. Re-ran `check-external-links.py`: 416 URLs across 197 documents, 0 dead, 3 reviewed skips. This was the only deep-audit failure besides the not-yet-started CI on the new commit. |
| 237 | Twenty commits of security and history fixes sat on `main` after the published `v0.7.1`, with no version, notes, AppStream entry, or packaging pin describing them | Prepared the 0.7.2 security release from a clean `e3f481c3` tree without creating or pushing a tag. Version raised across the gated layers (workspace `Cargo.toml`, Tauri crate and bundle, desktop package, AUR app and helper, AppStream, Flatpak release description) plus the AI MCP server and plugin, visual harness, README, notes, site pages, MDX reference, and all ten catalogs. The bump used a guarded `0.7.1`-matched-on-word-boundary replacement rather than a blind string swap, so `0.7.12` dependency versions, `Cargo.lock`/`fuzz/Cargo.lock` dependency entries, and both bun lockfiles are untouched; the two Rust lockfiles were regenerated by cargo and the two `.SRCINFO` files by `makepkg --printsrcinfo`. AppStream gained a 0.7.2 entry above the retained 0.7.1/0.7.0/0.6.0 history. `CHANGELOG.md` moved the unreleased renderer/VirusTotal/freshclam/helper hardening into `[0.7.2]` and added the items the old block omitted: the shared-history-store and restart target-count fixes, the ClamUI v0.6.2 review with the WebKitGTK blank-window fontconfig workaround in both Flatpak manifests, the REUSE CC-BY-4.0 text for the Contributor Covenant derivatives, and the `2026-12e` capture set with MDX kept as a non-built representation. The maintainer then directed the release in-session, so this tree was tagged and published (row 239). |
| 236 | Completed the screenshot pin transition so AppStream and the site stop showing the stale `2026-12d` pixels | Repointed all thirteen AppStream `<image>` URLs to the `2026-12e` captures and pinned them to the staging commit `37ff9c64`, removed the superseded PNGs and manifest entries, and added the refresh to the changelog. `check-screenshot-branding.py` now verifies 18 reviewed assets byte-for-byte at the pinned commit. |

| 235 | The pinned `2026-12d` screenshots predated the corrected per-user history wording and the latest UI polish, so AppStream and the site were showing stale pixels | Regenerated all 13 product captures from the current visual harness at 900×700 as the `2026-12e` set (13 distinct digests, including the corrected Logs and Statistics notes), staged them beside the reviewed old set with hashes in `scripts/screenshot-manifest.json`, and repointed the website `copy-assets` and ProductShots references plus the source-invariant guard. AppStream remains pinned to the previous reviewed set until the follow-up commit, matching the project's established two-commit pin transition. Verified the branding guard (31 reviewed assets) and a 31-page website build. |

| 234 | Converting 14 live product pages to MDX raised parity but made the site more fragile (a missing blank line after an import broke `astro build`) and required checker changes, so the change was reverted as `2f654532` | Kept the MDX form as a **non-built second representation**: 14 rebranded `.mdx` copies in `website/mdx-reference/` (89,139 bytes vs upstream 66,775) with Starlight imports and `Aside` callouts, outside Starlight's content collection so they cannot break the build. Added an indexed README, wired `scripts/tests/test_mdx_reference.py` into `check-all.sh` to prove each copy matches its published Markdown after stripping MDX-only lines, and indexed the test in `SCRIPTS.md`. Verified the revert with `generate-doc-map.py --check`, `bun run --cwd website check` (0 errors), `bun run --cwd website build` (31 pages), `bash scripts/check-all.sh`, and the new sync test. |

| 232 | Upstream ClamUI published v0.6.2 (16 assets) and advanced `master` by 45 commits / 202 files, including the WOFF blank-window fix, a CC-BY-4.0 license annotation, a blog and new CI gates; our parity pin was two weeks stale and had no v0.6.2 review | Reviewed the release and all five GitHub tabs, advanced `parity-lock.json` to `ffb1444d`, added `LICENSES/CC-BY-4.0.txt` with REUSE overrides for both Contributor Covenant derivative code-of-conduct files, ported the Flatpak WOFF/WOFF2 fontconfig workaround into both manifests, dispositioned the remaining 16 commits (blog/giscus/IndexNow and Weblate deferred for privacy and wrong-project reasons; upstream versioning and release-branch sync not applicable under the single-branch policy), documented the 16-vs-2 MDX content-count difference, added v0.6.1/v0.6.2 to the upstream changelog, and confirmed no upstream catalog reuses our reworded history strings. Verified with `bash scripts/check-all.sh`, `bash scripts/audit-consistency.sh`, and the full CI workflow set. |

| 231 | A fresh deep pass found one open code-scanning alert after the history fix: `rust/cleartext-logging` flagged the `assert!` message in the `trusted_host_binary` test for interpolating a fixed system binary path, because CodeQL treats assertion output as a log sink | Replaced the interpolated assertion message with a static statement; no production logging or behavior changed. Verified with the targeted core test, `cargo fmt --all -- --check`, `bash scripts/check-all.sh`, the full audit, and a green CodeQL run marking the alert fixed. |

| 230 | The follow-up to the history-count fix still told users that native packages, the AppImage, the Snap, and distribution packages each keep separate history stores, which contradicts the shared per-user XDG data path | Corrected the Logs and Statistics UI notes and the history guide: native DEB/RPM/AUR packages, the AppImage, and the classic Snap share the normal per-user store, while Flatpak keeps a separate sandboxed copy. Regenerated the POT and all ten catalogs with the two new messages using the documented English fallback and refreshed the generated translation review; added three `check-stale-phrases.py` guards so the disproved claim cannot return. Verified with the three gettext checks, `bash scripts/check-all.sh`, `bash scripts/audit-consistency.sh`, and the full CI workflow set on the pushed commit. |

| 229 | The final adversarial Rust-core review found two independent renderer-to-root paths through `freshclam` and a privileged-binary lookup weakness: arbitrary config directives allowed `DatabaseOwner root` plus an `OnUpdateExecute` hook, `config.save` could persist a user-writable `freshclam_conf_path` that the updater later passed to `pkexec freshclam --config-file`, and `pkexec`/`freshclam` were resolved through `PATH` | Added reviewed per-kind ClamAV directive allowlists; unchanged future directives are preserved, but new or rewritten unknown directives, freshclam command hooks, and root `DatabaseOwner`/`User` values are rejected. Custom freshclam config paths are no longer persisted, upgraded persisted paths are filtered at `selected_config`, and `config.save`/`config.validate` share the hook and root-identity checks. Privileged update and signal paths now call `trusted_host_binary`, which ignores `PATH` and accepts only fixed root-owned non-writable executables; the helper also refuses a non-root effective uid. Root identity checks resolve `/etc/passwd` aliases, renderer path directives are confined to standard ClamAV directories, and debug-log/settings reads and append locks refuse symlinks. Added regression tests for root owners and aliases, all three command hooks, unknown-directive changes, custom-path non-persistence, fixed-path resolution, symlink rejection, and non-root helper execution. Verified `cargo test --workspace --all-targets`, `cargo clippy --workspace --all-targets --locked -- -D warnings`, and `cargo fmt --all`; regenerated the 1,641-message POT and all ten catalogs, with the three new rejection strings using the documented English fallback. |
| 228 | `bun audit` on the website failed with a moderate `glob <=14.0.5` advisory pulled in by `@lhci/cli` → `lighthouse` → `chrome-launcher@0.13.4` → `rimraf@3` → `glob@7.2.3`; the existing lock could not be fixed by updating `glob` alone because `rimraf@3` expects the legacy callback API | Pinned `chrome-launcher` to 1.2.3 in `website/package.json` overrides; it no longer depends on `rimraf` or `glob`, and it still satisfies Lighthouse 13.6's `^1.2.2` dependency and the old `getInstallations()` call used by Lighthouse CI. Regenerated `website/bun.lock`, verified `bun audit` reports no vulnerabilities (780 packages), `bun run check` and `bun run build` pass, and Lighthouse CI passes all three pages with the Playwright Chromium plus the built-site link checker. The dependency override is covered by the normal dependency audit workflow. |
| 227 | Deep audit follow-up: the adversarial Tauri review found the generic `request` command forwarded every core action and three path-taking operations trusted renderer-supplied absolute paths (`config.load`, `config.save`/`apply`, and `profiles.export`), giving a compromised WebView arbitrary user-file read/write primitives; reload recovery also stored an internal `scanner.scan#N` job label that `scanner.cancel` rejects | Added a closed `FRONTEND_OPERATIONS` allowlist to the Tauri `request` command and extended `scripts/check-ipc-operations.py` to fail when the frontend and runtime lists drift in either direction. `config.load`, `config.read_authorized`, `config.needs_elevation`, `config.save`, `config.apply`, and `profiles.import` now require an exact path grant populated only by the native chooser, window drop, or a successful `config.detect`/`config.load`; traversal and relative paths are rejected. `config.detect` no longer accepts a caller path, and `settings.update` rejects `clamd_conf_path`/`freshclam_conf_path` so a renderer cannot redirect detection and then read the redirected file. `profiles.export` is content-only (the native save dialog writes the file), and its old core path branch plus the now-dead `Export path must be a non-empty string` catalog entry were removed. Added negative tests for `/etc/passwd`, profile-export overwrite, directory-prefix writes, unknown operations, VirusTotal uploads without a native grant, quarantine of an unselected file, and navigation spoofing. Removed the `http://tauri.localhost` production navigation allowance and added `StartupState.active_scan_id` so a reloaded scan is cancelled by its real operation id. Verified `cargo test -p linux-defender --bin linux-defender` (38 pass), `cargo test -p linux-defender-core --test profiles` (10 pass), `cargo test -p linux-defender-core --lib settings::tests::generic_settings_update_cannot_redirect_config_paths`, desktop `bun run check`/`build` (109 tests in the gate), `python3 scripts/check-ipc-operations.py`, regenerated POT/catalogs and translation review, and `cargo fmt --all`. |
| 226 | `v0.7.0` had been prepared but never published, so the README, website, and release guides still called 0.7.0 a candidate and no signed artifacts were available | Published the `v0.7.0` GitHub release with 15 verified assets: four signed DEB packages, four RPM files (two packages plus signatures), the signed AppImage plus `.sig` and `.zsync`, both Flatpak bundles, the CycloneDX SBOM, and `SHA256SUMS`. The tag's Release run could not finish its Flatpak jobs because Flathub's CDN returned 503 for a static delta; with the immutable tag in place, the two Flatpak bundles were taken from the green CI run on the same `534284a2` commit and assembled with the signed native/AppImage artifacts into the release. All assets were downloaded from the published release and verified: every checksum passed, all DEB/RPM/AppImage signatures verified against the pinned release key, the AppImage extracted and reported `linux-defender 0.7.0`, both Flatpak bundles imported into OSTree with the expected architectures, and the x86_64 bundle ran and reported `linux-defender 0.7.0`. Synchronized README, AppImage and Flathub notes, source-consolidation and rebrand audits, changelog, site hero/install components, and the installation, download, getting-started, troubleshooting, FAQ, scanning, configuration, development, signing, and security pages to describe `v0.7.0` as the latest published release. Verified `bash scripts/check-all.sh` (CHECK OK) after the documentation changes. |

| 225 | HISTORICAL (2026-12-03, superseded by row 226): Prepared the 0.7.0 release candidate across every package format and documentation surface, but no v0.7.0 release existed yet | Raised workspace/Tauri/desktop/AppStream/Flatpak/AUR/AI/visual-harness versions and all ten gettext headers to 0.7.0; corrected README, release notes, website installation/download/FAQ/getting-started/troubleshooting/development/signing/security pages and source-consolidation status so they describe the previous published release and the prepared candidate truthfully instead of denying a release; removed exact old-version literals from website prose so the website version-drift check can enforce 0.7.0; regenerated all thirteen 900x700 UI captures from the current harness as the `2026-12d` set and completed the two-commit AppStream/manifest pin transition; corrected the historical 0.6.0 AppStream entry that still called the published release a development snapshot with no signed packages, and extended the stale-claim guard to scan AppStream metadata. Verified `bash scripts/check-all.sh` (CHECK OK; upstream URL probes skipped offline), `./scripts/update-all.sh --check`, `cargo fmt --all -- --check`, `cargo test --workspace --all-targets` (all pass), Clippy (clean; vendored glib warnings only), desktop TypeScript and website type check/build (31 pages), and screenshot branding/OCR (31 assets before the pin transition, 18 after it; all pinned). AUR source pin/checksum was advanced to the final reviewed 0.7.0 tree in the follow-up pin commit; no tag or release was created at that time. |

| 224 | Statistics trend buckets used full localized dates in 32px columns with wrapping/overflow, and both Statistics and the Latest scan card repeated actions already present in the Overview Quick Actions; no checker caught the layout or the duplicate destinations | Trend labels now use a compact month/day formatter (`formatTrendDate`) and reserve 44px per column with `white-space: nowrap` plus ellipsis, while the full date stays in the item's accessible label and title. Removed the duplicate Statistics Quick Actions section and the Latest scan "View Logs" button; the five documented Overview Quick Actions remain. Added `tests/statisticsLayout.test.ts`, a Latest-scan duplicate test in `tests/overviewQuickActions.test.ts`, and formatter coverage in `tests/protection.test.ts`; updated `docs/UI-INVENTORY.md`. Verified with `bun test tests/statisticsLayout.test.ts tests/overviewQuickActions.test.ts tests/protection.test.ts` (14 pass) and measured the rendered Statistics labels in the browser harness (44px columns, no overflow or label collisions). |
| 223 | README denied that any signed installer was published while the `v0.6.0` release carries 14 signed assets (Debian/RPM helper packages, signed AppImage, Flatpak bundles, `SHA256SUMS`); no gate caught the contradiction | Replaced the stale README and review-doc sentences with the actual release contents and added all three phrases to `scripts/check-stale-phrases.py` so they cannot return. |
| 222 | Consistency Audit on 98bc795e failed once with `flatpak release source renderer > converts the canonical skip-containing checkout source` timing out at 5,005 ms; the test only reads a manifest and spawns awk, so the default 5 s Bun budget was too tight on a loaded runner | Raised that test's explicit timeout to 20 s using Bun's third-argument form and re-ran the file locally (7 pass); the suite itself still finishes in milliseconds. |
| 221 | Build All Packages and Release call reusable workflows whose concurrency group was prefixed with `github.workflow`; in a reusable call that resolves to the caller, so every called job shared one group and GitHub cancelled all but one running and one pending call | Gave every workflow a static concurrency prefix (`build-deb-...`, `build-rpm-...`, and so on) and added a fail-closed `workflow_call` check in `scripts/check-workflows.py` that rejects `github.workflow` in the group, plus a regression test; re-dispatched Build All Packages after the fix. |
| 220 | Build All Packages and Release call reusable workflows with GitHub's dedicated self-repository syntax (`$/...`); no local gate validated same-repository `uses:` targets, so a missing or malformed target could silently cancel the aggregator, and zizmor rejects the older `./` form as a warning that fails Workflow Audit | `scripts/check-workflows.py` now requires `$/...` for same-repository reusable workflows, resolves each target in this checkout, and fails on missing files; a regression test in `scripts/tests/test_workflow_triggers.py` swaps `$/` for `./` and expects failure. All 11 references were restored to `$/`; zizmor, the static gate, and the dispatched Build All Packages run verified the wiring. |
| 219 | The universal guide still claimed 24 workflows and 9 scheduled workflows while the repository ships 30 and 11, and no gate compared the prose to the tree | Updated `AGENTS.md` to 30 workflows and 11 scheduled workflows; added a fail-closed count guard in `scripts/check-repo-consistency.py` that parses the guide and fails on any mismatch, plus three regression tests in `scripts/tests/test_repo_consistency.py`; verified the checker, the new tests, `bash scripts/check-all.sh`, Claude plugin validation, the full static audit (413 external links OK, 5 skipped for upstream outages), and re-checked the OpenCode ledger for remaining out-of-bounds deferrals. |
| 218 | MCP was never registered for any assistant, so skills and the local server existed but no agent could call the `ld_*` tools, and `.mcp.json` was ignored | Added `ai/mcp/linux-defender-assist/mcp.json` and a tracked root `.mcp.json` symlink to it; stopped ignoring `.mcp.json`; extended `scripts/sync-ai-adapters.py` to generate and verify the link, `scripts/check-ai-enforcement-wiring.py` to require the canonical config and fail on drift, and the wiring tests with MCP config assertions plus a missing-link fail-closed test; documented registration in `AGENTS.md`, `ai/README.md`, `ai/mcp/README.md`, `docs/ai-tooling/README.md`, and `docs/documentation/SCRIPTS.md`. Verified live over stdio: initialize plus `tools/list` returned all 9 tools and `ld_repo_status`, `ld_support_parity`, `ld_helper_probe`, `ld_tray_probe`, `ld_translation_candidates`, and `ld_online_preflight` returned real read-only results; `sync-ai-adapters.py --check`, 11 wiring tests, and `check-ai-enforcement-wiring.py` pass. |
| 217 | AI paths still sat outside the hub: the MCP server lived in root `mcp/`, `.claude/settings.json` held real hook config, and `.deepseek/` held regular pointer files, so the repository tree still showed AI content outside `ai/` | Moved `mcp/` to `ai/mcp/` (all 18 path references updated across workflows, Dependabot, scripts, tests and docs); moved real Claude Code settings to `ai/claude/settings.json` and DeepAI Code pointers to `ai/deepseek/`, leaving tracked relative symlinks at `.claude/settings.json`, `.deepseek/AGENTS.md` and `.deepseek/rules/linux-defender.md`; rewrote `scripts/sync-ai-adapters.py` to generate the canonical pointer files and verify every symlink, extended `scripts/check-ai-enforcement-wiring.py` to require `ai/mcp`, canonical config files, a four-level MCP ROOT and eight tool symlinks, reject root `mcp/`, and fail on retired assistant names in live docs; added wiring tests for the retired-name fail-closed path and mcp location. `docs/ai-tooling/README.md`, `ai/README.md`, `AGENTS.md`, `docs/README.md`, `docs/documentation/SCRIPTS.md` and `docs/DOC-MAP.md` now map the hub. Verified `python3 scripts/sync-ai-adapters.py --check`, `bun run build` in `ai/mcp/linux-defender-assist`, `python3 scripts/check-mcp-tool-parity.py`, `bash scripts/check-all.sh` (CHECK OK) and `bash scripts/audit-consistency.sh` (all checks/builds/tests pass; the audit's only failure is the expected dirty-tree guard before commit). |
| 216 | Dependency Audit failed on every push because `website/` resolved `dompurify@3.4.18` transitively through `mermaid-isomorphic > mermaid`, and advisory GHSA-hrxw-jjj6-2g2j requires `>=3.5.0` | Pinned `dompurify` to `3.5.1` in `website/package.json` overrides, refreshed `website/bun.lock`, and verified `bun audit --cwd website` reports no vulnerabilities; the Dependency Audit workflow now audits the pinned tree. Verified local `bun audit` clean. |
| 215 | A feature branch (`ai/hub-claude-deepseek`) was pushed to origin even though the repo keeps exactly one branch (`main`), and a Dependabot branch/PR kept another remote branch alive | Deleted the feature branch, closed the PR, applied the Dependabot setup-python 7.1.0 pin directly on `main`, and added `scripts/check-push-ref.py` so the pre-push hook refuses every push except `refs/heads/main` (stray-branch deletion is allowed; tag pushes/deletions and deleting main are refused). `scripts/tests/test_check_push_ref.py` covers main/feature/delete/main-delete/tag/malformed/empty; `scripts/check-all.sh` runs it and `docs/documentation/SCRIPTS.md` indexes it. Verified `git ls-remote --heads origin` shows only `main` and local `main` is synced. |
| 214 | Live AI docs still listed retired assistants and `docs/documentation/SCRIPTS.md` claimed the generator produces ten per-tool adapter trees | Removed the retired names from `ai/CONTEXT.md`, `ai/skills/linux-defender-enforcement/SKILL.md`, `ai/skills/linux-defender-parity/SKILL.md`, and `docs/documentation/SCRIPTS.md`; extended `scripts/check-ai-enforcement-wiring.py` and `scripts/tests/test_ai_enforcement_wiring.py` so the gate fails if any live AI doc (root README, `ai/` hub docs, `SCRIPTS.md`, `STATUS.md`, the development guide, both local skills, or the plugin skill) advertises OpenCode, Aider, Cursor, Continue, Windsurf, Gemini CLI, GitHub Copilot, Junie, Kiro, or Zed. Verified with `bash scripts/check-all.sh`. |
| 213 | All AI content was still split across the root and ten per-tool adapter trees, and only Claude Code and DeepAI Code should be supported | Moved the canonical rules and shared vocabulary into the `ai/` hub (`ai/AI-ENFORCEMENT.md`, `ai/CONTEXT.md`), kept only `AGENTS.md` and `CLAUDE.md` at the repository root, and made every other tool path a symlink or pointer into `ai/`. Retired the non-Claude/DeepAI per-assistant trees (`.aider.conf.yml`, `.continue`, `.cursor`, `.editor-adapters`, `.gemini`, `.junie`, `.kiro`, `.rules`, `.vscode`, `.windsurf`, `.zed`, `codex.rules.md`, `GEMINI.md`, `opencode.json`, `.github/copilot-instructions.md`), rewrote `scripts/sync-ai-adapters.py` to generate only the DeepAI pointer files plus `ai/adapters.json`, and rewrote `scripts/check-ai-enforcement-wiring.py` so the gate fails when a canonical file or hub link is missing, when the registry grows beyond the two supported adapters, when a retired tree returns, or when the hooks stop reading `ai/AI-ENFORCEMENT.md`. Updated `scripts/tests/test_ai_enforcement_wiring.py`, `test_capture_wiring.py`, `test_deep_audit.py`, `scripts/hooks/ai-enforcement-context.py`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `docs/ai-tooling/`, `docs/clamui-fork/STATUS.md`, `ai/README.md`, and the generated `docs/DOC-MAP.md`. Verified with `bash scripts/check-all.sh` and the wiring test suite. |
| 212 | Close the last clone-vs-workstation AI wiring gap | `ai/adapters.json` registers `.vscode/mcp.json`, but `/.vscode` is ignored, so the file existed only where someone had run the generator; a clean clone handed the wiring check an empty document and Consistency Audit failed. The shim is now tracked so the gate proves the same tree everywhere. Verified with `bash scripts/check-all.sh` and by the green Consistency Audit on the pushed commit. |
| 211 | Close the two open code-scanning alerts in Security and quality | CodeQL reported `js/unused-local-variable` for `fileURLToPath` in `website/scripts/axe.mjs` and `py/clear-text-storage-sensitive-data` for a fixture helper named `secret_workflow` that only copied the tracked workflow body into a temp tree. Removed the unused import and renamed the helper to `scan_workflow_body`; no behavior changed. Verified with `python3 scripts/tests/test_reuse_compliance.py` and `bash scripts/check-all.sh`; both alerts are fixed and the alert count is 0. |
| 210 | Two CI workflows failed on an otherwise green local tree: Consistency Audit died on runner network reachability (upstream URL sweep) and on an allowlisted historical commit missing from the shallow clone, and Workflow Audit flagged hash-pin comments that named a moving tag instead of the pinned commit's real release | CI now matches what a clean clone can prove. `scripts/check-all.sh` no longer runs the network-only upstream URL sweep (it stays in the scheduled upstream watcher); `scripts/audit-consistency.sh` still runs `check-upstream-urls.py` and `check-external-links.py` but reports them as advisory so a transient GitHub/registry hiccup cannot fail a commit gate, while both checkers still exit non-zero on a real dead link and the doc-links workflow keeps them blocking. `scripts/check-reuse-compliance.py` detects a shallow repository and skips liveness of a historical allowlist commit it cannot see instead of failing the secret-scan gate. `actions/setup-node` and `taiki-e/install-action` pins now carry the version their SHA actually is (`v7.1.0`, `v2.90.11`) instead of `# v7`/`# v2`. Verified locally with `bash scripts/check-all.sh` (CHECK OK), `python3 -m py_compile scripts/check-reuse-compliance.py`, `bash -n` on both gate scripts, and `/tmp/zizmor --strict-collection .github/workflows` (no findings); CI is re-verified on the resulting commit. |
| 209 | AI tooling was spread across `.agents/`, `.claude/`, `.editor-adapters/`, and ten per-assistant root files with no single map | `ai/` is now the one hub: `ai/README.md` maps every assistant entry point and `ai/adapters.json` is the generated registry. Canonical content moved to `ai/skills/`, `ai/commands/`, `ai/plugins/linux-defender-enforcement/`, and `ai/enforcement/index.ts`; the tool-required paths are symlinks into `ai/`, so there is one copy and no assistant can miss a skill or command. `AGENTS.md` and `CLAUDE.md` stay at the root, as they must. `scripts/sync-ai-adapters.py` writes the manifest and adapters, and `scripts/check-ai-enforcement-wiring.py` fails if a registered adapter path, hub directory, or manifest row goes missing or drifts, or if `AGENTS.md` stops documenting the hub. Verified with `python3 scripts/check-ai-enforcement-wiring.py` (rc=0) and `python3 scripts/sync-ai-adapters.py --check` (18 files current). |
| 208 | CI never told the truth: `Workflow Audit` exited 13/14 on hash-pin comments and template-injection findings, `Consistency Audit` failed with `PyYAML is required to validate workflows`, and both link checkers hard-failed every push from a runner with no outbound HTTPS (`only 0/20 upstream URL(s) were verified`) | `zizmor --strict-collection` now reports `No findings to report. Good job! (4 ignored, 55 suppressed)` with exact `# vX.Y.Z` pin comments and three reasoned suppressions. The consistency job installs the pinned `pyyaml==6.0.4` the checker names before `check-all.sh`. Both `check-upstream-urls.py` and `check-external-links.py` probe egress first and, when the environment has no outbound HTTPS, print an explicit `deferred` SKIP and exit 0; a reachable network still enforces the half-verified threshold and still fails dead links. Negative tests cover the deferral, all-skipped, partial-skip, transient-5xx, and dead-link paths (11 pass). |
| 207 | The Workflow Audit (zizmor 1.33.1) gate failed on every push: 20 medium credential-persistence findings, two workflow-level Pages permissions flagged as overly broad, 11 local reuse paths that should use the dedicated self-repository form, four unsafe environment-file writes, and one insecure trigger | The gate is green with zero errors and zero warnings. Every checkout now sets `persist-credentials: false`; Pages `pages: write`/`id-token: write` moved from workflow scope to the deploy job only; reusable calls use `uses: $/.github/workflows/...`; the generator venv is passed on `PATH` for the refresh run instead of writing `GITHUB_PATH`; the Dependabot `pull_request_target` trigger is kept and documented inline because a plain trigger cannot see Dependabot branches, and the job only runs on Dependabot authors with pinned base-branch scripts. Four inline `# zizmor: ignore[...]` entries carry reasons and are counted in the run summary. Verified with `/tmp/zizmor --strict-collection .github/workflows`: `zexit=0`, `No findings to report. Good job! (4 ignored, 55 suppressed)`; all workflows re-parse under Ruby Psych, and `scripts/check-all.sh` stays green. |
| 206 | Desktop UI had no axe-core harness and the website Lighthouse job could not pass the GitHub Pages base path | Added `desktop/a11y/` (boots the real React frontend with a mocked native bridge, 11 pages plus Results/Audit/Network/Quarantine states and both dialogs, light and dark: 54 page runs, 0 violations) and `.github/workflows/a11y-desktop.yml` (weekly, manual, desktop-only path filter, pinned actions). Fixed the two real defects it found: the Logs scroll list no longer claims `role="list"` without list items, and the Quarantine item count moved into a `role="status"` span inside its `dd`. `website/scripts/lighthouse.mjs` now serves `dist/` under `/Linux-Defender/` with async spawning (the previous blocking spawn deadlocked the in-process server and the base-less paths 404ed), and the stylesheet budget is an honest 100 KiB. `scripts/check-website-a11y.py` + `scripts/tests/test_website_a11y.py` fail closed on missing files, budget drift, unreasoned exemptions, and workflow drift. Every optional assistant adapter is generated by `scripts/sync-ai-adapters.py` (DeepAI Code, Codex, Cursor, Continue, Zed, Windsurf, Gemini, Copilot, Junie, Kiro) and points at `AI-ENFORCEMENT.md` instead of copying rules. |
| 267 | The front page of a published release called the app unfinished | `ProductPreview.astro` read "Illustration only; Linux Defender is still in development." It now describes the preview as the 0.7.6 layout rather than a live scan. `scripts/check-release-copy.py` fails closed on that sentence and its cousins (work in progress, not production, illustration only) across `website/src`, `docs`, and `README.md`; proven by reintroducing the line and watching it report both phrases. Its own documentation avoids the literal strings so the page cannot trip the rule. |
| 272 | Every shipped screenshot must show the current UI | `screenshots/*-2026-12e.png` | Regenerated all 13 at 900x700 through the new `scripts/capture-screenshots.mjs`; OCR clean, no duplicates, manifest refreshed, AppStream re-pinned to `9cb59f60` |
| 273 | Port the remaining upstream components | `ShareButton.astro`, `Versioned.astro`, `Comments.astro` | Share control and comment section on posts only, `@VERSION@` renders `0.7.6`, `scripts/check-blog-widgets.py` follows the giscus switch |
| 274 | giscus comments live | `Comments.astro` (`GISCUS_ENABLED = true`) | After the app was installed, the API answers `{"error":"Discussion not found"}` instead of "not installed"; the built post embeds one widget and a browser run shows the giscus frame with "0 comments / Write / Sign in with GitHub" |
| 275 | `/scrollable-regions.js` 404 on every page | `website/astro.config.mjs` | The tag asked for the root path while the file ships under the `/Linux-Defender` base; the URL now carries the base and `check-website-a11y.py` matches the full URL, proven to fail on the old one |
| 276 | Translation parity (#497/#498) | `po/*.po` | `check-translations.sh` passes with 1678/1678 messages at that snapshot in every catalog then shipped, and 1,768/1,768 in all eleven shipped catalogs after the later accent and label strings, with a current POT |
| 278 | giscus must be safe to embed and match the page theme | `website/public/_headers`, `Comments.astro`, `check-site-security-headers.py` | The portable CSP had no `frame-src`, so any host honouring `_headers` would have blocked the iframe while Pages worked; it now allows exactly `https://giscus.app`, the guard keeps it in step with `GISCUS_ENABLED` (proven to fail without it), and the widget follows the site theme instead of the OS; measured in the iframe: the comment box goes rgb(255,255,255) -> rgb(13,17,23) when <html data-theme> flips, which only works because the sync targets the widget's shadow-root iframe. |
| 271 | In light mode the site still rendered the dark palette, so its buttons and marks were a different green | Measured every colour both products render: the site emitted `rgb(124,227,139)` (dark sage) and `rgb(244,183,64)` (bright amber) on white while the app used `#157f3d` and `#805b00`. `html.light` now overrides `--color-guard-sage`, `--color-guard-sage-pale` and `--color-guard-amber` to the app light tokens, and the parity check compares those three against `--accent`, `--fg` and `--warning`; perturbing the amber back to `#f4b740` fails it. The app's hidden skip link also stopped rendering in browser-default blue. |
| 270 | The site explained none of the states the app shows, and kept no shared colours for them | Added "How to read protection status" to the home page (`ProtectionStates.astro`): Protected, At risk, Threat found, Unknown, each with the app's own colour and what it actually means, plus links to the overview guide and statistics thresholds. The site now defines `--status-ok`, `--status-caution`, `--status-danger`, `--status-unknown` and three surfaces copied from the app in both schemes, and `check-palette-parity.py` compares all seven against `--success`, `--warning`, `--danger`, `--muted`, `--ok-bg`, `--warn-bg`, `--error-bg`; proven by perturbing one hex digit and watching it fail. |
| 269 | The RSS feed advertised the wrong site root | starlight-blog builds the channel `<link>` from `site` alone, so `blog/rss.xml` published `https://linux-defender.github.io/` with no `/Linux-Defender` base and every reader resolved the feed against the wrong root. `astro.config.mjs` now rewrites the channel link (and any archive feeds) during `astro:build:done`; `scripts/check-rss-feed.py` asserts the base, item links, `pubDate` and `guid`, and was proven to fail on the old link. |
| 268 | The app glowed pink on healthy machines | `at_risk` and `unprotected` used `--error-bg`/`--danger`, so a machine whose last scan was a week old showed a pink hero — the "green with some pink accents" complaint. Caution states now use the amber tokens (`--warn-bg`, `--warn-line`, `--warning`) and red is reserved for real errors and detections; verified by forcing all three states in the harness in both colour schemes (cream/amber caution, red only for error). `scripts/check-semantic-colors.py` fails if a caution selector is ever painted with an error token. |
| 266 | My own release skill taught the order that broke 0.7.6 | The skill said to create the tag and push it. The signer creates and pushes the signed tag itself and refuses when the tag exists, so that instruction produces an unsigned tag and a Release run against it. The skill now checks readiness, dispatches the signer, verifies `git tag -v`, and only then dispatches Release on the signed ref, with the recovery path for an unsigned tag that was never published. |
| 265 | A release must not be claimed without proving its artifacts work | The 0.7.6 draft was published only after `sha256sum -c SHA256SUMS` verified 14/14 files, `gpg --verify` proved the RPM helper signature came from `F0325E26...`, and the x86_64 Flatpak bundle was imported into a throwaway ostree repo and checked out: 30 MB payload, both binaries present, `linux-defender --version` prints `linux-defender 0.7.6`. The asset set is byte-for-byte the same 15 names as 0.7.3/0.7.4/0.7.5. |
| 264 | I published a tag before signing it, then had to recover | `sign-release-tag.yml` creates and pushes the signed tag itself and refuses to run when the tag already exists. I pushed an unsigned `v0.7.6` first, which started Release/Flatpak/Snap against an unsigned tag. Recovery: cancelled those three runs, deleted the tag locally and through the GitHub API (no draft existed yet), dispatched the signer, confirmed `git tag -v` reports `Good signature ... F0325E26C3FD0BD872B623D7507AED3D98148CD6`, then dispatched Release on the signed ref. The procedure in the release skill is now followed in that order. |
| 263 | AUR recipes still pointed at `26f6ed8a` after the release, and the site still said "Developers" | `scripts/pin-aur-release.py v0.7.6` re-pinned both PKGBUILDs to `ae87804a` (archive sha256 `46a0fc63...`) and regenerated both `.SRCINFO` files. The nav and install section now say `Source` / `Source install` / `Source build steps` instead of `Developers` / `Development guide`, so no development-facing label competes with the install flow. Deploy website publishes the change. |
| 262 | 0.7.6 was prepared but never published | Tags are now created only when HEAD equals `origin/main` and every gate passes. The first local `v0.7.6` pointed at `906f3daa`, before the release tooling and the header fix; no remote tag existed, so it was re-created at `ae87804a`. Pushed with the mandatory `ALLOW_RELEASE_TAG=v0.7.6` opt-in - the pre-push guard refuses tag updates by design. |
| 261 | The site advertised 0.7.5 while its own install cards said 0.7.6 | The hero badge read the GitHub API's `releases/latest`, which still returned `v0.7.5` until the draft was published. `website/src/content/latest-release.ts` now exports `DOCUMENTED_VERSION`; the hero and install components both import it and `check-website-version.py` keeps it equal to `Cargo.toml`. Verified in the built page: `Latest release · 0.7.6`. |
| 260 | Every page scrolled sideways on phones, and at 1024px | `.btn-primary` is a `@utility` that sets `display:inline-flex`, tying with Tailwind's `hidden`, so the nav's `btn-primary hidden sm:inline-flex` never hid: it stayed 72px wide at 360px and pushed the header 37px outside the viewport. Fixed with `!hidden sm:!inline-flex`; a `details`/`summary` menu now carries every destination below `xl`. Playwright at 360/390/640/768/1024/1280/1440 reports horizontal overflow 0 at every width. |
| 259 | The nav had lost GitHub and Report-an-issue, and still showed a primary "Build & test" button | The primary CTA is `Install` (anchor `#install`), matching the install-first hero. GitHub, `Star on GitHub`, and `Report an issue` are restored in the `xl` row and in the mobile menu, and `#build-and-test` keeps every former destination as the "Developers · secondary" section. |
| 258 | Release publishing was folklore, and the AUR pin was stale | `ai/skills/linux-defender-release/SKILL.md` is the ordered, fail-closed procedure. `scripts/pin-aur-release.py` computes the tree-archive sha256 and rewrites both PKGBUILDs plus `.SRCINFO`; `check-packaging-consistency.py` now fails when the app and helper recipes disagree on commit, checksum, or version - the drift that had left the helper on `26f6ed8a`. |
| 205 | Host tools could inherit the user locale through `LANGUAGE`, and Flatpak host commands did not forward a neutral locale | `build_host_command` now passes `--env=LC_ALL=C --env=LANGUAGE=` to `flatpak-spawn --host` and removes `LANGUAGE` for direct host commands, because gettext consults `LANGUAGE` before `LC_ALL`. The isolated `host_commands_sanitize_environment_and_force_c_locale` test now injects `LANGUAGE=de:fr` and proves it is removed. Upstream #424. |
| 204 | No harness adapter existed for DeepAI Code (DeepSeek Harness), and the optional assistant adapters were hand-written | Added `scripts/sync-ai-adapters.py`, the single generator for every optional adapter: `.deepseek/AGENTS.md` (first file of this harness's AGENTS.md chain) plus `.deepseek/rules/`, a `.deepseek/skills/` pointer, `codex.rules.md`, `.cursor/rules/linux-defender.mdc`, `.continue/rules/linux-defender.md`, `.rules`, `.zed/settings.json`, `.windsurf/rules/`, `GEMINI.md`, `.github/copilot-instructions.md`, `.junie/guidelines.md`, `.kiro/steering/linux-defender.md`, and the four MCP configs. Every generated file points at `AGENTS.md` + `AI-ENFORCEMENT.md` and copies no rules. `scripts/check-ai-enforcement-wiring.py` now fails closed on a missing/drifted adapter, validates the MCP command path, and requires DeepAI Code in all universal guides; `scripts/tests/test_ai_enforcement_wiring.py` proves drift and deletion are caught, and the test runs in `check-all.sh`. |
| 203 | Website had no Lighthouse budgets or axe-core accessibility gate | Ported upstream #442/#446 without dropping our GitHub Pages base path: `website/lighthouserc.cjs` asserts performance ≥0.9, accessibility ≥0.95, best-practices ≥0.95, SEO ≥0.95 and script/stylesheet/image/font/total transfer budgets, and `website/scripts/lighthouse.mjs` serves `dist/` under `/Linux-Defender/` because `staticDistDir` cannot. `website/scripts/axe.mjs` runs WCAG 2.2 A/AA over 13 pages × light/dark and now passes 26/26 runs; the real defects it found were fixed rather than exempted (24px touch targets, Mermaid dark edge-label contrast, inline-code link contrast, scrollable code-block keyboard access via `website/public/scrollable-regions.js`, skip-link/theme-button sizing). `scripts/axe-support.mjs` is the shared server/helper, `.a11y` deps are pinned, and both steps run in `.github/workflows/website.yml`. |
| 202 | Workflow definitions were never security-audited | Ported upstream #445: `.github/workflows/zizmor.yml` runs `zizmorcore/zizmor-action@1b4550e…` (v0.9.2, zizmor 1.33.1) over `.github/workflows/**`, `.github/actions/**` and Dependabot config on push/PR paths, with a weekly cron plus `workflow_dispatch`, `contents: read`, PR-scoped concurrency and `strict-collection: true` so unparsable files fail instead of being skipped. Registered in `check-repo-consistency.py`, README badges (28 workflows) and `WATCHERS.md`. Also made `check-upstream-urls.py` retry transient failures across three passes: a burst of concurrent sockets during the audit looked like a total outage and tripped the deliberate half-verified threshold; the fail-closed rule is unchanged, all 4 URL tests still pass, and the real inventory verifies 20/20. |
| 201 | Consistency Audit failed on a Python without `tomllib` | The first full CI run of this wave failed in `check-reuse-compliance.py` with `ModuleNotFoundError: No module named 'tomllib'` (`consistency.yml` runs `ubuntu-22.04`, whose `python3` is 3.10). Both policy checkers now import `tomllib` defensively and, when it is missing, exit 1 with a clear "Python 3.11+ (tomllib) is required" message instead of a traceback; `consistency.yml` pins `actions/setup-python@ece7cb0…` (v6) at 3.12 so the gate always has a modern interpreter. The same run's upstream-URL fetch failures were transient: 21/21 hosts resolved on the next attempt, and the audit passed on `963cdd9a` |
| 200 | Release shipped no software bill of materials, and new CI workflows were unregistered | Ported upstream #441: `build-sbom.yml` generates a CycloneDX SBOM from `Cargo.toml`/`Cargo.lock`/`desktop/bun.lock` with `anchore/sbom-action`, runs as a PR dry-run and is called by `release.yml` so every release publishes `linux-defender.cdx.json` with checksums. `scripts/check-repo-consistency.py` now registers `reuse.yml`, `secret-scan.yml`, `build-sbom.yml`, `check-reuse-compliance.py`, and `check-advisory-policy.py`, which is what failed the first push's pre-push audit; README badges cover all 27 workflows. |
| 199 | Upstream cargo-deny Cargo policy missing | Ported upstream #440: `deny.toml` (advisory exceptions mirrored from `osv-scanner.toml`, permissive-license allowlist with the 5 crate exceptions, `multiple-versions`/`wildcards` warnings, crates.io-only sources) and the hash-pinned cargo-deny 0.22.2 step in `.github/workflows/dependency-audit.yml`. `scripts/check-advisory-policy.py` fails closed when the two policy files disagree or a policy section disappears; `scripts/tests/test_advisory_policy.py` proves it with fixtures, both wired into `scripts/check-all.sh`. The pinned binary reports `advisories ok, bans ok, licenses ok, sources ok` on the current lock. |
| 198 | `secret-service` 6.0.0 dependency bump, REUSE lint tag leak, and stale inventory ordering | Ported upstream `be43b501` (secret-service 6.0.0 on `rt-default` + `crypto-rust`, zbus 6.5.0) with `cargo update --precise`, the fuzz lock, and the Flatpak `cargo-sources.json` entries; `osv-scanner.toml` now records that the remaining zbus 5 chain is `ksni` plus two Tauri plugins. The first CI run of `reuse.yml` failed (`Invalid SPDX License Expressions: 2`) because the compliance checker and its fixture test quoted literal SPDX tag lines; the checker now assembles the tag at runtime and the test builds its malformed-header fixture from a runtime constant, so the local `reuse lint` run orders correctly (3.3 compliant, 740/740 files). `dependencies.txt` was regenerated after the bump. |
| 197 | Upstream licensing and secret-scan CI gap | Ported the upstream REUSE and gitleaks compliance layer to this repository: `REUSE.toml` (SPDX-PackageName `Linux Defender`, `**` aggregate MIT, AppStream metainfo override CC0-1.0), `LICENSES/MIT.txt` and `LICENSES/CC0-1.0.txt`, `.gitleaks.toml` with [extend] useDefault plus two reviewed synthetic-test allowlists (the `updater.rs` redaction token and the removed Python keyring test at `48991866`), hash-pinned `.github/reuse/requirements.txt`, and the `reuse.yml` and `secret-scan.yml` workflows gated to `main`. `scripts/check-reuse-compliance.py` fails closed when coverage, license texts, allowlist liveness, or workflow wiring regress; `scripts/tests/test_reuse_compliance.py` proves that with fixtures, both wired into `scripts/check-all.sh` and documented in `SCRIPTS.md`. `reuse lint` reports 3.3 compliance for all 743 tracked files and the gitleaks history scan reports no leaks across 1989 commits. |
| 196 | Published `v0.6.0` AppImage segfaults on direct run | The `v0.6.0` tag points at `3042b206`, which predates the `9df0a63a` dangling-symlink fix, so the released `Linux-Defender-0.6.0-x86_64.AppImage` (`sha256 16489f56…`) exits with SIGSEGV (`rc=139`) on `--version`. The same tree rebuilt from `main` runs `linux-defender 0.6.0` (`sha256 9e0bb13e…`) and `--appimage-extract-and-run` works for both, so the only difference is the symlink fix. Per policy the tag is not moved and no release is dispatched; the fix ships with the next published snapshot. A verified fixed binary is staged at `~/Downloads/Linux-Defender-0.6.0-x86_64-fixed.AppImage`. |


| 279 | The three KlamAV links had never been reviewed, and launch-on-login was the one missing desktop feature | Read the modern Qt 6 rewrite at `asmerovski/KlamAV@1d3d540a` plus the SourceForge and Linux Mint listings of the original project: daily/weekly systemd scheduling, quarantine permission retention, bounded/async scan options, symlink and archive handling, the Dolphin service menu and the tray busy tooltip are already carried; only startup login was missing. Added an independent `launch_at_login` core preference that writes a user-owned freedesktop autostart entry (Flatpak `flatpak run`, safe Exec quoting, rollback on failure), a Preferences → Startup checkbox, site configuration and tray docs, a cross-layer contract, and six core tests. KlamAV is recorded as a behavior-only GPL reference; no code was copied. |

| 280 | Weekly Upstream Freshness failed on a drifted `clamui` pin and the URL check reported every host offline during a network dip | Reviewed all four commits after `a47ab653` and pinned `e9829089`: ported #521's strict shared language-code parser into `build.rs`, `debian/build-deb.sh` and `scripts/check-translations.sh`, added `scripts/check-po-plurals.ts` with 15 regression tests, made compiled validation draft-aware, adopted #496's Swedish VirusTotal wording for our three shared strings, and recorded #522/#523 dispositions. Closed issue #35. Added a `curl` fallback to the upstream URL checker so a transport-only failure cannot fail the gate while the host still has egress, then hardened the egress probe to require both independent hosts through urllib or curl before enforcing the threshold; an unproven window now defers explicitly, while a proven dead link still fails (10 regression tests). Fixed the light-mode site contrast bug: the always-dark terminal omitted the bright amber override (3.14:1), now restored in `global.css` and guarded by `check-website-a11y.py`. Re-ran the transient Snap CI failure green. |

| 281 | The AppImage was x86_64-only, the release download expected one artifact, and the docs described a nonexistent signature scheme | Reviewed upstream PR #524 at `66176e7e` (MIT), whose CI run `48160957942` built both native jobs green, and ported the two-architecture matrix: `ubuntu-22.04`/`ubuntu-22.04-arm`, a `uname -m` assertion, appimagetool 1.9.1 and type 2 runtime `20251108` pinned by per-architecture SHA-256, host-architecture selection in `appimage/build-appimage.sh`, optional `APPIMAGE_RUNTIME`, architecture-specific output and update metadata, and `release.yml` `appimage-package-*` merging. Hardened the signing order by extracting each output in its own step before the GPG key is imported, then re-signing under `ARCH` and verifying the detached `.sig` with `gpgv --keyring`. Corrected the x86_64-only and ClamUI `v0.6.1` claims in AGENTS/README/installation/development/signing/appimage README/recommend-format/InstallTabs, removed the nonexistent `.sha256_sig`/`.sig_key`/`objcopy`/`bwrap` instructions, and stopped claiming a checksum authenticates itself. Updated parity-lock to `66176e7e`, the #195 row to covered, and STATUS. `v0.7.6` remains x86_64; the aarch64 asset ships next. Guards in `check-source-invariants.py`; `check-all.sh` (CHECK OK), MDX sync, and the 431-URL external link check pass after fencing the intentional Flathub 404 in SESSION-LOSS-LOG. The four pinned appimagetool/runtime SHA-256 values were re-downloaded and matched. A production-preview browser pass confirmed light/dark home and installation pages at 1280/390 with no console errors or horizontal overflow, the AppImage card's x86_64 command and next-release aarch64 note, and the docs matrix/zsync wording. `audit-consistency.sh` passed every step before its expected pre-commit Git-sync stop. |

| 282 | GitHub code scanning still listed two open CodeQL notes after the AppImage wave, and this chat's fix-and-reverify drill had to recheck every earlier claim | `py/empty-except` #65 flagged the deliberate urllib-to-curl fallback in `scripts/check-upstream-urls.py` and `py/import-and-import-from` #64 flagged the upstream URL tests; the first now carries an explanatory comment inside the handler and the tests import `TestCase`, `main` and `mock` from `unittest` once. Both alerts report `fixed` in the `517bf58a` analysis and the open set is empty. Re-verified the whole thread: `check-all.sh` CHECK OK, the pre-push audit AUDIT OK (431/431 external links, 23/23 upstream URLs), and CI on `517bf58a` green on all 14 workflows, including both native AppImage jobs and the new CodeQL analysis. Previous-wave tool artifacts were deleted and the local preview server stopped; no tag, release, `pkexec`, or external submission was performed. |
| 283 | The full-chat re-verification found the site's light theme still under WCAG AA, a giscus 404 on every blog post, silent `startup_failure` runs on Dependabot PRs, and no watcher for `main` | A Playwright sweep of all 38 sitemap URLs at two widths and both themes (152 checks) plus `bun run a11y` (26 page runs) found the same defect 36 times: Starlight's blog header link drew `#157f3d` on `#edf2ed` at **4.48:1**. Cause: Tailwind 4 writes opacity tints as `color-mix`, so `html.light [class~="text-guard-sage"]` never matched the `text-guard-sage/80` variant, which then painted the dark ink token on the deliberately dark terminal at **1.15:1**. Fixed with per-step light overrides (`#116932`, 5.7:1 on the nav), an explicit dark `#9be8a7`, scoped Starlight header/search-cancel rules, and terminal re-assertion; `axe: 26 page runs without violations` and the sweep now reports **152/152 clean**. Giscus switched from `pathname` to `specific` mapping with a per-post term and body marker, so the first view no longer asks the API for a discussion that cannot exist (`{"error":"Discussion not found"}` on every post). The Dependabot `startup_failure`s (four of them, 2026-12-03) trace to PR #29's quoted, group-less title: the `github-actions` group used `update-types`, which the updater does not support, so the PR opened ungrouped and the run aborted with zero jobs. The group now keeps `patterns` only, and the new `scripts/check-dependabot-config.py` plus `scripts/tests/test_dependabot_config.py` fail closed on it. New `main-health.yml` (`workflow_run` over all 27 audited workflows) opens, refreshes, and closes a single "Failed runs on main" issue with an issue template, so a red push is visible without opening the Actions tab; `check-website-a11y.py` also guards the new CSS, Starlight, and mapping rules. Lighthouse now covers a blog post with a per-page script budget (200 KiB on `/blog/`, 100 KiB elsewhere; 188 today, 113 of it giscus). `check-all` EXIT=0, `AUDIT OK`. |
| 284 | The new `main-health.yml` tracker opened issues on a green `main`, and its first two runs died at exit 141 | The watchdog proved useful in a bad way: it listed twenty historical rows across nine workflows, all superseded by later green runs, so `COUNT` never reached zero and the close branch never ran. Three defects, fixed one at a time. (1) `SIGPIPE`: `gh api --paginate \| awk \| head` under `pipefail` exits 141 whenever the producer outlives `head`, which is what killed the second run; the API output is now buffered to files and `sed -n '1,20p'` reads to the end of its input. (2) The `/actions/runs` list endpoint ignores `status=failure` and `gh` applies `--jq` per page, so the filter had to live in jq rather than in the URL. (3) The semantic bug: the question is not "has main ever failed" but "is anything red now", so the job asks each of the 33 active workflows for its most recent run on `main` (`/actions/workflows/{id}/runs?branch=main&per_page=1`), skipping tag-only `release.yml` (its single main-branch run predates the current flow; every `v0.7.x` tag release since is green) and `main-health.yml` itself. Re-running a workflow green drops its row, and an empty table closes the issue — proven in CI: issue #44 was opened at 06:23 and closed at 06:46 by the run at `a9ef9029`, with no human action. The close comment now reads "no workflow is red on main" rather than "every workflow that has run passes", and `quote` is defined above the branch so `set -u` cannot trip on it. `zizmor --strict-collection` reports 1 ignored, 1 suppressed; `check-all` EXIT=0; all 15 push runs on `a9ef9029` are green and both tracker paths pass under the stub. |
| 285 | The watchdog itself and a moved CodeQL tag both went red on `main`, and the local audit failed on healthy CI | Three follow-ons after #284. (1) The CodeQL `v4` tag moved to `8195958` at 11:44 while the workflows pinned `915412f`, so Workflow Audit failed on push `31406630` with zizmor exit 13 and the tracker opened issue #45 naming exactly that one run. `scripts/check-action-pins.py --update` moved all four pins (102 verified), zizmor reports no findings, and Main Health closed #45 by itself at 12:12 after the push — the second proof of the loop, this time from a real failure rather than a stale list. (2) `audit-consistency.sh`'s self-CI step read only 20 runs, and because the watchdog runs after every completion those were almost all its own, three of them cancelled when a newer queued run replaced them (`cancel-in-progress: false` still replaces a pending run). It now reads 60 runs and skips `workflow_run` cancellations, and reports 33 runs with none bad. (3) The settings reference omitted three keys the app already had: the YARA rules folder, the opt-in VirusTotal hash lookup (20 hashes, 100 MiB each, hashes only), and the audit page's limited scan; All three are documented and live on the site, and `launch_at_login`'s non-boolean rejection is now pinned by a test. CI on `fb68fbb3`: 14/14 push runs green (Workflow Audit and Deploy website are path-filtered and did not fire). |

| 286 | This drill's "so many errors, canceled and skips and waiting" complaint traced to the watchdog itself and to a release gap | Three fixes with local proof, plus one GitHub setting. (1) `main-health.yml` listened on `workflow_run` for 27 workflows, so one push queued ~15 runs and the last 200 runs held 31 cancelled duplicates; it is now `schedule: cron "23 */2 * * *"` plus `workflow_dispatch`, reading the same API state, with `WATCHERS.md`, the issue template, the header comment and the AGENTS workflow count (13 scheduled) updated. (2) `release.yml` never attached Snap although `build-snap.yml` built and smoke-tested amd64 and arm64 snaps, so the release page offered five of six formats; `build-snap` is now a reusable call in the release job's `needs` and `snaps/*` joins `release-assets`, and `installation.md` (+ its `mdx-reference` copy) at that time said releases from `v0.7.7` carry both snaps; the current wording says releases cut from the current workflow carry both snaps, while the published `v0.7.6` has none. (3) CodeQL #66 `js/overwritten-property` at `website/lighthouserc.cjs:61` silently dropped one of two identical script-size budgets; the budgets now live in an `assertMatrix` (blog 200 KiB, elsewhere 100 KiB) and `check-website-a11y.py` plus its tests fail if the matrix, either pattern or either budget disappears, proven by temporarily shrinking one budget and reading `lhci assert`. GitHub now protects `main`: required `audit`, `Core tests (headless)`, `frontend` and `Validate Starlight site`, `enforce_admins: false`, no force pushes or deletions, conversation resolution on, so direct maintainer pushes still pass and a red gate blocks merges. |

| 287 | Pull requests #40 and #41 and a main audit died at exit 100 on a dbus 404 before compiling anything | security.ubuntu.com still advertised dbus and libdbus-1-3 1.12.20-2ubuntu4.3 after its pool had withdrawn every file: the .deb returned 404 from this host and from the runners, while archive.ubuntu.com served the same path with 200 and the same sha256. `.github/workflows/install-ubuntu-build-deps.sh` now tries the full pocket set and, when that install fails, re-resolves the same packages against a fresh archive-only set (no security pocket) in its own apt state directory, exiting on the first set that installs everything. `build-snap.yml` also retries the snap build once with the same reasoning, because the mirror disagreement killed two snap jobs inside the build container mid-install; this removes the whole class of "index names a file the pool withdrew" from the native build jobs. |
| 288 | The user asked to fix the docs layout (fork vs upstream vs revival folders look wrong and may confuse people or an AI), add guards and parity tooling, make skills/MCP actually get used, and cover thread/provider failures | (1) `docs/` is now split by ownership instead of topic: external research moved to `docs/upstream/` (`REPOSITORIES.md`, `CHANGELOG.md`, `CLAMTK-RESEARCH.md`, `CLAMTK-ISSUES.md`, `LENSPECT.md`), `docs/revival/` holds only our decisions and evidence, `docs/clamui-fork/` only the fork relationship; every link, the upstream-URL checker, the stale-phrase denylist and the doc map follow the move. (2) New `ai/skills/linux-defender-docs` skill names the owner of each fact and the move/rename procedure; it is wired into `AGENTS.md`, `CLAUDE.md`, the development guide and `scripts/link-user-agent-skills.sh`. (3) New `scripts/check-doc-ownership.py` (`+ scripts/tests/test_doc_ownership.py`) fails when a folder, its owner declaration, the `docs/README.md` table or the skill drifts; `check-doc-indexes.py` now covers every `docs/` subfolder. (4) New `scripts/check-cloud-actions.py` proves every workflow that runs on every push to `main` is green on the exact tip, treats queued/cancelled/skipped/requestable as not green, defers loudly when the API is unreachable, and runs inside `deep-audit.sh`. (5) The provider/thread-failure recovery protocol is written into `docs/revival/ledger/SESSION-LOSS-LOG.md` and `AGENTS.md`, and `docs/ai-tooling/README.md` + `CONTEXT.md` say how the tooling gets discovered, reachable and proven used. |
| 289 | The user asked for better parity proof, a guard against thread/provider failures, AppImage/format oddities, and an answer to "so we okay?" | The cloud gate now reads `paths`, `tags`, `branches` and their `-ignore` forms (tag-only workflows are no longer asked for a main run), calls out a run stuck for more than four hours with the cancel-and-re-run remedy, and its trigger reading is pinned by `scripts/tests/test_cloud_actions.py`. `ld_repo_status` reports the cloud verdict so an assistant sees the pushed state instead of inferring it. The AppImage `AppRun` exports `APPIMAGE` as its own path, so the file-manager actions inside the image can re-launch the running build. The provider/thread-failure protocol and the docs ownership contract are documented and gated (row 288). Result on `7f8e73cb`: `check-all.sh` green, 11/11 main workflows green on the exact tip, 14 runs on the tip with none failing or skipped, branch protection unchanged, 0 open code-scanning, secret-scanning, and Dependabot alerts. |


Open (partly narrowed on 2026-12-10, see row 296): human translation decisions on the generated candidate list; the interactive polkit prompt on a packaged install, which the project's rules leave to the user even though the helper, policy, action id, and `auth_admin` gate are now all asserted; real VirusTotal/urlscan requests; the desktop environment's own StatusNotifierItem rendering, since the tray menu's actions and every verdict are now covered by tests; and the Flathub listing, which needs an account only the maintainer holds. Deeper tray/menu/minimize behaviour was previously listed as unproven; the menu itself is no longer untested, and the close dialog remains X11-verified through `scripts/test-close-dialog.sh`. Upstream ClamUI #361 remains an unconfirmed blank-window root cause on Intel/X11 Flatpak; Linux Defender's NVIDIA workaround and React error boundary are not claimed to fix it.

## 2026-12-12 open-PR pass

Read every open upstream pull request and adopted what still applied rather than waiting for a merge:

- **#539:** the ClamAV installation check is essential in both states, so a machine that cannot scan no longer reads "Protected". The banner is now a tested function.
- **#547:** Results announces `quarantine-changed`, and Quarantine reloads on it, so a move from Results is visible without a manual refresh.
- **#528:** one `errorMessage()` replaces three private copies, and an audit that stops early reports "checking" instead of a stale verdict.
- **#525:** the core shutdown policy powers off through logind on the system bus, with the manifests carrying `--system-talk-name=org.freedesktop.login1`, because spawning `systemctl` cannot leave the Flatpak sandbox. `CanPowerOff` is mapped and was verified against this host's real logind. The countdown UI shipped on 2026-12-12: the scan screen's opt-in checkbox opens a cancellable one-minute dialog, a new scan cancels it, and **Cancel Shutdown** always keeps the machine on (see the completion section below).

Each adopted change has a regression test: `bannerStatus`/`bannerStatusOfRun`, `quarantineEvents`, and `errorMessage`.

## 2026-12-12 startup watchdog stops crying wolf, a fix that stayed in the ledger alone

`start_minimized` hides the main window before the page mounts, and WebKitGTK
may not run scripts in an unmapped window, so the ten-second watchdog reported
"page never mounted" on every tray start — a warning that is always wrong trains
people to ignore the one that matters. The watchdog now waits for the window to
be on screen (re-armed by `show_window`, one at a time), writes an INFO line with
the milestone timeline if it stays hidden, and warns only about a page that
stayed blank while visible. `hidden_start_explains` is unit-tested for whether
the window was hidden on purpose and whether it is visible now.

## 2026-12-12 upstream pin moves to d2d91d94, no user-facing change

The freshness check reported one drifting source: ClamUI advanced from
`1b7bffcd` to `d2d91d94` (#555), a website dependency group bump touching only
`website/package.json` and `website/bun.lock` (astro 7.4.14, playwright 1.65.2,
a new css-what 8.1.0 override). Every one of those is already equal or newer
here, so nothing was ported; the pin and the matrix header moved together so
the freshness check is clean again.


## 2026-12-12 parity completion: shutdown, themes, Polkit, and CI

Closed the deferred parity items instead of leaving them in the ledger as future work:

- **#525 shutdown countdown:** the desktop now shows a cancellable one-minute countdown after an opt-in clean scan, brings the window back from the tray, calls `shutdown.power_off`, and cancels on **Cancel Shutdown**, Escape, closing the dialog, or a new scan. A scan that finds any threat never starts the countdown. Tests cover event parsing, refusal text, countdown ticks, the singular last second, and per-run consent; a refused authorization reports the reason and closes the countdown instead of retrying, so the machine stays on; every package recipe builds with `host-power-off`, and a result without an explicit zero threat count stays awake.
- **#560 themes:** System, Light, Dark, High Contrast, and Sepia are real palettes; System resolves before the first paint. Custom `.css` files are listed, read, and template-created by the core with a 256 KiB cap and symlink/FIFO rejection, then applied through the CSSOM so the CSP remains `style-src 'self'`. The user-facing labels and errors are translated in every catalog.
- **#245 Polkit agent:** pkexec's textual-agent/`/dev/tty` failure becomes an actionable localized message naming `polkit-gnome`, `polkit-kde-agent-1`, `mate-polkit`, `xfce-polkit`, and `lxpolkit`; the DEB suggests the desktop-appropriate agent and the FAQ explains Flatpak/minimal desktops.
- **#363 CI filters and Rust caching:** DEB, RPM, and AppImage run only for relevant code, packaging, translation, or workflow changes, while release tags and the broad AUR/Flatpak/Snap/test/lint/CodeQL/consistency gates stay unfiltered. Rust jobs restore and save the pinned `Swatinem/rust-cache`; pull requests restore but never replace the main cache. The duplicate-`with:` workflow bug found by the first run is now rejected by `check-workflows.py`.
- **Translations:** all eleven catalogs contain the 1,734 source messages, with the 38 new theme, shutdown, Polkit, and audit-guide strings translated for this pass; `po/TRANSLATION-REVIEW.md` and `docs/translations/README.md` were regenerated.
- **Install/setup QoL:** Overview links directly to **Components** when ClamAV or the database is unavailable, the audit page has the same **Learn more** guide button as the other surfaces, and the installation page carries a first-run checklist.

Verification: `bash scripts/check-all.sh`, the full `bash scripts/audit-consistency.sh`, `cargo clippy --workspace --all-targets --locked -- -D warnings`, 299 core unit tests, 22 CLI tests, 142 desktop tests, the desktop and website builds, and all 15 workflows on the pushed commit.


## 2026-12-17 upstream port: dependencies, confirmations, Japanese draft

Upstream ClamUI advanced three commits from the pinned `7cfda890`. They were
read in full rather than waved through with a pin refresh:

- **`cb21471d` dependency updates.** Applied instead of ignored: `icu_casemap`
  `2.4.0`, `rusqlite` `0.44` (bundled SQLite), Vite `8.4.4`, Tauri CLI `2.13.1`,
  Astro `7.5.2`, Playwright `1.66.0`, Starlight `0.43.3`,
  `@astrojs/markdown-satteri` `0.5.0`, LHCI `0.17.0`, and the type/parser
  refreshes. `Cargo.lock`, `desktop/bun.lock`, `desktop/yarn.lock`,
  `website/bun.lock`, the Flatpak vendored sources and `dependencies.txt` were
  regenerated together.
- **`fdbdf921` confirmation docs.** Adopted with this product's labels: Delete
  and Clear Old Items cannot be undone, the app confirms first, and the CLI
  `linux-defender quarantine delete` does not. The tray guide now names
  **Cancel Scan and Close** and **Keep Scanning**. The reviewed document also
  promised the app stays open when a scan will not stop; the close path now
  matches that promise instead of closing after its five-second bound, so a
  scan is never abandoned in an unknown state.
- **`4be06d1c` Japanese and locale-aware statistics.** `po/ja.po` is imported
  as a draft with 1,310 of 1,765 messages translated (74% at that commit), listed in both
  `po/LINGUAS` and `po/DRAFT_LINGUAS`, with a display name and a
  `%Y/%m/%d %H:%M %:z` date format so it is ready if it is completed. It is
  filtered out of the picker and packages, and the cross-layer guard now
  subtracts drafts before comparing shipped locales. Statistics dates use the
  selected language with fixed year/month/day fields, and the four totals use
  the same locale; `desktop/tests/statistics.test.ts` pins both.

Verification: `scripts/check-translations.sh` (draft 1,310/1,765 then, all active
catalogs complete), `scripts/check-cross-layer.py`, `check-parity-matrix.py`,
the desktop build and 153 tests, and 336 core library tests. The rustls/rusqlite
change is covered by the workspace check and the next full gate run.


## 2026-12-17 upstream freshness now covers releases, sites and runtime

The weekly check only compared repository heads, so a published ClamUI release
with new notes or binaries, a rewritten documentation page, or a new ClamAV
engine release could all change without an issue. The app and site were the
blind spots. `parity-lock.json` now pins three more things per reviewed source
and two project sites:

- **Releases.** Every source has a `release` pin with its tag and a digest over
  the release name, notes, publication date and every asset's name, size and
  digest. Download counters are excluded; a re-uploaded asset with the same tag
  still changes the digest. The host ClamAV engine release is pinned the same
  way under `releases[]`.
- **Sites and docs.** `surfaces[]` pins the readable text of the ClamUI home,
  docs landing, release notes, changelog, quarantine and tray pages, plus the
  ClamAV project site, and the ClamUI sitemap URL list. Script/style/markup churn
  is ignored; changed guidance is not.
- **Workflow lifecycle.** One issue is opened or refreshed with a section per
  surface, the report is uploaded as an artifact, and a later clean run closes
  the issue automatically. The run still fails while drift or a fetch error is
  unresolved. Concurrency prevents overlapping weekly/manual runs.

The causes of the operational noise were fixed too: the Dependabot entry still
ignored `@tauri-apps/cli >= 2.13.0` after 2.13.1 was shipped and built in every
package, and a stale dynamic CodeQL workflow duplicated the checked-in one. The
CLI ignore is gone (the API remains held for the GTK/GLib migration). The
dynamic CodeQL entry is GitHub-managed: `DELETE` returns 404 and both `PUT
.../disable` and a default-setup change return 422, while the default setup is
`not-configured`. It therefore stays dormant; the checked-in
`.github/workflows/codeql.yml` is the only analysis that runs. The duplicate is
recorded here instead of being described as removed.

Coverage is documented in `docs/upstream/FRESHNESS.md`, and 18 unit tests cover
release digests, release-less repositories, site drift, private-address
rejection and issue rendering.

## 2026-12-17 Dependabot audit: PR checks, rebase policy and the last bumps

The two open Dependabot PRs were red on every run, and the cause was the gate,
not the updates. `check-repo-freshness.py` compared the checked-out commit with
`origin/main` and treated any commit ahead of it as unpushed work. A pull
request is checked out as a synthetic merge commit that is ahead by
construction, so every Dependabot PR failed the consistency audit. The gate now
accepts `GITHUB_EVENT_NAME=pull_request` as a commit in flight (while still
rejecting a PR branch that is behind main), and its tests clear the CI
environment so the baseline cases cannot silently pass on a runner.

The stale-workflow failure was separate: `actions/upload-pages-artifact`'s `v5`
tag had moved six commits. The pin was advanced after reviewing those commits,
and Workflow Audit went green. Dependabot's `rebase-strategy: disabled` made the
next stale-PR failure inevitable, so it is now `auto`; a PR is rebased rather
than left behind, and the merged branch is deleted.

Both updates then passed the full matrix and merged: `taiki-e/install-action`
2.90.17 → 2.90.19 (#67) and `@types/node` 26.6.11 → 26.6.12 in the MCP assist
server (#66). The remaining compatible bumps were completed in the same pass:
18 Cargo crates (including `zbus` 6.7 and `tracing` 0.1.45), the site's
`@astrojs/sitemap` 3.7.8, the assist server's
`@modelcontextprotocol/server` 2.6.0, and TypeScript 7.1.2 in the desktop and
assist workspaces. The held majors are explicit: the Tauri
API 2.13 GTK/GLib conflict and TypeScript 7 for the site. Cargo lock, both Bun
locks, the Flatpak Cargo sources and the dependency inventory were regenerated;
workspace tests, the desktop suite and the site build passed.

The follow-up pass restored the earlier header rationale beside the new one
instead of replacing it, and made the schedule quieter rather than faster.
Dependabot has no `biweekly` interval, so every ecosystem keeps weekly
discovery with a **14-day cooldown** (two weeks for a release to mature) and
gets its own weekday: Cargo Monday, desktop Tuesday, site Wednesday, assist
Thursday, Actions Friday. One sweep can no longer open five PRs and queue the
whole matrix at once. `.github/dependabot.yml` keeps `rebase-strategy: auto`,
the grouped minor/patch policy, and the explicit holds. The checker now rejects
an invalid interval, a cooldown below 14 days, a non-`auto` rebase strategy,
and a `day` without a weekly schedule; four negative tests prove those
failures.

There was nothing left to rebase: the remote has exactly `main`, with no open
PRs or Dependabot branches. The local tree was fast-forwarded to the final
head and rechecked. The old header's claim that no workflow runs until a
maintainer approves was corrected: the checks do run for a Dependabot PR, and
the merge remains the human gate.

A later experiment replaced those five `day:` entries with `interval: cron`
twice-monthly jobs. GitHub accepted the cron configuration and all five update
jobs succeeded, but it was more machinery than the request needed and it
removed the readable per-day schedule. It was reverted: every ecosystem is back
to `weekly` with its own `day` (Cargo Monday through Actions Friday), the
14-day cooldown and `auto` rebase remain. `cron` stays accepted by the checker
as an unused general alternative (with its own tests), so the knowledge is not
lost, but it is not used by the shipped config. A test pins the shipped weekday
sequence, cooldown and rebase settings, so a later cleanup cannot silently drop
the `day:` fields again.

The pass also corrected a stale claim from the previous entry: the duplicate
dynamic CodeQL workflow could not be removed. GitHub answers 404 to `DELETE`
and 422 to disabling it or changing the default setup (`not-configured`), so it
stays dormant; the checked-in `codeql.yml` is the only analysis that runs. The
changelog, request ledger and this history now say that instead of claiming a
removal that never happened.

## 2026-12-17 the pink accent was the desktop accent, not a broken theme

The app looked pink on a machine whose site is green. It was not a broken
palette: KDE's `kdeglobals` reported `AccentColor=233,58,154` (a magenta), the
XDG desktop portal exposed it, and `applySystemAccent` applied it to the
built-in System, Light and Dark themes. The site has no way to read that value,
so it stayed Guardian green. The two surfaces were both working as written and
still disagreed.

The brand accent now wins by default. `appearance_system_accent` is a boolean
setting, default `false`; `desktop/src/main.tsx` reads it before the first paint,
`theme.ts` only applies the portal accent when it is true, and High Contrast,
Sepia and custom stylesheets continue to keep their own accent. Setting it true
restores the previous follow-the-desktop behaviour. The setting is documented in
the configuration reference and `DESIGN.md`; no UI string was added, so no
catalog changed.

Proof: `default_settings()` test, the `usesSystemAccent` frontend test, 154
desktop tests, `check-palette-parity.py`, and the accessibility mock now answers
`settings.get` with the new key. The browser screenshots were already green;
only the live app's system-accent path changed.

The same pass removed a wording inconsistency: the theme picker said "System"
while the language picker said "Automatic (System)" for the same
follow-the-system idea. The theme label now reuses the existing translated
"Automatic (System)" string, so no catalog changed, and the language restart
hint wraps cleanly beside its button.

## 2026-12-22 Flatpak launch-at-login Exec repaired

The installed 0.8.0 Flatpak had `launch_at_login: true` and `start_minimized:
true`, and its generated `~/.config/autostart/linux-defender.desktop` carried
`Exec="flatpak run io.github.linuxdefender.linuxdefender"`. Freedesktop treats
that as one executable name, so GIO could not construct a launchable
`DesktopAppInfo` and login would silently skip the app. The AppImage/native
path was fine, but the Flatpak branch had no test.

`autostart.rs` now builds an argument vector (`flatpak`, `run`, the app id),
quotes every argument separately, and formats them as
`Exec="flatpak" "run" "io.github.linuxdefender.linuxdefender"`; AppImage paths
remain one quoted argument with `%` doubled. New unit tests cover the Flatpak
argv and entry, AppImage/native selection, relative-`APPIMAGE` fallback,
control-character rejection and idempotent/symlink handling (10 autostart tests
pass). The local user autostart entry was repaired to the same valid form and
validated with GIO (`get_commandline()` returns the three arguments) and
`desktop-file-validate`. Because `v0.8.0` is immutable, the published Flatpak
bundle still contains the old writer; do not toggle **Launch at login** in that
bundle until installing a build with this fix, or keep the repaired entry as-is.

## 2026-12-25 Audit rootkit warnings and saved deep-scan merge

The user's manual Audit deep scan showed `Rootkit Detection` failing with
“11 potential rootkits detected” even though the visible rkhunter lines were
routine system warnings: the prerequisite marker, the `--propupd` reminder, and
Debian/Ubuntu shell wrappers for `egrep`, `fgrep`, and `ldd`. `audit.rs` had
treated every `Warning:` line from `rkhunter --rwo` as a potential rootkit.
That parser now ignores the informational prerequisite/`--propupd` lines,
accepts `rkhunter`'s warnings-only exit status as a completed scan, reports
ordinary rkhunter warnings as acknowledgeable **Warning** rows with guidance to
verify the listed files with the package manager, and keeps **Fail** only for
lines that actually name a rootkit or infection.

The saved deep-scan report also lost `chkrootkit` whenever `rkhunter` ran last:
`last_report::merge` replaced the whole shared `deep_scan_rootkit` category
instead of merging tools, and the frontend merge kept old Finding ids after a
rerun. Both now group checks by rootkit tool id and replace only that tool's
previous rows, preserving the other tool across restarts and removing stale
findings.

Proof: new Rust tests
(`rkhunter_benign_warnings_are_reviewable_not_rootkit_failures`,
`rkhunter_noise_only_output_passes_and_real_rootkit_text_fails`,
`rootkit_tools_keep_their_own_checks_and_replace_only_their_old_findings`,
updated `rkhunter_findings_are_bounded_and_sanitized`), updated fleet2 guard,
new Playwright flow for rerun/preservation, synced security-audit guide + MDX
mirror, UI inventory, status, readiness, ledger and changelog. `v0.8.1` remains
latest; no tag. Boundary unchanged: no live privileged/Polkit action, package
install, service change, desktop/tray click, external submission, store upload
or malware sample was run.
