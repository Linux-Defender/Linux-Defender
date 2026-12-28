# Session loss log and store submissions

Index: [ledger](README.md). Request proof lives in [REQUESTS.md](REQUESTS.md).

Written 2026-12-07 after the requests "account for errors and make sure nothing ever lost" and 
"PROVIDER ERROR HAPPENED YET AGAIN". Earlier runs kept losing the same asks between provider
failures, so this page adds what the ledger cannot: what a lost turn looked like, and the two
owner actions that were promised but never written down. Nothing here replaces a row in
[`REQUESTS.md`](REQUESTS.md); each item names the row, file, or command that proves it.

## Losses in this session, and what now holds each one

| What was lost | How it showed | What now holds it |
| --- | --- | --- |
| The reply to a browser call, not the call itself | the navigation completed, its answer never arrived | the work is verified from the repository and the live site, not from tool replies: `git log`, `bash scripts/check-all.sh`, and a browser read of the built page. A lost reply changes nothing that a fresh read cannot re-establish |
| A user report that was mistaken for a bug in the feed | the RSS button "led to" an XML page | the feed was correct; the entry point was not. not fully fixed the first time: both buttons pointed at a third-party preview that is a generic copy of the feed. `website/src/components/FeedPage.astro` now renders `/blog/feed/` from the same post collection the feed is built from, both entries open it, the feed is advertised in every page head, `scripts/check-built-links.py` fails if that page loses a post or a route, the CSP no longer allows a foreign frame, and the page was checked in a browser and with headless Chromium |
| A pin that stopped one commit short | `parity-lock.json` named `a55f69f9` while upstream `main` was `85de4712` | re-reviewed and pinned to `85de4712`. `scripts/check-upstream-freshness.py` reports drift and now falls back to the authenticated `gh` client when the anonymous API is rate limited, so a limit cannot masquerade as an outage |
| A green CI habit mistaken for a nightly failure | `Doc Links` and `Upstream Freshness` last ran red on `ce3cc8a5`, before the fixes | both are fixed on `main` (`1e1ad755`, `41b8abcd`); the scheduled run of 06:43 predates them, and the same checks pass locally against the same URLs |
| A cloud gate that demanded runs which cannot exist | `check-cloud-actions.py` reported `release.yml: no run on main` and waited forever for `i18n.yml`/`zizmor.yml` on every tip | the trigger parser now reads block-list items under `paths`, `branches`, `tags` and their `-ignore` forms, and a tag-only push never counts as a main push, so the gate asks only for runs GitHub can actually create. A later pass found the other half of the same bug — a workflow listing `main` and a `v*` tag together was skipped entirely — and the classifier now reads `branches`/`branches-ignore` first, which made Build Snap, Build AUR and Build Flatpak verifiable on main. `scripts/tests/test_cloud_actions.py` pins every trigger shape. Found and fixed before anyone trusted a red gate as a real failure |
| Test noise read as a code defect | `each_cli_topic_has_a_subprocess_help_path` failed once, then passed on retry | recorded as a flake. The assertion that fired checked an empty stderr, so the log named no cause; every assertion in that test now names the stream it read |

## Provider and thread failures: the recovery protocol

A provider error, a cancelled turn, or a truncated reply is not a reason to
re-derive state from memory — memory is exactly what was lost. Recover in this
order, and let the repository answer instead of the conversation:

| Step | Command | What it re-establishes |
| --- | --- | --- |
| 1. Where was I? | `git status --short && git log --oneline -5` | Which work is committed, which is uncommitted, and on which commit the last turn stopped |
| 2. Is the tree sound? | `bash scripts/check-all.sh` | Every static gate, on the actual files — not on what a previous reply claimed |
| 3. Is the pushed tip green? | `python3 scripts/check-cloud-actions.py` | Whether the commit on `main` is green in every workflow that runs on every push (queued/cancelled/skipped runs count as not green) |
| 4. Is nothing forgotten? | the Open table in [`REQUESTS.md`](REQUESTS.md) | Every outstanding ask, with its proof |
| 5. What was lost? | this page | Add a row for any ask that vanished with the turn, and the guard that would have caught it |

The same five steps are the first thing `AGENTS.md` asks for after an
interruption, and they never create a tag, dispatch Release, or run `pkexec`.
If a turn is lost again, append a row above rather than reopening the question:
the ledger and the gates hold the state, not the chat.

## Owner actions that cannot be done from this repository

These need an account, a token, or a review that belongs to the maintainer. The repository side
is finished: the Flathub manifest, its generated sources, and the CI that builds it exist and run
green on `main`.

Maintainer decision: Flathub is the only store submission that is pursued. The Snap Store
and the AUR are deliberately not submitted, so their recipes stay in the repository as
buildable artifacts and nothing here asks for an account or a token.

Status: the new-app form has not been submitted yet, so the app page
`https://flathub.org/apps/io.github.linux_defender.linux-defender` answers 404.

### Flathub

The manifest in `flathub/` matches the layout Flathub now prefers (full manifest, generated
`cargo-sources.json` and `bun-sources.json` in the same directory, `finish-args` documented
inline). The app ID `io.github.linux_defender.linux-defender` maps to
`https://github.com/linux-defender/linux-defender` under Flathub's GitHub code-hosting rule.
The submission is a human-maintainer PR on GitHub (Flathub's AI policy forbids assistant-opened
or automated submissions). The current exact steps live in
[docs/release/STORES.md](../release/STORES.md#flathub): fork `flathub/flathub`, check out
`new-pr`, add the manifest and both generated source files at the fork root, and open the PR
against `new-pr` titled `Add io.github.linux_defender.linux-defender`; include the template's
screenshots/link fields and AI-disclosure. Flathub builds the manifest in its own CI; a
reviewer checks the sandbox and license, which are documented in the file's comments.

## Fork draft action failure (resolved 2026-12-09)

`Refresh Dependabot sources` used to fail on Dependabot branches with `startup_failure`. The
original note blamed the fork secrets; the evidence now points at the updater itself. Every
failure was a `pull_request_target` run at 2026-12-03 12:24-13:46 with zero jobs, the last
success (17:52 the day before) used the identical workflow file, and the PR that prompted
them, #29, was titled `"Bump softprops/action-gh-release ... in the github-actions-minor-patch
group"`: quoted, with no group name. The `github-actions` group asked for `update-types`,
which GitHub's Dependabot docs list for the package managers only, so the updater could not
resolve the group and opened the PR ungrouped; the run then aborted before any job started.

`scripts/check-dependabot-config.py` now fails closed on that combination (regression tests
in `scripts/tests/test_dependabot_config.py`), the `github-actions-minor-patch` group keeps
`patterns` without `update-types`, and the new `Main Health` tracker opens an issue when any
workflow fails on `main`, so a red run cannot sit unnoticed again. The confirmation is the
next `pull_request_target` run on a Dependabot PR. If that still fails, this hypothesis is
wrong; the next step is then to reproduce with a manual `workflow_dispatch` run on `main`
using the failing PR number and read the step log, because `startup_failure` runs have no
logs at all.

## Dependabot refresh trigger (re-diagnosed 2026-12-09)

The `update-types` hypothesis was wrong. With the guard in place and a grouped
`cargo-minor-patch` PR (#46), the automatic `pull_request_target` run still ended in
`startup_failure` with zero jobs, while `workflow_dispatch` for the same PR number ran both
jobs to success. The updater is not the cause; the event is.

What the dispatch exposed is a second bug: the refresh republishes generated files and then
dispatching `consistency.yml` on the update branch made `check-repo-state.py` fail, because
that guard only accepted `main` or a release tag in CI. The guard now also accepts the
`dependabot/<ecosystem>/**` namespace — and nothing else, because a normal feature branch
still has to prove it targets `main` — so a refreshed Dependabot branch can run the full
audit. Refreshing a Dependabot pull request is therefore an explicit
`gh workflow run dependabot-refresh.yml -f pr_number=<n>` until GitHub fixes the bot
`pull_request_target` trigger; the manual run publishes the regenerated sources and
dispatches verification exactly as the automatic path was meant to.

The automatic trigger is now removed rather than left in place: it could only produce a
red `startup_failure` run next to every Dependabot pull request, and it never reached a
job. Re-adding it is one `on: pull_request_target:` block once a probe shows it working
again.

**2026-12-28 update:** upstream ClamUI PR #682 merged as `ff71a83a` and replaced the
blocked `pull_request_target` trigger with guarded Dependabot branch pushes
(`dependabot/cargo/**`, `dependabot/bun/**`, `dependabot/npm_and_yarn/**`) plus manual
`workflow_dispatch` fallback. Linux Defender ported and hardened that workflow for
`main`: it validates the Dependabot sender, pushed head and eligible Cargo/desktop files
from a dependency-data snapshot, skips unrelated updates without failing, gates publish
on eligibility, and uses one serialized `dependabot-refresh` concurrency group so a
branch push and a manual run cannot race publishing to the same branch. The manual
`gh workflow run dependabot-refresh.yml -f pr_number=<n>` path remains available.

