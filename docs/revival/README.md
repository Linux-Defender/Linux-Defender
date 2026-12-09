# Revival decisions and release readiness

This folder answers one question: **what did the revival decide, and is the
result ready to ship?** It holds decision records and release evidence only. It
is not a research folder and not a chat archive.

| Not here | Home |
| --- | --- |
| Research about someone else's code (ClamUI, ClamTk, Lenspect) | [`../upstream/`](../upstream/README.md) |
| Where we stand against ClamUI: fork status, parity matrix, rebrand audit | [`../clamui-fork/`](../clamui-fork/README.md) |
| Per-request proof and session losses | [`ledger/`](ledger/README.md) |
| Contributor operations, script index, host setup | [`../documentation/`](../documentation/README.md) |
| What users read | [`../../website/src/content/docs/`](../../website/src/content/docs) |

## Records

| Record | Question it answers |
| --- | --- |
| [RELEASE-READINESS.md](RELEASE-READINESS.md) | What is ready to ship, which commands prove it, and what still needs a human? |
| [ledger/README.md](ledger/README.md) | Did you actually do it, what was lost, and which tree is canonical? |

## Adding a decision

Record the decision and the evidence that proves it here, and link to the
owning record instead of copying it. External research goes to `../upstream/`,
fork status to `../clamui-fork/`, and a request's proof to `ledger/REQUESTS.md`.
Every new document must be named by this index: `scripts/check-doc-indexes.py`
fails otherwise, and `scripts/check-doc-ownership.py` fails if this folder stops
declaring what it owns.
