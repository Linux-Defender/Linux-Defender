# Linux Defender 0.8.1 — release notes source

Source notes for the 0.8.1 patch release. The canonical release body is
[RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared from this draft after
re-reading `CHANGELOG.md`; readiness proof stays in [READINESS.md](READINESS.md).

## Patch scope

- **Flatpak autostart:** autostart argument vectors are quoted per argument, so
  `flatpak`, `run` and the application id reach GIO as three arguments instead
  of one invalid executable name. AppImage paths stay one quoted argument, and
  empty/control-character arguments are rejected. The 0.8.0 Flatpak bundle is
  immutable; install 0.8.1 before toggling launch-at-login again, or keep a
  manually repaired valid entry.
- **Development shutdown and warnings:** `tauri dev` uses the graceful wrapper
  that turns a stop signal into one clean SIGINT, exits 0 on an intentional
  stop, and keeps real failures non-zero. The vendored glib crate root carries
  targeted lint allows, removing 34 warnings while keeping its soundness patch.
- **Release blog and guard:** the restored 0.8.0 post keeps its local SVG cover
  and featured pinning. `docs/release/BLOG-POST-TEMPLATE.md` and
  `scripts/check-release-blog.py` require a template-compliant, featured post
  for the current version, ordered first on the release-notes page, and the
  Release workflow preflight blocks on that guard before builds or a draft.
- **Signer and CI hardening:** an existing signed tag on `origin` is verified
  in a clean clone with the checked-in key and skipped rather than re-signed or
  rejected; the annotated tag object and peeled commit are checked separately.
  The cloud Actions gate treats truncated Actions API responses as a loud
  deferral, and the website lockfile pins fixed `css-select` and `domutils`
  packages.
- **Release set:** 0.8.1 keeps the 20-asset release set and 20-asset release
  workflow: four DEB app/helper packages, four RPM/`.asc` helper packages, six
  AppImage/`.sig`/`.zsync` files, two Flatpak bundles, two classic Snap packages,
  the CycloneDX SBOM and `SHA256SUMS`.

- **Upstream ClamUI #545/#546 refinement:** audit and deep-scan titles,
  host clamd/database details, Debug runtime fallbacks and updater freshclam
  status now reach the catalogs and render localized; stored scan history
  relocalizes summaries, details, counts and threat names after a language
  change (legacy free-text entries stay intact); Statistics warns instead of
  reporting Protected after an infected latest scan; Results updates its banner
  after all threats are quarantined or excluded; Components shows the host
  `clamd --version`; and `scripts/check-gettext-sources.py` guards extraction.
  All 12 shipped catalogs now carry 2,044 messages (Japanese draft
  1,386/2,044).

- **Logs countdown guard (ClamUI PR #672 follow-up):** the daemon live-refresh
  **Refresh in N s** countdown appears only while a daemon refresh is
  scheduled, matching merged upstream commit `99984e98` (PR head `e495050f`);
  a Bun source-contract regression test guards the timer and availability
  condition.

- **Responsive fallback-font layout:** minimal Linux and CI systems without
  Cantarell fall back to DejaVu Sans, whose wider metrics clipped the long Scan
  action label at 1280/1440px, wrapped the 360px compact header onto two rows,
  squeezed the native-titlebar title at 821px, clipped the Preferences theme
  select at 740px, and pushed the Preferences Back/title/Save header to 77px
  at 360px. Four-column Scan actions now wrap the label inside equal-height
  buttons, the compact header keeps its folder icon, short **Quick Scan**
  label, About/Menu and window controls on one non-wrapping row, preference
  field controls keep an 18rem flex basis so selects and longer translations
  fit at 740px, the compact Preferences header stays on one row with 32px
  controls at 360px, and the native-titlebar folder action collapses to its
  icon through 880px. A fallback-font Playwright flow plus layout-fit guards
  and mutation tests pin all five.

## Store channels

Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR
recipes remain source recipes awaiting a maintainer account and submission. The
AUR recipes carry the 0.8.1 package version during preparation and are re-pinned
to the signed tag archive by `scripts/pin-aur-release.py v0.8.1` only after the
release exists. Nix continues to build from the flake at the repository root
rather than a signed release asset. The Flatpak bundles and classic Snap
packages are built and verified by CI and checksummed but not GPG-signed by the
release key.

## Format and helper guidance

For current releases, Flatpak and AppImage release assets do not include a
separately packaged privileged helper. Protected host ClamAV settings need the
version- and architecture-matched helper with explicit graphical Polkit
authorization; Flatpak stays sandboxed and can install that signed helper
package only through an explicit authorized host action on supported
Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching
helper executable for explicit host installation. Every other feature works
without the helper, and nothing installs or starts when the app opens or exits.

## Release boundary

Preparing the 0.8.1 release commit does not create or move a tag, publish a
release, or modify `v0.8.0`. The signed tag is created through the release
signer workflow by the maintainer, then the Release workflow builds and the
maintainer verifies the draft before publication. Live Polkit prompts, package
installation, host service changes, desktop/tray pointer clicks, external
submissions and real malware samples remain manual boundaries documented in
[RELEASING.md](../../RELEASING.md#live-verification-boundaries).

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps.
