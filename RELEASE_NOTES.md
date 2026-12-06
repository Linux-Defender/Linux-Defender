# Linux Defender 0.7.4

Linux Defender 0.7.4 is a ClamUI-parity and hardening patch on top of the signed 0.7.3 release. It keeps the same asset set: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap and the AUR remain preview/source recipes rather than published store packages.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.4-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.4-x86_64.AppImage`.

## VirusTotal

- Unknown files are uploaded only after a second, explicit confirmation. The dialog explains that VirusTotal may share uploaded files with premium customers, and the core verifies the reviewed SHA-256 again before sending anything.
- Folder scans stay lookup-only, so selecting a folder never mass-uploads its contents.
- Lookups, folder previews, URL scans and uploads are cancellable; a cancelled operation cannot later report completion.
- History entries keep the file name and SHA-256 without the directory, notifications show the verdict, and engine totals count only engines that actually scanned.
- Request limits are configurable in **Settings → VirusTotal**, and the daily count survives restarts; `0` disables a local limit.

## Network lookups

- VirusTotal and urlscan honor `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`, then the desktop proxy (GNOME settings or the Flatpak proxy portal). SOCKS-only settings are refused with guidance instead of falling back to a direct connection. Redirects stay disabled and TLS uses bundled roots.

## Database updates

- The updater signals the freshclam service's current MainPID and watches the database files for up to 15 seconds. A confirmed change is reported as success; an unconfirmed one becomes a warning with a service-log hint.
- Proxy credentials in freshclam output are masked before they reach logs or notifications, and unreadable ClamAV databases now explain the permission/`clamav` group and daemon-backend options.

## Accessibility and translations

- Modal dialogs restore focus to their opener, with visible keyboard focus preserved.
- English is detected as the gettext source language instead of being listed in `LINGUAS`; all nine translated catalogs were updated to 1,661 messages.

## Release status

`v0.7.4` is the latest published release, following `v0.7.3`. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.