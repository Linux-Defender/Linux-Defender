# Revival decisions and release evidence

**Where this sits:** [docs](../README.md) › revival · [project README](../../README.md)

This folder is the **dead line we came from and the decision it produced**: it
owns [ClamTk](clamtk/README.md) — the abandoned project the revival replaced —
and the [release-readiness report](RELEASE-READINESS.md) that says whether the
result of reviving it is fit to ship.

Nothing here is a live project. ClamUI, the base we forked and still follow,
lives in [`../clamui-fork/`](../clamui-fork/README.md); any other live project
lives in [`../upstream/`](../upstream/README.md). A record about *how the work
went* is not a revival decision and does not belong here: it goes to
[`../ledger/`](../ledger/README.md). `scripts/check-revival-scope.py` enforces
this, so the folder cannot quietly become a third place for everything.

| Not here | Home |
| --- | --- |
| ClamUI, the live base we forked (status, parity, rebrand) | [`../clamui-fork/`](../clamui-fork/README.md) |
| Lenspect and every other live external project | [`../upstream/`](../upstream/README.md) |
| Per-request proof, dated history, session losses, source of truth | [`../ledger/`](../ledger/README.md) |
| Contributor operations, script index, host setup | [`../documentation/`](../documentation/README.md) |
| How an assistant works here (rules, adapters, skills) | [`../ai-tooling/`](../ai-tooling/README.md) |
| What users read | [`../../website/src/content/docs/`](../../website/src/content/docs) |
| The live catalog workflow (ClamTk's catalogs are dead) | [`../translations/`](../translations/README.md) |

## Records

| Record | Question it answers |
| --- | --- |
| [RELEASE-READINESS.md](RELEASE-READINESS.md) | What is ready to ship, which commands prove it, and what still needs a human? |
| [clamtk/README.md](clamtk/README.md) | What did the abandoned ClamTk line do, and what did we take from it? |
| [RELEASE-NOTES-0.8.0.md](RELEASE-NOTES-0.8.0.md) | What will the 0.8.0 release say, and what is still unpublished? (draft) |

## Adding a record

A new record here answers a question about ClamTk or about whether the revival
is ready to ship. Anything else belongs to the folder above that owns it, and
linking to it is always better than copying it. Every new document must be named
by this index: `scripts/check-doc-indexes.py` fails otherwise, and
`scripts/check-doc-ownership.py` fails if this folder stops declaring what it owns.
