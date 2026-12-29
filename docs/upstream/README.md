# Upstream and related projects (external research)

**Where this sits:** [docs](../README.md) › upstream · [project README](../../README.md)

Everything in this folder is about code we do **not** own: ClamUI (the base we
forked), Lenspect, the ClamTk plugin repositories, and the signature-format
references the revival targeted. It is evidence, not a promise — nothing here
describes Linux Defender's own state.

ClamTk itself is abandoned, and its research and dispositions are part of the
revival record: see [`../revival/clamtk/`](../revival/clamtk/README.md), not this folder.

| Document | What it records |
| --- | --- |
| [REPOSITORIES.md](REPOSITORIES.md) | Canonical, link-checked inventory of every external repository and site (ClamUI, ClamTk, Lenspect, their plugin repos, the ClamAV bytecode compiler, and the extra ClamAV GUI references). |
| [CHANGELOG.md](CHANGELOG.md) | Upstream ClamUI release history, preserved for code provenance. Not a Linux Defender release log. |
| [FRESHNESS.md](FRESHNESS.md) | What the weekly freshness check watches (skills, repository heads, releases, sites and the ClamAV engine), how a drift becomes one issue, and how to refresh a pin after review. |
| [LENSPECT.md](LENSPECT.md) | Lenspect (GPL-3.0) behavior review, license boundary, and what we implemented independently. |
| [EXTERNAL-SCANNERS-REVIEW.md](EXTERNAL-SCANNERS-REVIEW.md) | LinuxSecurity scanning-engine/location reporting guidance, LMD, and SourceForge c-icap, shortcutvirusremover and Linux SecureGuard review dispositions. |

## Where our side lives

- The dead line we came from: [`../revival/`](../revival/README.md)
- Release records and readiness: [`../release/`](../release/README.md)
- Evidence that the work happened, and what is still open: [`../ledger/REQUESTS.md`](../ledger/REQUESTS.md)
- ClamUI fork relationship, porting status and parity matrix: [`../clamui-fork/`](../clamui-fork/README.md)
- How to build, test and ship: [`../documentation/`](../documentation/README.md)
- How an assistant works in this repository: [`../ai-tooling/`](../ai-tooling/README.md)
- Published user and contributor docs: [`../../website/src/content/docs/`](../../website/src/content/docs)
- Our own catalog workflow (nothing here is ours to translate): [`../translations/`](../translations/README.md)

## Rules

1. Record what upstream **does**, with a date and a link; never restate what we
   do here — link to `../revival/` instead.
2. Every repository added here also gets a row in
   [REPOSITORIES.md](REPOSITORIES.md); `python3 scripts/check-upstream-urls.py`
   proves each URL still resolves.
3. Never copy GPL or non-free code from these projects; the review notes record
   only behavior.

Release records live in [`../release/`](../release/README.md).
