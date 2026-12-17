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
| `sys` | restored | A 5.4 MB screenshot artifact committed during the 0.7.6 preparation. It was removed for privacy, then restored on 2026-12-16 at the maintainer's explicit request; it is not upstream, and it stays in the tree (and in the Keep list) from here on. |

`.github/workflows/.gitkeep` was removed in the same cleanup and has been
**restored** (it exists upstream); it is not a deletion at HEAD.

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
