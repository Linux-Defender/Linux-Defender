# Ledger: request proof, losses, and source of truth

**Where this sits:** [docs](../README.md) › ledger · [project README](../../README.md)

This folder owns **evidence, not decisions**: what was asked and whether it was
done, what an interruption cost, and which checkout is canonical. It used to
sit inside [`../revival/`](../revival/README.md), which made revival look like
it owned the process record; a record here is about the work, not about ClamTk.

The revival chat lost asks repeatedly across provider and thread failures, so
the proof of every ask lives here rather than in a conversation. A row is
evidence; if it says **open**, it is not done and must not be reported as done.

| Record | Question it answers |
| --- | --- |
| [REQUESTS.md](REQUESTS.md) | What was asked, where it landed, which check proves it, and what is still Open? Start here. |
| [HISTORY.md](HISTORY.md) | What did earlier passes of the revival change, in order? The dated log behind the Open table. |
| [SESSION-LOSS-LOG.md](SESSION-LOSS-LOG.md) | What did a lost turn or a provider error look like, what was lost, and how is state re-established now? |
| [CII-BEST-PRACTICES.md](CII-BEST-PRACTICES.md) | Prepared answers for the OpenSSF Best Practices badge application, keyed by criterion, with the file that backs each one. |
| [SOURCE-CONSOLIDATION.md](SOURCE-CONSOLIDATION.md) | Which checkout and tree is the single source of truth, and where did the other repositories go? |
| [REMOVALS.md](REMOVALS.md) | Which files were removed, why, and which paths must never disappear? |

## Where the other records live

This folder proves the work; it does not decide it. The decision is in
[`../revival/`](../revival/README.md), the fork relationship in
[`../clamui-fork/`](../clamui-fork/README.md), live external research in
[`../upstream/`](../upstream/README.md), how to build and ship in
[`../documentation/`](../documentation/README.md), and the catalog workflow in
[`../translations/`](../translations/README.md).

How an assistant works in this repository is owned by
[`../ai-tooling/`](../ai-tooling/README.md).

## Rules

- Rows are additive. A superseded row says so and points at its replacement;
  nothing is deleted to make a page look finished.
- A row names the file that carries the change **and** the check that proves it.
  A claim without a command is not a row.
- Which command to trust: `bash scripts/check-all.sh` for the files,
  `python3 scripts/check-cloud-actions.py` for the pushed tip.
- After an interruption, re-establish state from git, the two gates and
  `REQUESTS.md` — never from memory. The protocol is in
  [SESSION-LOSS-LOG.md](SESSION-LOSS-LOG.md).

Release records live in [`../release/`](../release/README.md).
