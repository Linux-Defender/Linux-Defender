# Watchers index

Every scheduled workflow and what it watches. This is internal contributor
documentation; `scripts/check-watchers.py` verifies the index cannot drift.

| Workflow | Schedule | Watches |
| --- | --- | --- |
| `consistency.yml` | Weekly | Full repo/app/site audit: static checks, builds, clippy, tests, git/CI sync. |
| `a11y-desktop.yml` | Weekly | axe-core WCAG 2.2 A/AA and Playwright UI flows over the desktop UI in light and dark themes, with a mocked native bridge. |
| `codeql.yml` | Weekly | Code scanning for Actions workflows, TypeScript, Python, and Rust with security and quality queries; `.github/codeql/codeql-config.yml` excludes untracked build output such as `target/` and vendored third-party crates under `vendor/` (reviewed instead through pinned hashes and security regression tests). |
| `dependency-audit.yml` | Weekly | Rust (cargo-audit with `.cargo/audit.toml`, cargo-deny with `deny.toml`) and all Bun workspaces, including the MCP assist server. |
| `deploy-website.yml` | Weekly | Published site rebuild so the latest-release navigation stays current. Runs on `ubuntu-latest`, whose image ships third-party apt repositories; the Chromium install for Mermaid therefore retries, falls back to a browser-only install, and proves the browser launches before the build depends on it. |
| `doc-links.yml` | Weekly | Every external documentation link; opens or refreshes one issue on dead links and closes it once the checks are clean again. |
| `fuzz.yml` | Weekly | `cargo-fuzz` targets over the ClamAV transcript parsers and configuration validation; pull requests that touch the core fuzz for 90 seconds per target, the weekly and manual runs use ten minutes, and a crash uploads its input as an artifact. |
| `scorecard.yml` | Weekly | OpenSSF Scorecard supply-chain analysis, published to the Scorecard API and uploaded to code scanning; runs without `SCORECARD_TOKEN` by falling back to the default token. |
| `main-health.yml` | Twice an hour | The most recent run on `main` of every other workflow; opens one "Failed runs on main" issue for failed, timed-out, startup-failed, or cancelled runs, refreshes it, and closes it once nothing is red. |
| `proof-html.yml` | Weekly | Built-site HTML structure (DOCTYPE, duplicate IDs, alt text); installs Playwright for Mermaid and validates a throwaway copy with the `/Linux-Defender/` base path rewritten to root. |
| `packaging-sync.yml` | Weekly | All eight package formats, version/app-id agreement, and the AUR reference in `packaging-lock.json`. |
| `signature-database.yml` | Weekly | Host ClamAV database age, EICAR detection, and the product-default URLhaus export. |
| `zizmor.yml` | Weekly | Workflow/action security audit: unpinned actions, over-broad permissions, template injection, credential persistence; weekly schedule catches newly known-vulnerable actions. |
| `nix.yml` | Weekly | The flake and its Yarn dependency hash: `scripts/check-nix-yarn-hash.sh` verifies `fetchYarnDeps` against `desktop/yarn.lock` from the pinned nixpkgs, then the workflow builds the package, asserts the helper, policy and desktop entry it ships, and evaluates the three NixOS module configurations. The NixOS VM test needs KVM, so it runs where `nix flake check` does. |
| `osv-scan.yml` | Weekly | Every lockfile (Rust application and fuzz, all three Bun workspaces) through OSV-Scanner, the engine behind the GitHub advisory page. |
| `upstream-freshness.yml` | Weekly | Imported skill hashes; every reviewed repository head, release tag/notes/assets, pinned site/docs/blog fingerprint and open issue/PR tracker snapshot in `parity-lock.json`; and the ClamAV engine release. One issue is opened on drift and closed automatically once a run is clean. See [upstream freshness](../upstream/FRESHNESS.md). |

`test.yml` runs the headless core tests, the Tauri desktop build, the website build and link
validation, and a Debian 12/Fedora 41 container matrix (`distro`) so a distro toolchain
difference fails before a tag instead of after it.

Event/PR workflows (`test.yml`, `lint.yml`, `release.yml`, `sign-release-tag.yml`,
`i18n.yml`, `website.yml`, `dependency-review.yml`, `mutants.yml`,
`pr-checks.yml`, `dependabot-refresh.yml`, `auto-assign.yml`) run on their
declared events. `mutants.yml` mutates changed `linux-defender-core` code and
reports caught/missed/timeout/unviable counts without blocking a pull request;
`pr-checks.yml` enforces a Conventional Commits PR title and DCO sign-off for
outside contributions only.
`packages.yml` gates `build-deb.yml`, `build-rpm.yml`, `build-arch.yml`,
`build-appimage.yml`, `build-flatpak.yml` and `build-snap.yml` on pull requests
and pushes to `main`: a `changes` job compares the triggering commits (or the PR
base/head) and only calls the formats whose package inputs changed, or all six
when the `build-packages` label is present or the comparison is uncertain. A
foreign label runs the `changes` job with all outputs false and finishes green
instead of skipping the whole workflow. `common()` and `matches()` in
`packages.yml` are the single source of truth for the path routes; each format
workflow repeats its own route list in its header comment and links back there,
without duplicating the triggers, so a push cannot double-build a package. Every
workflow gets its own per-run concurrency group and disables cancellation
(`cancel-in-progress: false`), so a newer push cannot replace an older run with
a cancelled/grey entry. `pr-checks.yml` keeps all three jobs running on every
event and handles manual dispatch inside their steps, so no PR check appears
skipped. The six format workflows remain
`workflow_dispatch`/`workflow_call` reusable workflows, and Flatpak/Snap keep
their standalone `v*` tag triggers. Every workflow also declares
`workflow_dispatch` so it can be triggered manually for verification, and every
workflow is listed in the README badges index.

One workflow is a watchdog rather than a check of its own: `main-health.yml`
sweeps every other workflow twice an hour (and on demand), opens a single
"Failed runs on main" issue, refreshes it, and closes it once the table is empty.
A row means the workflow's most recent run on `main` failed;
re-running it green drops the row, so the issue always mirrors the current state
rather than the repo's history. It is the redundant layer that makes a failed push
visible without reading the Actions tab, and it is why a transient failure (the
2026-12-03 Ubuntu mirror 404 in the Snap build, the drifted `clamui` pin in
Upstream Freshness) can no longer sit red unnoticed. Release is excluded: it runs
for `v*` tags and manual dispatches only, and a main-branch run from before the
current release flow is not a signal about `main`.

## Dependabot: pull requests only

Dependabot never writes to `main` and never merges. GitHub's approval setting
applies to fork pull requests, not to branches inside the repository, so the
checks of a Dependabot pull request do run when it opens (`all_external_contributors`
was verified not to hold them); the human gate is the merge, and the refresh
step below. The updater is configured for noise control rather than speed:

- `.github/dependabot.yml` groups minor and patch updates per ecosystem, so one
  weekly sweep opens one PR per group instead of one per dependency; the assist
  server also has a separate major group, while GitHub Actions groups every
  update because the updater does not support `update-types` there.
- The earlier grouping policy is kept here for context: every ecosystem had a
  minor/patch group and a major group, so one weekly sweep opened at most two
  PRs per ecosystem. The minor/patch grouping is unchanged; the assist server
  retains its major group, and Actions still groups every update as one.
- `open-pull-requests-limit` caps the queue (two for Cargo, desktop and site;
  one for the assist server and Actions). `rebase-strategy: auto` keeps a PR
  current when `main` moves, so its synthetic merge commit is never stale; the
  freshness gate treats a pull-request merge commit as a commit in flight
  instead of an unpushed local change.
- `rebase-strategy: disabled` was the earlier choice: it stopped Dependabot
  force-pushing a branch every time `main` moved, at the cost of leaving the PR
  on a stale base. `auto` deliberately reverses that trade-off because a stale
  base is what made the full matrix fail; the updater now refreshes the branch
  instead of the maintainer rebasing it by hand.
- Each ecosystem runs on its own weekday (Cargo Monday, desktop Tuesday, site
  Wednesday, assist Thursday, Actions Friday) and has a 14-day cooldown, so a
  release matures for two weeks and one sweep cannot open five PRs at once.
  Dependabot has no `biweekly` interval; weekly discovery plus the cooldown is
  the supported approximation, not an invalid schedule.
- The checker also accepts `interval: cron` with a five-field `cronjob` as a
  general alternative, and proves the rule with tests. The shipped config does
  **not** use it: the weekly schedule plus the explicit `day:` per ecosystem is
  the simpler, readable path, and a test pins the Monday-to-Friday sequence. A
  cron experiment was tried and reverted; its rationale stays in `HISTORY.md`
  rather than replacing the weekday schedule.
- No auto-merge exists on the repository or in a workflow: a maintainer merges
  the PR, and the branch is deleted so a merged update cannot leave a duplicate
  branch behind.
- `dependabot-refresh.yml` republishes the generated Flatpak/Dependabot sources and
  re-dispatches verification. It runs automatically on Dependabot branch pushes
  (`dependabot/cargo/**`, `dependabot/bun/**`, `dependabot/npm_and_yarn/**`) after
  GitHub began blocking `pull_request_target` on public repositories, with
  Dependabot sender/head/eligible-file guards, a dependency-data-only snapshot
  and trusted scripts from `main`; one serialized concurrency group prevents a
  branch push and a manual run from racing. A maintainer can still run it from
  `main` before merging:

      gh workflow run dependabot-refresh.yml -f pr_number=<n>

  `check-repo-state.py` accepts that one `dependabot/<ecosystem>/**` namespace in CI
  (nothing else) so the refreshed branch can pass the full audit, and
  `check-dependabot-config.py` rejects a group the updater cannot resolve. When
  the refresh changes `desktop/yarn.lock`, it also dispatches `nix.yml` with the
  expected commit so the pinned `fetchYarnDeps` hash cannot drift silently.

## Not automatable: third-party indexes

[DeepWiki](https://deepwiki.com/Linux-Defender/Linux-Defender) re-indexes this
repository on its own schedule and exposes no freshness signal, so no workflow can
watch it. Re-check it after a release or a large refactor: follow
[DEEPWIKI.md](./DEEPWIKI.md), which keeps it advisory and names the commands that
settle a claim against the tree.

A moved upstream head creates a review issue; nothing is auto-merged. The
host ClamAV engine and database are never bundled by any package format.
