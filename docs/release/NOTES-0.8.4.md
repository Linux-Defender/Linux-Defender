# Linux Defender 0.8.4 — release notes source

Source notes for the prepared 0.8.4 Flathub-identity, AppImage-scheduler,
failed-source recovery and ClamUI-parity release. `v0.8.4` is not yet tagged or
published; `v0.8.3` remains the latest published release. The canonical release
body is [RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared from this draft after
re-reading `CHANGELOG.md`; readiness proof stays in [READINESS.md](READINESS.md).

## Release scope

- **Failed custom signature source jump:** a failed custom freshclam source now
  shows a Database warning with **Open database settings**, which opens
  **Preferences → Database → Custom Signature Databases**, focuses and
  highlights the matching URL and scrolls it into view (including a provider row
  hidden by **Suggested**) using a SHA-256 fingerprint while keeping API keys and
  private paths out of the UI and errors. Redaction runs before localization so
  the safe origin survives live IPC replies; `freshclamStringValue` mirrors
  ClamAV `optparser.c` for quoted values and inline `#` comments so quoted
  URLhaus/provider rows are still hidden and masked; move up/down swaps only
  visible neighbors and preserves hidden rows. The host freshclam source order
  and stop-on-failure behavior are unchanged and documented.
- **Flathub-compliant application ID:** all live identity surfaces now use
  `io.github.linux_defender.linux-defender`, derived from
  `https://github.com/linux-defender/linux-defender` under Flathub's GitHub
  code-hosting rule. The desktop entries, AppStream metadata, icons, Polkit
  policy and action (`.apply-preferences`), file-manager integrations,
  Tauri/window identity (the config keeps the Tauri-valid build id
  `io.github.linux-defender.linux-defender` because Tauri rejects underscores;
  runtime startup overrides it with the public Flathub ID), AppImage/DEB/RPM/
  Snap/Flatpak/AUR/Nix recipes, MCP paths, scripts, active docs and website
  moved from the retired
  `io.github.linuxdefender.linuxdefender` ID. Both Flatpak manifests install
  `LICENSE` under `/app/share/licenses/io.github.linux_defender.linux-defender/`.
  `clamui` aliases, the protocol-v4 staging path, the helper binary path and
  native `~/.config/linux-defender` / `~/.local/share/linux-defender` data are
  unchanged. The old Flatpak sandbox used
  `~/.var/app/io.github.linuxdefender.linuxdefender`; because sandboxes cannot
  see each other's data, the release notes and website guide tell upgraders to
  copy its `config/` and `data/` into the new sandbox before launch. Historical
  records retain the old ID only where it describes prior releases.
- **Persistent AppImage scheduled scans:** `appimage/build-appimage.sh`
  preserves the runtime `APPIMAGE` and falls back to absolute
  `ARGV0`/`$HERE/AppRun` only when absent; `scheduler.rs` selects a persistent
  launcher and rejects `/tmp`/runtime-directory mounts in scheduling and rebind.
  Guarded by scheduler tests, `scripts/tests/test_fleet2_fixes.py`, the
  `appimage-persistent-launcher` support-parity contract and a generated-AppRun
  shell probe.
- **Dependency security backport:** `RUSTSEC-2026-0724` affects zbus 5.19.0 and 6.7.0 with no fixed 5.x release. The vendored `vendor/zbus-5.19.0` applies upstream PR #2251 so unknown D-Bus header field codes and flag bits are ignored, the direct zbus 6 chain moves to 6.9.0, both lockfiles and `flathub/cargo-sources.json` are synced, and `crates/linux-defender-core/tests/zbus_security.rs`, `scripts/tests/test_zbus_backport.py` and `scripts/check-build-wiring.py` guard the backport.
- **Rootkit finding evidence:** `crates/linux-defender-core/src/audit.rs`
  parses chkrootkit `INFECTED:` output with the absolute file paths printed on
  following lines (up to 20 findings and 8 paths each, sanitized). Heuristic
  warnings such as `INFECTED: Possible Malicious Linux.Xor.DDoS installed`
  (chkrootkit flags any executable under `/tmp`, including AppImage
  `/tmp/.mount_*` mounts) now show the exact paths to verify; the
  security-audit guide and MDX mirror explain the check. No UI string changed.
- **Live verification and freshness:** the owner-requested 2026-12-26 session
  exercised real AppImage pointer navigation, Audit -> rkhunter through root
  `pkexec`, Scheduled systemd user units, one confirmed Website URL submission
  to both keyring services, isolated Flatpak user install/run/uninstall, live
  SNI/DBusMenu tray click, EICAR scan/quarantine/restore/delete and
  `qemu-aarch64-static` execution of aarch64 AppImage/DEB/Snap binaries. The
  post-publish ClamUI review advanced the pin through `b0844db8` and successive
  tracker refreshes to the final reviewed
  `72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (`v0.6.2`, 33 open issues, 0 open
  PRs) with zero freshness drift. PR #683's notification/audit label
  corrections were ported; PR #684 and PR #692 were untranslated Weblate
  Turkish skeletons (0/1,537) and were not imported; issue #685's Turkish
  attachment was reviewed; merged PR #686 (`5ca99d9a`) supplied the Turkish
  catalog, completed here as a reviewed 2,140/2,140-message catalog (2,136 at
  the port plus four failed-source strings; `po/tr.po`, 0 fuzzy, 0
  untranslated) with `tr` in `po/LINGUAS`, picker name/date format, config/MCP,
  docs/MDX mirrors, skills, guards and tests. Merged PR #687 (`862ede28`)
  supplied `ACCESSIBILITY.md`, adapted and ported as the root statement with
  Linux Defender's real desktop/website axe commands, CI triggers, exemptions,
  WebKitGTK/Chromium boundary, limitations and reporting plus website README,
  CONTRIBUTING and development-guide links and the fail-closed
  `check-website-a11y.py` guard. Merged PR #688 (`20cba0c9`, More sidebar
  grouping and Documentation button) was reviewed and not imported because this
  fork keeps its own primary/More layout and directly reachable views. Merged
  developer/action PRs were applied: #680 `es-toolkit` override and stronger
  TypeScript 7 ignore (keeping `domutils` 4.1.2); #676 website `@lhci/cli`
  0.18.0 and Playwright 1.66.1; #681 desktop `@babel/parser` 8.1.9 with
  TypeScript 7.1.2 already current and Flatpak bun sources refreshed; #677 a11y
  Playwright 1.66.1 with tracked `desktop/a11y/bun.lock`; #690 zbus advisory
  ignore superseded by the patched vendored zbus 5.19.0/zbus 6.9.0 policy; and
  #691 action pins `taiki-e/install-action` v2.91.5 and
  `softprops/action-gh-release` v3.1.0. PR #689's dependency update merged as
  `72dd8ab4` after advancing through `8f593800`; it was ported ahead of merge as
  libc 0.2.192 and the resolved newer patch zip 9.10.1 with lockfiles, Flatpak
  cargo sources and `dependencies.txt` matching the merged commit.
  Merged PR #682 (`ff71a83a`) moved the Dependabot refresh to guarded branch
  pushes; it was ported and hardened in `.github/workflows/dependabot-refresh.yml`
  for `main` (branch push triggers plus manual fallback, Dependabot sender/head/
  eligible-file checks, safe skip for unrelated updates and a publish gate) with
  one serialized concurrency group fixing the push/manual publish race noted in
  upstream review. #692 closed unmerged. The pin is `72dd8ab4`, changelog
  `395cfe28...`, with 0 open PRs (empty-list digest `4f53cda1...`, reviewed
  2026-12-28) and 33 open issues (`36fc827a...`), zero freshness drift.
- **Release set:** 0.8.4 keeps the 20-asset release set: four DEB app/helper
  packages, four RPM/`.asc` helper packages, six AppImage/`.sig`/`.zsync`
  files, two Flatpak bundles, two classic Snap packages, the CycloneDX SBOM
  and `SHA256SUMS`.

## Store channels

Flatpak has no Flathub listing yet; the app ID is now ready for the
maintainer-owned Flathub submission described in [STORES.md](STORES.md). Snap
has no Snap Store publication, and the AUR recipes remain source recipes
awaiting a maintainer account and submission. The AUR recipes carry the 0.8.4
package version during preparation while their source commit and checksum
remain pinned to immutable `v0.8.3` until `scripts/pin-aur-release.py v0.8.4`
runs after the release exists. Nix continues to build from the flake at the
repository root rather than a signed release asset. Flatpak bundles and classic
Snap packages are built and verified by CI and checksummed but not GPG-signed by
the release key.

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

Preparing the 0.8.4 release commit does not create or move a tag, publish a
release, or modify `v0.8.3`; `v0.8.3` remains the latest published release
until the maintainer sends the release word, signs `v0.8.4` through the
signer workflow, verifies the draft and publishes it. Live Polkit prompts,
package installation, host service changes, desktop/tray pointer clicks,
external submissions and real malware samples remain manual boundaries
documented in [RELEASING.md](../../RELEASING.md#live-verification-boundaries).
Flathub submission is a human-owned external action under Flathub's AI policy;
no listing exists yet.

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps.
