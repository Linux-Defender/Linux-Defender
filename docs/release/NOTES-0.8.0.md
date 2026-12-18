# Linux Defender 0.8.0 — draft

Draft notes for the next release. **Not published:** the version files and the
tag stay at 0.7.6 until the maintainer cuts 0.8.0. Copy this into
`RELEASE_NOTES.md` at that point, after re-reading `CHANGELOG.md` for anything
that landed later. Readiness proof stays in [READINESS.md](READINESS.md).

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

## App

- Network shows real sockets: listener/connection cards, service names beside
  well-known ports, reachability pills that pair colour with words, VirusTotal
  and open/copy actions, and filters that match service and port.
- Appearance has a visible **Match desktop accent color** checkbox instead of a
  settings-file-only key. It is off by default, so the app and site share the
  Guardian green; checking it follows the desktop accent immediately and after
  restart, while High Contrast, Sepia and custom stylesheets keep their own and
  disable the checkbox, so it never promises a change the theme ignores.
- Audit runs on open and keeps its per-check commands and Learn more links; the
  Components tab gained guides for NixOS, Snap, Alpine, Gentoo and Void.
- Scan actions lay out in four columns on wide windows, so labels no longer clip
  between 900 and 1280 pixels.
- Cancelling an update kills the whole process group without needing `procps`,
  and clamd/freshclam detection reads `/proc` for the same reason.

## Release engineering and CI

- The test workflow builds and tests the core crate on **Debian 12 and Fedora 41**
  as well as Ubuntu, as desktop users with a machine-id, so a glibc or
  system-library difference fails before a tag. It found three real bugs: group
  cancellation and daemon detection depending on `procps`, and the tests sending
  SIGINT through `/bin/kill`.
- Every container image and the pinned Rust toolchain are named by sha256;
  CodeQL's Pinned-Dependencies alert on the new job is fixed and no code-scanning
  alert is open.
- Screenshots are decided by ancestry **and** timestamp against
  `screenshots/verified.json`, and `check-capture-coverage.py` fails when a page
  has no capture in either browser path or the review harness loses a field the
  page validates.

- Statistics dates and counts follow the selected language, and the language
  picker still offers the eleven complete catalogs. Japanese is tracked as a
  draft (1,313 of 1,768 messages) and stays out of the picker and packages until
  it is complete.
- Dependencies were refreshed from upstream's reviewed set: `icu_casemap` 2.4,
  `rusqlite` 0.44, Vite 8.4.4, Tauri CLI 2.13.1, Astro 7.5.2, Playwright 1.66,
  Starlight 0.43.3, markdown-satteri 0.5 and LHCI 0.17, with the Flatpak
  sources and dependency inventory regenerated.

## Documentation

- Upstream Freshness covers app releases (tag plus a digest of notes and assets),
  the ClamUI docs pages and sitemap, the ClamAV site and the ClamAV engine
  release, not only repository heads. A clean run closes the review issue.
- Eight folders own their records and every index names every other one (56
  routes), so a reader can reach the decision, the proof, the fork, the build
  guide, the release record and the tooling from anywhere; the ledger is its own
  folder and release records are no longer filed with the dead line.

## Release status at draft time

`v0.7.6` is still the latest published release. Flatpak has no Flathub listing,
this release attaches the classic Snap packages (with no Snap Store publication
yet), the AUR recipes are not submitted, and host ClamAV and FreshClam remain
required. Re-run `scripts/release-readiness.py` before tagging.
