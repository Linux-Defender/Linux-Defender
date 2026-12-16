# Documentation

**Where this sits:** [docs](../README.md) › documentation · [project README](../../README.md)

Source material for Linux Defender's published documentation lives in
[`../../website/src/content/docs/`](../../website/src/content/docs). This
folder holds **hand-written, in-repo reference and contributor documentation**
that is not part of the published website — things you need when developing,
reviewing, or migrating around the project.

## In this folder

| Document or folder | Contents |
|---|---|
| [DEEPWIKI.md](./DEEPWIKI.md) | How the project uses the third-party DeepWiki index: advisory only, never canonical, with the verification steps to run before repeating an answer |
| [CACHYOS-TEST-SETUP.md](./CACHYOS-TEST-SETUP.md) | Arch-based host setup: distro packages, build, and the smoke test that proves a source build runs before you touch the UI |
| [`../clamui-fork/`](../clamui-fork/) | ClamUI fork history: what was ported from upstream, the [rebrand audit](../clamui-fork/REBRAND.md), and the [parity matrix](../clamui-fork/PARITY-MATRIX.md) |
| [`../upstream/`](../upstream/README.md) | External research on the live projects we did not write: the link-checked repository inventory, ClamUI's upstream changelog and Lenspect |
| [`../translations/`](../translations/README.md) | The catalog workflow those checkers enforce: filling a catalog, proving it, and what a translator may not change |
| [`../revival/`](../revival/README.md) | The dead line we came from and the decision it produced: [release readiness](../release/READINESS.md) and [ClamTk](../revival/clamtk/README.md) |
| [`../ledger/`](../ledger/README.md) | Proof the work happened: [one row per request](../ledger/REQUESTS.md) and its Open table, plus losses and the source of truth |

See also: [scripts index](SCRIPTS.md) and the [watchers index](WATCHERS.md) — every tracked script in `scripts/`, grouped by purpose.
An assistant works here under [`../ai-tooling/`](../ai-tooling/README.md), with the canonical rules in [`../../ai/AI-ENFORCEMENT.md`](../../ai/AI-ENFORCEMENT.md).

Blog comments are documented separately: [blog comments](BLOG-COMMENTS.md) records how giscus binds a post to its GitHub Discussion thread, how to seed one for a new post, and what a renamed slug breaks.

## Documentation guides

- **Troubleshooting:** [`website/src/content/docs/docs/troubleshooting.md`](../../website/src/content/docs/docs/troubleshooting.md)
- **Architecture:** [`website/src/content/docs/docs/contributing/architecture.md`](../../website/src/content/docs/docs/contributing/architecture.md)
- **Configuration:** [`website/src/content/docs/docs/reference/configuration.md`](../../website/src/content/docs/docs/reference/configuration.md)
- **Development:** [`website/src/content/docs/docs/contributing/development.md`](../../website/src/content/docs/docs/contributing/development.md)
- **Design tokens:** [`../../docs/DESIGN.md`](../../docs/DESIGN.md)

## Where to add what

- **User-facing docs** (app behavior, config, recovery): add/update files in
  `website/src/content/docs/docs/`. Use repository-page `/Linux-Defender/docs/.../` links.
- **Internal docs**: fork, parity, and rebrand records go in `docs/clamui-fork/`;
  release records in `docs/release/` (request proof in
  `docs/ledger/`); host setup, script and automation guides here. The
  full ownership table is [`../README.md`](../README.md).
- **Translator notes, po/PO extraction details:** [`website/src/content/docs/docs/contributing/translating.md`](../../website/src/content/docs/docs/contributing/translating.md).

Release records live in [`../release/`](../release/README.md).
