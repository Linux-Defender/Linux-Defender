---
title: Installation and testing
description: Release status, per-format choices, and source-build guidance for every Linux desktop.
badge:
  text: Latest release
  variant: success
---

## Release status

Linux Defender **0.8.5 is the latest published release**, following
`v0.8.4`. Its GitHub release attaches signed DEB app/helper, RPM helper, and x86_64/aarch64 AppImage artifacts, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` (20 assets). The repository defines eight build formats: the eighth, an x86_64 Arch Linux helper package (`arch/`, `linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` with a detached `.asc`), is built by CI and joins the next release cut (25 assets), but it is not part of the published `v0.8.5` set. AUR source recipes live in the repository's `arch/aur/` directory but have not been submitted to the AUR, and there is no Snap Store publication yet. The source checkout and those recipes remain the way to test local changes. An upstream app package is a different product build.

Canonical identifiers are `linux-defender` for the app, CLI, helper and data; pre-rename `clamui*` names and old XDG directories are tested compatibility aliases. Native builds use XDG paths and Flatpak uses `~/.var/app/io.github.linux_defender.linux-defender/`; legacy ClamUI directories are merged on first launch. ClamTk preferences, history, schedules, and quarantine are not imported automatically, so keep a ClamTk backup and reconfigure them manually before testing.

**Flatpak data migration:** releases through 0.8.3 used the `io.github.linuxdefender.linuxdefender` sandbox at `~/.var/app/io.github.linuxdefender.linuxdefender`. Flatpak sandboxes cannot read each other's data, so after installing the 0.8.5 bundle copy the old `config/` and `data/` directories into `~/.var/app/io.github.linux_defender.linux-defender/` on the host before launching, or re-enter settings. Native `~/.config/linux-defender` and `~/.local/share/linux-defender` data is unaffected, and upgrading the host helper replaces the old Polkit policy with `io.github.linux_defender.linux-defender.policy`.

**Old and new Flatpak both installed?** The retired ID `io.github.linuxdefender.linuxdefender` (used before 0.8.4) can stay installed beside the current ID.
Both launchers are named Linux Defender; About shows the version of the app that is actually running. After copying any settings you need, remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` (decline the sandbox-deletion prompt if you still need its files) and launch the current app with `flatpak run io.github.linux_defender.linux-defender`.

## Which format?

You do not have to choose from a matrix. All eight formats share one version, app id and host-ClamAV boundary; the Fedora/RHEL RPM and the x86_64 Arch Linux helper package ship only the matching privileged helper, and AUR builds from source. Run `./scripts/recommend-format.sh` from a source checkout for a read-only recommendation for this host: native DEB or AUR (or the matching Arch helper package) where they exist, the helper RPM plus AppImage on Fedora/RHEL, and AppImage as the universal fallback. Flatpak adds sandboxing and can use a Flathub listing once published; Snap uses classic confinement to reach host ClamAV; the `v0.8.5` release attaches both amd64 and arm64 classic Snap packages, with no Snap Store listing yet.

## Host ClamAV

Linux Defender calls the host-installed ClamAV tools. Install `clamscan` and `freshclam` using your distribution's package manager. Daemon scans also require `clamd` and `clamdscan`. FreshClam owns the shared signature database through the service or timer configured by your distribution; Linux Defender does not bundle a second database or automatically install arbitrary third-party feeds.

The **Components** view lists all nine host tools (`clamscan`, `clamdscan`, `clamd`, `freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf`, `clamdtop`), installs missing packages only after explicit administrator authorization, and offers explicit Start/Stop for `clamd` and `clamonacc`. **Preferences → On-Access** configures opt-in on-access scanning, and **Logs → On-Access** shows bounded detection history.

The distribution owns signature updates, and Linux Defender keeps that default. Debian, Ubuntu, Fedora, and openSUSE ship FreshClam with a service or timer; enabling it, as shown below, is all the setup the app needs. The app can also start an update on request from the Database page, but it never runs one on its own, never replaces the engine, and never schedules a competing updater.

On Debian or Ubuntu:

```bash
sudo apt install clamav clamav-freshclam
sudo systemctl enable --now clamav-freshclam
# Optional daemon scanning:
sudo apt install clamav-daemon
sudo systemctl enable --now clamav-daemon
```

On Fedora Workstation:

```bash
sudo dnf install clamav clamav-freshclam
sudo freshclam
sudo systemctl enable --now clamav-freshclam
# Optional daemon scanning:
sudo dnf install clamd
sudo systemctl enable --now clamd@scan
```

On CachyOS or Arch, the package is `clamav`:

```bash
sudo pacman -S --needed clamav
# To upgrade the engine later: sudo pacman -Syu && sudo pacman -S clamav
# then verify clamscan --version, clamd --version, freshclam --version and
# restart the daemon. See the troubleshooting guide. ClamTk is not required.
sudo freshclam
sudo systemctl enable --now clamav-freshclam
# Optional daemon scanning:
sudo systemctl enable --now clamav-daemon
```

On openSUSE Tumbleweed or Leap, the package is also `clamav`:

```bash
sudo zypper install clamav
sudo freshclam
# Optional daemon scanning:
sudo systemctl enable --now clamd
```

On NixOS, ClamAV and Linux Defender both come from `configuration.nix`. The flake ships a NixOS module that installs the app, its privileged helper and its polkit policy, and turns on `services.clamav`:

```nix
{
  inputs.linux-defender.url = "github:Linux-Defender/Linux-Defender";

  imports = [ inputs.linux-defender.nixosModules.linux-defender ];

  programs.linux-defender.enable = true;
  # Required for the privileged helper; the module warns when it is off.
  security.polkit.enable = true;
  security.polkit.enablePkexecWrapper = true;
}
```

To use the app without installing it, run `nix run github:Linux-Defender/Linux-Defender`.

```bash
sudo nixos-rebuild switch
```

The module enables `services.clamav.daemon` and `services.clamav.updater`. If ClamAV is already provided by another module or an imperative install, set `programs.linux-defender.clamav = false` and keep that configuration. The on-access scanner (`services.clamav.clamonacc`) is left to your system, because it changes how every file read on the host behaves.

There is nothing to install from the app on NixOS: the privileged helper and its Polkit policy come from the same configuration, `install-privileged-helper` and the repair dialog both say so, and the ClamAV configuration pages show the files `/nix/store` provides read-only instead of editing them, since the next build would undo an edit. System tools are resolved from the current generation in `/run/current-system/sw/bin`, so the scanner and daemon are found even though they are not in `/usr/bin`.

If you already enabled `clamav-freshclam-once.timer`, leave updates to that timer. You can check the ClamAV database version and update-service status from the Linux Defender Database page; to inspect that one-shot timer specifically, run `systemctl status clamav-freshclam-once.timer`.

### Verify host ClamAV

Confirm the tools the app calls are present and the optional daemon is reachable:

```bash
clamscan --version
freshclam --version
clamdscan --ping 1 && echo "daemon reachable"   # only if you enabled clamd
```

The **Database** page shows the same host database version and update-service status. While `clamav-freshclam` runs, a manual `sudo freshclam` can report a locked log file; that is expected.

## Software updates

ClamAV signature updates and Linux Defender software updates use separate channels. FreshClam updates signatures through the service or timer supplied by the Linux distribution. Linux Defender updates through its installation source: a configured system package repository for native packages, the Flatpak remote for a Flatpak installation, or the external AppImageUpdate tool with the release `.zsync` metadata for an AppImage.

Linux Defender does not ship a universal in-app self-updater. The `v0.8.5` release provides signed x86_64/arm64 DEB app and helper packages, signed RPM helper packages, signed x86_64/aarch64 AppImages, x86_64/aarch64 Flatpak bundles, and classic amd64/arm64 Snap packages; the next release cut adds the signed x86_64 Arch Linux helper package, signed Flatpak bundles and `SHA256SUMS.asc`. Update through the source you installed from. CachyOS/Arch has local AUR source recipes but no published AUR package or update channel. The project is not yet validated across all distributions.

## Compatibility status

| Target | Current project status |
| --- | --- |
| CachyOS / Arch | AUR `PKGBUILD` recipes for the app and the matching helper exist in `arch/aur/`, but are not published to the AUR. The x86_64 Arch Linux helper package in `arch/` builds the same helper-only payload with `makepkg` and is built and signed by CI for the next release cut (not in published `v0.8.5`). An initial Sway/window validation pass is recorded in the tray guide; interactive menu and dialog checks remain open. A tray watcher such as `waybar` is expected. |
| Debian / Ubuntu | Signed amd64 and arm64 DEB app and helper packages are attached to the `v0.8.5` release. |
| Fedora | The signed RPM package is the matching privileged helper only, not the full desktop app; use the AppImage for the desktop. |
| Fedora Atomic | Helper-only RPM delivered by verified `rpm-ostree` layering plus reboot; no immutable-host source installer. |
| openSUSE Tumbleweed/Leap | Host ClamAV install guidance only (`sudo zypper install clamav`); use the AppImage or Flatpak for the desktop app. |
| AUR (Arch derivatives) | Local source recipes for app and helper in `arch/aur/`; not submitted to the AUR and no update channel. |
| Snap | Classic-confinement amd64 and arm64 builds produced by CI; the `v0.8.5` release attaches both snaps, and there is no Snap Store publication yet. Build one locally with `snapcraft pack`. |
| Flatpak | CI builds x86_64 and aarch64; the `v0.8.5` release publishes both bundles. No Flathub listing is published. |
| AppImage | The `v0.8.5` release attaches signed x86_64 and aarch64 AppImages, each with detached signature and zsync metadata. |
| Other distributions | No compatibility claim until build, install, update, desktop, and scanner behavior are tested there. |

The Rust/Tauri UI is shared, but GTK/WebKitGTK versions, helper packages, ClamAV paths, services, desktop menus, and release channels differ. A successful source build alone does not establish distribution support.

File-manager integrations ship in two format-correct variants: native packages use `linux-defender ...` launchers, while Flatpak uses `flatpak run io.github.linux_defender.linux-defender ...`. Both sets contain the same eight Nautilus, Nemo, Dolphin, and Thunar actions, checked by `scripts/check-integration-parity.py` on every commit. Dolphin and Konqueror service menus cover all file types and directories, so text files, images, and archives also offer the scan actions. Every action passes all selected paths to the scanner; the exception is the Nautilus VirusTotal script, which submits only the first selected file. VirusTotal folder analysis submits up to 100 files individually.

## First-run checklist

1. Install the host engine from the commands above (`clamscan` and `freshclam`; add `clamd`/`clamdscan` only for daemon scans).
2. Open **Components** in Linux Defender to review host tool status. Missing allowlisted components show **Install {name}** and an installed daemon shows **Start/Stop clamd**; both ask for administrator authorization when you choose them and run only then. The exact manual command for your distribution stays visible as a fallback, and unsupported or NixOS hosts keep the copyable command as the manual path. Linux Defender never installs or starts anything on app open or exit.
3. Update definitions with `freshclam` or the service your distribution provides, then check **Database** for the database date.
4. Run **Quick Scan** on the home folder. EICAR is available from **Scan** when you want a harmless detection test.
5. Set exclusions or a schedule only after the first clean scan. See [Scheduled scans](/Linux-Defender/docs/guides/scheduling/) and [Settings](/Linux-Defender/docs/guides/settings/).

If the engine or database is unavailable, **Overview → Protection checks** shows a **Set up** shortcut that opens the Components setup actions and manual guidance.

## Build and run from source (all distributions)

One command works on every supported desktop after installing the host ClamAV engine and the GTK 3 / WebKitGTK 4.1 build prerequisites for your distribution:

```bash
cd "$HOME/Linux-Defender"
git switch main
./scripts/local-run.sh --pull   # pulls, installs locked deps, frees port 1420, runs
```

### Arch / CachyOS prerequisites

Shared prerequisites are Rust, Bun, GTK 3 and WebKitGTK 4.1. Use the distro-specific package lists in the development guide: [Debian or Ubuntu](/Linux-Defender/docs/contributing/development/#debian-or-ubuntu), [Fedora](/Linux-Defender/docs/contributing/development/#fedora), [Fedora Atomic](/Linux-Defender/docs/contributing/development/#fedora-atomic), [openSUSE](/Linux-Defender/docs/contributing/development/#opensuse-tumbleweed--leap), and [Arch / CachyOS](#arch--cachyos-prerequisites).

Install Tauri's current Arch build dependencies, Rust, and Bun:

```bash
sudo pacman -S --needed rust bun webkit2gtk-4.1 base-devel curl wget file openssl appmenu-gtk-module libappindicator-gtk3 librsvg xdotool
```

From the Linux Defender checkout:

```bash
cd Linux-Defender
git switch main
cargo test --workspace --locked
./scripts/local-run.sh --pull   # preferred: prerequisites, deps, free port 1420, run
```

The full Rust workspace suite (`cargo test --workspace --locked`) passes locally with zero failures. Three environment-gated tests stay ignored by design: the GTK clipboard test (needs `xvfb-run`), the signed-RPM bootstrap test (needs a built signed helper RPM), and the signed-Arch-helper bootstrap test (needs a built signed helper `.pkg.tar.zst`). A successful app launch does not replace interactive desktop validation.

### AUR source build (Arch and derivatives)

From a checkout, build and install the application recipe, then the optional
version-matched helper recipe:

```bash
cd arch/aur && makepkg -si
cd linux-defender-privileged-helper && makepkg -si
```

Both recipes pin the same source commit and verify its SHA-256. Install
`clamav` separately; no engine or signature database is bundled. On Sway,
install `waybar` with a tray module and `xdg-desktop-portal-wlr` for native
dialogs. See the [tray guide](/Linux-Defender/docs/guides/tray/) and the `arch/aur/README.md`
in your repository checkout.

## Arch Linux helper package

`arch/build-privileged-helper-pkg.sh` builds the helper-only x86_64 Arch Linux
package with `makepkg`; it installs `/usr/bin/linux-defender-apply-preferences`
and the matching Polkit policy, and ships no GUI or ClamAV. CI builds, installs
and signature-tests it, and the next release cut publishes the signed package
with `SHA256SUMS`; the published `v0.8.5` set predates it. The AUR app recipe or
another app package stays the desktop app, and the app and helper must share one
version. The AUR helper recipe uses the same package name, so `pacman` upgrades
between them.

```bash
# requires Rust, base-devel/makepkg, pacman and bsdtar on x86_64
./arch/build-privileged-helper-pkg.sh dist
sudo pacman -U ./dist/linux-defender-privileged-helper-*-1-x86_64.pkg.tar.zst
```

Verify a release package with `gpg --verify <helper>.pkg.tar.zst.asc
<helper>.pkg.tar.zst`, inspect its `.PKGINFO` (pkgname, version, arch), and
confirm the installed files with `pacman -Qkk linux-defender-privileged-helper`.

## Distribution-specific prerequisites

Tauri's native desktop build needs Rust, Bun, GTK 3, WebKitGTK 4.1, and the distribution's build tools. Package names and available versions differ. See the [Tauri Linux prerequisites](https://v2.tauri.app/start/prerequisites/) and the [development guide](/Linux-Defender/docs/contributing/development/). A distribution is not supported until its build, package, and desktop behavior have been tested.

## Native DEB (Debian / Ubuntu)

CI builds `linux-defender_<version>_<arch>.deb` and the version-matched
`linux-defender-privileged-helper_<version>_<arch>.deb` for amd64 and arm64; the
`v0.8.5` release attaches all four signed packages. Install the pair together
and do not mix versions or architectures:

```bash
DEB_ARCH="$(dpkg --print-architecture)"
sudo apt install "./linux-defender_<version>_${DEB_ARCH}.deb" \
  "./linux-defender-privileged-helper_<version>_${DEB_ARCH}.deb"
```

The application ships `linux-defender` and `linux-defender-scheduled-scan`; the
helper ships `/usr/bin/linux-defender-apply-preferences` and its Polkit policy.
Build locally with `./debian/build-deb.sh` and
`./debian/build-privileged-helper-deb.sh`.

## Fedora / RHEL helper RPM

There is no Linux Defender GUI RPM: install the desktop app from Flatpak or as
an AppImage, then add the helper to edit host ClamAV settings from **Preferences**.
CI builds `linux-defender-privileged-helper-<version>-1.x86_64.rpm` (and
`aarch64`) with a detached signature. A locally built RPM is unsigned; only a
matching signed RPM is an eligible in-app installer asset.

- Workstation / Server: accept the in-app helper offer and install the host
  signing key deliberately.
- Atomic (Silverblue, Kinoite): use verified `rpm-ostree` layering and reboot.

```bash
sudo rpm-ostree install <signed-helper>.rpm
sudo reboot
```

Never run the source helper installer against immutable `/usr`.

## AppImage (any distro)

Native x86_64 and aarch64 builds, produced on an Ubuntu 22.04-compatible
baseline so bundled GTK 3 / WebKitGTK 4.1 keeps its glibc floor. The `v0.8.5`
release attaches both the x86_64 and aarch64 images. Host ClamAV is still required; no engine or signature database is
bundled.

```bash
# Use the AppImage matching your machine architecture (x86_64 or aarch64).
chmod +x Linux-Defender-0.8.5-x86_64.AppImage
./Linux-Defender-0.8.5-x86_64.AppImage
```

Verify the detached `.sig` against the pinned release key first. The release
`.zsync` sidecar enables delta updates with the external AppImageUpdate tool;
each architecture has its own update metadata, so a delta never crosses
architectures. The signed AppImage and `SHA256SUMS` remain the trust roots.
Build with `./appimage/build-appimage.sh` on the matching architecture.

## Flatpak (sandboxed)

CI builds x86_64 and aarch64 on GNOME Platform 51. The `v0.8.5` release attaches
`linux-defender-x86_64.flatpak` and `linux-defender-aarch64.flatpak` plus
`SHA256SUMS`; the published `v0.8.5` bundles are checksum-verified, and the next
release cut adds detached `.flatpak.asc` signatures and `SHA256SUMS.asc`. No
Flathub listing or other update remote is published. Host ClamAV is reached through
`flatpak-spawn --host`, and the host database directory is read host-side.
Home is available for scanning and quarantine. Grant extra directories outside home narrowly:

```bash
sha256sum --ignore-missing -c SHA256SUMS
# from the next release cut onward, also authenticate the manifest and bundle:
# gpg --verify SHA256SUMS.asc SHA256SUMS
# gpg --verify linux-defender-x86_64.flatpak.asc linux-defender-x86_64.flatpak
flatpak install --user ./linux-defender-x86_64.flatpak
flatpak run io.github.linux_defender.linux-defender
flatpak override --user --filesystem=/path/to/directory io.github.linux_defender.linux-defender
```

App data lives under `~/.var/app/io.github.linux_defender.linux-defender/`. Build
locally with the `.local.yml` recipe in `flathub/`.

## Snap (classic confinement)

`snap/snapcraft.yaml` builds amd64 and arm64 snaps on the core22 base; the
`v0.8.5` release attaches both snaps and no Snap Store publication exists. Download the matching
release `.snap` and verify it against `SHA256SUMS`, or build one locally with
`snapcraft pack`. Classic confinement is required because the app runs host
ClamAV, edits host configuration through Polkit, and manages user systemd
timers. Either way the install is deliberate:

```bash
# use the verified release asset, or build locally with `snapcraft pack`
# snapcraft pack
sudo snap install --dangerous --classic ./linux-defender_*_amd64.snap
```

Scheduled scans use `/snap/bin/linux-defender.scheduled-scan`, which survives
refreshes. Protected settings still need the version-matched helper.

## Nix and NixOS

The repository is a flake. `nix/package.nix` installs the desktop app, the
version-matched privileged helper, the polkit policy, the desktop entry and the
AppStream metainfo; `nix/nixos-module.nix` and `nix/home-manager-module.nix`
wire all of it up declaratively. ClamAV itself stays under `services.clamav`:
the module enables the daemon and updater, and the app never bundles the engine.

```bash
nix run github:Linux-Defender/Linux-Defender        # try it, nothing installed
nix build .#linux-defender                           # build the package
sudo nixos-rebuild switch                            # after enabling the module
```

```nix
{
  imports = [ inputs.linux-defender.nixosModules.linux-defender ];
  programs.linux-defender.enable = true;
}
```

`programs.linux-defender.clamav` (default `true`) turns on
`services.clamav.daemon` and `services.clamav.updater`; set it to `false` when
ClamAV already comes from another module or an imperative install. The
on-access scanner (`services.clamav.clamonacc`) is deliberately left to you.
Home Manager users enable `programs.linux-defender.enable` from the Home
Manager module instead. `nix flake check` runs the package build and the NixOS
VM test; `nix/README.md` has the module option reference and the test host.

## Privileged helper by format

| Format | Helper |
| --- | --- |
| Native DEB | Version- and architecture-matched `.deb` installed as a pair |
| Fedora/RHEL RPM | Signed helper-only RPM; GUI comes from Flatpak/AppImage |
| Arch Linux helper | Signed x86_64 helper-only `.pkg.tar.zst` with detached `.asc` from the release workflow (next cut); the AUR recipe also ships a version-matched helper package |
| Flatpak, AppImage, AUR, source | No separately packaged helper in the Flatpak/AppImage assets. Flatpak installs only the matching signed host helper package through an explicit Polkit-authorized host action on supported Debian, Fedora, and Arch Linux hosts (automatic Arch installation needs matching release assets); AppImage and source builds bundle the matching helper executable for explicit host installation; AUR ships a separate helper recipe |
| Snap | Bundles the matching helper executable for explicit host installation with `sudo linux-defender install-privileged-helper` or the matching helper package; classic confinement |
| Nix and NixOS | Version-matched helper installed by `nix/package.nix`; polkit policy from the same derivation |

Flatpak and AppImage release assets do not include a separately packaged
privileged helper. Flatpak stays sandboxed and never writes host files
directly: on supported Debian, Fedora, and Arch Linux hosts it can install the
matching signed helper package only through an explicit graphical
Polkit-authorized host action, and manual host installation works too. AppImage and Snap bundle the
matching helper executable for explicit host installation, but no separate
helper package is attached for those formats. Everything except protected host
ClamAV settings works without the helper; protected host configuration stays
blocked until the version- and architecture-matched helper is installed.
Nothing installs or starts when the app opens or exits. Atomic and
Flatpak hosts must not use the source installer against `/usr`. On Debian-family
hosts, the in-app helper installer needs host `gnupg` and `dpkg-sig`; the native
DEB declares both as dependencies, while Flatpak, AppImage, and Snap users on
those hosts should install them first (`sudo apt install gnupg dpkg-sig`).
Fedora-family automatic installation needs host `gnupg` plus the system
`dnf`/`rpm-ostree` and `rpm`/`rpmkeys` tools. Arch Linux automatic installation
needs host `gnupg`, `bsdtar` (libarchive), `pacman`, and Polkit, and the helper
package declares `glibc`, `libgcc`, and `polkit`; it uses a matching signed
`linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` and `.asc`
from a published release. After installing, click **Save** in Preferences to
retry pending changes.

Before installing any release asset, first verify `SHA256SUMS`, then verify
signed packages with the project's checked-in public key: `dpkg-sig --verify
<app.deb>` and the same for the version-matched helper `.deb`;
`gpg --verify <helper>.rpm.asc <helper>.rpm` followed by
`rpm --checksig <helper>.rpm`; `gpg --verify <helper>.pkg.tar.zst.asc
<helper>.pkg.tar.zst` followed by `bsdtar -xOf <helper>.pkg.tar.zst .PKGINFO`
(pkgname `linux-defender-privileged-helper`, matching version, arch `x86_64`)
and `pacman -Qkk linux-defender-privileged-helper` after installation; and
`gpgv --keyring <checked-in-keyring.gpg> <AppImage>.sig <AppImage>` before
executing the AppImage. The published `v0.8.5` Flatpak bundles are checksum-verified and installed with
Flatpak; the next release cut adds detached `.flatpak.asc` signatures and
`SHA256SUMS.asc`. Use the release page's `SHA256SUMS` and signatures for the
published set.

Release automation does not run live privileged/Polkit actions, install
packages, change host services, click desktop pointer/tray UI, submit
externally, upload to stores, or run real malware samples; those remain
documented manual verification steps in [RELEASING.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md#live-verification-boundaries).

## Remove Linux Defender

Removal follows the way it was installed, and it never deletes your settings,
profiles, logs, quarantine, or scan history:

```bash
sudo apt remove linux-defender            # native DEB (remove the matching helper package too)
sudo dnf remove linux-defender-privileged-helper  # Fedora/RHEL helper RPM
sudo pacman -R linux-defender-privileged-helper  # Arch helper package
flatpak uninstall io.github.linux_defender.linux-defender  # Flatpak
sudo snap remove linux-defender           # Snap
cargo uninstall linux-defender            # only if you installed the CLI with cargo
```

Nix installs are removed by removing the module line and rebuilding, which is
the only way back for a declarative install:

```nix
# delete programs.linux-defender.enable (and the import) from configuration.nix
sudo nixos-rebuild switch
nix profile remove linux-defender          # only if you used `nix profile install`
```

A local native install (`cargo build --release` + copied binaries) is removed by
the checked-in `uninstall.sh`, which takes the same prefix it was installed to:

```bash
./uninstall.sh            # ~/.local
sudo ./uninstall.sh --system  # /usr/local
```

It prints every file it removes, keeps all user data, and deliberately leaves the
system privileged helper to the package manager that installed it. Purge the
configuration only when you mean it — `sudo apt purge linux-defender`,
`rm -rf ~/.config/linux-defender`, or `~/.var/app/io.github.linux_defender.linux-defender`
for Flatpak.

## Safe testing

- Use the built-in EICAR test or another harmless test fixture; do not download real malware.
- Keep VirusTotal and urlscan checks opt-in. Read the confirmation each time; submitted files or URLs may be retained or shared by those services.
- Test quarantine and restore with disposable files before trusting it with important data.
- Back up the legacy ClamUI directories before upgrading: startup merges them into the Linux Defender locations and renames the old directory `<name>.migrated` (nothing is deleted). ClamTk preferences, history, schedules, and quarantine are not imported automatically; keep a ClamTk backup and reconfigure them manually.
