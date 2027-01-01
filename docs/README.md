# docs

**Where this sits:** [project README](../README.md) › docs

Repo documentation and internal reference material. Every folder owns exactly
one kind of record; [the documentation-layout skill](../ai/skills/linux-defender-docs/SKILL.md)
states the rule, and the gates below enforce it.

## Which folder owns what

| Folder (docs/<name>/) | Owns | Ask it when you want to know |
| --- | --- | --- |
| `docs/README.md` (this page) | The ownership table itself and the guards below | *Where does a record live?* |
| [`upstream/`](upstream/README.md) | External research on live projects we did **not** write and did **not** fork: ClamUI's changelog snapshot, Lenspect, the plugin repos, and the link-checked repository inventory | *What does upstream do?* |
| [`revival/`](revival/README.md) | The dead line the revival came from: [ClamTk research and dispositions](revival/clamtk/README.md). Nothing here is a release record. | *What did the abandoned ClamTk do?* |
| [`release/`](release/README.md) | Release records: [readiness and what still needs a human](release/READINESS.md), the [0.8.5 release notes](release/NOTES-0.8.5.md), historical [0.8.4 notes](release/NOTES-0.8.4.md), [0.8.3 notes](release/NOTES-0.8.3.md), [0.8.2 notes](release/NOTES-0.8.2.md), [0.8.1 notes](release/NOTES-0.8.1.md) and [0.8.0 notes](release/NOTES-0.8.0.md), the [release blog post template](release/BLOG-POST-TEMPLATE.md) and [how the stores get published](release/STORES.md) | *What is ready to ship, and what does the current release say?* |
| [`ledger/`](ledger/README.md) | Evidence of the work, not decisions about it: one row per request with its carrier and check ([REQUESTS.md](ledger/REQUESTS.md)), the [dated history](ledger/HISTORY.md), the [session-loss log](ledger/SESSION-LOSS-LOG.md), the [OpenSSF answers](ledger/CII-BEST-PRACTICES.md), and [which checkout is canonical](ledger/SOURCE-CONSOLIDATION.md) | *Did you actually do it, what was lost, and what is still open?* |
| [`clamui-fork/`](clamui-fork/README.md) | The fork relationship: why it exists, [ported/superseded status](clamui-fork/STATUS.md), the [parity matrix](clamui-fork/PARITY-MATRIX.md) against related projects, and the [rebrand audit](clamui-fork/REBRAND.md) | *Where do we stand against ClamUI?* |
| [`documentation/`](documentation/) | Contributor operations: [scripts index](documentation/SCRIPTS.md), [watchers index](documentation/WATCHERS.md), DeepWiki notes, [CachyOS host setup and smoke test](documentation/CACHYOS-TEST-SETUP.md) | *Which script or automation does X, and how do I build here?* |
| [`translations/`](translations/) | Gettext catalog status and the human-review workflow | *How do I finish a translation?* |
| [`ai-tooling/`](ai-tooling/) | Assistant adapters, skills, plugins, MCP tooling, shared vocabulary | *How do I use an assistant here?* |
| [`../website/src/content/docs/`](../website/src/content/docs/) | Published user and contributor documentation (the Starlight site) | *How do I install or use Linux Defender?* |

## Direct contents

- [Project-root guides](../README.md#documentation) — [`DESIGN.md`](../DESIGN.md) (visual identity), [`RELEASING.md`](../RELEASING.md) (release procedure), [`CONTRIBUTING.md`](../CONTRIBUTING.md), [`SECURITY.md`](../SECURITY.md), [`ACCESSIBILITY.md`](../ACCESSIBILITY.md)
- [UI-INVENTORY.md](UI-INVENTORY.md) — do-not-lose catalog of every desktop and website UI surface before upstream-inspired rework
- [DOC-MAP.md](DOC-MAP.md) — generated map of every Markdown/MDX document in the repository

## Package formats

[DEB](../debian/README.md), [RPM helper](../rpm/README.md), [Arch helper](../arch/README.md), [AppImage](../appimage/README.md), [Flatpak](../flathub/README.md), [Snap](../snap/README.md), [AUR](../arch/aur/README.md), [Nix](../nix/README.md) — each README covers build prerequisites, the host-ClamAV boundary, and release status.

## Guards that keep this honest

- `python3 scripts/generate-doc-map.py --check` — no document can be written and then forgotten.
- `python3 scripts/check-doc-indexes.py` — every folder document is named by its index, and every index by this page.
- `python3 scripts/check-doc-links.py` — no relative link points at a file that moved.
- `python3 scripts/check-dead-files.py` — no orphaned document or module.

To add or move a document, follow *Moving or renaming a document* in
[the documentation-layout skill](../ai/skills/linux-defender-docs/SKILL.md).

