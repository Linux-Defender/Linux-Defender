# Linux Defender 0.7.1

Linux Defender 0.7.1 is a Flatpak reliability patch for the signed Linux desktop security scanner. It keeps the reviewed ClamUI Rust/Tauri/React source baseline and publishes the same asset set as 0.7.0: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap and the AUR remain preview/source recipes rather than published store packages.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.1-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.1-x86_64.AppImage`.

## Fixes

- Quick, Home Folder, and Full scans in the Flatpak now inspect and enumerate host targets on the host through `flatpak-spawn`. Host-only paths such as `~/Downloads` no longer fail a sandbox-local existence check, and daemon scans receive host paths instead of sandbox-local paths.
- The Flatpak bundle grants home access so quarantine, restore, and other file-backed actions work on detected home files. The permission uses the same fd-relative, no-follow checks as native builds; scanning and helper operations still run on the host, and directories outside home remain a narrow `flatpak override --filesystem=...` opt-in.
- A trusted host helper on Arch and other distributions without a supported package-manager backend is reported as installed instead of unsupported. Missing-helper guidance now points to the source recipe where no automatic install exists.
- The CLI resolves host-only scan paths under Flatpak, including relative paths, instead of rejecting them during sandbox-local canonicalization.
- Flatpak host enumeration now mirrors the native file exclusions, including nested basename patterns, and keeps FUSE files in the stream phase.

## Release status

`v0.7.1` is the latest published release. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
