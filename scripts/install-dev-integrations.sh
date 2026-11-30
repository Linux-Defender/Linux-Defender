#!/usr/bin/env bash
# Install file-manager actions for a Linux Defender source checkout.
#
# Native packages install these actions through their package scripts, and
# Flatpak builds offer them through Preferences -> Configure Integration. A
# plain source run (`bun run tauri dev`) installs nothing, so a context menu
# will not show Linux Defender until a package is installed or this helper is
# used. This helper is user-level only: it never uses root or pkexec.
#
# Usage (from any directory):
#   ./scripts/install-dev-integrations.sh                 # all file managers
#   ./scripts/install-dev-integrations.sh --manager dolphin
#   ./scripts/install-dev-integrations.sh --remove        # remove our files
#
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SOURCE="$ROOT/assets/integrations-native"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN="$ROOT/target/debug/linux-defender"
MANAGER="all"
REMOVE=0

while [ "$#" -gt 0 ]; do
    case "$1" in
        --manager)
            [ "$#" -ge 2 ] || { echo "[ERROR] --manager needs a value" >&2; exit 1; }
            MANAGER="$2"
            shift 2
            ;;
        --remove)
            REMOVE=1
            shift
            ;;
        -h|--help)
            sed -n '2,16p' "$0"
            exit 0
            ;;
        *)
            echo "[ERROR] unknown argument: $1" >&2
            exit 1
            ;;
    esac
done

case "$MANAGER" in
    all|nautilus|nemo|dolphin|thunar) ;;
    *) echo "[ERROR] unknown file manager: $MANAGER" >&2; exit 1 ;;
esac

[ -d "$SOURCE" ] || { echo "[ERROR] integration assets missing: $SOURCE" >&2; exit 1; }

wanted() {
    [ "$MANAGER" = all ] || [ "$MANAGER" = "$1" ]
}

dolphin_dir() {
    if [ -d "$DATA/kio" ]; then
        printf '%s' "$DATA/kio/servicemenus"
    elif [ -d "$DATA/kservices5" ]; then
        printf '%s' "$DATA/kservices5/ServiceMenus"
    else
        printf '%s' "$DATA/kio/servicemenus"
    fi
}

# Files created by this helper. Only these are removed with --remove.
INSTALLED=()

install_rewritten() {
    local source="$1" destination="$2" target_dir="$3" executable="${4:-no}"
    mkdir -p "$target_dir"
    # Native assets call `linux-defender`, which is not on PATH for a source
    # run. Point the launcher at the locally built binary instead, and use the
    # checkout icon because the hicolor icon is not installed for source runs.
    sed -e "s|^Exec=linux-defender|Exec=$BIN_ESCAPED|" \
        -e "s|^Icon=io.github.linuxdefender.linuxdefender|Icon=$ICON_ESCAPED|" \
        -e "s|^Icon-Name=io.github.linuxdefender.linuxdefender|Icon-Name=$ICON_ESCAPED|" \
        "$source" > "$destination"
    if [ "$executable" = yes ]; then
        # KDE executes service-menu .desktop files; a non-executable one shows
        # "You are not authorized to execute this file" in Dolphin.
        chmod 755 "$destination"
    fi
    INSTALLED+=("$destination")
    echo "[INFO] Installed: $destination"
}

install_nautilus_script() {
    local source="$1" destination="$2" target_dir="$3"
    mkdir -p "$target_dir"
    sed -e "s|command -v linux-defender|test -x '$BIN'|" \
        -e "s|LAUNCHER=linux-defender|LAUNCHER='$BIN'|" \
        "$source" > "$destination"
    chmod 755 "$destination"
    INSTALLED+=("$destination")
    echo "[INFO] Installed: $destination"
}

if [ "$REMOVE" -eq 1 ]; then
    dirs=()
    wanted nautilus && dirs+=("$DATA/nautilus/scripts")
    wanted nemo && dirs+=("$DATA/nemo/actions")
    wanted dolphin && dirs+=("$(dolphin_dir)")
    wanted thunar && dirs+=("$DATA/Thunar/sendto")
    for dir in "${dirs[@]}"; do
        [ -d "$dir" ] || continue
        for name in \
            io.github.linuxdefender.linuxdefender.nemo_action \
            io.github.linuxdefender.linuxdefender-virustotal.nemo_action \
            io.github.linuxdefender.linuxdefender.service.desktop \
            io.github.linuxdefender.linuxdefender-virustotal.desktop \
            io.github.linuxdefender.linuxdefender.thunar-scan.desktop \
            io.github.linuxdefender.linuxdefender.thunar-virustotal.desktop \
            "Scan with Linux Defender" \
            "Scan with VirusTotal"; do
            if [ -f "$dir/$name" ]; then
                rm -f "$dir/$name"
                echo "[INFO] Removed: $dir/$name"
            fi
        done
    done
    echo "[INFO] Restart your file manager if the entries are still visible."
    exit 0
fi

if [ ! -x "$BIN" ]; then
    echo "[ERROR] built app not found or not executable: $BIN" >&2
    echo "[HINT] Run './scripts/local-run.sh' once (or 'cd desktop && bun run tauri dev')." >&2
    exit 1
fi
BIN_ESCAPED="${BIN// /\\ }"
ICON="$ROOT/icons/io.github.linuxdefender.linuxdefender.svg"
ICON_ESCAPED="${ICON// /\\ }"

if wanted dolphin; then
    dolphin_target="$(dolphin_dir)"
    install_rewritten "$SOURCE/io.github.linuxdefender.linuxdefender.service.desktop" \
        "$dolphin_target/io.github.linuxdefender.linuxdefender.service.desktop" "$dolphin_target" yes
    install_rewritten "$SOURCE/io.github.linuxdefender.linuxdefender-virustotal.desktop" \
        "$dolphin_target/io.github.linuxdefender.linuxdefender-virustotal.desktop" "$dolphin_target" yes
fi

if wanted nemo; then
    for action in "$SOURCE"/*.nemo_action; do
        install_rewritten "$action" "$DATA/nemo/actions/$(basename "$action")" "$DATA/nemo/actions"
    done
fi

if wanted thunar; then
    install_rewritten "$SOURCE/io.github.linuxdefender.linuxdefender.thunar-scan.desktop" \
        "$DATA/Thunar/sendto/io.github.linuxdefender.linuxdefender.thunar-scan.desktop" "$DATA/Thunar/sendto"
    install_rewritten "$SOURCE/io.github.linuxdefender.linuxdefender.thunar-virustotal.desktop" \
        "$DATA/Thunar/sendto/io.github.linuxdefender.linuxdefender.thunar-virustotal.desktop" "$DATA/Thunar/sendto"
fi

if wanted nautilus; then
    install_nautilus_script "$SOURCE/linux-defender-scan-nautilus.sh" \
        "$DATA/nautilus/scripts/Scan with Linux Defender" "$DATA/nautilus/scripts"
    install_nautilus_script "$SOURCE/linux-defender-virustotal-nautilus.sh" \
        "$DATA/nautilus/scripts/Scan with VirusTotal" "$DATA/nautilus/scripts"
fi

echo "[INFO] Installed ${#INSTALLED[@]} source-checkout integration file(s)."
echo "[INFO] Restart your file manager if the actions do not appear immediately."
echo "[INFO] Remove them later with: $0 --remove"
