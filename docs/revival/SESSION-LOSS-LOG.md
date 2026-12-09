# Session loss log and store submissions

Written 2026-12-07 after the requests "account for errors and make sure nothing ever lost" and 
"PROVIDER ERROR HAPPENED YET AGAIN". Earlier runs kept losing the same asks between provider
failures, so this page adds what the ledger cannot: what a lost turn looked like, and the two
owner actions that were promised but never written down. Nothing here replaces a row in
[REQUEST-LEDGER.md](REQUEST-LEDGER.md); each item names the row, file, or command that proves it.

## Losses in this session, and what now holds each one

| What was lost | How it showed | What now holds it |
| --- | --- | --- |
| The reply to a browser call, not the call itself | the navigation completed, its answer never arrived | the work is verified from the repository and the live site, not from tool replies: `git log`, `bash scripts/check-all.sh`, and a browser read of the built page. A lost reply changes nothing that a fresh read cannot re-establish |
| A user report that was mistaken for a bug in the feed | the RSS button "led to" an XML page | the feed was correct; the entry point was not. not fully fixed the first time: both buttons pointed at a third-party preview that is a generic copy of the feed. `website/src/components/FeedPage.astro` now renders `/blog/feed/` from the same post collection the feed is built from, both entries open it, the feed is advertised in every page head, `scripts/check-built-links.py` fails if that page loses a post or a route, the CSP no longer allows a foreign frame, and the page was checked in a browser and with headless Chromium |
| A pin that stopped one commit short | `parity-lock.json` named `a55f69f9` while upstream `main` was `85de4712` | re-reviewed and pinned to `85de4712`. `scripts/check-upstream-freshness.py` reports drift and now falls back to the authenticated `gh` client when the anonymous API is rate limited, so a limit cannot masquerade as an outage |
| A green CI habit mistaken for a nightly failure | `Doc Links` and `Upstream Freshness` last ran red on `ce3cc8a5`, before the fixes | both are fixed on `main` (`1e1ad755`, `41b8abcd`); the scheduled run of 06:43 predates them, and the same checks pass locally against the same URLs |
| Test noise read as a code defect | `each_cli_topic_has_a_subprocess_help_path` failed once, then passed on retry | recorded as a flake. The assertion that fired checked an empty stderr, so the log named no cause; every assertion in that test now names the stream it read |

## Owner actions that cannot be done from this repository

These need an account, a token, or a review that belongs to the maintainer. The repository side
is finished: the Flathub manifest, its generated sources, and the CI that builds it exist and run
green on `main`.

Maintainer decision: Flathub is the only store submission that is pursued. The Snap Store
and the AUR are deliberately not submitted, so their recipes stay in the repository as
buildable artifacts and nothing here asks for an account or a token.

Status: the new-app form has not been submitted yet, so the app page
`https://flathub.org/apps/io.github.linuxdefender.linuxdefender` answers 404.

### Flathub

The manifest in `flathub/` matches the layout Flathub now prefers (full manifest, generated
`cargo-sources.json` and `bun-sources.json` in the same directory, `finish-args` documented
inline). To publish it:

1. Sign in to https://flathub.org with the GitHub account that owns `Linux-Defender`.
2. Open the new-app form: app id `io.github.linuxdefender.linuxdefender`, then follow the
   instructions to fork `flathub/io.github.linuxdefender.linuxdefender`.
3. Put the contents of `flathub/` at the repository root and open a pull request against
   `new-pr`.
4. Flathub builds the manifest in its own CI. A reviewer checks the sandbox and the licence,
   which are already documented in the file's comments.

## Fork draft action failure (known, not blocking)

`Refresh Dependabot sources` fails on Dependabot branches with `startup_failure`: the
repository secrets are not readable from a fork's `dependabot/*` branch. The scheduled run on
`main` is green, and Dependabot cannot open pull requests in this repository anyway, so the
workflow exists for future use.

