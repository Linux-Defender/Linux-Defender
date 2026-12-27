#!/usr/bin/env bash
# Build the native-architecture (x86_64 or aarch64) Linux Defender AppImage
# from the Rust/Tauri workspace. ClamAV and its signature database remain
# host-owned integrations.
set -euo pipefail


readonly APP_ID="io.github.linux_defender.linux-defender"
readonly SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
readonly PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
readonly HOST_ARCH="$(uname -m)"

# Reproducible archives: use the packed commit's timestamp unless the caller
# supplies one explicitly.
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "${PROJECT_ROOT:-.}" log -1 --format=%ct 2>/dev/null || echo 0)}"
readonly BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/ld-appimage.XXXXXX")"
readonly APPDIR="$BUILD_DIR/Linux-Defender.AppDir"
readonly TAURI_CONFIG="$PROJECT_ROOT/desktop/src-tauri/tauri.conf.json"
readonly RELEASE_DIR="$PROJECT_ROOT/target/release"
# Always remove the extracted AppDir, including on an early die().
trap 'rm -rf "$BUILD_DIR"' EXIT

log() {
    printf '[appimage] %s\n' "$*"
}

die() {
    printf '[appimage] error: %s\n' "$*" >&2
    exit 1
}

show_help() {
    cat <<'EOF'
Usage: ./appimage/build-appimage.sh [--help]

Builds the Linux Defender AppImage for the host architecture (x86_64 or
aarch64) with the Tauri bundler; there is no cross-compilation. Build on the
oldest supported Linux baseline (Ubuntu 22.04-compatible) so bundled
WebKitGTK/GTK libraries retain that compatibility floor.

Required host tools: cargo, bun, appimagetool and pkg-config.

APPIMAGE_RUNTIME may name a type 2 runtime file to embed. Without it,
appimagetool downloads its current default runtime. CI passes a pinned one.

UPDATE_INFORMATION may contain AppImageUpdate metadata, for example:
  gh-releases-zsync|Linux-Defender|Linux-Defender|latest|Linux-Defender-*-ARCH.AppImage.zsync
where ARCH is the host architecture, so updates never cross architectures.

Output: Linux-Defender-VERSION-ARCH.AppImage (and a .zsync sidecar when update
information is supplied). The release workflow signs those artifacts after
this script returns; this script never handles private keys.
EOF
}

case "${1:-}" in
    "") ;;
    --help|-h) show_help; exit 0 ;;
    *) die "unknown option: $1" ;;
esac

require_command() {
    command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"
}

require_file() {
    [ -f "$1" ] || die "required file not found: $1"
}

workspace_version() {
    local version
    version="$(awk -F '"' '/^[[:space:]]*version[[:space:]]*=[[:space:]]*"[0-9]/{print $2; exit}' "$PROJECT_ROOT/Cargo.toml")"
    [ -n "$version" ] || die "could not read a package version from Cargo.toml"
    printf '%s\n' "$version"
}

check_prerequisites() {
    case "$HOST_ARCH" in
        x86_64|aarch64) ;;
        *) die "unsupported architecture: $HOST_ARCH (expected x86_64 or aarch64)" ;;
    esac
    require_file "$PROJECT_ROOT/Cargo.toml"
    require_file "$PROJECT_ROOT/Cargo.lock"
    require_file "$PROJECT_ROOT/desktop/package.json"
    require_file "$PROJECT_ROOT/desktop/bun.lock"
    require_file "$TAURI_CONFIG"
    require_command cargo
    require_command bun
    require_command pkg-config

    if ! pkg-config --exists webkit2gtk-4.1; then
        die "WebKitGTK 4.1 development files are required by Tauri 2 (webkit2gtk-4.1); webkit2gtk-4.0 is not sufficient"
    fi
    pkg-config --exists gtk+-3.0 || die "GTK3 development files are required by Tauri on Linux"
}

appimagetool_path() {
    local tool="${APPIMAGETOOL:-appimagetool}"
    if [ -x "$tool" ]; then
        printf '%s\n' "$tool"
        return
    fi
    command -v "$tool" >/dev/null 2>&1 || die "appimagetool is required (set APPIMAGETOOL to an explicit executable if needed)"
    command -v "$tool"
}

clean_build_environment() {
    # An activated Python/AppImage/GTK environment must not affect Cargo, Bun,
    # Tauri's dependency collection, or the eventual packaged launcher.
    unset PYTHONHOME PYTHONPATH PYTHONSTARTUP PYTHONUSERBASE
    unset VIRTUAL_ENV CONDA_PREFIX CONDA_DEFAULT_ENV
    unset GTK_PATH GTK_DATA_PREFIX GTK_EXE_PREFIX GTK_THEME GI_TYPELIB_PATH
    unset GDK_PIXBUF_MODULE_FILE GDK_PIXBUF_MODULEDIR GSETTINGS_SCHEMA_DIR
    unset LD_LIBRARY_PATH LD_PRELOAD
    # linuxdeploy's AppImage plugin tests whether these metadata variables
    # exist, not whether they contain metadata.  Do not let a CI expression
    # that resolves to an empty string become an invalid `appimagetool -u ""`.
    if [ -z "${UPDATE_INFORMATION:-}" ]; then
        unset UPDATE_INFORMATION
    fi
    if [ -z "${LDAI_UPDATE_INFORMATION:-}" ]; then
        unset LDAI_UPDATE_INFORMATION
    fi
}

# Tauri downloads linuxdeploy and the AppImage runtime while bundling. A
# transient 5xx or a dropped connection once failed an aarch64 build with no
# code change, so retry only those, and let a real compile or packaging error
# fail on the first attempt.
run_tauri_bundle() {
    local attempt=1 status output
    output="$(mktemp)"
    while :; do
        if (cd "$PROJECT_ROOT/desktop" && \
            bun run tauri build --verbose --features host-power-off --config "$TAURI_CONFIG" --bundles appimage) >"$output" 2>&1; then
            rm -f "$output"
            return 0
        else
            # Capture the failed command's status inside the else branch. An
            # `if` with no taken branch exits 0, so `status=$?` after `fi`
            # reported success and hid a failed build behind stale artifacts.
            status=$?
        fi
        cat "$output" >&2
        if [ "$attempt" -ge 3 ] || ! grep -Eqi 'http status: 5[0-9][0-9]|timed out|connection reset|temporary failure|Could not resolve|network is unreachable' "$output"; then
            rm -f "$output"
            return "$status"
        fi
        rm -f "$output"
        log "Bundler tool download failed (attempt $attempt); retrying in 15s"
        attempt=$((attempt + 1))
        sleep 15
    done
}

build_tauri_bundle() {
    clean_build_environment
    rm -rf "$BUILD_DIR"
    # These are first-class Rust command binaries, not Tauri sidecars.
    (cd "$PROJECT_ROOT" && \
        cargo build --locked --release -p linux-defender-core \
            --bin linux-defender-scheduled-scan --bin linux-defender-apply-preferences)
    # Install the locked frontend toolchain so this builder works from a clean
    # checkout and `bun run tauri` resolves the project-local CLI.
    log "Installing locked Bun dependencies"
    (cd "$PROJECT_ROOT/desktop" && bun install --frozen-lockfile)
    # Keep linuxdeploy diagnostics visible: Tauri otherwise suppresses its
    # stderr at the default error log level, turning packaging failures into
    # an unactionable generic error.
    run_tauri_bundle
    [ -x "$RELEASE_DIR/linux-defender" ] || die "Tauri did not produce target/release/linux-defender"
    [ -x "$RELEASE_DIR/linux-defender-scheduled-scan" ] || die "scheduled scan helper was not built"
    [ -x "$RELEASE_DIR/linux-defender-apply-preferences" ] || die "privileged helper was not built"
}

find_tauri_appimage() {
    local -a images
    shopt -s nullglob
    images=("$RELEASE_DIR"/bundle/appimage/*.AppImage)
    shopt -u nullglob
    [ "${#images[@]}" -eq 1 ] || die "expected exactly one Tauri AppImage under target/release/bundle/appimage"
    printf '%s\n' "${images[0]}"
}

extract_tauri_appdir() {
    local image="$1"
    mkdir -p "$BUILD_DIR"
    (
        cd "$BUILD_DIR"
        "$image" --appimage-extract >/dev/null
        mv squashfs-root "$(basename "$APPDIR")"
    )
    [ -x "$APPDIR/usr/bin/linux-defender" ] || die "Tauri AppImage lacks /usr/bin/linux-defender"
}

install_packaging_assets() {
    # AppImage launches the native `linux-defender` command, so stage native
    # launcher actions (Flatpak's `flatpak run ...` variants belong only to the
    # Flatpak package).
    local assets="$PROJECT_ROOT/assets/integrations-native"
    local destination="$APPDIR/usr/share/linux-defender/integrations"

    [ -d "$assets" ] || die "integration assets missing: $assets"
    # First-class helpers are explicitly staged rather than Tauri externalBin
    # sidecars, preserving their canonical command names and trust boundary.
    install -Dm755 "$RELEASE_DIR/linux-defender-scheduled-scan" "$APPDIR/usr/bin/linux-defender-scheduled-scan"
    install -Dm755 "$RELEASE_DIR/linux-defender-apply-preferences" "$APPDIR/usr/bin/linux-defender-apply-preferences"

    mkdir -p "$destination"
    cp -a "$assets/." "$destination/"
    # Tauri names its generated desktop file and icons after the product name,
    # so remove whatever it wrote before installing the canonical ID in both
    # locations expected by AppImage desktop integration.
    # Include symlinks: Tauri leaves a root product-name desktop symlink that
    # points into usr/share/applications. If that target is removed, the
    # AppImage runtime finds the dangling symlink, fopen() returns NULL, and
    # the runtime crashes in getdelim() before AppRun starts.
    find "$APPDIR" -maxdepth 1 \( -type f -o -type l \) -name '*.desktop' -delete
    find "$APPDIR/usr/share/applications" -maxdepth 1 -type f \
        -name '*.desktop' ! -name "$APP_ID.desktop" -delete
    find "$APPDIR/usr/share/icons" -type f \
        \( -name '*.png' -o -name '*.svg' \) ! -name "$APP_ID.png" ! -name "$APP_ID.svg" -delete
    install -Dm644 "$PROJECT_ROOT/data/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
    install -Dm644 "$PROJECT_ROOT/data/$APP_ID.desktop" "$APPDIR/usr/share/applications/$APP_ID.desktop"
    # appimagetool associates root desktop files with an .appdata.xml file;
    # the same canonical AppStream metadata is installed system-wide below.
    install -Dm644 "$PROJECT_ROOT/data/$APP_ID.metainfo.xml" "$APPDIR/$APP_ID.appdata.xml"
    install -Dm644 "$PROJECT_ROOT/data/$APP_ID.metainfo.xml" "$APPDIR/usr/share/metainfo/$APP_ID.metainfo.xml"
    install -Dm644 "$PROJECT_ROOT/LICENSE" "$APPDIR/usr/share/doc/linux-defender/copyright"
    # Replace Tauri's generated root icon artifacts; appimagetool resolves the
    # canonical desktop Icon from the AppDir root and uses .DirIcon for
    # file-manager integration.
    rm -f "$APPDIR/.DirIcon"
    find "$APPDIR" -maxdepth 1 -type f \( -name '*.png' -o -name '*.svg' \) -delete
    install -Dm644 "$PROJECT_ROOT/icons/$APP_ID.png" "$APPDIR/$APP_ID.png"
    ln -s "$APP_ID.png" "$APPDIR/.DirIcon"
    install -Dm644 "$PROJECT_ROOT/icons/$APP_ID.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"
    install -Dm644 "$PROJECT_ROOT/icons/$APP_ID.png" "$APPDIR/usr/share/icons/hicolor/128x128/apps/$APP_ID.png"
}

verify_bundled_gui_runtime() {
    # The bundle must carry its GTK/WebKitGTK runtime instead of binding to a
    # potentially newer host library after a baseline-compatible build.
    if ! find "$APPDIR/usr/lib" -type f -name 'libwebkit2gtk-*.so*' -print -quit | grep -q .; then
        die "Tauri AppImage did not bundle WebKitGTK"
    fi
    if ! find "$APPDIR/usr/lib" -type f -name 'libgtk-3.so*' -print -quit | grep -q .; then
        die "Tauri AppImage did not bundle GTK 3"
    fi
}

write_clean_apprun() {
    # Preserve linuxdeploy's AppRun, which configures the bundled GTK/WebKit
    # runtime before it starts AppRun.wrapped. Cleaning the environment alone
    # would otherwise make the AppImage depend on host runtime paths.
    mv "$APPDIR/AppRun" "$APPDIR/AppRun.tauri"
    cat >"$APPDIR/AppRun" <<'EOF'
#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# AppRun.wrapped changes into the AppDir; the application restores this
# directory at startup so relative CLI paths resolve against where the user
# ran it.
LINUX_DEFENDER_LAUNCH_CWD=$PWD
export LINUX_DEFENDER_LAUNCH_CWD
unset PYTHONHOME PYTHONPATH PYTHONSTARTUP PYTHONUSERBASE
unset VIRTUAL_ENV CONDA_PREFIX CONDA_DEFAULT_ENV
unset GTK_PATH GTK_DATA_PREFIX GTK_EXE_PREFIX GTK_THEME GI_TYPELIB_PATH
unset GDK_PIXBUF_MODULE_FILE GDK_PIXBUF_MODULEDIR GSETTINGS_SCHEMA_DIR
unset LD_LIBRARY_PATH LD_PRELOAD
# The AppImage runtime already exports APPIMAGE as the persistent image path.
# Keep it: overwriting it with this mounted AppRun path makes scheduled units
# and file-manager actions point at a temporary /tmp mount that disappears.
# Only fall back to ARGV0/AppRun when the image was run or extracted without
# that environment, so actions still work from a terminal or launcher.
if [ -z "${APPIMAGE:-}" ] && [ -n "${ARGV0:-}" ]; then
  case "$ARGV0" in
    /*) APPIMAGE="$ARGV0" ;;
  esac
fi
if [ -z "${APPIMAGE:-}" ]; then
  APPIMAGE="$HERE/$(basename -- "$0")"
fi
export APPIMAGE
exec "$HERE/AppRun.tauri" "$@"
EOF
    chmod 0755 "$APPDIR/AppRun"
}

normalize_appdir_permissions() {
    # Extracted Tauri AppDirs recreate owner-only directories. World-readable,
    # non-writable modes keep loop mounts (firejail, catalog tests) usable.
    chmod -R u+rwX,go+rX,go-w "$APPDIR"
}

check_appimage_permissions() {
    local image="$1" offset closed
    command -v unsquashfs >/dev/null 2>&1 || {
        log "unsquashfs not found; skipping squashfs permission check"
        return 0
    }
    offset="$("$image" --appimage-offset)"
    closed="$(unsquashfs -o "$offset" -lln "$image" | awk '
        $1 !~ /^l/ && (substr($1, 2, 1) != "r" || substr($1, 5, 1) != "r" || substr($1, 8, 1) != "r" ||
            ($1 ~ /^d/ && (substr($1, 4, 1) != "x" || substr($1, 7, 1) != "x" || substr($1, 10, 1) != "x"))) {print}')"
    [ -z "$closed" ] || die "AppImage contains entries not readable by all users:
$closed"
}

create_appimage() {
    local version="$1"
    local appimagetool="$2"
    local output="$PROJECT_ROOT/Linux-Defender-${version}-${HOST_ARCH}.AppImage"
    local -a args=(--appimage-extract-and-run)

    rm -f "$output" "$output.zsync"
    if [ -n "${APPIMAGE_RUNTIME:-}" ]; then
        require_file "$APPIMAGE_RUNTIME"
        args+=(--runtime-file "$APPIMAGE_RUNTIME")
    fi
    if [ -n "${UPDATE_INFORMATION:-}" ]; then
        args+=(-u "$UPDATE_INFORMATION")
    fi
    ARCH="$HOST_ARCH" "$appimagetool" "${args[@]}" "$APPDIR" "$output"
    [ -f "$output" ] || die "appimagetool did not produce $output"
    chmod 0755 "$output"
    check_appimage_permissions "$output"
    if [ -n "${UPDATE_INFORMATION:-}" ] && [ ! -f "$output.zsync" ]; then
        die "UPDATE_INFORMATION was supplied but no zsync sidecar was generated"
    fi
    log "created $(basename "$output")"
}

main() {
    local version appimagetool tauri_image
    check_prerequisites
    version="$(workspace_version)"
    build_tauri_bundle
    tauri_image="$(find_tauri_appimage)"
    extract_tauri_appdir "$tauri_image"
    install_packaging_assets
    verify_bundled_gui_runtime
    write_clean_apprun
    normalize_appdir_permissions
    appimagetool="$(appimagetool_path)"
    create_appimage "$version" "$appimagetool"
}

main
