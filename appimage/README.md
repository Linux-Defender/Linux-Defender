# AppImage

`build-appimage.sh` builds the x86_64 Linux Defender AppImage from the
Rust/Tauri workspace. Build on an Ubuntu 22.04-compatible baseline so the
bundled GTK3/WebKitGTK libraries keep that glibc floor.

```bash
./appimage/build-appimage.sh
```

Requirements: `cargo`, `bun`, `appimagetool`, and `pkg-config`. Output is
`Linux-Defender-<version>-x86_64.AppImage` with an optional `.zsync` sidecar for
update metadata. The AppImage uses host ClamAV; it must not bundle an
engine or signature database. Native dialogs and the SNI tray are provided by
the runtime/desktop, not by a Python helper.

The `v0.7.6` GitHub release attaches the x86_64 AppImage, a detached GPG
signature, and `.zsync` metadata. Use the release asset URL with AppImageUpdate
for delta updates, and verify the detached signature against the pinned release
key and the published `SHA256SUMS` before running the AppImage. See
[installation](/Linux-Defender/docs/installation/) and the
[development guide](/Linux-Defender/docs/contributing/development/).
