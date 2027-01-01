#!/usr/bin/env bash
# One answer to "which Linux Defender package?" — read-only, no install, no
# download. Detects the host and prints the format with the deepest integration
# that works here, plus the universal fallback. All eight formats share the same
# core, version, app id, host-ClamAV boundary and integration assets, so this
# is a presentation choice, not a product split.
set -uo pipefail

ID=""
if [ -r /etc/os-release ]; then
    ID="$(. /etc/os-release && printf '%s' "${ID:-}")"
fi

recommend=""
reason=""
case "$ID" in
    debian|ubuntu|linuxmint|pop|raspbian)
        recommend="DEB (application + privileged helper)"
        reason="native systemd timers, polkit helper and package-installed file-manager actions" ;;
    fedora|rhel|centos|rocky|almalinux|alma)
        recommend="Fedora/RHEL helper RPM + AppImage app"
        reason="signed helper RPM for privileged configuration; portable AppImage for the GUI" ;;
    arch|cachyos|manjaro|endeavouros)
        recommend="AUR (app + version-matched helper) or x86_64 Arch helper package"
        reason="source recipes pinned to one commit, or the signed helper-only pkg.tar.zst from the next release" ;;
    nixos)
        recommend="Nix flake (NixOS module)"
        reason="the module declares the app, its privileged helper, the polkit policy and host ClamAV in configuration.nix" ;;
    opensuse*|sles)
        recommend="AppImage app + host ClamAV from zypper"
        reason="universal portable app; host tools installed with the distribution package manager" ;;
    *)
        case "$(uname -m)" in
            x86_64|aarch64)
                recommend="AppImage"
                reason="portable $(uname -m) single file with bundled GTK3/WebKitGTK 4.1 and host ClamAV" ;;
            *)
                recommend="architecture-matched AUR, DEB or RPM source recipe"
                reason="no native AppImage build exists for this architecture; build from the matching source recipe" ;;
        esac ;;
esac

alt=""
# A NixOS host always has Nix, so the flake is offered as the alternative even
# when the primary recommendation came from ID=nixos.
if [ -x /nix/var/nix/profiles/default/bin/nix ] || command -v nix >/dev/null 2>&1; then
    alt="Nix flake (\`nix run github:Linux-Defender/Linux-Defender\`) — best when you manage the host declaratively"
elif command -v flatpak >/dev/null 2>&1; then
    alt="Flatpak (sandboxed; release bundle, Flathub listing not published yet) — best when you prefer isolation"
elif command -v snap >/dev/null 2>&1; then
    alt="Snap (classic confinement; attached to current releases, no Snap Store listing yet) — best when snapd is your package layer"
else
    alt="Flatpak or Snap can be added later; Flatpak adds sandboxing, Snap uses classic confinement and ships as a release asset"
fi

printf 'Recommended for this host (%s): %s\n' "${ID:-unknown}" "$recommend"
printf 'Why: %s\n' "$reason"
printf 'Universal alternative: %s\n' "$alt"
printf 'All eight formats share one version, app id and host-ClamAV boundary; the RPM and x86_64 Arch helper package are helper-only, AUR builds from source, Nix installs the app and helper from one derivation, and the AppImage builds natively for x86_64 and aarch64.\n'
printf 'Details: website/src/content/docs/docs/installation.md and the repository README.\n'
