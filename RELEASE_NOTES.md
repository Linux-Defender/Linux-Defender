# Linux Defender 0.7.5

Linux Defender 0.7.5 is a ClamUI-parity, diagnostics and interface release on top of the signed 0.7.4 release. It keeps the same asset set: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap and the AUR remain preview/source recipes rather than published store packages.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.5-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.5-x86_64.AppImage`.

## Interface

- The tray icon animates while a scan or database update is running, and its tooltip and menu identify the busy state. Selecting the busy menu entry opens the running scan or update.
- The Network page offers a grouped **By Program** view beside the socket list. Unknown owners stay visible, and each group shows its PID and socket count.
- **Settings → Window Appearance** can draw minimize, maximize/restore, and close controls inside the window instead of using the system title bar. The system title bar remains the default, and a restart applies the choice.

## Scanner

- A daemon file that clamd rejects with `fd[N]: Not a regular file` is retried through stdin with the stream limit read from the same effective `clamd.conf`. Quoted and octal limits match ClamAV, a stream that grows past the limit is reported as skipped rather than clean, and a scan where every file was skipped becomes an error. Files with line breaks and long Flatpak paths use the same fallback.

## Security and credentials

- The Flatpak build uses `secret-service` 5 with its Rust crypto backend, so the keyring works behind older `xdg-dbus-proxy` versions without falling back to plaintext. D-Bus error names are logged in a scrubbed form and a transient `InvalidArgs` reply is retried once.
- Proxy credentials remain masked in freshclam diagnostics, and unreadable ClamAV databases continue to explain the permission/`clamav` group and daemon-backend options.

## Accessibility and translations

- Added Swedish (`sv`) and synchronised every catalog to the 1,675-message template, including the tray, Network and window-control strings. Translators can keep using the existing Weblate workflow.

## Release status

`v0.7.5` is the latest published release, following `v0.7.4`. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
