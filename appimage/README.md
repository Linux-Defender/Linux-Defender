# AppImage

`build-appimage.sh` builds the Linux Defender AppImage for the host
architecture (`x86_64` or `aarch64`) from the Rust/Tauri workspace; there is
no cross-compilation. Build on an Ubuntu 22.04-compatible baseline so the
bundled GTK3/WebKitGTK libraries keep that glibc floor.

```bash
./appimage/build-appimage.sh
```

Requirements: `cargo`, `bun`, `appimagetool`, and `pkg-config`. Set
`APPIMAGE_RUNTIME` to a type 2 runtime file to embed a pinned runtime; without
it, appimagetool downloads its current default. Output is
`Linux-Defender-<version>-<arch>.AppImage` with an optional `.zsync` sidecar
for update metadata. The AppImage uses host ClamAV; it must not bundle an
engine or signature database. Native dialogs and the SNI tray are provided by
the runtime and desktop, not by a Python helper.

The CI matrix builds and smoke-tests both architectures on native runners. The
`v0.7.6` GitHub release attached the x86_64 AppImage, its detached GPG
signature, and `.zsync` metadata; the aarch64 AppImage ships from the next
release. Use the release asset URL with AppImageUpdate for delta updates, and
verify the detached `.sig` against the checked-in release key and confirm the
file in the published `SHA256SUMS` before running the AppImage. Each architecture has its
own update metadata, so a delta update never crosses architectures. See
[installation](/Linux-Defender/docs/installation/) and the
[development guide](/Linux-Defender/docs/contributing/development/).
