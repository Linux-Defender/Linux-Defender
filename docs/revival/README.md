# Revival decisions and evidence

`REQUEST-LEDGER.md` is the per-request answer sheet: every ask from the working
session, the file that carries it, and the check that proves it, with an explicit
Open table so unfinished work cannot be reported as done.

This folder holds our side of the revival - our decisions and evidence: what Linux Defender decided, why,
and the evidence that proves it. Research about other projects' code lives in
[`../upstream/`](../upstream/README.md); fork-specific porting status lives in
[`../clamui-fork/STATUS.md`](../clamui-fork/STATUS.md). When a question is about
someone else's behavior, answer it from `../upstream/` and record only the
decision here.

## Records

| Record | Question it answers |
| --- | --- |
| [RELATED-PROJECT-REVIEW.md](RELATED-PROJECT-REVIEW.md) | What do related projects do, and is our behavior at parity with them? (the parity matrix) |
| [REBRAND-AUDIT.md](REBRAND-AUDIT.md) | Is any upstream branding left anywhere in the product, packaging, or site? |
| [SOURCE-CONSOLIDATION.md](SOURCE-CONSOLIDATION.md) | Which checkout, branch, and tree is the single source of truth? |
| [CACHYOS-TEST-SETUP.md](CACHYOS-TEST-SETUP.md) | How is a build validated on a real host? |
| [FINAL-REPORT.md](FINAL-REPORT.md) | What is release-ready, with which commands, and what needs a human? |
| [SESSION-LOSS-LOG.md](SESSION-LOSS-LOG.md) | What did a lost assistant turn look like, and which guard holds it now? |
| [CHAT-AND-PROJECT-AUDIT.md](CHAT-AND-PROJECT-AUDIT.md) | Consolidated requirement ledger for the whole revival conversation. |
| [REQUEST-LEDGER.md](REQUEST-LEDGER.md) | Every request, its carrier, its proof, and the still-Open table. |

## Upstream material (not stored here)

| Subject | Home |
| --- | --- |
| External repository inventory | [../upstream/REPOSITORIES.md](../upstream/REPOSITORIES.md) — canonical, link-checked |
| ClamUI releases | [../upstream/CHANGELOG.md](../upstream/CHANGELOG.md) — upstream changelog snapshot |
| ClamTk | [../upstream/CLAMTK-RESEARCH.md](../upstream/CLAMTK-RESEARCH.md) and [../upstream/CLAMTK-ISSUES.md](../upstream/CLAMTK-ISSUES.md) |
| Lenspect | [../upstream/LENSPECT.md](../upstream/LENSPECT.md) |
| ClamUI fork relationship | [../clamui-fork/README.md](../clamui-fork/README.md) |
| Published user and contributor documentation | [`../../website/src/content/docs/`](../../website/src/content/docs) |

## Adding a new related project

Put the external research in [`../upstream/`](../upstream/README.md) and its row
in [REPOSITORIES.md](../upstream/REPOSITORIES.md); put the decision we made in
the parity matrix in [RELATED-PROJECT-REVIEW.md](RELATED-PROJECT-REVIEW.md) and,
if it needs approval, in [REQUEST-LEDGER.md](REQUEST-LEDGER.md). The link
checker verifies the inventory on every commit, and the dead-file checker
requires every new document to be linked from a folder index.

