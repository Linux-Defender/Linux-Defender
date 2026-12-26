# Linux Defender 0.8.2 — release notes source

Source notes for the 0.8.2 quality, parity and online-check release. The
canonical release body is [RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared
from this draft after re-reading `CHANGELOG.md`; readiness proof stays in
[READINESS.md](READINESS.md).

## Release scope

- **Scan progress and automatic VirusTotal checks:** multi-target and daemon
  shard progress is cumulative, a valid approximate estimate stays a moving
  determinate bar while unknown/exceeded states are animated and
  reduced-motion-safe, and automatic hash checks pipeline local hashing with
  ordered lookups, deduplicate repeated hashes without losing per-file results,
  and emit live checked-of-total progress with the shared 4/minute and 500/day
  limits. The opt-in `virustotal_auto_hash_check` setting is shared between
  Scan and Preferences with the same wait explanation and slow-check warning;
  every non-test scan path waits for the pass before finishing, cancel stops
  it, an online detection blocks shutdown without relabeling the local verdict,
  and Overview/Statistics show the same automatic summary as Scan/Results.
- **VirusTotal and urlscan.io inspection:** Website URL inspection runs both
  configured services automatically, or the configured service when one key is
  missing, and shows **Partial** with inline key guidance instead of forcing a
  switch or rescan; optional single-provider choice lives under **Advanced**.
  Every manual/automatic file or folder result and every URL result shows its
  normalized SHA-256, duration, **Copy Hash**, truthful report links and
  slow-check warning; URL results show the conservative combined assessment
  plus one detailed card per service. Both provider panels share one
  validation/format/storage/status source, and structured URL logs never record
  raw URLs.
- **YARA:** **Preferences → YARA Rules** merges the optional **YARA-X** engine
  and local ClamAV YARA rules folder into one top card with YARA-X first,
  preserving legacy deep links, all settings and the default EICAR rule.
- **Audit:** routine rkhunter prerequisite lines, `--propupd` reminders and
  distro wrapper warnings no longer fail rootkit checks; exit 1 with warnings
  completes, ordinary warnings are acknowledgeable **Warning** rows with review
  guidance, and only rootkit/infection lines remain **Fail**. Saved deep-scan
  results preserve both `chkrootkit` and `rkhunter`, and the limited local
  malware audit scan setting is synchronized across Audit, Overview and
  Preferences.
- **Cleanup and follow-ups:** stale regular `.linux-defender-clamdscan-*` files
  older than seven days are removed at scan start without touching symlinks,
  directories, fresh or unrelated files. Reviewed ClamUI's five open Dependabot
  PRs and #674 follow-up comment, advanced `taiki-e/install-action` to the
  reviewed pin, added the `clamd --config` diagnostic to troubleshooting, and
  cleared the duplicate-key CodeQL fixture finding with an AST guard.
- **Release set:** 0.8.2 keeps the 20-asset release set and 20-asset release
  workflow: four DEB app/helper packages, four RPM/`.asc` helper packages, six
  AppImage/`.sig`/`.zsync` files, two Flatpak bundles, two classic Snap packages,
  the CycloneDX SBOM and `SHA256SUMS`.

## Store channels

Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR
recipes remain source recipes awaiting a maintainer account and submission. The
AUR recipes carry the 0.8.2 package version during preparation and are re-pinned
to the signed tag archive by `scripts/pin-aur-release.py v0.8.2` only after the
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

Preparing the 0.8.2 release commit does not create or move a tag, publish a
release, or modify `v0.8.1`. The signed tag is created through the release
signer workflow by the maintainer, then the Release workflow builds and the
maintainer verifies the draft before publication. Live Polkit prompts, package
installation, host service changes, desktop/tray pointer clicks, external
submissions and real malware samples remain manual boundaries documented in
[RELEASING.md](../../RELEASING.md#live-verification-boundaries).

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps.
