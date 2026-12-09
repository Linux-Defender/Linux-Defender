# docs

Repo documentation and internal reference material. Every folder owns exactly
one kind of record; [the documentation-layout skill](../ai/skills/linux-defender-docs/SKILL.md)
states the rule, and the gates below enforce it.

## Which folder owns what

| Folder (docs/<name>/) | Owns | Ask it when you want to know |
| --- | --- | --- |
| `docs/README.md` (this page) | The ownership table itself and the guards below | *Where does a record live?* |
| [`upstream/`](upstream/README.md) | External research only: ClamUI, ClamTk, Lenspect, their plugin repos, the upstream changelog snapshot, the link-checked repository inventory | *What does upstream do?* |
| [`revival/`](revival/README.md) | Our decisions and evidence: parity matrix, rebrand and consolidation audits, validation setup, final report, session-loss log, requirement ledger | *What did we decide, and why?* |
| [`clamui-fork/`](clamui-fork/README.md) | The ClamUI fork relationship only: why it exists, ported/superseded status per ClamUI feature, rebrand state | *Where do we stand against ClamUI?* |
| [`documentation/`](documentation/) | Contributor operations: [scripts index](documentation/SCRIPTS.md), [watchers index](documentation/WATCHERS.md), DeepWiki notes | *Which script or automation does X?* |
| [`translations/`](translations/) | Gettext catalog status and the human-review workflow | *How do I finish a translation?* |
| [`ai-tooling/`](ai-tooling/) | Assistant adapters, skills, plugins, MCP tooling, shared vocabulary | *How do I use an assistant here?* |
| [`../website/src/content/docs/`](../website/src/content/docs/) | Published user and contributor documentation (the Starlight site) | *How do I install or use Linux Defender?* |

## Direct contents

- [DESIGN.md](DESIGN.md) — visual identity (Guardian color tokens, typography, component rules)
- [UI-INVENTORY.md](UI-INVENTORY.md) — do-not-lose catalog of every desktop and website UI surface before upstream-inspired rework
- [DOC-MAP.md](DOC-MAP.md) — generated map of every Markdown/MDX document in the repository

## Package formats

[DEB](../debian/README.md), [RPM helper](../rpm/README.md), [AppImage](../appimage/README.md), [Flatpak](../flathub/README.md), [Snap](../snap/README.md), [AUR](../aur/README.md) — each README covers build prerequisites, the host-ClamAV boundary, and release status.

## Guards that keep this honest

- `python3 scripts/generate-doc-map.py --check` — no document can be written and then forgotten.
- `python3 scripts/check-doc-indexes.py` — every folder document is named by its index, and every index by this page.
- `python3 scripts/check-doc-links.py` — no relative link points at a file that moved.
- `python3 scripts/check-dead-files.py` — no orphaned document or module.

To add or move a document, follow *Moving or renaming a document* in
[the documentation-layout skill](../ai/skills/linux-defender-docs/SKILL.md).

