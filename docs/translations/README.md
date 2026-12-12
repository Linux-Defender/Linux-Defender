# Translations

**Where this sits:** [docs](../README.md) › translations · [project README](../../README.md)

Status and instructions for the **Linux Defender** gettext catalogs.

## TL;DR

- Catalogs: `po/linux-defender.pot` (template), the source-language
  `po/en.po`, and 10 shipped translated catalogs `de es fr hu it nb pt_BR sv vi zh_CN`.
  `po/et.po` is tracked as a draft in `po/DRAFT_LINGUAS`: `po/LINGUAS` names it,
  `et` appears in that list above, and it still does not ship.
- **Automated status: green.** `update-pot.sh --check`, `check-potfiles.sh`,
  `check-translations.sh`, `msgfmt -c`, and `msgcmp` all pass. Every active
  catalog contains all 1,696 source messages. Four configuration directive
  rejection strings, two latest-scan strings, and one history note currently
  use the documented English fallback.
- **Human status: still open.** The generated
  [`po/TRANSLATION-REVIEW.md`](../../po/TRANSLATION-REVIEW.md) lists long English
  strings that remain identical in non-English catalogs. Some are legitimate
  protected literals; a translator must decide each case.
- `po/MISSING_TRANSLATIONS.txt` is a historical snapshot from the audit refactor,
  not a current gap list.
- A draft's count is expected to be low: `et` is upstream ClamUI's own Estonian
  catalog, imported as-is with 87 of 1,696 entries translated and 18 fuzzy. It
  never ships, so its partial count is not a regression; the report labels it
  `(draft, not shipped)` and keeps it out of the candidate review. A **shipped**
  catalog that loses an entry fails `check-translations.sh` (proven by test), so
  partial translation cannot reach a release by accident.

## How to validate a catalog change

1. Edit the source literal(s) and precise translator note in Rust/TypeScript.
2. Regenerate and merge with `python3 scripts/merge-catalogs.py` (it runs `update-pot.sh`, `msgmerge` for every active locale, and fills only newly added entries with the English fallback).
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
- [`../revival/RELATED-PROJECT-REVIEW.md`](../clamui-fork/PARITY-MATRIX.md) — upstream parity matrix.
