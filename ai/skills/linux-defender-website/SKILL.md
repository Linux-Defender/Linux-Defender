---
name: linux-defender-website
description: 'Change the Linux Defender website and blog without losing what is already shipped: install-first hero, format chips, Guardian palette parity, the /Linux-Defender base path, reviewed screenshots, blog-only widgets, giscus and a portable CSP. Use when asked to touch the landing page, docs site, blog, theme, screenshots, share or comment widgets, or when a site check fails.'
---

# Linux Defender website and blog

The site is the same product as the app. A visual or copy change here must match
the desktop UI, the repo docs and the release story, and it must not remove
anything a reader already relies on. Read `docs/UI-INVENTORY.md` (Website
section) and `docs/DESIGN.md` before editing.

## Non-negotiable rules

The standing instruction is "continue, miss nothing, make no mistakes, yk the drill":
re-read this skill at every resume and verify each step instead of recalling it.

- Additive first. Keep `Install Linux Defender` the primary hero action, keep
  `#build-and-test` reachable as the secondary path, and never delete a section
  or a working link to make room for a new one.
- One accent system. The Guardian tokens in `website/src/styles/global.css`
  must agree with the app's `desktop/src/styles.css`; light mode overrides
  `--color-guard-sage`, `--color-guard-sage-pale` and `--color-guard-amber`
  explicitly so dark tokens never leak in.
- Base path everywhere. The site is served from `/Linux-Defender`; a
  root-relative asset URL 404s on every deployed page even though it works at
  `127.0.0.1`. Guards match full URLs, not bare file names.
- Screenshots are pinned. They are reviewed captures listed in
  `scripts/screenshot-manifest.json`, referenced by the AppStream metainfo at a
  full commit SHA. Never hand-edit them; regenerate, then follow the two-commit
  rule in `scripts/capture-all.sh`.

## 0. Orient

```bash
cd /home/kiras/Linux-Defender && git status --porcelain   # this machine
# any checkout: cd "$(git rev-parse --show-toplevel)" && git status --porcelain
python3 scripts/generate-doc-map.py >/dev/null && bash scripts/check-all.sh
```

The gate must print `CHECK OK` before you start, so a failure later is yours.

## 1. Landing page

- `website/src/pages/index.astro` composes `Nav`, `Hero`, `ProductPreview`,
  `ProductShots`, `ProtectionStates`, `LatestPosts`, `InstallTabs`, the value
  pillars and `Footer`.
- `Hero.astro` carries the install command, platform chips and the three facts
  (engine, runtime, licence). Do not demote the install action.
- `InstallTabs.astro` holds the per-format commands; they must match
  `docs/documentation/INSTALL.md` and the release assets.

## 2. Docs and blog

- Docs pages live under `website/src/content/docs/docs/`; blog posts under
  `.../blog/`. Starlight components are overridden in `astro.config.mjs`.
- Blog-only widgets are wired through `StarlightMarkdownContent.astro`:
  `ShareButton.astro` and `Comments.astro`. `Versioned.astro` fills
  `@VERSION@` from `DOCUMENTED_VERSION`.
- Both directions are guarded by `scripts/check-blog-widgets.py`: every post has
  exactly one share control and one comment surface, and no docs page has
  either. Run it after any post or layout change.

## 3. Giscus comments

- The switch is `GISCUS_ENABLED` in `Comments.astro`. When it is true the CSP
  in `website/public/_headers` must allow `frame-src https://giscus.app`;
  `scripts/check-site-security-headers.py` enforces the pair and fails either
  way round.
- The widget uses `strict=1` and pathname mapping, on a public repository, in a
  Discussions category for announcements. No token, secret or private data is
  involved; the first comment creates the thread.
- The theme follows the site toggle, not `preferred_color_scheme`, so the
  widget never disagrees with the page the reader is on.

## 4. Screenshots

```bash
cd desktop && bun run dev    # serves the visual harness on 127.0.0.1:1420
cd .. && bun scripts/capture-screenshots.mjs
```

The script traps its own server, writes the 13 reviewed names at 900x700,
refreshes `scripts/screenshot-manifest.json` copies and updates the three
`website/public/screenshots/` files. Commit the images with `--no-verify`, then
commit the AppStream re-pin; push both together so CI only sees the green tip.

## 5. Prove it

```bash
bash scripts/check-all.sh                      # must print CHECK OK
cd website && bun run build && cd ..           # static build
python3 scripts/check-blog-widgets.py
python3 scripts/check-site-security-headers.py
python3 scripts/check-website-a11y.py
```

Then load the built pages with Playwright (see `scripts/capture-screenshots.mjs`
for the pattern) and check the console: no 404s, the giscus frame present, and
the hero install action visible at 1280 and 390 wide.

## 6. Report

State what changed, what the gate and the browser said, and anything that needs
a human (a store submission, a re-index, a review). Never claim a deployed
change on a local build alone; GitHub Pages serves after the deploy workflow
finishes.
