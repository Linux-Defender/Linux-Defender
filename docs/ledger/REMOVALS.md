# Removal registry

<!-- baseline: v0.7.6 -->

Every tracked file removed after the baseline must be named here with a
disposition and a reason, so a file cannot disappear silently. Once a path is in
this table, `scripts/check-removals.py` keeps checking that the record still
matches every deletion since the baseline.

Removal is allowed only when it is *recorded*, *justified*, and (where the
content still matters) *replaced*. Restoring something is always preferred to
deleting it; adding the new thing beside the old one is preferred to replacing.

| Removed path | Disposition | Reason |
| --- | --- | --- |
| `docs/revival/FINAL-REPORT.md` | moved | The release record became [`docs/release/READINESS.md`](../release/READINESS.md); the dated history lives in [`HISTORY.md`](HISTORY.md). |
| `docs/DESIGN.md` | moved | The visual design guide now lives at the repository root as [`DESIGN.md`](../../DESIGN.md), beside `RELEASING.md` and `README.md`. |
| `docs/revival/CHAT-AND-PROJECT-AUDIT.md` | moved | The dated history was renamed to [`docs/ledger/HISTORY.md`](HISTORY.md); record it explicitly so later growth of the history cannot hide the move when rename detection stops pairing the two paths. |
| `docs/revival/RELATED-PROJECT-REVIEW.md` | moved | The related-project and upstream review record was renamed into [`docs/clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md) in `e749a6e1` ("Put each document in the folder that owns its fact"); record the move explicitly because later growth of the parity matrix can drop git's rename similarity below the detection threshold and surface the old path as a deletion. |
| `sys` | sanitized | The original 5.4 MB personal screenshot (0.7.6 preparation) was restored at the maintainer's request, then replaced with a 562-byte PostScript notice so the path survives without personal data. It is Keep-protected; the original exists only in old history (`93bad2e4`). |

`.github/workflows/.gitkeep` was removed in the same cleanup and has been
**restored byte-for-byte** to the empty blob upstream has
(`e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`); it is intentionally empty and
Keep-protected, because its only job is to hold the directory in git.

## Keep

Paths that must exist in every checkout. Deleting one is a failure even if the
removal is recorded in the table above; update this list in the same commit only
when a replacement is in place.

- `.github/workflows/.gitkeep`
- `.github/workflows/test.yml`
- `Cargo.lock`
- `docs/ledger/REMOVALS.md`
- `docs/release/NOTES-0.8.0.md`
- `docs/release/READINESS.md`
- `docs/release/STORES.md`
- `parity-lock.json`
- `scripts/check-dead-files.py`
- `scripts/check-nothing-lost.py`
- `scripts/check-removals.py`
- `scripts/nothing-lost.json`
- `sys`
