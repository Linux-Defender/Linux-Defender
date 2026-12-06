# Linux Defender 0.7.3

Linux Defender 0.7.3 is a file-manager integration patch on top of the signed 0.7.2 security release. It keeps the reviewed ClamUI Rust/Tauri/React source baseline and publishes the same asset set as 0.7.2: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap and the AUR remain preview/source recipes rather than published store packages.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.3-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.3-x86_64.AppImage`.

## Fixes

- The Preferences → Behavior → File Manager Integration manager now lists Nemo, Nautilus, Dolphin and Thunar in every packaged build. Previously it returned an empty list outside Flatpak, so AppImage users saw only a Close button even though the manager is documented for all packaged formats.
- Native and AppImage builds install format-correct `linux-defender` launchers, while Flatpak keeps `flatpak run io.github.linuxdefender.linuxdefender`. An AppImage installs launchers that point at the exact running image, because a file manager does not inherit the AppImage `PATH`. An unrelated AppImage named in `APPIMAGE` is never used as a launcher.

## Release status

`v0.7.3` is the latest published release, following the published `v0.7.2` security patch. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
