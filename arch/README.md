# Arch Linux helper package

This folder is the single home for Arch Linux packaging. It builds the privileged helper from a release/local artifact, while [`aur/`](aur/README.md) holds the AUR source recipes for the application and helper.
`build-privileged-helper-pkg.sh` and `PKGBUILD` produce a version-matched,
root-owned x86_64 helper plus its PolicyKit policy as
`linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst`.

```bash
./arch/build-privileged-helper-pkg.sh
```

Requirements: `base-devel` (including `makepkg` and `pacman`), `bsdtar`
(`libarchive`), `readelf` (binutils), `cargo`, `pkg-config`, and GLib
development files; a helper-only build needs neither Python nor the Bun GUI
toolchain. `LINUX_DEFENDER_ARTIFACT_DIR`, `CARGO_TARGET_DIR`, and
`CARGO_BUILD_TARGET` select prebuilt or nondefault artifacts; the build asserts
the x86_64 ELF architecture. `makepkg` refuses to run as root.

The release workflow builds this helper-only package next to the `.deb` and
`.rpm` assets and signs it with a detached `.asc` signature when signing is
requested. Arch Linux itself is x86_64 only here, and the in-app installer
accepts only the signed published package for the exact version. A locally built
package is unsigned and is not an eligible in-app installer asset.

Each build mode shares one install contract with the AUR helper recipe: same
`pkgname`, description, license, dependency set, helper binary path,
PolicyKit action and license path. `scripts/check-packaging-consistency.py`
fails closed if the two recipes drift apart; keep both versions matched when
bumping.

The AUR source recipes in [`arch/aur/`](aur/README.md) are separate: `arch/aur/PKGBUILD`
builds the desktop application (without the helper) and
`arch/aur/linux-defender-privileged-helper/PKGBUILD` builds the same helper package
from a pinned source archive. Because they share the package name, `pacman`
upgrades between the two helper builds instead of keeping both installed. The
release helper package intentionally does not conflict with `linux-defender`;
installing both is the supported setup.

ClamAV remains host-installed and is never bundled. See
[installation](/Linux-Defender/docs/installation/) for current release status.
