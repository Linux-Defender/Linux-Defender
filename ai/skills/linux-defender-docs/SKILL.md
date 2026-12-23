---
name: linux-defender-docs
description: Maintain Linux Defender's documentation and knowledge layout - which folder owns which record (upstream reference, revival record, release readiness/notes, fork porting status, published docs, AI tooling, generated map), how indexes and links stay wired, and how to move or rename a document without orphaning it. Use when adding, moving, or editing docs, when a doc-index/DOC-MAP/dead-link gate fails, when an assistant cannot tell where a record lives, or when asked to "re-organize docs", "update the README", "sync the docs", or "find where we document X".
---

# Linux Defender documentation layout

Documentation is split by *ownership*, not by topic, so a record has exactly
one home. Read this before adding, moving, or deleting any document.

| Folder | Owns | Never holds |
| --- | --- | --- |
| `docs/upstream/` | External research on live projects: ClamUI's upstream changelog snapshot, Lenspect, the plugin repos, and the link-checked repository inventory. Research about someone else's code. | ClamTk (dead ancestry), our decisions, our porting status |
| `docs/revival/` | The dead line the revival came from: `clamtk/` (abandoned ClamTk research and dispositions). Nothing here is a live project, and nothing here is about shipping. | Live upstream research, release records, fork parity status, per-request proof, host setup, published user docs |
| `docs/release/` | Release records: the readiness report (what is ready to ship, which commands prove it, what needs a human), the next version's notes draft, the release blog post template, and how the stores get published. | Changelogs, tags, the dead line, published user docs |
| `docs/ledger/` | *Evidence of the work, not decisions about it*: one row per request with its carrier and check (`REQUESTS.md`) plus its Open table, the dated history, the session-loss log, the OpenSSF answers, and the single-source-of-truth record. | Decisions without evidence, research about other projects |
| `docs/clamui-fork/` | The *fork relationship*: why the fork exists, the ported/superseded status per ClamUI feature (`STATUS.md`), the parity matrix against every related project (`PARITY-MATRIX.md`), and the rebrand audit (`REBRAND.md`). Research it cites stays in `docs/upstream/`. | Revival request proof, host setup, upstream research |
| `docs/documentation/` | Contributor-facing operational reference: the script index, the watchers/automation index, DeepWiki notes, Arch/CachyOS host setup and smoke test, and the folder index. | Product or user docs |
| `docs/translations/` | Gettext catalog status and the human-review workflow. | Translation source strings (those live in `po/`) |
| `docs/ai-tooling/` | The assistant hub index: adapters, skills, plugins, MCP tooling, shared vocabulary. | Assistant rules (those live in `ai/AI-ENFORCEMENT.md`) |
| `website/src/content/docs/` | *Published* user and contributor documentation (the Starlight site). | Internal research, decisions, ledgers |
| `ai/` | Machine-consumed assistant content: canonical rules, adapters, skills, commands, the plugin, the MCP server. | Human product docs |

## Moving or renaming a document

1. Move with `git mv`, so history follows the file.
2. Repoint every reference — check both the full path and the bare file name,
   because relative links and prose mentions break differently:
   `grep -rn '<old path>\|<OLD-NAME>.md' --include=*.md --include=*.mdx --include=*.py --include=*.sh .`
3. Fix the new location's *relative* links by hand: a file that moved a folder
   deeper turns `../upstream/x.md` into `../../upstream/x.md`.
4. Name it in the destination folder index; `scripts/check-doc-indexes.py` fails
   when a document is not reachable from its index, and
   `scripts/check-doc-ownership.py` fails when a folder stops declaring what it owns.
5. Re-run `python3 scripts/generate-doc-map.py` (the map is generated, never
   hand-edited), then `scripts/check-doc-links.py` and `scripts/check-dead-files.py`.
   The generator reads tracked **and** untracked-but-not-ignored files, so a new
   document makes the check fail until the map is regenerated; do it after any
   move or new file, never as a separate cleanup commit.
6. If the move changes what a folder owns, update the ownership table in
   `docs/README.md` **and** the table above in the same commit, or the two
   disagree.
7. Add a line to `docs/documentation/WATCHERS.md` only if automation reads the
   document; otherwise the map is enough.

## Where a question is answered

- *What does a live upstream project do?* -> `docs/upstream/`
- *Where do we stand against ClamUI, or how far did the rebrand go?* -> `docs/clamui-fork/`
- *What did the abandoned ClamTk line do?* -> `docs/revival/clamtk/` (dead ancestry, not upstream)
- *What did the revival take from the dead line?* -> `docs/revival/clamtk/` (the dead line it came from)
- *Is it ready to ship, and what will the next release say?* -> `docs/release/`
- *What is still missing?* -> the Open table in `docs/ledger/REQUESTS.md`
- *Did an earlier turn already do this?* -> `docs/ledger/HISTORY.md`
- *How do I build and smoke-test on this host?* -> `docs/documentation/CACHYOS-TEST-SETUP.md`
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
