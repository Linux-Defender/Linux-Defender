# Translations

**Where this sits:** [docs](../README.md) › translations · [project README](../../README.md)

Status and instructions for the **Linux Defender** gettext catalogs.

## TL;DR

- Catalogs: `po/linux-defender.pot` (template), the source-language
  `po/en.po`, and the shipped translated catalogs
  `de es et fr hu it nb pt_BR sv tr vi zh_CN` — twelve translations beside the
  English source. `po/LINGUAS` names every one of them, plus the Japanese
  draft `ja` in `po/DRAFT_LINGUAS`: 1,407 of 2,296 messages (61%), tracked but
  never shipped until complete. The published `v0.8.5` release shipped the
  2,140-message catalog; `main` adds scan/URL provenance, coverage/YARA skip
  details, and full ClamAV tool/config coverage (2,296 messages).
- **Automated status: green.** `update-pot.sh --check`, `check-potfiles.sh`,
  `check-gettext-sources.py` (7 guard tests), `check-translations.sh` (including
  the per-locale `Plural-Forms` header guard), `msgfmt -c`, and `msgcmp` all pass. Every active
  catalog contains all 2,296 source messages, including both plural forms where
  the source has a plural.
- **Human status: open by design.** The generated
  [`po/TRANSLATION-REVIEW.md`](../../po/TRANSLATION-REVIEW.md) lists long English
  strings that remain identical in non-English catalogs. Some are legitimate
  protected literals; a translator must still decide each case.
- `po/MISSING_TRANSLATIONS.txt` is a historical snapshot from the audit refactor,
  not a current gap list.
- `po/tr.po` ports the complete ClamUI 0.6.2 Turkish translation by
  `umitsolmz` and completes every Linux Defender-specific message
  (2,296/2,296, including plural forms); it ships in the picker and packages.
- `po/et.po` came from upstream ClamUI's own Estonian catalog. It used to be a
  draft with 87 of the then-1,696 entries translated; it is now complete, leaves
  `po/DRAFT_LINGUAS`, and ships in the picker and the packages.
- A draft's count is expected to be low, and a draft never reaches a release.
  When `po/DRAFT_LINGUAS` lists a code, the report labels it
  `(draft, not shipped)` and keeps it out of the candidate review, while the
  code stays in `po/LINGUAS` so Weblate keeps tracking it. A **shipped** catalog
  that loses an entry fails `check-translations.sh` (proven by test), so partial
  translation cannot reach a release by accident.

## How to validate a catalog change

1. Edit the source literal(s) and precise translator note in Rust/TypeScript.
2. Regenerate and merge with `python3 scripts/merge-catalogs.py` (it runs `update-pot.sh`, `msgmerge` for every active locale, and fills only newly added entries with the English fallback; draft catalogs stay intentionally partial).
3. If you merge a catalog manually, use `msgmerge --update --no-fuzzy-matching po/<loc>.po po/linux-defender.pot` so fuzzy entries cannot be mistaken for translations (the project rejects them).
4. Fill the affected entries, preserving placeholders, markup, whitespace, and
   every required `msgstr[N]` form for plurals.
5. Run `./scripts/check-translations.sh`, `./scripts/check-potfiles.sh`, and
   `./scripts/update-pot.sh --check`.
6. Regenerate the review report with
   `python3 scripts/generate-translation-review.py` and commit it with the
   catalog changes. The Translations CI workflow verifies it.

Use a real PO library (for example `polib`) or a full regeneration from the POT
if you need to script catalog edits. Hand-rolled PO parsers previously corrupted
duplicate msgids, plurals, and multiline strings.

## Translator conventions

- Keep gettext arguments static literals; select conditional branches around
  each translated literal, then interpolate after lookup.
- Use the existing plural API and keep every form meaningful; never introduce
  pseudo-plurals.
- Preserve Unicode `—`, `–`, and `…` unless a translator note says otherwise.
- Protected literals (commands, packages, file names, app IDs) stay unchanged;
  a `// Translators:` note must say so.

## Related docs

- [Translator guide](../../website/src/content/docs/docs/contributing/translating.md) — published conventions and language-specific notes.
- [`../clamui-fork/`](../clamui-fork/) — fork status and porting record.
- [`../documentation/`](../documentation/README.md) — how to build, test and ship a catalog change.
- [`../ledger/REQUESTS.md`](../ledger/REQUESTS.md) — what was asked and which check proves it.
- [`../ai-tooling/`](../ai-tooling/README.md) — assistant rules, adapters and skills.
- [`../clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md) — upstream parity matrix.
- [`../upstream/`](../upstream/README.md) — external projects we did not write; none of their catalogs are ours to translate.
- [`../revival/`](../revival/README.md) — the ClamTk line we replaced; its catalogs are dead, which is why this folder owns the live one.

Release records live in [`../release/`](../release/README.md).
