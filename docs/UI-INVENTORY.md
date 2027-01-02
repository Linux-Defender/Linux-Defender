# UI surface inventory (do-not-lose catalog)

This is the authoritative "every fiber" catalog of the Linux Defender desktop app and
website. Before any large UI rework or upstream-inspired rehaul, read this file and
verify every item below still exists and works. It complements the generated
[documentation map](DOC-MAP.md) and the visual identity rules in [DESIGN.md](../DESIGN.md).

The product is a fork/revival with its own identity. Upstream ClamUI and ClamTk are
sources of behavior and inspiration, not replacements. Preserve Linux Defender's
Guardian identity, descriptive labels, quick actions, privacy disclosures and
accessibility work while adopting safe upstream ideas additively.

## Desktop shell and navigation

- File-manager actions and tray behavior are catalogued in the website desktop-integrations
  reference; native and Flatpak launchers live in `data/` and each packaging format.
  The Configure Integration manager is available in every packaged build and hidden only in a
  source checkout, where `install-dev-integrations.sh` installs namespaced `ld-dev-` actions.

- App shell grid with a persistent sidebar, including while Preferences is open:
  `desktop/src/App.tsx`, `desktop/src/styles.css` (`.app-shell`, `.preferences-shell`).
  The brand lives in the sidebar and the header shows the page title or Preferences
  with Back and an always-visible Save button, matching upstream ClamUI.
- Header actions: Scan File or Folder split menu, Scan System (Quick Scan), direct About button, application
  menu (Preferences / Quit): `App.tsx` header section. Keep `.header-title` at `flex: 1 1 auto` and
  `.header-actions` at `flex: 0 0 auto` in `styles.css`: a 100%-width title squeezes the actions into
  a wrapped row that overlaps the page header at narrow window widths. Under 720px the
  duplicate shell title is hidden on non-Preferences pages (data views and Guide index) so the actions row stays
  readable; Preferences keeps its Back/Preferences/Save header.
- Window: first run opens at the restored **900×700** logical pixels
  (minimum 360×480), and `window_state.rs` restores the later normal size and
  maximized state. Saved states older than revision 3 that do not exceed the
  largest former default (1120×760) are migrated to 900×700 once with the
  maximized flag preserved; larger custom sizes and current-revision resizes are
  preserved.
- Sidebar page list (overview, scan, database, logs, components, quarantine,
  statistics, audit, network) plus a sidebar footer for Results, Profiles,
  **Guide index** and Preferences (also reachable from the application menu):
  `App.tsx`, `desktop/src/pageId.ts`. Keep every existing item in its original
  position and look; the 35th inline SVG icon is the open-book glyph used for
  Guide index and the compact in-page contents bar. At 720px and narrower the
  sidebar stays one horizontally scrollable rail in the same order (no wrapped
  two-row pills, no clipped overflow); `App.tsx` scrolls the active item into
  view when the page changes.
- Keyboard navigation: Ctrl+0..8, Ctrl+S/U/,/Q, Arrow/Home/End in menus and tablists,
  Escape for dialogs: `App.tsx`, `pages/Scan.tsx`, `pages/Logs.tsx`. The About
  dialog lists the navigation keys plus Escape and tab-strip arrows.
- In-page contents: every data page keeps a one-row **On this page** bar whose
  section chips appear only when the target section exists (MutationObserver-
  refreshed as data loads), stay in a non-shrinking row when all visible chips
  fit at natural width, or switch to one compact select labeled **On this page**
  listing the visible sections so nothing is clipped or scrolled off-screen.
  Chips and the select focus a visible-outlined target; a missing target shows a
  visible notice. At 440px and narrower the **Guide index** button collapses to
  its icon while keeping its accessible name.
  Logs keeps all three tab panels mounted (inactive panels `hidden`) so section jumps
  switch to the Historical Logs, ClamAV Daemon or On-Access tab; Scan chips preserve
  Website URL for the shared overview and switch to Files & Folders for panel
  sections; Preferences category panels carry the category id as a focus target.
  The canonical user-facing list lives in the website keyboard-shortcuts reference. The About dialog also lists every shortcut in-app; keep both in sync.
- Custom events that must survive rewrites: `linux-defender-event`,
  `linux-defender-navigate`, `-page-selected`, `-notify`, `-scan-state`, `-scan-result`,
  `-vt-result`, `-profiles-updated`, `-quick-scan`, `-notification-activated`.
- Modal/dialog family: `desktop/src/Modal.tsx` (overlay dialog with inert background, focus trap, Escape,
  focus return, `busy`), About, helper-trust-error, configuration-recovery,
  fullscreen-log, scan-close and helper onboarding dialogs.
- Skip link, polite/assertive toasts, activity banner, startup error boundary:
  `App.tsx`, `desktop/src/main.tsx`, `desktop/src/UiErrorBoundary.tsx`.

## Desktop pages

- **Overview** (`pages/Overview.tsx`): protection hero, metric cards, protection checks,
  quick actions and Latest scan card. The four Scan Statistics cards use
  `.statistics-grid-four`: two balanced rows at 900×700 and four across when there is room,
  so a single orphan card can never sit alone on its own row. At the default
  900×700 window the hero and Scan Statistics fit above the bottom edge; on a
  wider 1084×700 window the compact spacing also fits protection checks and
  quick actions above the bottom edge. A Latest scan card adds its section when
  history exists, and smaller windows scroll.
  Keep the Linux Defender-specific **Quick Actions** section (Quick Scan, System Security
  Check, Update Database, View Scan Logs, Quarantine). Do not remove or replace it.
  The latest-scan strip belongs inside the Latest scan card (`latest-scan-metrics`), not as
  a separate row floating above it; keep the four values (last scanned, target, files, threats) there.
  The card's only action is **View Results**; scan logs are already one click away in
  Quick Actions, so do not repeat that destination inside the card. When the opt-in
  automatic VirusTotal hash check has a result for the same scan, the card also renders
  the same truthful VirusTotal badge and summary as Scan and Results; keep **View Results**
  as the only action and do not add a second setup action. After a restart the
  target row recovers the persisted non-identifying target count from history instead of
  claiming that no target was recorded; the in-session path remains visible until then.
- **Scan** (`pages/Scan.tsx`): a **Scan overview** summary card (selected profile,
  target count, database state) directly below **On this page** and above the
  **Files & Folders** / **Website URL** tabs, before any notice, profile, or target
  controls; the tabs sit beneath the overview, then profile select, drag-and-drop targets,
  progress panel (which shows cumulative overall files scanned across multi-target scans,
  combines target position with current-target percentage for a monotonic bar, eases a
  transform-driven determinate fill, switches to a transform-animated indeterminate segment
  with a reduced-motion fallback for unknown/exceeded estimates, and names the automatic
  hash-check phase with live checked-of-total progress when an opted-in pass is running), EICAR self-test, VirusTotal file/folder dialogs, system-check callout.
  Keep the Latest scan summary directly below the action row and above the post-scan cards;
  the **Automatic VirusTotal hash check** card sits full-width directly below Latest scan and
  Details and directly above `.scan-after-grid` with the Shut Down When Done and Full System
  Check cards (never between the actions and the result it would push down; outside the grid
  so it never inherits a stretched row height). Its **Automatic hash check** switch is the same
  saved setting as Preferences → VirusTotal → Behavior, explains that every scan waits for the
  hash check before finishing, warns that checks can take a while, and carries a
  **VirusTotal preferences** shortcut. Latest scan shows the local verdict badge and a separate
  automatic hash badge (`No detections`, `Detections found`, `Not found on VirusTotal`, `Pending`,
  `Completed with errors`, `Skipped — no key`, etc.) with a summary that names VirusTotal.
  **No detections** is green only when checked results are clean; not-found is neutral alone
  or a warning when mixed with clean files, pending is neutral, unknown/error results warn,
  and a malformed detection count never renders clean. The scan result carries the core's
  authoritative `shutdown_requested` decision, so the Shut Down When Done card never claims
  a countdown that online detections, cancellation or interruption withheld. Starting Quick Scan (or a profile, dropped target, or overview
  shortcut) selects Files & Folders, and a finished scan scrolls the Latest scan card into
  view once and focuses it without moving it.
  A Run EICAR Test result carries `self_test`, shows an **EICAR self-test** badge
  in Latest scan and Results, offers no quarantine or exclude actions, is never
  written to scan history, statistics, events or persisted result storage, and
  reaches the lazily mounted Results page through the in-memory
  `resultStore.rememberTransient` slot only for the current session. Conditional Latest scan section
  chips appear after a scan result exists. When the host scanner is missing, a warning banner
  shows the missing component's install hint with a **Components** link, and Start Scan and Run
  EICAR Test stay disabled until **Refresh status** finds the scanner.
- **Database** (`pages/Database.tsx`): a **Database overview** summary card (FreshClam,
  update service, database freshness), host FreshClam/service status, official base
  databases, custom signature providers, normal/force/cancel update and terminal log.
  Service-signal results distinguish confirmed replacement, an already-current
  database (`service_database_current`), and an unconfirmed request awaiting service
  logs; the tray restores its settled status when an unconfirmed result on unknown
  database age proves nothing either way. A structured failed custom signature source
  (`failed_custom_source`: safe URL origin, SHA-256 fingerprint, optional HTTP status)
  adds a warning above the freshclam output with permanent-unavailable (404/410)
  versus retry guidance and **Open database settings**. Database freshness shows a
  concise availability/age badge and description; when no readable database is found,
  the long host probe text (configured/default fallback paths and permission errors)
  stays collapsed behind **Technical details**, and the recognized-file inventory
  remains separate from that status. The button opens
  **Preferences → Database → Custom Signature Databases**, highlights the matching
  URL (including a URLhaus/provider row hidden by **Suggested**) and scrolls it into
  view; API keys, credentials, paths and query tokens are never exposed. Below the
  database sections, read-only **ClamAV Signature Tools** expose bounded `sigtool`
  inventory/verification info, signature search and MD5/SHA-1/SHA-256 hashes for a
  natively selected regular file, plus **Submit a Sample** (`clamsubmit`) with an
  explicit confirmation dialog, validated metadata and a native file grant. Their
  three grouped forms stay inset from the card border, align actions with inputs,
  and use one shared `.file-picker` row (read-only selected path with **No file
  selected** placeholder plus **Choose file**) for hashing and submission; submission
  type, selected file, email/name and review actions use full-span rows where needed.
  No mutating `sigtool` commands or automatic uploads are exposed.
- **Logs** (`pages/Logs.tsx`): a **Log overview** summary card (saved logs, ClamAV daemon,
  on-access scanner, export formats), Historical/ClamAV Daemon/On-Access tabs, CSV/JSON/text
  export, clear-all, live daemon and on-access refresh with a localized one-second
  **Refresh in N s** countdown next to status whenever a refresh is scheduled (hidden
  otherwise), fullscreen log viewport. All three tab panels stay mounted with inactive
  panels `hidden` so On this page section jumps select the matching tab. The **On-Access**
  tab reads bounded `clamonacc` log/detection history through `logs.on_access`, shows
  source and detection count, and keeps live updates opt-in. Keep the visible note
  that history is local to each installation format and that **Clear All** affects only
  that installation. Saved scan records include redacted coverage detail lines (excluded
  rules, skipped symlinks, inaccessible paths and non-fatal warnings) without raw target
  paths. The **Log type** filter switches **All / Scan / Update / VirusTotal / urlscan.io**,
  rows label their type, status, scheduled marker, file name and URL hash prefix, details/text exports show
  the type heading plus scheduled/file/SHA-256 metadata, and the list refreshes on
  `virustotal-complete`, `virustotal-auto-complete` and `urlscan-complete` as well as scan/update completion.
  VirusTotal URL entries use the VirusTotal type with a URL SHA-256; urlscan entries use the
  urlscan.io type, **URLSCAN LOG** heading and URL SHA-256, never a raw URL or file name.
  The **Saved logs** count comes from `logs.count` so it stays the total under a filter,
  and export/clear remain available when the filtered list is empty.
- **Components** (`pages/Components.tsx`): host-tool status for `clamscan`, `clamdscan`,
  `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf` and `clamdtop`, a
  **Host environment** summary card (host family, installation/package format,
  automatic-install availability) above **Component status**, per-component
  **Install {name}** actions for missing ClamAV tools, **Start/Stop clamd** and
  **Start/Stop clamonacc** for installed services, and copyable per-distro commands as
  the manual fallback. Keep the header and per-component **Learn more** links
  (`HelpLink.tsx`) to the ClamAV manual; do not add an Audit cross-link or a copy-only
  warning here. Install and service actions use `audit.install_target` and
  `audit.service_action` with explicit administrator authorization only. When the host
  reports no automatic installer (for example NixOS or an unknown distribution) or no
  supported ClamAV service manager, keep the automatic action unavailable and explain
  which setup command in the row details is the manual path. Two diagnostics cards sit
  below the rows: **ClamAV Diagnostics** (`clamconf` non-default/full report with copy)
  and **ClamAV Monitor** (bounded `clamd` socket version/stats with connection state,
  refresh and copy; never spawns the interactive `clamdtop` TUI).
- **Quarantine** (`pages/Quarantine.tsx`): a **Quarantine Storage** summary card (total
  size, item count, search state) with **Refresh** in the page header, search debounce,
  paging, rescan-all, restore/delete confirmation, focus-to-banner, and a backend
  **Clean up old items** preview (count, size, cutoff) whose confirmation stays disabled
  until removable entries exist and blocks deletion if the preview fails. v2 directory
  identity keeps earlier configured quarantine roots manageable and rejects copied markers.
- **Statistics** (`pages/Statistics.tsx`): a `.page-status` protection card matching the
  Overview/Audit status language, timeframe selector, metric cards and CSS trend
  chart. This is a read-only analysis page: do not repeat the Overview Quick Actions here; the
  header and Overview remain the single place for shortcuts. In `styles.css`, `.trend-chart`
  must be a column flex container and its `[role="list"]` child a row flex container; otherwise
  the day columns stack vertically and the chart grows by 120px per day. Trend columns reserve
  at least 44px and labels use compact month/day text with `white-space: nowrap` so buckets
  never overlap; the full date stays in the item's accessible label and title. Keep Scan
  Activity between Timeframe and Scan Statistics: the chart belongs with the selected timeframe
  and the metric cards summarize it below. The initial All Time selection matches Overview's
  lifetime counters; narrower periods filter the Statistics cards and chart only.
- **Adaptive checks**: the opt-in hash-only VirusTotal follow-up (`virustotal_auto_hash_check`,
  available on the Scan page and in Preferences → VirusTotal → Behavior) reuses the active
  profile's recursion, hidden-file, symlink, size, exclusion and file-count rules, runs after UI,
  CLI, scheduled and device scans, skips ineligible files with counted reasons, and caps a pass at
  100 files / 100 MiB per file / 512 MiB total without ever uploading contents. Overview and Statistics use the shared `useLatestScanAuto` hook and `autoHashForScan`
  matching so their **Latest scan** cards show the same matching VirusTotal badge and
  summary as Scan and Results, and Logs filters/refreshes by log type. Every scan path
  waits for an enabled pass before emitting `scan-complete`; the worker shares the job's
  `Arc<AtomicBool>` cancellation flag, a cancelled hash check stops the pass and skips
  shutdown, online detections block Shut Down When Done like a local finding without
  relabeling the local verdict, and skipped/not-found/pending/error outcomes never appear
  as a clean check. Candidate hashing runs on a producer thread with a 64 KiB buffer while
  ordered VirusTotal lookups stream through the shared rate limiter, identical file contents
  within one pass reuse the first lookup without dropping per-file results or logs, and
  `virustotal-auto-progress` drives the live checked-of-total summary; the shared defaults of
  4 lookups per minute and 500 per day are named in the slow-check warning with a pointer to
  Request Limits. The auto-hash card warns that checks can take a while, and the manual
  VirusTotal file/folder dialogs warn the same way; file/folder results show SHA-256,
  **Copy Hash**, **View on VirusTotal**, and duration where present. The opt-in bounded
  local audit scan (`audit_limited_scan`, non-recursive over `/etc`, `/home`, `/tmp`) stays
  default-off and is available in Preferences → Behavior → Scan Behavior, the Audit
  controls, and the Overview **Quick actions** header; those controls share the saved
  value and stay in sync through `settingsSync.ts`. The Audit path uses the normal
  `scanner.scan` result pipeline (stored for Overview **Latest scan** and Results, with
  the same automatic VirusTotal hash handling) but always passes `shutdown_after: false`
  so an audit can never inherit the unattended shutdown policy. The site guides,
  reference, and highlighted control states document the same behavior.
- **Audit** (`pages/Audit.tsx`): seven hardening categories, deep scans (Lynis,
  chkrootkit, rkhunter), issue/warning/pass summary, Protected/Action status,
  Essentials and Acknowledged groups, hide-missing-optional toggle, Open Ports
  detail table, authorize/launch/GitHub actions, **Install {name}** for missing
  allowlisted tools, and explicit **Start/Stop** controls for installed fail2ban,
  CrowdSec, and ClamAV daemon services (fixed allowlist, authorized through
  pkexec; `audit.service_action` accepts only `start`/`stop`, and
  `audit.install_target` only fixed target keys; nothing is automatic on app
  open/exit). Keep **Run all security scans** and **Refresh audit** in one
  right-aligned page-header action row; below it render the two opt-in toggles +
  **Learn more** in `.audit-controls`, then the `.audit-status` card with the
  Protected/Checking/Action copy and labeled **Issues / Warnings / Passed /
  Unknown** metrics, then the **Deep scans** card directly below the status card
  with individual **Run {tool}** buttons and completed results inside
  `.audit-deep-results`. Next comes Essentials as a flat check list with its own
  **Learn more** link to `#essentials` and a description naming the four checks
  that decide Protected status (ClamAV installation, virus database, ClamAV
  daemon, active firewall manager). Then the **Hardening checks** wrapper
  (recommended checks beyond Essentials, with its own **Learn more** link to
  `#hardening-checks`) renders seven compact `.audit-group` cards, and the
  Acknowledged disclosure closes the page as a reviewed archive. Hardening
  checks are recommendations outside the Protected score, not optional-to-ignore
  requirements; category labels are stable and specific: **Firewall Details**,
  **Access Control**, **Automatic Updates**, **ClamAV Updates & Schedules**,
  **Intrusion Detection**, **SSH Security**, and **Application Firewalls**.
  Categories sort attention first (fail, warning, unknown, checking, pass,
  skipped), use an `h3` disclosure button with `aria-expanded`/`aria-controls`
  spanning the header row (title left, status badge, readable status label, and
  chevron right), and hide the repeated `.row-title` when its single check shares
  the category title. Every category starts collapsed but keeps its scope
  description, check count, readable status, and compact `.audit-guide-link`
  visible; opening reveals its check rows. Warning/unknown rows inside a
  category also start collapsed so long tables (for example Open Ports) do not
  dump into the page, while actionable Install/Start/Stop/Open/Authorize rows
  stay open; the expanded-category set lives in page state so a refresh or
  service action does not collapse the category, and collapsing never remounts
  the rows. `.audit-deep-results` is a `<details>` whose summary shows
  **Latest deep scan results** plus each tool's title, status badge, and status
  label; its `.audit-deep-results-body` is explicitly `display: none` while
  closed and bounded/scrollable when open so long results never bury checks.
  Saved results start collapsed, a fresh deep scan opens the disclosure, and
  deep **Finding** rows suppress their repeated title and start collapsed until
  opened for recommendation/Learn more/Acknowledge. Do not restore the old
  `.audit-hero`/`.audit-overview` blocks. Each section has a short description
  and **Learn more** link to its guide anchor; refreshing preserves completed
  deep-scan results, and one failing deep tool does not hide the others.
  Both rootkit tools are merged by tool id in the page and in the saved report
  (`last_report.rs`), so re-running one replaces only its own Finding rows and
  never drops the other. rkhunter prerequisite/`--propupd` status lines are
  ignored, ordinary rkhunter warnings are acknowledgeable Warning rows, and
  only a line naming a rootkit is shown as a failure; up to 20 Finding rows are
  shown so the count and visible rows agree. Keep
  the deep launcher card and action rows spaced so they do not look squished at
  narrow widths; the hardening `.audit-group-header` stays a wrapping row with
  `flex: 0 0 auto` copy at narrow widths so the column header rule cannot create
  vertical empty space; background/auto refreshes keep their own toast and do
  not emit a second audit-summary toast. `.page-header > .actions` stays
  `flex: 0 0 auto` so header buttons share one row at desktop widths and stack
  only at the narrow media breakpoint.
  `scripts/check-audit-hierarchy.py` statically enforces this top-level order,
  the stable labels and the always-visible category header guidance, with
  mutation tests in `scripts/tests/test_audit_hierarchy.py`; the Playwright
  organization flow proves the rendered result.
- **Network** (`pages/Network.tsx`): a **Network snapshot** summary card (socket,
  listener, and connection totals), socket list with filters/search/paging, and the
  per-IP VirusTotal report disclosure confirmation.
- **Profiles** (`pages/Profiles.tsx`): a **Profile overview** summary card (profile
  count, default profile, saved targets) above actionable profile cards with
  use/edit/duplicate/export/delete/import/restore-defaults.
- **Results** (`pages/Results.tsx`): scan and VirusTotal panels, quarantine/exclude
  actions, copy/export, fullscreen log, verdict/status badges, and scan diagnostics
  metrics naming skipped excluded paths, the matched exclusion rules in a disclosure,
  and skipped symlinks when no follow option is enabled. Every local result shows **Engines** (ClamAV, plus
  YARA-X when the optional pass ran) and **Scanned locations** (the exact selected targets) in a
  `.summary-list.scan-provenance`; copy/export and CLI text/JSON carry the same backend, engines,
  targets, coverage counts, excluded-rule breakdown, and warnings; saved history keeps only redacted counts/warnings.
  EICAR self-test
  results show the **EICAR self-test** title/detail badge, hide all quarantine and
  exclude actions, and arrive through the in-memory `resultStore.ts` transient slot
  even when the page mounts lazily; they are never persisted to session storage.
- **Guide index** (`pages/Index.tsx`, `desktop/src/appIndex.ts`,
  `desktop/src/SectionIndex.tsx`): an additive book-style table of contents in
  the sidebar footer directly above Preferences. It has a three-fact summary card,
  a search/status toolbar directly below it, four Start here cards in a two-by-two
  grid (four across at 1100px and wider, one column under 720px), search across
  views/sections/preferences/docs, App views in sidebar order with direct section
  buttons, all 12 Preferences categories grouped as in Preferences (including the combined YARA Rules page), and every
  website guide/reference/contributing page in docs sidebar order. `SectionIndex.tsx` renders one compact **On this page** bar
  below every data page's header (Overview, Scan, Database, Logs, Components,
  Quarantine, Statistics, Audit, Network, Profiles, Results) with jump buttons
  for its real section anchors plus a **Guide index** route; its label and Guide
  index button share `.section-index-head` around a non-shrinking chip track
  that shows chips only when they all fit, otherwise rendering a compact
  ellipsized select labeled **On this page**, so the Guide index chip never
  floats alone, no chip is clipped, and the bar never grows a thicker second row
  or scrolls sideways; the same one-row layout holds under 720px. Preferences
  keeps all twelve wrapped category tabs visible at every width (no compact
  category select); preference rows, Scan Profile fields, result threat rows and
  config/integration paths wrap controls below copy; the header at 600px or
  narrower keeps the folder action icon-only, shows the short **Quick Scan**
  label (ellipsized only if a longer translation overflows), and keeps all
  actions and 30px window controls on one non-wrapping row; in the default
  native system-titlebar mode the page title ellipsizes and the folder action
  collapses to its icon at 721–880px beside the full sidebar so the widest
  title fits under the fallback font, while the Preferences Back/title/Save
  header stays on one row down to 360px with 32px controls in the ≤600px
  compact grid, preference field controls keep an 18rem flex basis so selects
  and longer translations stay unclipped, and wide four-column Scan actions wrap a
  long label inside equal-height buttons instead of clipping it, and Overview's
  Latest scan threats render as one vertical wrapped list.
  `App.tsx` resolves `args.section` links after the page mounts, scrolls to the
  target and focuses it for keyboard users. Page contents and existing card order/layout must not
  move when this bar is present. Every Preferences category keeps its own
  resolving guide URL in `PREFERENCE_GROUPS`, and the help row adds a unique
  **Guide index** route beside the contextual **Learn more** link.
  `scripts/check-guide-index.py` plus `scripts/tests/test_guide_index.py`
  guard sidebar order, docs groups/paths/titles/anchors, section anchors,
  preferences guides and the wired routes; the Playwright flows exercise the
  search filter, section jump/focus, preferences category link and compact bars.
  Keep `website/astro.config.mjs` and `desktop/src/appIndex.ts` `DOC_GROUPS` in
  the same order and keep `website/src/components/ProductPreview.astro` in
  sync with the sidebar footer.
- **Preferences** (`pages/Preferences.tsx` plus `SettingsPreferences.tsx` and
  `ConfigPreferences.tsx`): 12 categories including the combined YARA Rules page (top YARA-X card with Rules and Local ClamAV YARA rules groups inside it);
  deep-link `args.section`; selecting a category from the Guide index or a section
  jump updates the selected category and focuses its panel (the panel carries the
  category id as its focus target); optimistic per-key
  settings autosave with rollback; staged config validation, on-access loop prevention,
  manual configuration recovery, durable path tracking and explicit Save & Apply. A
  header **Save** button is available (disabled while clean); the Save category has a separate **Save & Apply** button, and switching
  config files with unsaved edits uses an in-app modal rather than blocking native
  `window.confirm`. Non-privileged config edits auto-save when leaving a section
  (`config.needs_elevation` probe + `partitionByElevation`); privileged edits stay
  pending for one batched authorization via the always-visible header **Save** button. ClamUI-style flushing is wired in: leaving Preferences, or quitting while
  Preferences is open, batches all pending privileged edits into one save; the
  explicit Save & Apply button and the Save category remain available. Path lists can
  be reordered by drag or up/down buttons, and provider rows show external-link icons.
  The help row carries a **Learn more** link to the selected category's matching guide, and Appearance, Language, the YARA-X card, its Local ClamAV YARA rules group and System Information carry their own contextual **Learn more** links to the matching guide anchors; the help row also offers **Guide index**. Appearance carries the theme picker and a separate **Match desktop accent color**
  checkbox, off by default; checked, it follows the desktop accent live and after
  restart, while High Contrast, Sepia and custom stylesheets keep their own accent
  and disable the checkbox until a theme that follows the desktop is selected.
  VirusTotal and urlscan.io API key panels share one `ProviderApiKeySection` and
  `providerKeyHint` guidance source: identical key source/format text, storage
  description, masked status, Refresh
  and Get/Save/Delete key actions, with provider-specific Behavior, Request Limits,
  Information and delete-confirmation copy preserved. VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces.
  The **Automatic hash check** row under VirusTotal → Behavior uses the same saved
  switch as the Scan page, shows the same wait explanation and slow-check warning,
  and notes that the same option is on the Scan page; both mounted views stay in sync
  through `settingsSync.ts`.
  **YARA Rules** leads with the optional YARA-X card (enable/disable,
  Core/Extended/Full package choice, weekly-update note, and the **Rules**
  group with status/skipped-rule count and **Update Rules Now**). The
  **Local ClamAV YARA rules** group sits inside that same card (rules folder
  path, Choose/Open Folder, suggested documentation, and the copyable inert
  example), with **Information** (engine version, license/YARA Forge links,
  and the clear rule-match/manual-review warning) below. The local folder and
  YARA-X remain separate backends, and legacy `yara_x` deep links resolve to
  the merged category. In **Scanner**, **Daemon Status** uses
  `scannerSummaryText` to say **Daemon connected**, **Using clamscan because the
  daemon is unavailable** for Auto's fallback, or **Using clamscan** when that
  backend was chosen explicitly; the clamd connection error appears only for an
  explicit daemon choice or when clamscan cannot take over. **Advanced Scanner and Daemon Settings**
  renders every safe `clamd.conf` directive and **Advanced Database Settings** renders
  every safe `freshclam.conf` directive: each directive is a responsive bordered
  `.advanced-config-field` card with a human-readable label, the raw directive key
  beside it as a small monospace token when it differs, consistent full-width
  boolean switch rows, wide cards for lists/read-only hooks, and readable labels
  generated from directive identifiers rather than new gettext literals (e.g.
  `JsonStoreHTMLURIs` → **JSON Store HTML URIs**, `OnAccess*` → **On-Access …**).
  Curated fields remain in their dedicated sections, command hooks (`VirusEvent`,
  `OnErrorExecute`, `OnOutdatedExecute`, `OnUpdateExecute`) and privilege identities
  (`User`, `DatabaseOwner`) stay visible read-only, and dangerous directives remain
  fail-closed in the core allowlist. **On-Access** adds an explicit `clamonacc`
  status/Refresh/Start/Stop card (no automatic start or boot enable), monitored
  include/exclude/mount path lists, every safe on-access behavior/performance/loop-
  prevention field, and a Logs pointer.

## Shared UI components and visual language

- `Icon.tsx` (35 inline SVG icons), `SummaryCard.tsx`, `SectionIndex.tsx`, `appIndex.ts`, `NumberStepper.tsx`, `ScanProgressPanel.tsx`, `ScanLogViewport.tsx`,
  `ConfigurationRecovery.tsx`, `HelperTrustErrorDialog.tsx`, `UiErrorBoundary.tsx`.
- Design tokens in `desktop/src/styles.css`: Guardian green accent/success, focus ring
  fixed to a high-contrast color, surface/group/control tokens, dark theme overrides,
  responsive breakpoints, reduced-motion.
- Patterns: grouped-list/row/card system, `.summary-card` / `.summary-facts` data-page
  overviews, `.page-status` protection/audit status cards, status badges, notices,
  segmented controls, tablists, switches, progress bars, terminal-style log, skeleton/empty
  states, `.quick-actions`, `.trend-chart`, `.overview-hero`, wrapped Preferences pill tabs,
  `.advanced-config-fields` directive cards, `.file-picker` rows, `.form-span` fields and
  `.form-actions` alignment.
- All user-facing strings are gettext IDs in `po/` with translator notes for protected
  literals; twelve shipped translated locales (`po/LINGUAS` minus `po/DRAFT_LINGUAS`) plus the source-language `po/en.po` and the tracked draft `po/ja.po`. Reuse IDs, do not rename them casually.

## Unique features that must not be dropped in a merge

- Automatic best-available Website URL inspection (urlscan + VirusTotal when configured,
  partial result with inline add-key guidance when one key is missing, locked/unavailable keyring warnings and per-service failure cards while the other service still runs, optional Advanced
  single-service override) with one confirmation, conservative **Combined assessment**,
  one detailed result card per service (status, **Checked URL**, **Source**,
  visibility/engine counts, expandable VirusTotal engine result/category details, errors, **URL SHA-256**,
  **Copy Hash**, **Duration**, direct **Open urlscan result** / **Open VirusTotal analysis** buttons,
  and slow-check warnings on the page and confirmation) and two-way key-page deep links.
- System security audit with read-only checks and optional privileged deep scans.
- Network Connections view with explicit IP-report disclosure.
- Bounded VirusTotal file/folder scans with progress, cancellation, and an explicit-consent upload path pinned to the reviewed SHA-256.
- Privileged-helper lifecycle: onboarding, trust errors, config recovery, protocol v4.
- Device auto-scan, Flatpak file-manager integration, live daemon logs, EICAR self-test,
  profile import/export, quarantine integrity rescan, opt-in system accent (Guardian green by default), tray actions.

## Website

- Landing page and components: `website/src/pages/index.astro`, `Nav.astro`, `Hero.astro`,
  `ProductPreview.astro`, `ProductShots.astro`, `ProtectionStates.astro`, `LatestPosts.astro`,
  `TerminalDemo.astro`, `ValuePillars.astro`, `FeatureRow.astro`, `WhyLinuxAV.astro`,
  `InstallTabs.astro`, `Footer.astro`, `ThemeToggle.astro`, `StarlightSocialIcons.astro`.
- Shared external links live in `links.ts` (`REPORT_ISSUE_URL`, `DISCUSSIONS_URL`,
  `REPOSITORY_URL`) and drive the desktop **Report issue** button, hero action, and
  docs header actions; the docs header also carries an explicit **Home** link back to
  `${base}/`. Every blog post carries local SVG `cover` frontmatter rendered by
  `LatestPosts.astro`; `TerminalDemo.astro` ends with the blinking `.term-caret`
  (disabled under reduced motion). `features.ts` includes the three upstream-parity
  cards (scan profiles/entry points, history and statistics, host-aware preferences).
- Blog-only components, wired through the Starlight `MarkdownContent` override
  (`astro.config.mjs` -> `StarlightMarkdownContent.astro` -> `starlight-blog`):
  `ShareButton.astro` (system sheet or copy-the-link) and `Comments.astro` (giscus,
  gated by `GISCUS_ENABLED`, following the site theme). `Versioned.astro` fills
  `@VERSION@` from `DOCUMENTED_VERSION` on the release-notes page. Docs pages and the
  blog index must never render either blog widget; `scripts/check-blog-widgets.py`
  asserts both directions.
- Theme/SEO: `Base.astro` (canonical/OG/Twitter/JSON-LD and theme bootstrap),
  `website/src/styles/global.css` (Guardian tokens), `starlight.css` (dark/light docs),
  `astro.config.mjs` sidebar groups and ToC range.
- Docs tree under `website/src/content/docs/docs/`: getting started, installation,
  download, guides, reference, contributing and troubleshooting.
- Search via PageFind, sitemap/robots, reviewed screenshots pinned in
  `scripts/screenshot-manifest.json` and guarded by `check-screenshot-branding.py`;
  four reviewed captures (overview with result, audit, components, results) are generated
  into `website/public/screenshots/` and shown with alt text and captions in
  `ProductShots.astro` on the landing page. `ProductPreview.astro` mirrors the current
  Audit status card and Components Host environment summary in an illustrative app frame
  (marked as such), with the sidebar order and guide copy kept in parity.
- Site-specific identity: `/Linux-Defender` base path, GitHub Pages deployment, own
  signing guide, no custom domain or upstream branding. Every root-relative asset URL
  inherits that base (`/Linux-Defender/scrollable-regions.js`); `check-website-a11y.py`
  matches the full URL precisely because a bare file name once shipped root-relative.
- Portable security headers: `website/public/_headers` carries the CSP, including
  `frame-src https://giscus.app` while the comment widget is enabled;
  `scripts/check-site-security-headers.py` keeps the two in step. GitHub Pages ignores
  the file, Cloudflare and Netlify honour it.

## Cross-cutting invariants for any rehaul

- One request path from frontend to native runtime; Rust validates every IPC argument.
- Host ClamAV/FreshClam only; no bundled engine or signature database in any format.
- Compatibility identifiers (`clamui-apply-preferences`, `~/.config/clamui`, `clamui.log*`,
  cron markers, Nautilus fallbacks) stay accepted with dedicated tests.
- Adding/removing a page, nav ID, component, shortcut, token or message requires updating
  all consuming layers, cross-layer/support-parity contracts and `check-all.sh` gates.
