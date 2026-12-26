# Linux Defender 0.8.3 — release notes source

Source notes for the 0.8.3 scan-progress hotfix release. The canonical release
body is [RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared from this draft
after re-reading `CHANGELOG.md`; readiness proof stays in
[READINESS.md](READINESS.md).

## Release scope

- **Scan progress parity and fluidity:** multi-target and daemon-shard progress
  stays cumulative and monotonic across targets and phases. Native traversal
  uses `CLAMSCAN_DEFAULT_DIRECTORY_DEPTH = 15` to match ClamAV's default
  `--max-dir-recursion` and Flatpak host `find` root/directory counts; sharded
  daemon events rewrite shard-local `files_scanned`, `percentage`,
  `estimate_exceeded`, `infected_count`, `files_scanned_total` and
  `total_estimate` to target-cumulative values before emitting. The frontend
  combines target position with the current target's percentage and renders a
  transform-transition `.progress-fill` for determinate progress and a
  transform-driven `.progress-segment` indeterminate animation with a
  reduced-motion fallback, exposed as `role="progressbar"` with
  `aria-valuenow`.
- **Regression guards:** Rust depth/parity/shard tests pin the 15-level
  traversal behavior and cumulative daemon events, Bun monotonic-progress tests
  cover target boundaries and shards, the updated Playwright flow asserts the
  custom bar structure and accessibility, and `scripts/check-scan-layout.py`
  adds mutation checks for the transform transition, transform keyframe and
  reduced-motion fallback.
- **Release set:** 0.8.3 keeps the 20-asset release set and 20-asset release
  workflow: four DEB app/helper packages, four RPM/`.asc` helper packages, six
  AppImage/`.sig`/`.zsync` files, two Flatpak bundles, two classic Snap packages,
  the CycloneDX SBOM and `SHA256SUMS`.

## Store channels

Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR
recipes remain source recipes awaiting a maintainer account and submission. The
AUR recipes carry the 0.8.3 package version during preparation and are re-pinned
to the signed tag archive by `scripts/pin-aur-release.py v0.8.3` only after the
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

Preparing the 0.8.3 release commit does not create or move a tag, publish a
release, or modify `v0.8.2`. The signed tag is created through the release
signer workflow by the maintainer, then the Release workflow builds and the
maintainer verifies the draft before publication. Live Polkit prompts, package
installation, host service changes, desktop/tray pointer clicks, external
submissions and real malware samples remain manual boundaries documented in
[RELEASING.md](../../RELEASING.md#live-verification-boundaries).

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps.
