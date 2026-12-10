# Request ledger

Index: [ledger](README.md). The dated history behind these rows is in [HISTORY.md](HISTORY.md).

The same asks were resent many times because earlier runs lost them between
provider failures. This page is the answer to "did you actually do it": one row
per request, the file that carries it, and the check or measurement that proves
it. If a row says **open**, it is not done and should not be described as done.

Rows are additive. Nothing is removed when a later request supersedes it; the
superseded row says so and points at the replacement.

## Release

| Request | Landed in | Proof |
| --- | --- | --- |
| Publish 0.7.6 with all formats | GitHub release `v0.7.6` | 15 assets, same names as 0.7.3-0.7.5; `sha256sum -c SHA256SUMS` 14/14; RPM `.asc` good signature |
| Flatpak must actually ship | `linux-defender-x86_64.flatpak`, `-aarch64` | Bundle imported into a throwaway ostree repo, checked out (30 MB), `files/bin/linux-defender --version` prints `linux-defender 0.7.6` |
| AUR recipes re-pinned after the release | `aur/*/PKGBUILD`, `.SRCINFO` | `scripts/pin-aur-release.py v0.7.6`, `pkgver=0.7.6`, `_commit=ae87804a...` |
| Do not repeat the unsigned-tag mistake | `ai/skills/linux-defender-release/SKILL.md` | Skill dispatches the signer and verifies `git tag -v` before Release; recovery path documented |

## Site

| Request | Landed in | Proof |
| --- | --- | --- |
| Install is the primary action, like clamui.com | `website/src/components/Hero.astro` | Live page: `Install Linux Defender`, `Star on GitHub`, `Open the repository` |
| Keep the old build/test destination, as a secondary area | `InstallTabs.astro#build-and-test` | Section still present; hero chip links to it |
| Format chips above the install buttons | `Hero.astro` | `Flathub · Flatpak · .deb · Arch Linux · AppImage · Source` |
| Engine / Runtime / License facts | `Hero.astro` `dl` | Live page carries `Host ClamAV, never bundled`, `GTK 3 + WebKitGTK 4.1`, `MIT` |
| No development wording on the front page | `ProductPreview.astro` | `scripts/check-release-copy.py` (proven to fail on the old sentence) |
| Site and app must share one palette | `website/src/styles/global.css`, `--status-*` | `scripts/check-palette-parity.py` compares accent, foreground, warning, danger and seven status tokens in both schemes |
| Explain what the states mean | `ProtectionStates.astro` | Home page section "How to read protection status" in the app colours |
| RSS feed must work | `website/astro.config.mjs` | Channel link now carries `/Linux-Defender`; `scripts/check-rss-feed.py` asserts it |
| Header must not overflow on phones | `Nav.astro` | Playwright `hOverflow: 0` at 360/390/640/768/1024/1280/1440; `scripts/check-button-display.py` guards the `hidden` trap |

## App

| Request | Landed in | Proof |
| --- | --- | --- |
| No pink on a healthy machine | `desktop/src/styles.css` | Caution states use amber; harness measurement in light and dark shows cream/amber caution and red only for error; `scripts/check-semantic-colors.py` |
| Accent parity with the site | `desktop/src/styles.css` | `#157f3d` / `#7ce38b` with matching foregrounds, asserted by the parity check |

## Repository

| Request | Landed in | Proof |
| --- | --- | --- |
| Guards instead of promises | `scripts/check-*.py`, `scripts/check-all.sh` | Every new guard was proven by reintroducing the defect and watching it fail |
| Record everything | `docs/revival/ledger/HISTORY.md` | Rows 263-270 cover the release, the recovery, the caption, the skill, the RSS root and the caution colours |
| Documentation for every script | `docs/documentation/SCRIPTS.md` | New entries for each guard |

| 272 | Every shipped screenshot must show the current UI | `screenshots/*-2026-12e.png` | Regenerated all 13 at the AppStream 900x700 size with `scripts/capture-screenshots.mjs` (new, documented); every view renders its own page, OCR finds no ClamUI/Dashboard words, no duplicates, manifest refreshed, AppStream re-pinned to `9cb59f60` |
| 273 | Port the remaining upstream components | `ShareButton.astro`, `Versioned.astro`, `Comments.astro`, `StarlightMarkdownContent.astro` | Share works from a blog post, `@VERSION@` renders `0.7.6` on the release-notes page, comment section renders on posts only; `scripts/check-blog-widgets.py` follows the giscus switch and was proven to fail when a widget is removed |
| 274 | Translation parity (#497/#498) | `po/*.po` | `bash scripts/check-translations.sh` passes: 1678/1678 in every one of the ten locales; the POT is current (regenerating it only moved the creation date) |
| 275 | Giscus comments live on the blog | `Comments.astro`, `GISCUS_ENABLED = true` | App installed by the owner; the API now answers `{"error":"Discussion not found"}` (repository authorised, thread created on the first comment) instead of "giscus is not installed"; the built post embeds one widget and a browser run shows the giscus frame with "0 comments / Write / Sign in with GitHub"; the guard reports `(giscus)` |
| 276 | A site script 404 on every deployed page | `website/astro.config.mjs` | `/scrollable-regions.js` was requested root-relative while the file ships under the `/Linux-Defender` base; the URL now carries the base and `check-website-a11y.py` matches the full URL, proven to fail on the old one |
| 277 | Stale repository metadata | GitHub repo settings | Description now names Rust + GTK + system ClamAV; topics lost the stale `python` and gained `tauri`, `gtk`; Discussions enabled for the comment section |
| 278 | A pinned action drifted from its tag | `.github/workflows/*.yml` | `crazy-max/ghaction-import-gpg` was pinned to `2dc316de` while tag `v7` now points to `a5df6135` in four workflows; all four updated. New `scripts/check-action-pins.py` resolves each comment against the upstream tag (98 pins OK) and `--update` rewrites a stale one | |
| 279 | Two RUSTSEC advisories for `serde_json` | `Cargo.lock`, `flathub/` | RUSTSEC-2026-0649 (unvalidated `RawValue` from a Map) and -0650 (stack overflow on crafted input) affect <1.0.157; bumped to 1.0.157, workspace builds, Flathub cargo sources regenerated with the pinned generator and the packaging gate passes | |
| 280 | Doc Links failed on an X profile | `scripts/check-external-links.py` | `https://x.com/shuding` answered 403 to the bot client while the profile is live (a browser user agent gets 200); the checker now re-probes X/Twitter with that agent, and registry-style pages already went through their API | |
| 281 | Code-scanning alert `expected` unused | `scripts/check-blog-widgets.py` | The variable is now used: the comment surface must appear once and match the `GISCUS_ENABLED` switch, proven to fail on a duplicated widget |
| 282 | Clear a log selection by clicking it again | `desktop/src/pages/Logs.tsx` | Ported from ClamUI #511: clicking the selected history row deselects it and hides the detail panel, exactly one row is announced with `aria-current`, and a detail answer or error that settles after the selection changed is dropped instead of naming another row. `desktop/tests/logsSelection.test.ts` fails on the previous code and passes now |
| 283 | An RSS button that can actually be subscribed to | `website/src/components/Nav.astro`, `website/src/components/LatestPosts.astro`, `website/public/_headers` | The button opened the raw feed, and a browser shows XML with a warning instead of offering a subscription. Both buttons now open the feed rendered as a page, the CSP admits exactly that one frame with a gate rule, and the page head keeps advertising the raw feed to real readers. Proven against the live feed: rss.bloople.net returns 200 and both post titles |
| 284 | Draft translations never ship | `po/DRAFT_LINGUAS`, `crates/linux-defender-core/build.rs`, `debian/build-deb.sh`, `scripts/check-translations.sh` | Ported from ClamUI #515. Weblate tracks a started language in LINGUAS long before its catalog is complete, so a tested ledger keeps such codes out of the picker and the packages. The gate fails when a draft is missing from LINGUAS or names the source language, both proven by probe |

| 290 | The revival folder held records that are not revival decisions (a ClamUI parity matrix, a rebrand audit, a host setup guide) and a flat pile of ledgers nobody could route | `docs/clamui-fork/PARITY-MATRIX.md`, `docs/clamui-fork/REBRAND.md`, `docs/documentation/CACHYOS-TEST-SETUP.md`, `docs/revival/RELEASE-READINESS.md`, `docs/revival/ledger/` | Moved with `git mv` into the folder that owns each fact; the remaining revival folder is one release-readiness report plus `ledger/` (request proof, dated history, loss log, source of truth). Every index, skill, adapter, deep-audit brief and checker message was repointed; relative links were fixed by hand after the folder-depth change. Proof: `check-doc-links.py` (207 files, 0 broken), `check-doc-indexes.py` (6 folders), `check-doc-ownership.py` (6 owners), `check-source-invariants.py`, `test_doc_ownership.py` 4/4, and `check-all.sh` green. Eight denylist phrases now fail the gate if an old path is written again |
| 291 | ClamUI was filed under revival and ClamTk under upstream, i.e. exactly backwards: ClamUI is the base we forked and ClamTk is the abandoned line the revival came from | `docs/revival/clamtk/` (`README.md`, `RESEARCH.md`, `ISSUES.md`), `docs/clamui-fork/`, `docs/upstream/` | Moved the two ClamTk records out of `docs/upstream/` into `docs/revival/clamtk/` with a new index that states the rule in one line: ClamTk is dead ancestry kept by the revival, ClamUI is the live base we forked, everything else is plain upstream research. Ownership tables in `docs/README.md`, the docs skill, the ai-tooling vocabulary and the fork index were corrected, and four denylist phrases fail the gate if either ClamTk file is ever put back under `docs/upstream/`. Proof: 208 files, 0 broken links; doc indexes and ownership green; `check-source-invariants.py`, `check-host-tool-guidance.py` green; `check-all.sh` green |
| 292 | The cloud gate silently skipped every workflow that lists both a branch and a tag filter, so a failing Snap, AUR or Flatpak build on `main` would still have read as all-green | `scripts/check-cloud-actions.py` (`runs_on_main_push`), `scripts/tests/test_cloud_actions.py` | GitHub runs a workflow when *any* filter matches, so `branches: [main]` plus `tags: ["v*"]` does run on main. The classifier now evaluates `branches`/`branches-ignore` first and treats tags-only as tag-only; three new tests pin the branch+tag, ignore-main and ignore-other cases. The gate went from 11 to 14 checked workflows on `c59f9581` and all 14 are green, so Build Snap, Build AUR and Build Flatpak are now actually verified instead of assumed |
| 293 | OSV-Scanner failed on `main` because `css-what@7.0.0` (transitive via `css-select`/`svgo` in `website/bun.lock`) picked up three medium advisories, fixed only in 8.1.0 — outside the range `css-select` and `svgo` declare | `website/package.json` (override), `website/bun.lock` | Pinned `css-what` to 8.1.0 through the existing `overrides` block and rebuilt: `astro build` plus the built-link check pass, `bun run check` reports 0 errors and 0 warnings, and `bun install --frozen-lockfile` is clean. `cargo audit` still reports the five RustSec *unmaintained* notices that `osv-scanner.toml` pins, so those ignores stay; OSV prints them as unused on this invocation, which the workflow comment already explains |
| 294 | Upstream `main` moved ten commits past the reviewed ClamUI pin, and the weekly Upstream Freshness run fails red while that drift is open — so the Actions tab shows a failed workflow | `parity-lock.json`, `.github/workflows/dependency-audit.yml`, core `scheduler.rs`/`logs.rs`/`config.rs` | Reviewed all ten commits (`c4d1aab9`, `ed80b0c8`, `160ae1b7`, `7a3b1491`, `dfbdb3de`, `666a3e14`, `8864d650`, `3da79785`, `0a5dc1d7`, `e912fb49`). Ported what applies to our tree: hardened crontab read (no silent `unwrap_or_default`, BusyBox no-crontab detection, post-write verification), hardened debug-log export (dir pinned by fd, `O_NOFOLLOW`/`O_NONBLOCK`, size and file caps), CR/LF/NUL rejection for config values, and auditing `fuzz/Cargo.lock` in CI. The rest is N/A: no history double-write (our `scan` persists once), no `freshclam-update.sh`, and the 805-line update-path rewrite is already covered by our trusted-path `selected_config` plus the pkexec/trusted-binary rules. Pin moved to `e912fb49`, freshness now reports 0 drift |
| 295 | `Workflow Audit` failed at `c1cac33c`: zizmor reported nine `impostor-commit` errors for `dtolnay/rust-toolchain@39008827` — the `stable` branch had been force-pushed upstream, so the pinned commit was no longer reachable from any ref even though the commit object still existed | `.github/workflows/*.yml`, `docs/documentation/SCRIPTS.md` | Re-pinned every use to `d915a31d` (the commit the `v1` tag and `master` share, reachable from a tag and from the default branch) and added `toolchain: stable` explicitly, because the `master`/`v1` action requires that input while the old `stable` branch defaulted it. Verified by running the exact CI version (zizmor 1.33.1) over a worktree at the failing commit (nine errors) and over the working tree (`No findings to report`) |

## Open

| Request | Why it is open | What closes it |
| --- | --- | --- |
| DeepWiki usage and staleness policy | `docs/documentation/DEEPWIKI.md` | Records the 2026-12-06 index, its nine sections, and the rule that it is advisory: code, guards, DOC-MAP and this ledger stay canonical; a claim is verified with `check-all.sh`, `git grep` or `gh release list` before it is repeated. Linked from the documentation index. |
| giscus security | `_headers`, `Comments.astro` | CSP now allows exactly `https://giscus.app` (it had no `frame-src`, so hosts honouring the file would block the widget); `strict=1`, pathname mapping, public repo, Discussions category for announcements, no secrets; `check-site-security-headers.py` ties the allowance to the switch. Widget theme follows the site theme, including inside the widget's shadow-root iframe (measured white -> dark on a live flip). |
| Store packages for 0.7.6 | The GitHub release is complete (15 assets), but building a package is not publishing it: there is no Flathub listing, no Snap Store release and no AUR package. DeepWiki's summary of the repository agrees: "none is currently live in its external store". | Flathub: open a submission PR with the manifest from `flathub/` and pass review. Snap: `snapcraft upload` with a store account and a registered name. AUR: push `aur/` recipes with an AUR account's SSH key. Each needs an account only you hold. |
