# Linux Defender design system — Guardian

Linux Defender uses one visual identity across the desktop app and the website:
**Guardian** — ink surfaces, paper text, and a single safety-green accent.

It replaces the teal/navy palette inherited from ClamUI. If you add a screen, pull
colors, spacing, and shapes from the tokens below instead of hard-coding values.

## Principles

- **One accent.** Safety green marks the live, healthy, and actionable path. Nothing
  else competes with it; secondary emphasis uses neutral ink, not a second hue.
  The built-in themes use it by default. The **Match desktop accent color** checkbox
  in **Preferences → Behavior → Appearance** is an opt-in escape hatch for people
  who want their desktop accent; `appearance_system_accent` stores the same choice.
  It never overrides High Contrast, Sepia or a custom stylesheet, and the checkbox
  disables itself while one of those themes is selected.
- **Ink and paper.** The dark shell reads as a control surface; the light theme reads
  as paper. Both share the same green and the same geometry.
- **Quiet destructive actions.** Destructive controls are tonal (outlined, danger
  text) and only fill with color on hover, so they never dominate a screen.
- **Status is honest.** Border and text color carry state; tinted backgrounds stay
  low-saturation so notices never shout.

## Color tokens

The app defines these in `desktop/src/styles.css` (`:root` for light,
`:root[data-theme="dark"]` for the ink theme, plus explicit `contrast` and `sepia`
palettes). `appearance_theme` stores the choice; the renderer resolves `system`
before the first paint. The website mirrors them as Tailwind theme variables
`--color-guard-*` in `website/src/styles/global.css`, and Starlight docs map them
to `--sl-color-*` in `website/src/styles/starlight.css`.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#f5f8f5` | `#0a0c0b` | Window / page background |
| `--sidebar-bg` | `#edf2ed` | `#0d1210` | Navigation rail |
| `--surface` | `#ffffff` | `#111614` | Cards, tables, dialogs |
| `--group-bg` | `#f1f5f0` | `#141b17` | Grouped rows, progress track |
| `--control-bg` | `#ffffff` | `#151c19` | Inputs, secondary buttons |
| `--fg` | `#14201a` | `#e6ede9` | Primary text |
| `--muted` | `#56655d` | `#93a39b` | Secondary text, paths |
| `--border` | `#d9e2da` | `#1f2a25` | Hairlines, card outlines |
| `--control-border` | `#728678` | `#607566` | Input and button outlines |
| `--accent` | `#157f3d` | `#7ce38b` | The safety-green accent |
| `--accent-soft` | `#e4f3e8` | `#14261b` | Active nav, accent chips |
| `--accent-line` | `#2f9a55` | `#2f6b45` | Accent outlines and gradients |
| `--accent-fg` | `#ffffff` | `#06110a` | Text on an accent fill |
| `--danger` | `#b52330` | `#f0707a` | Destructive text and outlines |
| `--warning` | `#805b00` | `#f4b740` | Warnings |
| `--notice-bg` / `--ok-bg` / `--warn-bg` / `--error-bg` | pale tints | ink tints | Banner backgrounds |

Contrast: body text and the accent both clear WCAG AA against their own surface in
both themes. Never place `--accent` (#7ce38b) text on a light surface or `--accent-fg`
on a mid-tone; use `--accent` in light as `--accent` (#157f3d) already is.

## Type and shape

- Family: Cantarell / Noto Sans / system UI for the app, the same stack for the site.
- Headings use tight tracking (`-0.02em` at page level, `-0.01em` for section titles).
- Radii: `--radius-group: 10px` for cards and panels, `--radius-control: 6px` for
  inputs and buttons, `999px` for progress and pills.
- Elevation: one shadow token, `--shadow-pop`, for menus, toasts, and dialogs.

## Components

- **Website parity surfaces:** all external product links live in
  `website/src/content/links.ts` so the app/site/docs Report issue action uses
  one URL. The docs header carries an explicit Home link to `${base}/`. Blog
  posts use local 1200×400 SVG covers rendered by `LatestPosts.astro`, and the
  landing terminal demo ends in a size-matched `.term-caret` that blinks in the
  Guardian green and becomes a visible static caret under reduced motion.
- **Brand mark:** shield glyph in `--accent` on an `--accent-soft` tile with an
  `--accent-line` border. The sidebar brand renders it from `Icon name="shield"`; the
  site and packages use `icons/io.github.linux_defender.linux-defender.svg`.
- **Navigation:** active item uses `--accent-soft` background, an inset 3px accent
  rule, and an accent-tinted icon.
- **Primary button:** accent fill with `--accent-fg` text; app `:focus-visible` ring in `--focus` (mirroring `--color-guard-sage` on the site), keyboard-only on buttons/links/summaries, a tighter `-1px` offset for controls, a `+2px` outset for checkboxes/radios/ranges, and no outline on programmatic-only `-1` targets.
- **Number stepper:** `.number-stepper` wraps the native labelled number input with pointer-only `−`/`+` helpers; keyboard entry commits on blur/Enter and invalid values are rejected. Selects use a themed chevron and `appearance: none`.
- **Danger button:** transparent fill, danger outline and text; fills on hover.
- **Progress:** custom-styled `<progress>` with an accent gradient value on a
  `--group-bg` track.
- **Banners:** `.notice` / `.warning` / `.error` / `.success` use the tinted tokens
  rather than fixed hex values.
- **Status cards:** the Overview protection hero, Audit status card, Statistics
  protection card, and result hero share one compact language: a 12px radius, a 38px
  circular mark, and state carried by border plus a low-saturation tint. Protected uses
  `--success` with `--ok-bg`; caution (`at_risk`, `unprotected`, Audit attention) uses
  `--warning` with `--warning-bg`; only real errors use `--danger` with `--error-bg`;
  no-data/unknown/checking stay on plain `--surface` with a muted mark.
- **Summary cards:** data pages (Scan, Database, Logs, Components, Quarantine, Network,
  Profiles) start with `.summary-card`: a heading, optional context line, and three
  `.summary-fact` tiles in one row that collapses to one column under 720px. Keep the
  fact count at three so no tile is orphaned at tablet width.
- **Guide index and in-page contents:** discoverability is additive. The sidebar
  footer keeps Results, Profiles, then adds **Guide index** directly above
  Preferences with the open-book icon; existing labels, order and sizing do not
  change. Each data page keeps its header and content order, then shows a quiet
  `.section-index` bar (`On this page`) below the header with outline chips for
  its real anchors and one accent-soft **Guide index** chip. At every width the
  bar is one three-column grid row: label, a section chooser, then Guide
  index. The section chooser shows all chips only when every visible chip fits
  completely at its natural width; otherwise it becomes a compact select
  labeled **On this page** listing the visible sections, so no chip is clipped,
  faded, or hidden behind the fixed ends and the bar never wraps or scrolls
  sideways. Chips draw their focus ring inside, and the label and Guide index
  tracks keep `max-content` width so neither can be squeezed. Under 720px the
  same single row is kept with tighter gaps; at 440px and narrower **Guide
  index** collapses to its open-book icon while keeping its accessible name;
  the sidebar becomes one horizontally scrollable rail in its original order
  and keeps the active view scrolled into view. The duplicate shell title is
  hidden at that width on non-Preferences pages, while Preferences keeps its
  Back and Save header. The Guide index page
  uses the shared page header, a three-fact summary card, a search/status toolbar
  directly below the summary, a balanced two-by-two Start here grid (four across
  at 1100px and wider), view cards in sidebar order with section chips, and docs
  cards in website sidebar order. It shows one count line and an empty-search
  notice instead of rendering nothing. All strings wrap with `overflow-wrap:
  break-word`, never split user words with `anywhere`.
- **Combined YARA preferences:** **YARA Rules** is one Preferences category led
  by the optional **YARA-X** card; its **Rules** update group and **Local
  ClamAV YARA rules** group share that top card, with **Information** below it.
  Both feature sets, their settings keys, their contextual **Learn more**
  links, and the legacy `yara_x` deep link stay reachable; no second YARA-X
  category button is rendered.
- **Combined URL result cards:** the automatic Website URL check leads with a
  conservative **Combined assessment** summary and then one detailed card per
  service inside the same notice. Each card carries its status, explanatory
  details (urlscan visibility, VirusTotal verdict/engine counts or errors), its
  **URL SHA-256** with **Copy Hash** and **Duration**, and its own **Open
  urlscan result** / **Open VirusTotal analysis** button alongside any inline
  missing-key action; the page and confirmation state that URL checks can take
  a while and never show cancelled or pending work as clean; the cards sit side by side when space allows and
  stack at narrow widths without horizontal overflow. Automatic mode resolves
  the live key-status combination on every submission (both services, one
  service, or none), names a missing, locked, or unavailable keyring in the
  readiness area, confirmation and per-service card while any usable service
  still runs, shows a failed service on its own card with a **Partial**
  assessment, and withholds a stale combined assessment (with controls
  disabled) until the busy submission settles.
- **Readable advanced configuration cards:** **Advanced Scanner and Daemon
  Settings** and **Advanced Database Settings** render each safe directive as a
  responsive bordered card in `.advanced-config-fields` (auto-fitting columns at
  desktop widths, single column when narrow), never a raw camelCase field wall.
  Each card shows a human-readable label from `humanizeConfigDirective()` and keeps
  the exact directive key as a muted monospace `.directive-key` when it differs;
  boolean rows use `.preference-row.switch-control` filling the card width, wide
  list/read-only hook cards span the row, and read-only hook/identity cards keep
  their existing translated explanation and value. The transformation is
  presentational only, so no new gettext message appears for each directive.
- **Database tool forms:** the three right-hand Database forms share
  `.grouped-list > .form-grid` insets, `.form-span` full-width rows and
  `.form-actions` bottom alignment; hashing and sample submission use one
  `.file-picker` row with a read-only selected path, **No file selected**
  placeholder and **Choose file** button, keeping path and action on one row at
  narrow widths.
- **Scan overview and result focus:** **Scan overview** sits directly under
  **On this page** and above the **Files & Folders** / **Website URL** tabs, so
  the tab values sit beneath the overview like they do in other views, before any
  notice, profile, or target controls. The action row stays between targets and
  **Latest scan**, and **Latest scan** stays above the **Shut Down When Done**
  and **Full System Check** cards. Starting Quick Scan from the header (or a
  profile, dropped target, or overview shortcut) selects Files & Folders so no
  result is hidden under the Website tab; choosing a section chip leaves
  Website URL selected for the shared Scan overview and switches to Files &
  Folders for sections inside that panel. A finished scan scrolls the
  **Latest scan** card into view once and moves focus to it, with an
  `.scan-result-summary:focus` outline; users can still tab through the action
  row above it. **On this page** lists only sections that exist in the current
  page (conditional Latest scan, Results and Acknowledged chips appear as data
  arrives), Logs section chips switch to the matching tab, Preferences category
  ids are focus targets, every focused tabindex target shows a visible outline,
  and a missing section gives a visible notice instead of failing silently.
  `Run EICAR Test` results are marked **EICAR self-test**, stay out of history,
  statistics and persisted result storage, offer no quarantine or exclude
  actions, and are handed to the lazily mounted Results page through a transient
  in-memory result slot for the current session. The About dialog lists
  `Escape` and tab-strip arrow keys.
- **Responsive shell and default window:** the first-run window is the restored
  **900×700** logical pixels (minimum 360×480), matching the original comfortable
  desktop window and reviewed 900×700 captures, and remembers its later size and
  maximized state. Older saved windows at or below the largest former default
  (1120×760) are migrated to the restored default once with the maximized flag
  preserved; larger custom sizes and later resizes are preserved. At the default
  900×700 size Overview keeps its hero and four Scan Statistics cards above the
  fold; on a wider 1084×700 window the compact spacing fits Protection checks
  and Quick Actions without vertical scrolling. A Latest scan card adds its
  usual section when history exists and the page scrolls normally. Smaller windows
  keep the one-row **On this page** bar, one-row sidebar rail, and page width
  inside the window. Controls wrap by content width, not just the sidebar
  breakpoint: preference rows, Scan Profile fields, result threat rows, and
  config/integration paths move wide selects, inputs, and action groups onto
  their own row before they crush the copy; the Scan Profile select stays
  full-width and ellipsized; Scan actions use one column except 600–720px and
  740px and wider, and four columns at 1280px and wider, where a label that is
  wider under the DejaVu Sans fallback wraps inside its equal-height button
  instead of being ellipsized; Preferences keeps its
  wrapped category tabs open at every width instead of replacing them with a
  compact category select; Overview's Latest scan threats are one vertical wrapped list
  rather than side-by-side columns; and the header at 600px or narrower keeps
  every action reachable on one non-wrapping row with an icon-only folder
  button, a short **Quick Scan** label that ellipsizes only if a translation
  overflows, and 30px window controls. With the native system titlebar (the
  default desktop titlebar) the header shares its row with the full sidebar, so
  its page title ellipsizes rather than paint under the actions and the folder
  action collapses to its icon at 721–880px so the widest page title stays
  whole with the fallback font; preference field controls keep an 18rem flex
  basis so selects and longer translations stay unclipped at 740px, and the
  Preferences Back/title/Save header stays on one row from 360px up with 32px
  controls in the ≤600px compact grid. At 900×700 the statistics cards still form two
  balanced rows, and the Start here cards stay two by two until four fit at 1100px.
- **Metric cards:** `--surface` cards in a two-up grid. Only the threat card takes
  the danger tint, and only while its count is above zero.
- **Audit hardening groups and deep results:** Audit uses **Deep scans**,
  **Essentials**, **Hardening checks**, and **Acknowledged** in that order below
  the status card. Deep scans sits directly below the status card at the top:
  **Run {tool}** buttons plus a collapsed `.audit-deep-results` summary
  (**Latest deep scan results** with per-tool status badges and status labels);
  saved results start closed, a fresh scan opens them, and the open body is
  bounded (`max-block-size: min(420px, 55vh)`) with internal scroll so long
  output never buries checks. Deep **Finding** rows start collapsed with their
  repeated title suppressed. Essentials is the flat list of the four checks
  that decide Protected status (ClamAV installation, virus database, ClamAV
  daemon, active firewall manager). **Hardening checks** are recommended checks
  beyond Essentials, not optional-to-ignore requirements, and never change
  Protected status. Its seven categories are compact `.audit-group` cards (12px
  radius, `--surface` fill, hairline border) sorted attention-first (fail,
  warning, unknown, checking, pass, skipped): Firewall Details, Access Control,
  Automatic Updates, ClamAV Updates & Schedules, Intrusion Detection, SSH
  Security, and Application Firewalls. The `h3` disclosure button spans the
  header row with the title left and the status badge, readable status label,
  and chevron right. Every category starts collapsed but keeps its scope
  description, check count, readable status, and one compact `.audit-guide-link`
  visible; opening reveals check rows whose warning and unknown details start
  collapsed while actionable install/service/launch rows stay ready. Expanded
  categories persist across refreshes. At narrow widths the `.audit-group-header`
  stays a wrapping row with `flex: 0 0 auto` copy so the column header rule
  cannot turn the copy's flex basis into empty vertical space.

## How this stays true

The tokens and the pairing are not maintained by reading them carefully:

- `scripts/check-palette-parity.py` compares the app's `--accent`, foreground,
  warning, danger and protection-state tokens with the site's `--color-guard-*`
  mapping, and fails on a difference.
- `scripts/check-semantic-colors.py` keeps caution states amber rather than
  error red, so a degraded check never reads as a failure.
- `scripts/check-website-a11y.py` holds the phone-width docs header: Starlight
  clips `.title-wrapper`, so the title must wrap at 30rem instead of losing its
  last letters (measured at 390x844: it read "Linux Defender Documentatio").
- Screenshots are pinned by SHA-256 in `scripts/screenshot-manifest.json` and
  cannot change without a review, and `scripts/check-screenshot-freshness.py`
  fails when the UI moves past the set that was recorded as verified.
- For the native window, `scripts/capture-app-window.sh --launch` opens the
  debug build, captures only that window and stops it; the title lookup needs no
  focus, and screen-wide tools require an explicit `--allow-screen`.

## Brand assets

- `icons/io.github.linux_defender.linux-defender.svg` — canonical app icon (ink tile,
  green shield, ink check). `..png` is rendered from it with
  `rsvg-convert -w 128 -h 128 …`.
- `desktop/src-tauri/icons/io.github.linux_defender.linux-defender.svg` — copy for the
  Tauri bundle.
- `website/src/assets/logo.svg` — copied to `website/public/favicon.svg` by
  `website/scripts/copy-assets.mjs`.
- `screenshots/social-preview.svg` and `website/src/assets/social-preview.svg` —
  1280×640 social card; `..png` rendered from the SVG.

When the mark changes, update the SVG sources and regenerate every PNG so the app
icon, favicon, and social card stay in step.

### UI screenshots

`screenshots/*-2026-12e.png` are 900×700 captures of the **current Linux Defender UI**,
not inherited ClamUI material. Regenerate them from `desktop/visual-harness.html`
served by `bun run --cwd desktop dev`: dispatch a
`linux-defender-navigate` window event with `{ page, args }`, capture at width
900, and pad to 900×700. The results capture additionally dispatches
`linux-defender-scan-result` after navigation; the "with scan result" overview
uses the harness `?threats` flag. The two social-preview PNGs are copies of
`website/src/assets/social-preview.png` (the branded card), not upstream art.

For a one-command visual review of every surface, run `./scripts/capture-all.sh` (see the development guide); it combines the native WebKitGTK window, every React view, and the site in both color schemes into one output directory. The landing-page `ProductPreview.astro` is an illustrative app frame and must mirror the current Audit status card and Components Host environment summary rather than an older layout; `ProductShots.astro` serves the four reviewed captures including Components.

`scripts/check-screenshot-branding.py` refuses any pixel change until it has
been reviewed: every image is pinned by SHA-256 in
`scripts/screenshot-manifest.json`, and Tesseract OCR additionally rejects the
old `ClamUI` / `Dashboard` branding when available. Refresh the manifest only
after inspecting the regenerated images.

Additional layout guards: `scripts/check-guide-index.py`,
`scripts/check-scan-layout.py`, and `scripts/check-layout-fit.py` (with
mutation tests under `scripts/tests/`) statically guard the Guide index head
row, Scan overview placement above the mode tabs, Latest scan focus/scroll
reveal, the fitting/compact On this page chooser, Scan Profile and preference
wrapping, the always-visible Preferences category tabs (no compact category
dropdown), compact and native-titlebar header rules, Overview Latest scan list,
narrow sidebar rail, start-up window size and migration, and Start here grid. `desktop/a11y/flows.mjs` exercises at
the 900×700 default Quick Scan focus, Overview fit at 900×700 and 1084×700,
conditional section chips or compact selector, always-open Preferences category
buttons,
Scan/Logs tab jumps, Preferences focus, About shortcuts, EICAR isolation,
Database current-service wording, narrow rail/Guide index alignment, native
system-titlebar header geometry at intermediate widths, and
overflow/overlap/truncation checks across every sidebar destination at fifteen
supported window sizes from 360×480 to 1440×900, including compact-header and
target-width assertions.
