# Linux Defender 0.8.1

Linux Defender 0.8.1 is a patch release on top of the signed `v0.8.0` release. It fixes Flatpak launch-at-login, makes `tauri dev` stop cleanly without vendored glib warnings, restores and guards the 0.8.0 release story, and hardens the release signer, dependency pins and release preflight. The host-ClamAV boundary is unchanged: no engine or signature database is bundled. This release validates and produces the same 20-asset set: signed DEB app/helper packages for amd64 and arm64, signed RPM helper packages for x86_64 and aarch64 (with detached `.asc` signatures), signed x86_64 and aarch64 AppImages (each with `.sig` and `.zsync`), x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS`. The seventh format, Nix, continues to build from the flake at the repository root rather than a separate release asset.

`v0.8.1` is the latest published release, following `v0.8.0`. Flatpak has no Flathub listing, there is no Snap Store publication, and the AUR source recipes remain unsubmitted. Host ClamAV and FreshClam remain required for scanning and database updates.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.8.1-x86_64.AppImage` or `linux-defender-x86_64.flatpak`; on ARM64 choose `Linux-Defender-0.8.1-aarch64.AppImage` or `linux-defender-aarch64.flatpak`. Classic Snap packages are available as `linux-defender_0.8.1_amd64.snap` and `linux-defender_0.8.1_arm64.snap`. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.8.1-x86_64.AppImage`.

## What changed

- **Flatpak launch-at-login works.** The 0.8.0 Flatpak wrote `Exec="flatpak run io.github.linuxdefender.linuxdefender"` as one quoted argument, which freedesktop/GIO rejects as an executable name, so login could skip Linux Defender. The autostart writer now builds an argument vector and quotes `flatpak`, `run`, and the app id separately; AppImage paths stay one quoted argument, and empty or control-character arguments are rejected. If you repaired your local 0.8.0 autostart entry, that valid entry still works after upgrading.
- **Development shutdown and toolchain output are clean.** `tauri dev` now runs through a wrapper that turns Ctrl+C, SIGTERM or SIGHUP into one SIGINT for the isolated session and exits 0 instead of reporting Bun `code 143` or a failed `beforeDevCommand`; real failures stay non-zero and repeated signals escalate safely. The vendored glib patch now has targeted crate-root lint allows, removing 34 warnings without changing its RUSTSEC-2024-0429 soundness fix.
- **The 0.8.0 release story and future release stories are guarded.** The missing 0.8.0 blog post is restored with its local SVG cover and linked first on the release notes page. Release posts now follow `docs/release/BLOG-POST-TEMPLATE.md`, are pinned as featured, and are validated by `scripts/check-release-blog.py` in `check-all.sh`, release readiness, and the Release workflow preflight before any package build or draft.
- **The release signer can be re-run safely.** When a signed release tag already exists on `origin`, `Sign Release Tag` verifies the tag object, peeled commit and signature in a clean clone with the checked-in key, then skips secret import, signing and pushing instead of failing. New tags still require both local and remote absence and an exact `main` commit. The signer now compares the annotated tag object and peeled commit separately.
- **Website dependencies and CI gates are hardened.** The website pins `css-select@7.0.0` and `domutils@4.1.2` with regenerated lockfile inputs to clear the `domutils@3.2.2` advisories; `bun audit` and pinned OSV-Scanner report no findings. The cloud Actions gate now reports truncated or malformed GitHub API responses as a loud deferral instead of crashing, and release/root documentation guards cover the new release-blog procedure.

- **Audit, log and Results polish from upstream ClamUI #545/#546.** Audit
  and deep-scan titles, host clamd/database details, Debug runtime fallbacks
  and updater freshclam status now render localized; historical scan logs
  relocalize stored summaries, details, counts and threat names after a
  language change while legacy entries stay intact. Statistics now warns
  instead of reporting Protected after an infected latest scan, Results updates
  its banner after all threats are quarantined or excluded, and Components
  shows the installed `clamd --version`. All 12 shipped catalogs now carry
  2,044 messages (Japanese remains the documented draft at 1,386/2,044).
- **Logs countdown guard from ClamUI PR #672.** The live daemon **Refresh in
  N s** countdown now appears only while a daemon refresh is scheduled,
  matching the merged upstream commit `99984e98`; a Bun source-contract test
  covers the timer and the availability guard.
- **Responsive layout under fallback fonts.** On minimal Linux and CI systems
  that fall back from Cantarell to DejaVu Sans, the wide Scan action row now
  wraps the long folder label inside equal-height buttons instead of clipping
  it, the 360px header keeps every action and window control on one row, and
  the native-titlebar folder action collapses through 880px so the widest page
  titles stay whole. Preference field controls keep an 18rem flex basis so the
  theme select and longer translations fit at 740px, and the compact
  Preferences Back/title/Save header stays on one row at 360px with 32px
  controls. A Playwright fallback-font regression flow and expanded layout-fit
  mutation tests guard all five behaviors.

## Upgrading

Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles and the classic Snap packages are attached to the release. Existing 0.7.x and 0.8.0 settings, scan history, quarantine and schedules upgrade in place. Linux Defender still does not bundle ClamAV or its virus database; install and update the host engine separately. The 0.8.0 Flatpak bundle is immutable and retains the old autostart writer, so install the 0.8.1 Flatpak before toggling launch-at-login again; a manually repaired entry remains valid.

Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR source recipes remain unsubmitted. Nix builds from the source flake in this repository and is not a signed release asset. The Flatpak bundles and classic Snap packages are built and verified by CI and checksummed but not GPG-signed by the release key; the detached signatures cover both AppImages and the RPM helper packages, and DEB packages carry their package signatures.

For current releases, Flatpak and AppImage release assets do not include a separately packaged privileged helper. Protected host ClamAV settings need the version- and architecture-matched helper with explicit graphical Polkit authorization; Flatpak stays sandboxed and can install that signed helper package only through an explicit authorized host action on supported Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching helper executable for explicit host installation. Every other feature works without the helper, and nothing installs or starts when the app opens or exits.

## Verify before you install

Check every download with `sha256sum --ignore-missing -c SHA256SUMS` and verify the detached signatures against fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. If you find a problem, open an issue with the version, distribution and relevant log lines. Security reports belong in the private advisory flow described in [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).

Release automation does not run live privileged/Polkit actions, install packages, change host services, click desktop pointer/tray UI, submit externally, upload to stores, or run real malware samples; those remain documented manual verification steps in [RELEASING.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md#live-verification-boundaries).
