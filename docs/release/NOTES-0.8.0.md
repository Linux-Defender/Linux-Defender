# Linux Defender 0.8.0 — release notes source

Source notes for the 0.8.0 release. The canonical release body is
[RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared from this draft after
re-reading `CHANGELOG.md`; readiness proof stays in [READINESS.md](READINESS.md).

## Host support

- Ten ClamAV families are documented in the app and on the website: Ubuntu and
  Debian, Fedora, Fedora Atomic, Arch, openSUSE, NixOS, Snap, Alpine, Gentoo and
  Void. The gate requires all ten, so a family cannot drop out unnoticed.
- Alpine, Gentoo and Void are detected from `/etc/os-release` and name their own
  package manager (`apk`, `emerge`, `xbps-install`) instead of showing nothing.
  A derivative with a known `ID_LIKE` resolves to its base family; MicroOS still
  resolves to nothing, because its updates are not a package install.
- NixOS hosts are supported natively: ClamAV is found in the current generation,
  the helper is refused because the NixOS module ships it, and configuration
  links into the store are accepted only while every path stays root-owned.
  Host tools such as stat, readlink, pkexec, firewall probes and database-update
  helpers also resolve through `/run/current-system/sw/bin` and
  `/run/wrappers/bin`, so NixOS no longer assumes every system tool is in
  `/usr/bin`.

## App

- **Tracker parity:** Logs live refresh shows a one-second countdown beside the
  daemon status; scan diagnostics explain skipped excluded paths/rules and
  skipped symlinks; Quarantine previews every old entry before **Clear Old
  Items** and keeps earlier configured directory roots manageable with v2
  directory identity. Every open ClamUI issue and PR reviewed on 2026-12-22 is
  dispositioned in the parity matrix.
- **Guide index** sits in the sidebar footer directly above Preferences without
  moving any existing item. It provides a searchable book-style table of
  contents: four Start here cards, a three-fact summary card, every app view in sidebar order with direct
  section jumps, all 13 Preferences categories grouped as in Preferences, and
  every website guide, reference, and contributing page in docs sidebar order.
  Each data page keeps its header, cards, and order and adds a compact **On this
  page** bar with a **Guide index** route. Its visible section chips appear when
  every chip fits at natural width; otherwise the bar switches to a compact
  **On this page** select listing those sections, so nothing is clipped or
  hidden behind the fixed label and Guide index ends. Choosing a chip or option
  scrolls to that section and focuses it. Preferences selects the matching
  resolving guide for each category and adds a **Guide index** route. The
  published `guides/guide-index.md` page documents the map, and
  `scripts/check-guide-index.py` with mutation tests plus Playwright flows guard
  the layout and links.
- **On this page** lists only sections that exist in the current page, hiding
  conditional Latest scan, Results and Acknowledged chips until their content
  appears, with a visible notice if a target is missing. Section chips switch
  Logs to the matching tab, keep Website URL for the shared Scan overview and
  switch to Files & Folders for panel sections, and focus the selected
  Preferences category with a visible outline. The About dialog lists `Escape`
  and tab-strip arrow keys. Run EICAR Test results are marked **EICAR
  self-test**, never enter history, statistics, persisted results or YARA rule
  counts, and offer no quarantine/exclude actions. The Database page explains an
  already-current freshclam service update, future database timestamps report
  unknown age, and Auto's clamscan fallback no longer shows the daemon
  connection error as a failure.
- The app opens at the restored **900×700** first-run window (minimum 360×480)
  and remembers later size changes; an older saved window at or below the
  largest former default (1120×760) is migrated once to 900×700 with its
  maximized flag preserved, while larger custom windows stay as saved. Overview
  keeps protection status and Scan Statistics above the fold at the default
  size; on a wider 1084×700 window compact spacing also fits Protection checks
  and Quick Actions, with **Latest scan** joining them when history exists. On narrow windows
  the sidebar remains one horizontally scrollable rail with the active view kept
  in view, the duplicate shell title collapses, and the **On this page** bar
  stays one thin row with its label, a fitting section chooser or compact
  **On this page** select, and **Guide index** fixed at the ends (icon-only at
  440px and narrower). Wide controls wrap by content width: preferences, Scan
  Profile fields, result rows and config/integration paths stack their controls
  below the copy, Scan actions stay single-column except 600–720px and 740px+
  (four columns at 1280px+), Preferences keeps its wrapped category tabs open
  at every width instead of a compact category select, Overview's Latest scan
  threats form one vertical wrapped list, and the compact header at 600px or narrower keeps the folder icon, a
  short **Quick Scan** label, and compact window controls; with the default
  native system titlebar the page title ellipsizes and the folder action stays
  icon-only at 721–820px beside the full sidebar, so title and actions never
  overlap. The Guide index search toolbar is visible
  above a balanced Start here grid, and **Scan overview** sits directly below
  **On this page** and above the **Files & Folders** / **Website URL** tabs. A
  finished scan switches to Files & Folders, scrolls **Latest scan** into view
  and focuses it while keeping it in its accepted spot above the shutdown and
  Full System Check cards. `guides/guide-index.md`, `guides/scanning.md`,
  `guides/overview.md`, getting-started, keyboard-shortcuts, UI inventory and
  design notes document the same behavior.
- Network shows real sockets: listener/connection cards, service names beside
  well-known ports, reachability pills that pair colour with words, VirusTotal
  and open/copy actions, and filters that match service and port.
- Appearance has a visible **Match desktop accent color** checkbox instead of a
  settings-file-only key. It is off by default, so the app and site share the
  Guardian green; checking it follows the desktop accent immediately and after
  restart, while High Contrast, Sepia and custom stylesheets keep their own and
  disable the checkbox, so it never promises a change the theme ignores. The
  theme picker now says **Automatic (system theme)** and the language picker
  says **Automatic (system language)**.
- Audit runs on open and leads with **Run all security scans** and **Refresh
  audit**; every section carries a plain-language description and a guide
  anchor. The **Deep scans** card sits directly below the status card with
  individual **Run {tool}** buttons; completed results stay folded in a **Latest
  deep scan results** disclosure with readable per-tool status labels across
  refresh (a fresh scan opens it, the open panel is bounded and scrolls
  internally, and one failed tool does not hide the others). Installed
  fail2ban, CrowdSec and ClamAV daemon rows offer explicit, authorized
  **Start**/**Stop** controls without ever changing services on app open or
  exit. Missing allowlisted ClamAV components, fail2ban and deep-scan tools show
  **Install {name}**, which asks for graphical administrator authorization,
  runs the fixed package-manager plan through trusted `pkexec` with no shell,
  reports cancellation or the Fedora Atomic reboot requirement, and runs a
  newly installed deep tool immediately.
  Audit presents one status card with labeled **Issues / Warnings / Passed /
  Unknown** counts, then **Deep scans**, then **Essentials** directly below it
  (ClamAV installation, virus database age, ClamAV daemon, and the active
  firewall manager — the checks that decide Protected status), then **Hardening
  checks** as compact categories, and the folded **Acknowledged** archive at
  the bottom. Hardening categories are Firewall Details, Access Control,
  Automatic Updates, ClamAV Updates & Schedules, Intrusion Detection, SSH
  Security, and Application Firewalls. They are recommended checks beyond
  Essentials — not optional-to-ignore requirements — and never change the
  Protected status. Categories sort attention first and all start collapsed
  with title left and status badge, readable status label, and chevron right,
  while their scope description, check count, compact **Learn more** link, and
  status stay visible even when collapsed; opening shows compact check rows
  whose warning or unknown details stay folded while actionable Install or
  Start/Stop rows stay ready, and expanded categories stay open across a
  refresh. **Essentials** carries its own **Learn more** anchor. Components
  shows a **Host environment** card naming the detected host family, package
  format (Flatpak, AppImage, Snap, DEB, RPM, AUR, Nix, source or native) and
  automatic-install availability, and disables automatic actions with manual
  guidance when the host has no installer or supported service manager; ClamAV
  daemon control follows systemd, OpenRC or runit. Components has guides for
  NixOS, Snap, Alpine, Gentoo and Void plus per-component ClamAV manual links,
  with no copy-only warning and no Audit cross-link; all main views, including
  Preferences, carry **Learn more** guidance. Every data page opens with a
  three-fact summary card (Scan, Database, Logs, Components, Quarantine,
  Network, Profiles), Overview/Audit/Statistics/Results share one status-card
  style, and the landing-page illustrative preview and four-capture showcase
  match the current Audit and Components layout.
- Scan actions stay in two columns until four genuinely fit at a 1280px content
  window, so labels no longer clip between 900 and 1280 pixels. The Scan tab also
  orders the actions that start a scan before the result they produce, and the
  Preferences category strip, quarantine header and action grid fit narrow
  windows.
- Cancelling an update kills the whole process group without needing `procps`,
  and clamd/freshclam detection reads `/proc` for the same reason.
- Scan checks for a missing ClamAV scanner before starting: when the required
  `clamscan` or `clamdscan` is absent, the page shows the component's install
  hint with a **Components** link and disables **Start Scan** and **Run EICAR
  Test** instead of failing with "No such file or directory (os error 2)."
- The Quit confirmation matches its documentation, quitting from the tray during
  a scan asks first, and the shut-down-when-done preference is reachable from the
  Scan screen. On/off preferences use the same switch style, failed requests show
  the core's own message without an added `Error:` prefix, and a late cancel
  reply cannot overwrite a finished scan's outcome.
- Quarantine records survive an unmounted volume, deleting a missing entry fails
  instead of reporting success, an infected target that also carries an error
  keeps its error output, and scan/quarantine fixes from upstream cover folder
  exclusions, shared history counts and local-time aging.

## Release engineering and CI

- The test workflow builds and tests the core crate on **Debian 12 and Fedora 41**
  as well as Ubuntu, as desktop users with a machine-id, so a glibc or
  system-library difference fails before a tag. It found three real bugs: group
  cancellation and daemon detection depending on `procps`, and the tests sending
  SIGINT through `/bin/kill`.
- Every container image and the pinned Rust toolchain are named by sha256;
  CodeQL's Pinned-Dependencies alert on the new job is fixed, CodeQL note #102 in
  the screenshot-freshness test is closed with one import, and no code-scanning
  alert is open. CodeQL now loads `.github/codeql/codeql-config.yml` to exclude
  `target/` and other generated build trees, so build script output from new
  dependencies cannot be reported as source findings.
- Screenshots are decided by ancestry **and** timestamp against
  `screenshots/verified.json`, and `check-capture-coverage.py` fails when a page
  has no capture in either browser path or the review harness loses a field the
  page validates. `check-screenshot-freshness.py --fresh` passes its output
  directory to the capture script through `SCREENSHOT_OUT`; previously the
  harness always wrote `/tmp/screenshot-check`, so any other comparison
  directory reported every image missing.
- PR and main package builds run only through `packages.yml`, whose
  fail-closed changed-file gate calls the format workflows (or all five for
  the `build-packages` label or an uncertain comparison); each format header
  repeats its route list and links back there, without duplicate triggers.
  Workflow path filters and the offline workflow guard are hardened: every
  package build triggers on the embedded `AUTHORS`, `LICENSE` and
  `signing-key.asc` plus the real `rust-toolchain.toml` (channel 1.100.1), Nix
  also on `vendor/**` and `assets/**`, the website on
  screenshots/icons/changelog/release notes, and the SBOM on `Cargo.toml` and
  `desktop/package.json`; every path and glob prefix must exist, and the guard
  now pins the restored `.github/actions/**`/`.github/zizmor.yml` entries and
  `rust-toolchain.toml` so they cannot be silently removed again. Flatpak and
  Snap keep their standalone `tags: ['v*']` triggers alongside the Release
  workflow, the AUR recipe skips the Japanese draft catalog in
  `po/DRAFT_LINGUAS`, and the online action-pin and upstream-URL checks block
  their CI jobs rather than only advising.
- VirusTotal's file action checks the chosen target first through
  `virustotal.can_scan`: only one regular file enables it, with the reason
  shown beside the button (`aria-describedby`) for empty, folder, symlink,
  unreadable or multi-target selections. The separate folder-upload action is
  unchanged, the three hints are translated in every catalog, and the reviewed
  Scan capture with its manifest digest and AppStream pin is refreshed.
- The release copy and packaging audit is enforced: `check-release-copy.py`
  scans README, site docs, `SECURITY.md`, `CHANGELOG.md`, `RELEASE_NOTES.md` and
  this draft; the guards cover the Nix payload/workflow, AUR tag pin, Snap path
  filters, dependency inventory, all 36 workflow references and the 20-asset
  release set (4 DEB, 4 RPM including detached signatures, 6 AppImage including
  per-architecture `.sig`/`.zsync`, 2 Flatpak, 2 classic Snap, SBOM and
  `SHA256SUMS`). The release job now validates every expected asset name and
  count before creating the draft, and attests all staged assets with GitHub
  build provenance; the root [RELEASING.md](../../RELEASING.md) guide and
  signer pointer replace duplicated release instructions.

- Snap builds download pinned Rustup 1.29.4 and Bun 1.3.14 archives for
  amd64/arm64 with SHA-256 verification and the `rust-toolchain.toml` channel
  instead of piping remote installer scripts. Debian helper installation
  exports the pinned GnuPG key into the temporary keyring, checks the host
  `dpkg-sig` binary and reports clear `gnupg`/`dpkg-sig` prerequisites (declared
  by the native DEB and documented for Flatpak, AppImage and Snap); quarantine
  markers bind to the directory's device and inode so a copied marker cannot
  prove a missing payload is gone. Packaging, RSS, built-link, screenshot
  branding, stale-phrase, Guide index, cross-layer and repository-consistency
  guards gained matching mutation tests. The 13 UI captures were recaptured and
  reviewed (5 visibly changed) with refreshed manifest/provenance and website
  copies, and AppStream re-pinned in the follow-up commit.
- Optional YARA-X second engine: **Preferences → YARA-X** enables a YARA Forge
  rule package (`core`, `extended`, or `full`) after a published SHA-256
  checksum verifies the download, updates weekly, and runs after ClamAV on
  scans you start and device scans; scheduled scans stay ClamAV only. Matches
  appear as **Rule match (YARA)** indicators named `YARA.<rule>` and are never
  quarantined automatically. `linux-defender yara status|update|scan` mirrors
  the controls from the CLI, and the new YARA guide covers tiers, limits,
  licenses and manual review.
- Statistics dates and counts follow the selected language, and the language
  picker still offers the eleven complete catalogs. Japanese is tracked as a
  draft (1,385 of 2,018 messages) and stays out of the picker and packages until
  it is complete.
- Dependencies were refreshed from upstream's reviewed set: `icu_casemap` 2.4,
  `rusqlite` 0.44, Vite 8.4.4, Tauri CLI 2.13.1, Astro 7.5.2, Playwright 1.66,
  Starlight 0.43.3, markdown-satteri 0.5 and LHCI 0.17, with the Flatpak
  sources and dependency inventory regenerated. A second compatible refresh
  landed 18 Cargo crates, `@astrojs/sitemap` 3.7.8,
  `@modelcontextprotocol/server` 2.6.0 and TypeScript 7.1.2; Tauri API 2.13 and
  site TypeScript 7 stay held. Dependabot checks are staggered across the week,
  use a 14-day cooldown, auto-rebase open PRs and delete merged branches.

## Documentation

- The website now shares Report issue links across desktop, mobile, hero and
  docs headers, adds a docs Home link, renders local SVG covers on all five blog
  posts, carries the three upstream feature-parity cards, and ends the terminal
  demo with a blinking caret that respects reduced motion.
- ClamUI's pin advanced to `2825b071` after reviewing `6d2b8200` action bumps
  (CI-only), `f7a2c7d7` language-list docs (not adopted: Japanese remains a
  draft and Estonian ships), `614330a9` VirusTotal single-file gating (ported)
  and `2825b071` YARA-X optional engine (ported with verified YARA Forge
  packages, weekly updates, manual-review matches and ClamAV-only scheduled
  scans; translated YARA-X strings and the new YARA guide are included). Upstream's
  unfiltered `zizmor.yml` pull_request trigger remains not adopted; this
  repository keeps its explicit path filter with `.github/actions/**` and
  `.github/zizmor.yml` backed by real files.
- ClamUI's pin advanced again from `da7d8854` to `94b0014e` (reviewed 2026-12-20)
- ClamUI's pin advanced from `94b0014e` to `f5d25729` (reviewed 2026-12-21)
- ClamUI's pin advanced from `f5d25729` to `5d45dd29` (reviewed 2026-12-21)
  after porting upstream #671's missing-scanner guidance (issue #544); the
  `clamui-changelog` site fingerprint was refreshed for the new changelog entry.
- ClamUI's pin advanced from `5d45dd29` to `30dadbfd` (reviewed 2026-12-21)
  after reviewing upstream #673, which stops Preferences showing the clamd
  connection error when Auto falls back to clamscan or clamscan was explicitly
  chosen. This tree already shipped `scannerSummary.ts` with six unit cases and
  the translated fallback string; added a Playwright Preferences flow covering
  Auto fallback and the explicit daemon error (43 flows total), kept the
  distinct explicit **Using clamscan** wording, and synced the parity
  matrix/status, settings and signing guides with MDX mirrors, UI inventory,
  release readiness and ledgers.
  after reviewing upstream #670 (cargo-mutants runs on Ubuntu 24.04; contributor
  CI policy, not ported) and #668 (keep the tray Protected after an unconfirmed
  freshclam service request on a current database; already covered by this
  release's `service_database_current`/`ServiceUpdateOutcome`/tray work, with
  the upstream serialization-contract test added).
  for a test-only hardening change (#669) that pins the draft-catalog "Up to date"
  plural tests to the real entry; the equivalent helper is adapted to this
  repository's Swedish draft fixtures and `check-upstream-freshness.py` reports
  zero drift. A new static gate, `scripts/check-audit-hierarchy.py` with
  mutation tests, now keeps Audit's status → Deep scans → Essentials →
  Hardening checks → Acknowledged order and the always-visible category
  description/status/count/Learn more header from silently regressing.
- ClamUI's pin then advanced from `2825b071` to `da7d8854` (reviewed 2026-12-19)
  for the translation-only Estonian Weblate refresh (#667); the 26 refreshed
  entries, including corrected singular/plural database-age strings, are synced
  into `po/et.po` and `check-upstream-freshness.py` reports zero drift.
- Website scanning, getting-started, guide-index, keyboard-shortcuts and
  installation docs match the app's EICAR self-test, **Shut Down When Done** /
  **Full System Check** labels, section-jump behavior and non-DEB helper
  prerequisites. The RSS feed reader page `/blog/feed/` carries its own canonical
  URL and **Read the post** CTA, the AppImage install summary names both native
  architectures, and website axe coverage includes the blog index, feed reader
  and a published post.
- Upstream Freshness covers app releases (tag plus a digest of notes and assets),
  the ClamUI docs pages and sitemap, the ClamAV site and the ClamAV engine
  release, not only repository heads. A clean run closes the review issue.
- Eight folders own their records and every index names every other one (56
  routes), so a reader can reach the decision, the proof, the fork, the build
  guide, the release record and the tooling from anywhere; the ledger is its own
  folder and release records are no longer filed with the dead line.
- Release copy, FAQ, installation, signing, troubleshooting, desktop-integration,
  history, the blog, README and CONTRIBUTING agree on Snap as a release asset
  from the current workflow onward (no store listing), Nix and the helper-only
  RPM, and the reviewed ClamUI pin. The 0.8.0 changelog section has one section
  set and no duplicate fixes, and guards block the old claims and structures.

## Release status

The 0.8.0 release is published as a 20-asset GitHub release (including both
native AppImage architectures and classic Snap packages), attached to the
signed `v0.8.0` tag at commit `997b2625`. Flatpak has no Flathub listing,
there is no Snap Store publication, the AUR recipes are pinned to the released
tag but remain unsubmitted, and host ClamAV and FreshClam remain required.
The operator record and verification proof are in
[READINESS.md](READINESS.md) and [REQUESTS.md](../ledger/REQUESTS.md).
