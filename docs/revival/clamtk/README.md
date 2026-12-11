# ClamTk: the abandoned line the revival came from

**Where this sits:** [docs](../../README.md) › [revival](../README.md) › clamtk · [project README](../../../README.md)

ClamTk is dead. Its project pages have not moved in years, its Perl reference
tree was retired from this repository on 2026-11-16, and no code here descends
from it — Linux Defender is a fork of **ClamUI** (see
[`../../clamui-fork/`](../../clamui-fork/README.md)).

So why does it live in `docs/revival/`? Because "revival" was the original
work: taking the abandoned ClamTk feature set and rebuilding it on a live base.
These two records are what that line left behind, and what we decided to carry
over, drop, or refuse.

| Record | Question it answers |
| --- | --- |
| [RESEARCH.md](RESEARCH.md) | What did the abandoned ClamTk tree actually do, feature by feature? |
| [ISSUES.md](ISSUES.md) | Which ClamTk issues, PRs and fork patches did we review, and what did we decide for each? |

## The rule

- **ClamTk** is dead ancestry: research and dispositions live here, in `docs/revival/`.
- **ClamUI** is the live base we forked: its status, the parity matrix against it,
  and the rebrand audit live in [`../../clamui-fork/`](../../clamui-fork/README.md).
- **Lenspect** and the rest are neither: external reference only, in
  [`../../upstream/`](../../upstream/README.md).

Behavior recorded here is a decision input, never a promise: the feature set we
ship is described by the parity matrix and the release-readiness report.
