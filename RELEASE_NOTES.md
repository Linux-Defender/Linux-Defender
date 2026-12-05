# Linux Defender 0.7.2

Linux Defender 0.7.2 is a security-hardening patch for the signed Linux desktop security scanner. It keeps the reviewed ClamUI Rust/Tauri/React source baseline and publishes the same asset set as 0.7.1: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap and the AUR remain preview/source recipes rather than published store packages.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.2-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.2-x86_64.AppImage`.

## Security fixes

- The generic Tauri `request` command now accepts only the closed set of operations the frontend uses. `config.load`, `config.read_authorized`, `config.needs_elevation`, `config.save`, `config.apply`, and `profiles.import` require a path selected through a native dialog, drop, or successful config detection; `config.detect` no longer takes a caller-supplied path, the settings patch rejects configuration-path keys, and `profiles.export` returns content so the native save dialog chooses the destination. Negative regression tests cover `/etc/passwd` reads, profile-export overwrites, unwrapped directory writes, and unknown operations.
- VirusTotal file and folder uploads now require the same exact native-selection grant as configuration writes, and quarantine accepts only a native-selected path or a file the scanner just reported as a detected threat. A compromised renderer can no longer upload arbitrary readable files or move unrelated ones.
- Closed two `freshclam` privilege-escalation paths. The configuration editor uses reviewed per-kind directive allowlists, rejects `OnErrorExecute`/`OnOutdatedExecute`/`OnUpdateExecute` hooks and a root `DatabaseOwner` or `User`, and confines log, PID, socket, temporary, database, and `NotifyClamd` paths to fixed standard ClamAV locations, so the editor cannot become an arbitrary root file-write or signal primitive.
- Privileged database updates and service signalling resolve `pkexec` and `freshclam` only from fixed root-owned system paths instead of `PATH`, the helper refuses to run without effective uid 0, root identity checks resolve `/etc/passwd` aliases, and debug-log/settings reads and append locks refuse symlinks.
- Removed the unnecessary `http://tauri.localhost` production navigation allowance, and reload recovery now uses the scanner operation ID so a recovered scan can actually be cancelled.

## Fixes

- Scan history keeps a non-identifying target count across restarts, so the latest-scan card no longer claims that no target was recorded. History and the user docs now spell out which installation formats share the per-user store and which (Flatpak) keep a sandboxed copy.
- The Flatpak manifests carry the WebKitGTK blank-window fontconfig workaround, guarded so a manifest edit cannot silently drop it.
- The website's `glob` advisory is cleared by overriding `chrome-launcher`; `bun audit` reports no vulnerabilities while Lighthouse CI, axe, and the built-site checks still pass.

## Release status

`v0.7.2` is the latest published release. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
