# Release records

**Where this sits:** [docs](../README.md) › release · [project README](../../README.md)

This folder owns what is ready to ship and what the next release says:
the [readiness report](READINESS.md), the [0.8.5 release notes](NOTES-0.8.5.md),
the historical [0.8.4 release notes](NOTES-0.8.4.md),
[0.8.3 release notes](NOTES-0.8.3.md),
[0.8.2 release notes](NOTES-0.8.2.md),
[0.8.1 release notes](NOTES-0.8.1.md) and
[0.8.0 release notes](NOTES-0.8.0.md), the
[release blog post template](BLOG-POST-TEMPLATE.md), the
[signing-key lifecycle](KEY-LIFECYCLE.md) and the
[store submission record](STORES.md).
It is not the revival decision - that lives with the dead line it came from -
and it does not own the changelog or the tag.

| Not here | Home |
| --- | --- |
| The dead line we came from and the decision it produced | [`../revival/`](../revival/README.md) |
| External research and the repository inventory | [`../upstream/`](../upstream/README.md) |
| Per-request proof and dated history | [`../ledger/`](../ledger/README.md) |
| The ClamUI fork relationship and porting status | [`../clamui-fork/`](../clamui-fork/README.md) |
| Contributor operations and the script index | [`../documentation/`](../documentation/README.md) |
| The translation and catalog workflow | [`../translations/`](../translations/README.md) |
| Assistant rules, adapters and skills | [`../ai-tooling/`](../ai-tooling/README.md) |
| What users read | [`../../website/src/content/docs/`](../../website/src/content/docs) |

## Records

| Record | Question it answers |
| --- | --- |
| [READINESS.md](READINESS.md) | What is ready to ship, which commands prove it, and what still needs a human? |
| [NOTES-0.8.5.md](NOTES-0.8.5.md) | What does the 0.8.5 security-hardening and ClamUI-parity maintenance release say, and which store channels remain unpublished? |
| [NOTES-0.8.4.md](NOTES-0.8.4.md) | What did the historical 0.8.4 identity and scheduler release say, and which store channels remain unpublished? |
| [NOTES-0.8.3.md](NOTES-0.8.3.md) | What does the historical 0.8.3 hotfix release say, and which store channels remain unpublished? |
| [NOTES-0.8.2.md](NOTES-0.8.2.md) | What does the historical 0.8.2 release say, and which store channels remain unpublished? |
| [NOTES-0.8.1.md](NOTES-0.8.1.md) | What does the historical 0.8.1 patch release say, and which store channels remain unpublished? |
| [NOTES-0.8.0.md](NOTES-0.8.0.md) | What does the historical 0.8.0 release say, and which store channels remain unpublished? |
| [BLOG-POST-TEMPLATE.md](BLOG-POST-TEMPLATE.md) | What shape must every release blog post follow, and how is it guarded? |
| [KEY-LIFECYCLE.md](KEY-LIFECYCLE.md) | Who owns the release key, where its fingerprint is pinned, and how it is rotated or revoked? |
| [STORES.md](STORES.md) | How do the AUR, Flathub and Snap channels get published, and what is waiting on a human? |

## Adding a record

A release record answers a question about shipping: readiness, notes, asset
verification. Anything about the dead line belongs in `../revival/`, and proof
that a request was done belongs in `../ledger/`. Every new document must be
named by this index: `scripts/check-doc-indexes.py` fails otherwise.
