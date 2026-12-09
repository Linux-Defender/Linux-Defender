# DeepWiki: how this project uses it

[DeepWiki](https://deepwiki.com/Linux-Defender/Linux-Defender) is a third-party
service that indexes the repository and answers questions about it. It is useful
as a second opinion, and it is **never** the source of truth.

## Status

- Indexed 2026-12-06. At that point its structure listed nine sections from
  "Overview" to "Glossary", including the core crate, the Tauri runtime, packaging
  and release engineering, the quality gates, i18n and the website.
- Re-indexing happens on DeepWiki's side, on its own schedule, after pushes. We
  cannot trigger it and it exposes no freshness signal, so any answer may describe
  an older tree than `origin/main`.

## Rule: advisory, never canonical

The canonical records are, in order:

1. the code and its tests;
2. `bash scripts/check-all.sh` and the guards it runs;
3. `docs/DOC-MAP.md` with the documents it indexes;
4. this repository's own docs, including `docs/revival/ledger/REQUESTS.md`.

DeepWiki sits outside that list. An answer from it is a lead to verify, not a
fact to quote. When it disagrees with the code, the code wins and the answer is
stale - do not "fix" the repository to match it.

## What it is good for

- Orientation in an unfamiliar area ("where does the privileged helper live?").
- A quick cross-check that our own description of a subsystem matches an
  independent reading.
- Finding parts of the tree we forgot existed, before writing new code.

## What it must not be used for

- Quoting version numbers, asset counts, store status or release dates. Those
  change with every push; read `scripts/screenshot-manifest.json`,
  `gh release list` or the ledger instead.
- Justifying a change on its own ("DeepWiki says X, so we changed Y").
- Anything involving credentials, private data or unpublished plans. Only public
  repository content is indexed.

## Checking a claim

Before repeating a DeepWiki answer in a document or a release note, confirm it
against the tree:

    bash scripts/check-all.sh
    git grep -n "<the symbol or path it mentioned>"
    gh release list --limit 3

If a claim cannot be verified, record it as "unverified" rather than writing it
as fact.

## Keeping it useful

Its value decays with time, so treat a stale index as expected, not as a fault.
When an answer looks old, re-check the file it cites on `main`; if the index is
badly behind after a large refactor, request a re-index at
<https://deepwiki.com/Linux-Defender/Linux-Defender> from a signed-in account.
The MCP plugin only exposes read tools, so indexing cannot be automated from here.
