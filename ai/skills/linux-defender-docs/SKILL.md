---
name: linux-defender-docs
description: Maintain Linux Defender's documentation and knowledge layout - which folder owns which record (upstream reference, revival/decision record, fork porting status, published docs, AI tooling, generated map), how indexes and links stay wired, and how to move or rename a document without orphaning it. Use when adding, moving, or editing docs, when a doc-index/DOC-MAP/dead-link gate fails, when an assistant cannot tell where a record lives, or when asked to "re-organize docs", "update the README", "sync the docs", or "find where we document X".
---

# Linux Defender documentation layout

Documentation is split by *ownership*, not by topic, so a record has exactly
one home. Read this before adding, moving, or deleting any document.

| Folder | Owns | Never holds |
| --- | --- | --- |
| `docs/upstream/` | Everything *external*: ClamUI, ClamTk, Lenspect, their plugin repos, the upstream changelog snapshot, the link-checked repository inventory, and the live issue/PR tracker. Research about someone else's code. | Our decisions, our porting status, our plans |
| `docs/revival/` | Our *decisions and evidence*: why we ported or declined something, the parity matrix against upstream, rebrand and consolidation audits, the final report, the requirement ledger, and the session-loss log. | Upstream-only research, published user docs |
| `docs/clamui-fork/` | The *fork relationship to ClamUI only*: why the fork exists, the ported/superseded status of each ClamUI feature, and the rebrand state. Links to `docs/upstream/` for research and `docs/revival/RELATED-PROJECT-REVIEW.md` for the matrix. | ClamTk or Lenspect status, upstream research |
| `docs/documentation/` | Contributor-facing operational reference: the script index, the watchers/automation index, DeepWiki notes, and the folder index. | Product or user docs |
| `docs/translations/` | Gettext catalog status and the human-review workflow. | Translation source strings (those live in `po/`) |
| `docs/ai-tooling/` | The assistant hub index: adapters, skills, plugins, MCP tooling, shared vocabulary. | Assistant rules (those live in `ai/AI-ENFORCEMENT.md`) |
| `website/src/content/docs/` | *Published* user and contributor documentation (the Starlight site). | Internal research, decisions, ledgers |
| `ai/` | Machine-consumed assistant content: canonical rules, adapters, skills, commands, the plugin, the MCP server. | Human product docs |

## Moving or renaming a document

1. Move the file and update every link with `grep -rn '<old path>' --include=*.md .`.
2. Re-run `python3 scripts/generate-doc-map.py` (the map is generated, never hand-edited).
3. Make sure the new location's folder index names it: `scripts/check-doc-indexes.py`
   fails when a document is not reachable from its index.
4. `python3 scripts/check-doc-links.py` and `python3 scripts/check-dead-files.py`
   must both pass; they catch broken relative links and orphaned files.
5. Add a line to `docs/documentation/WATCHERS.md` only if automation reads the
   document; otherwise the map is enough.

## Where a question is answered

- *What does upstream do?* -> `docs/upstream/`
- *What did we decide, and why?* -> `docs/revival/`
- *What is still missing?* -> the Open table in `docs/revival/REQUEST-LEDGER.md`
- *How do I use this?* -> the published guide under `website/src/content/docs/docs/`
- *How does an assistant/first-time contributor work here?* -> `AGENTS.md`,
  then `docs/ai-tooling/`

## The activation phrase

"yk the drill" (and `/deep-audit`, `./scripts/deep-audit.sh`, or the read-only
`ld_deep_audit` MCP tool) includes the documentation half of the review: this
skill's ownership table, `scripts/check-doc-ownership.py`,
`scripts/check-doc-indexes.py`, `scripts/check-doc-links.py`, and a regenerated
`docs/DOC-MAP.md`. Fix a layout problem with a guard, not with a paragraph.

## Rules

- Never hand-edit `docs/DOC-MAP.md`; regenerate it.
- Never write the same fact twice. Link to the owning record instead of
  copying it; a copy is drift waiting to happen.
- A new document that no index names is a dead file, and the gates reject it.
