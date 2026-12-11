# Revival decisions and release evidence

**Where this sits:** [docs](../README.md) › revival · [project README](../../README.md)

This folder answers one question: **what did the revival decide, and is the
result ready to ship?** It also owns the dead line that started the work:
**ClamTk**, which is abandoned and kept only as research and dispositions in
[`clamtk/`](clamtk/README.md).

| Not here | Home |
| --- | --- |
| ClamUI, the live base we forked (status, parity, rebrand) | [`../clamui-fork/`](../clamui-fork/README.md) |
| Lenspect and every other external project | [`../upstream/`](../upstream/README.md) |
| Per-request proof and session losses | [`ledger/`](ledger/README.md) |
| Contributor operations, script index, host setup | [`../documentation/`](../documentation/README.md) |
| What users read | [`../../website/src/content/docs/`](../../website/src/content/docs) |

## Records

| Record | Question it answers |
| --- | --- |
| [RELEASE-READINESS.md](RELEASE-READINESS.md) | What is ready to ship, which commands prove it, and what still needs a human? |
| [clamtk/README.md](clamtk/README.md) | What did the abandoned ClamTk line do, and what did we take from it? |
| [ledger/README.md](ledger/README.md) | Did you actually do it, what was lost, and which tree is canonical? |

## Adding a decision

Record the decision and the evidence that proves it here, and link to the
owning record instead of copying it. ClamUI fork status goes to
`../clamui-fork/`, other external projects to `../upstream/`, and a request's
proof to `ledger/REQUESTS.md`. Every new document must be named by an index:
`scripts/check-doc-indexes.py` fails otherwise, and
`scripts/check-doc-ownership.py` fails if this folder stops declaring what it owns.
