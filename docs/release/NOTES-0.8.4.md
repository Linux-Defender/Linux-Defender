# Linux Defender 0.8.4 — release notes source

Source notes for the 0.8.4 Flathub-identity and AppImage scheduler release. The
canonical release body is [RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared
from this draft after re-reading `CHANGELOG.md`; readiness proof stays in
[READINESS.md](READINESS.md).

## Release scope

- **Failed custom signature source jump:** a failed custom freshclam source now
  shows a Database warning with **Open database settings**, which opens
  **Preferences → Database → Custom Signature Databases** and highlights the
  matching URL (including a provider row hidden by **Suggested**) using a
  SHA-256 fingerprint while keeping API keys and private paths out of the UI and
  errors. The host freshclam source order and stop-on-failure behavior are
  unchanged and documented.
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
  post-publish ClamUI review pinned `b0844db8` and the then-six-PR tracker digest
  with zero drift; pre-release tracker refreshes reviewed PR #683 (merged
  upstream as `f5d34844`, with its notification/audit label corrections already
  ported), PR #684 (an untranslated Weblate Turkish skeleton, 0/1,537 messages)
  issue #685 (a complete Poedit Turkish attachment), and later PR #686
  (upstream `po/tr.po` with `tr` wiring, 1,537 upstream messages; open/unmerged
  and incomplete here after `msgmerge`: 1,282 translated, 440 fuzzy and 414
  untranslated of 2,136) plus PR #687 (merged as `862ede28`, accessibility
  statement). #686 was not imported; #687's upstream `ACCESSIBILITY.md` was
  adapted and ported as Linux Defender's root `ACCESSIBILITY.md` with its real
  desktop/website axe commands, CI triggers, exemptions, boundary, limitations
  and reporting, plus a website README accessibility section, CONTRIBUTING and
  website development-guide links, and a fail-closed `check-website-a11y.py`
  guard over the statement's audited claims and links. A later tracker
  refresh recorded PR #688 (upstream More sidebar grouping and Documentation
  button, head `34d90012`), reviewed open/unmerged; upstream then merged it as
  `20cba0c9`, and after reviewing the merged patch it was **not imported**
  because Linux Defender already has its own primary/More sidebar layout and
  docs URL and collapsing more entries would hide views this fork deliberately
  keeps directly reachable. PR #684 advanced to `285888aa`, still a 0/1,537
  skeleton and not imported. The pin is
  `20cba0c9`, with eight open PRs (`75081967…`) and 34 open issues
  (`61054f33…`) and zero drift. No unreviewed upstream code was pulled.
- **Turkish translation and reviewed dependency/action refresh (2026-12-27):** ClamUI was reviewed through `7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` (`v0.6.2`, 33 open issues, 3 open PRs #692/#689/#682). Merged #686 Turkish translation (`5ca99d9a`) was ported and completed as a reviewed 2,136/2,136-message catalog (`po/tr.po`, 0 fuzzy, 0 untranslated; `tr` in `po/LINGUAS`, picker name/date format, config/MCP, docs/MDX mirrors, skills, guards and tests). Merged dependency/action PRs were applied: #680 `es-toolkit` override plus strengthened TypeScript 7 ignore (keeping `domutils` 4.1.2); #676 website `@lhci/cli` 0.18.0 and Playwright 1.66.1; #681 desktop `@babel/parser` 8.1.9 with TypeScript 7.1.2 already current and Flatpak bun sources refreshed; #677 a11y Playwright 1.66.1 with tracked `desktop/a11y/bun.lock`; #690 zbus ignore superseded by the patched vendored zbus 5.19.0/zbus 6.9.0 policy; and #691 action pins `taiki-e/install-action` v2.91.5 and `softprops/action-gh-release` v3.1.0. Open PR #689's dependency update (libc 0.2.192 and zip 9.10.0 proposed) was ported ahead of merge as libc 0.2.192 and the resolved newer patch zip 9.10.1 with lockfiles, Flatpak cargo sources and `dependencies.txt` regenerated; open #692 is an empty 0/1,537 Weblate skeleton and was not imported; open #682 retains the deliberate explicit-dispatch workflow. The pin is `7d64cfb3`, changelog `395cfe28...`, with 3 open PRs (`63fc056e...`) and 33 open issues (`36fc827a...`), zero freshness drift.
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
