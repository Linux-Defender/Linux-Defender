# Linux Defender 0.8.5 — release notes source

Source notes for the 0.8.5 security-hardening and ClamUI-parity maintenance
release. `v0.8.5` is the latest published release, following `v0.8.4`. The
canonical release body is [RELEASE_NOTES.md](../../RELEASE_NOTES.md), prepared
from this draft after re-reading `CHANGELOG.md`; readiness proof stays in
[READINESS.md](READINESS.md).

## Release scope

- **Config path and native-grant hardening:** config load, save, apply,
  read-authorized and elevation checks accept only normalized absolute `.conf`
  paths that are known ClamAV locations, the configured path, or a regular
  config file selected for the config purpose in a native dialog. General
  scan/VT/profile grants cannot authorize config operations and config grants
  cannot authorize other operations. Symlink targets and real locations are
  checked, saved targets are kept only where they led when saved, non-UTF-8
  targets are refused, Flatpak resolves host paths with `readlink -fz --` and
  NUL-safe parsing, settings updates reject config path/target keys, and
  `/usr/local/etc/freshclam.conf` is included among the known locations.
- **Directory-only `open_path` boundary:** `open_path` opens only directories
  under the app-owned config/data roots, exact native-selected session
  directories, or the startup on-disk configured YARA rules directory. Files,
  final symlinks, traversal and outside paths are rejected, and paths are
  normalized before validation so a trailing slash cannot follow a final
  symlink.
- **VirusTotal origin and upload hardening:** large-file uploads require exact
  HTTPS `www.virustotal.com`, default port, no userinfo/query/fragment and
  non-empty `/_ah/upload/`; keyed API requests require exact `/api/v3/`.
  `ReqwestTransport` enforces the fixed VirusTotal origin in both `prepare`
  and `execute` before proxy lookup or API-key attachment. The configured-key
  mask shows zero key characters (full bullets), stricter than upstream's
  four-character reveal.
- **ClamUI parity and translation sync:** reviewed ClamUI through
  `c725ffedf7cca642865894d0cd4249518c193efd` (`v0.6.2`, 1 open PR #701,
  34 open issues, zero freshness drift), including PRs #693, #698, #699,
  #700, #701, #702 and #703. Ported/adapted the rebranded blog posts and flat
  Guardian covers from #702, ported reviewed translation improvements while
  preserving the complete 2,140/2,140-message catalogs, kept the Turkish
  `n > 1` plural header, retained the root accessibility statement and guards,
  and declined the Nix Yarn hash update because the local lockfile and
  Nix-verified hash differ.
- **Quality and release-truth guards:** the MCP assistant server now derives
  its version from `package.json` instead of a hard-coded string; active
  desktop harness mocks carry the workspace version; `check-repo-consistency.py`
  guards MCP/harness version truth and current-release markers;
  `check-install-guidance.py` keeps the coexisting old/new Flatpak diagnosis
  and cleanup guidance across README, Flathub README, installation, FAQ and
  troubleshooting plus MDX mirrors. Active docs, AppStream, AUR metadata, the
  release blog/cover, website release notes and changelog were regenerated and
  synced for 0.8.5.
- **Legacy Flatpak About explanation:** the pre-0.8.4 Flatpak ID
  `io.github.linuxdefender.linuxdefender` can coexist beside the current
  `io.github.linux_defender.linux-defender` app, both launchers are named Linux
  Defender, and About reports the app that is actually running. The guides
  now explain how to identify the legacy launcher, copy any needed settings,
  remove the legacy app and launch the current ID.
- **Release set:** the 20-asset release set consists of 20 assets: four DEB app/helper packages, four RPM/`.asc`
  helper packages, six AppImage/`.sig`/`.zsync` files, two Flatpak bundles, two
  classic Snap packages, the CycloneDX SBOM and `SHA256SUMS`. Host ClamAV and
  FreshClam remain required; no engine or signature database is bundled.

## Store channels

Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and
the AUR source recipes remain unsubmitted. The AUR recipes carry the 0.8.5
package version and were re-pinned to the signed `v0.8.5` tag commit
`0647850d` with archive SHA-256
`bb8cf6f3f793dddd2a59cd7b1a76333adc41b8a805121d703a47e303fa9a06e1` by
`scripts/pin-aur-release.py v0.8.5` (commit `e4fc3a93`) after the release
existed; they remain unsubmitted to the AUR. Nix continues to build from the
flake at the repository root rather than a signed release asset. Flatpak
bundles and classic Snap packages are built and verified by CI and checksummed
but not GPG-signed by the release key.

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

The 0.8.5 release was published at `2026-12-29T05:54:22Z` from the reviewed
signed tag `v0.8.5` (annotated tag object
`8160002c5cb723a81d5c0d8bfa929b8c68e14bf0`, commit
`0647850d6c4b37b94d25a186659c0107fa589967`) through the signed-tag workflow,
draft verification and GitHub release publication without moving or modifying
`v0.8.4`. Live Polkit prompts, package installation, host service changes,
desktop/tray pointer clicks, external submissions and real malware samples
remain manual boundaries documented in
[RELEASING.md](../../RELEASING.md#live-verification-boundaries). Flathub
submission is a human-owned external action under Flathub's AI policy; no
listing exists yet.

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps.
