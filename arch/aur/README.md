# Arch / AUR source packaging

All AUR source recipes now live under `arch/aur/`, alongside the Arch release helper recipe at `arch/PKGBUILD`.

These are **source recipes** for Arch Linux and derivatives (including
CachyOS). They are not yet submitted to the AUR; review and build them locally
first. Linux Defender 0.8.5 is the current release; these recipes are still
not submitted to the AUR, so a successful build is a local result rather than a
distribution-support claim.

```bash
cd arch/aur
makepkg -si                       # desktop application
cd linux-defender-privileged-helper
makepkg -si                       # optional matching helper package
```

The two recipes share one pinned source commit and a checked SHA-256. The
helper recipe is also one build mode of the shared Arch helper contract with
`arch/PKGBUILD`: package name, description, license, depends, helper path,
PolicyKit action and license path must stay identical, enforced by
`scripts/check-packaging-consistency.py`. Keep
`pkgver` in both equal to the workspace `Cargo.toml` version, and update the
commit, tarball hash, and `.SRCINFO` together when bumping the snapshot.
`scripts/pin-aur-release.py vX.Y.Z` does that re-pin after a verified release;
`python3 scripts/check-aur-submission-readiness.py` checks the submit-ready
metadata and `.SRCINFO`, and `makepkg --printsrcinfo > .SRCINFO` regenerates the
file from the PKGBUILD.

## Submission readiness

The AUR submission itself is a maintainer-only external step from an AUR
account. It is not automated, not performed by CI, and not claimed here. Before
submitting, run:

```bash
python3 scripts/check-aur-submission-readiness.py
python3 scripts/check-packaging-consistency.py
```

Then copy each recipe directory's `PKGBUILD` and `.SRCINFO` to the matching
`ssh://aur@aur.archlinux.org/...` repository and push from your account. Keep
the app and helper packages version- and commit-matched; see
[docs/release/STORES.md](../../docs/release/STORES.md) for the human
submission procedure.

## What is installed

- Application: `linux-defender`, `linux-defender-scheduled-scan`, desktop and
  AppStream metadata, icons, Nemo/KIO file-manager actions, Nautilus helpers,
  and compiled gettext catalogs.
- Helper: root-owned `/usr/bin/linux-defender-apply-preferences` and the
  PolicyKit policy at `/usr/share/polkit-1/actions/`. The GUI only offers
  protected configuration writes when this version-matched helper is trusted.
- Neither recipe bundles ClamAV, its engine, or its signature database. Install
  `clamav` with `pacman`; FreshClam owns the host database.

## Sway and other wlroots desktops

The tray is an in-process Rust StatusNotifierItem/DBusMenu implementation, so
no Python tray process or `libdbusmenu` binding is required. On Sway you still
need a tray **watcher** in your bar (for example `waybar` with a `tray` module)
and normally `xdg-desktop-portal-wlr` for native dialogs. These are listed as
`optdepends`, not hard dependencies: the app works without a visible tray.

See the [installation guide](/Linux-Defender/docs/installation/) and
[tray guide](/Linux-Defender/docs/guides/tray/) for validation status and
desktop-specific notes.
