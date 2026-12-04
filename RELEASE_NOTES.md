# Linux Defender 0.7.0

Linux Defender 0.7.0 is the current signed release of the Linux desktop security scanner, built on the reviewed ClamUI Rust/Tauri/React source baseline. The release publishes signed DEB app/helper, RPM helper, and AppImage artifacts, x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`. Development builds and source checkouts are not signed release artifacts.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.0-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.0-x86_64.AppImage`.

## Highlights

- Overview is the default dashboard, with all-time protection posture, engine and database state, quarantine count, and the documented Quick Actions. The post-`v0.6.0` scan and statistics views use bounded, consistent totals and readable trend labels.
- The Guardian design system now covers every native and Flatpak surface with one safety-green accent, shared focus rings, themed number/select controls, a visible About action, and a restart flow that batches pending protected edits.
- Scanning, quarantine, scheduling, database controls, system audit, and VirusTotal/urlscan checks remain one desktop app. Additions since `v0.6.0` include quarantine re-scanning, rkhunter alongside Lynis and chkrootkit, URLhaus provider support, and bounded updater/log behavior.
- Security hardening covers the native and Flatpak privileged-helper boundaries, credential storage and redaction, quarantine and scheduler confinement, external-URL validation, log sanitization, and fail-closed release and dependency gates.
- Every package format stays version-matched. Release assets are built and verified by CI; Snap and AUR source recipes remain CI-validated packaging paths rather than published store packages. Packaging stays synchronized across DEB, RPM helper, AppImage, Flatpak, Snap, and AUR. This release attaches signed DEB, RPM, and AppImage artifacts, x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`; Snap remains a CI preview and AUR remains a source recipe.
- The website, installation and troubleshooting guides, AppStream metadata, gettext catalogs, AppImage zsync routing, and per-format documentation track the same 0.7.0 version and application identity.

## Release status

`v0.7.0` is the latest published release. It adds the post-`v0.6.0` work on `main`. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
