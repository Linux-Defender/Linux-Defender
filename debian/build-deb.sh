#!/usr/bin/env bash
# Build the native Linux Defender Debian packages.
# Usage: ./debian/build-deb.sh [OUTPUT_DIR]

set -euo pipefail

umask 022

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Reproducible archives: use the packed commit's timestamp unless the caller
# supplies one explicitly.
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "${PROJECT_ROOT:-.}" log -1 --format=%ct 2>/dev/null || echo 0)}"
PACKAGE_NAME="linux-defender"
BUILD_DIR=""

log_info() { printf '[INFO] %s\n' "$1"; }
log_error() { printf '[ERROR] %s\n' "$1" >&2; }

show_help() {
    cat <<'EOF'
Usage: ./debian/build-deb.sh [OUTPUT_DIR]

Builds matching architecture-specific Linux Defender and privileged-helper Debian
packages. OUTPUT_DIR defaults to the project root.

Set LINUX_DEFENDER_ARTIFACT_DIR to an existing release-artifact directory containing
linux-defender, linux-defender-scheduled-scan, and linux-defender-apply-preferences to
package prebuilt native binaries without invoking Bun or Cargo.
EOF
}

if [ "$#" -gt 1 ]; then
    log_error "Expected at most one output directory."
    exit 2
fi
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
    show_help
    exit 0
fi

RAW_OUTPUT_DIR="${1:-$PROJECT_ROOT}"
mkdir -p "$RAW_OUTPUT_DIR"
OUTPUT_DIR="$(cd "$RAW_OUTPUT_DIR" && pwd)"
ARCHITECTURE="$(dpkg --print-architecture)"

extract_version() {
    local cargo_toml="$PROJECT_ROOT/Cargo.toml"
    if [ ! -f "$cargo_toml" ]; then
        log_error "Cargo.toml not found: $cargo_toml"
        return 1
    fi

    VERSION="$(grep -E '^version[[:space:]]*=' "$cargo_toml" | head -n 1)"
    VERSION="${VERSION#*=}"
    VERSION="${VERSION//[[:space:]]/}"
    VERSION="${VERSION#\"}"
    VERSION="${VERSION%\"}"
    VERSION="${VERSION#\'}"
    VERSION="${VERSION%\'}"
    if [ -z "$VERSION" ]; then
        log_error "Could not extract a workspace version from Cargo.toml"
        return 1
    fi

    DEB_FILENAME="${PACKAGE_NAME}_${VERSION}_${ARCHITECTURE}.deb"
}

check_prerequisites() {
    local command
    for command in dpkg-deb msgfmt; do
        if ! command -v "$command" >/dev/null 2>&1; then
            log_error "Required command not found: $command"
            return 1
        fi
    done

    if [ -z "${LINUX_DEFENDER_ARTIFACT_DIR:-}" ]; then
        for command in bun cargo; do
            if ! command -v "$command" >/dev/null 2>&1; then
                log_error "Required command not found: $command"
                return 1
            fi
        done
    fi
}

artifact_dir() {
    local target_root
    if [ -n "${CARGO_TARGET_DIR:-}" ]; then
        case "$CARGO_TARGET_DIR" in
            /*) target_root="$CARGO_TARGET_DIR" ;;
            *) target_root="$PROJECT_ROOT/$CARGO_TARGET_DIR" ;;
        esac
    else
        target_root="$PROJECT_ROOT/target"
    fi

    if [ -n "${CARGO_BUILD_TARGET:-}" ]; then
        printf '%s/%s/release' "$target_root" "$CARGO_BUILD_TARGET"
    else
        printf '%s/release' "$target_root"
    fi
}

verify_elf_architecture() {
    local binary="$1"
    local machine
    if ! command -v readelf >/dev/null 2>&1; then
        log_error "readelf is required to verify packaged binary architecture"
        return 1
    fi
    if ! machine="$(LC_ALL=C readelf -h "$binary" 2>/dev/null | awk '/Machine:/{print $NF}')"; then
        log_error "readelf could not inspect binary: $binary"
        return 1
    fi
    case "$ARCHITECTURE" in
        amd64) [ "$machine" = "X86-64" ] || [ "$machine" = "Advanced Micro Devices X86-64" ] ;;
        arm64) [ "$machine" = "AArch64" ] ;;
        *) log_error "unsupported Debian architecture: $ARCHITECTURE"; return 1 ;;
    esac || {
        log_error "binary architecture does not match $ARCHITECTURE: $binary ($machine)"
        return 1
    }
}

verify_artifacts() {
    local artifact
    for artifact in linux-defender linux-defender-scheduled-scan linux-defender-apply-preferences; do
        if [ ! -x "$ARTIFACT_DIR/$artifact" ]; then
            log_error "Expected compiled artifact is missing or not executable: $ARTIFACT_DIR/$artifact"
            return 1
        fi
        verify_elf_architecture "$ARTIFACT_DIR/$artifact" || return 1
    done
}

build_artifacts() {
    if [ -n "${LINUX_DEFENDER_ARTIFACT_DIR:-}" ]; then
        ARTIFACT_DIR="${LINUX_DEFENDER_ARTIFACT_DIR%/}"
        log_info "Using prebuilt native artifacts from $ARTIFACT_DIR"
        verify_artifacts
        return
    fi

    if [ ! -f "$PROJECT_ROOT/desktop/package.json" ]; then
        log_error "Tauri frontend manifest not found: desktop/package.json"
        return 1
    fi

    log_info "Installing locked Bun dependencies and building the frontend"
    ( cd "$PROJECT_ROOT/desktop" && bun install --frozen-lockfile )
    ( cd "$PROJECT_ROOT/desktop" && bun run build )

    log_info "Building release Rust binaries"
    (
        cd "$PROJECT_ROOT"
        cargo build --manifest-path "$PROJECT_ROOT/Cargo.toml" --release --locked \
            --features host-power-off --package linux-defender --bin linux-defender
        cargo build --manifest-path "$PROJECT_ROOT/Cargo.toml" --release --locked \
            --package linux-defender-core --bin linux-defender-scheduled-scan --bin linux-defender-apply-preferences
    )

    ARTIFACT_DIR="$(artifact_dir)"
    verify_artifacts
}

create_package_structure() {
    BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/linux-defender-deb.XXXXXX")"
    chmod 0755 "$BUILD_DIR"
    trap cleanup EXIT
    install -d -m 0755 \
        "$BUILD_DIR/DEBIAN" \
        "$BUILD_DIR/usr/bin" \
        "$BUILD_DIR/usr/share/applications" \
        "$BUILD_DIR/usr/share/icons/hicolor/scalable/apps" \
        "$BUILD_DIR/usr/share/icons/hicolor/128x128/apps" \
        "$BUILD_DIR/usr/share/metainfo" \
        "$BUILD_DIR/usr/share/nemo/actions" \
        "$BUILD_DIR/usr/share/kio/servicemenus" \
        "$BUILD_DIR/usr/share/kservices5/ServiceMenus" \
        "$BUILD_DIR/usr/share/linux-defender/integrations" \
        "$BUILD_DIR/usr/share/linux-defender"
}

cleanup() {
    if [ -n "$BUILD_DIR" ] && [ -d "$BUILD_DIR" ]; then
        rm -rf "$BUILD_DIR"
    fi
}

stage_native_binaries() {
    install -m 0755 "$ARTIFACT_DIR/linux-defender" "$BUILD_DIR/usr/bin/linux-defender"
    install -m 0755 "$ARTIFACT_DIR/linux-defender-scheduled-scan" \
        "$BUILD_DIR/usr/bin/linux-defender-scheduled-scan"
}

# Prints the language code on one manifest line, or nothing for a blank or
# comment line. Anything that is not a single code such as "de", "pt_BR" or
# "sr@latin" fails, the same format scripts/check-translations.sh and build.rs
# accept: "e t" (also with a no-break space) is never read as "et".
manifest_code() {
    local LC_ALL=C
    local line="${2%%#*}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    if [ -n "$line" ] && ! [[ "$line" =~ ^[A-Za-z]{2,3}(_[A-Za-z0-9]+)?(@[A-Za-z0-9]+)?$ ]]; then
        log_error "$1: not a language code: '$line'"
        return 1
    fi
    printf '%s' "$line"
}

stage_locales() {
    local language source destination
    local po_dir="$PROJECT_ROOT/po"
    local linguas="$po_dir/LINGUAS"
    local drafts=" "

    if [ ! -f "$linguas" ]; then
        log_error "Locale manifest not found: $linguas"
        return 1
    fi

    # English is the source language: po/en.po always ships and LINGUAS lists
    # only the translations.
    # A code in po/DRAFT_LINGUAS is tracked by Weblate but does not ship yet.
    if [ -f "$po_dir/DRAFT_LINGUAS" ]; then
        while IFS= read -r language || [ -n "$language" ]; do
            language="$(manifest_code "$po_dir/DRAFT_LINGUAS" "$language")" || return 1
            [ -n "$language" ] && drafts+="$language "
        done < "$po_dir/DRAFT_LINGUAS"
    fi

    local manifest
    if ! manifest="$(cat "$linguas")"; then
        log_error "Locale manifest could not be read: $linguas"
        return 1
    fi

    while IFS= read -r language || [ -n "$language" ]; do
        language="$(manifest_code "$linguas" "$language")" || return 1
        [ -z "$language" ] && continue
        [[ "$drafts" == *" $language "* ]] && continue
        source="$po_dir/$language.po"
        destination="$BUILD_DIR/usr/share/locale/$language/LC_MESSAGES"
        if [[ ! "$language" =~ ^[A-Za-z][A-Za-z0-9_@-]*$ ]]; then
            log_error "Invalid locale name in LINGUAS: $language"
            return 1
        fi
        if [ ! -f "$source" ]; then
            log_error "Locale listed in LINGUAS is missing: $source"
            return 1
        fi
        install -d -m 0755 "$destination"
        msgfmt --output-file="$destination/linux-defender.mo" "$source"
        chmod 0644 "$destination/linux-defender.mo"
    done <<< "en
$manifest"
}

stage_required_file() {
    local source="$1"
    local destination="$2"
    local mode="$3"
    if [ ! -f "$source" ]; then
        log_error "Required package asset is missing: $source"
        return 1
    fi
    install -m "$mode" "$source" "$destination"
}

stage_desktop_assets() {
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender.desktop" \
        "$BUILD_DIR/usr/share/applications/io.github.linux_defender.linux-defender.desktop" 0644
    stage_required_file "$PROJECT_ROOT/icons/io.github.linux_defender.linux-defender.svg" \
        "$BUILD_DIR/usr/share/icons/hicolor/scalable/apps/io.github.linux_defender.linux-defender.svg" 0644
    stage_required_file "$PROJECT_ROOT/icons/io.github.linux_defender.linux-defender.png" \
        "$BUILD_DIR/usr/share/icons/hicolor/128x128/apps/io.github.linux_defender.linux-defender.png" 0644
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender.metainfo.xml" \
        "$BUILD_DIR/usr/share/metainfo/io.github.linux_defender.linux-defender.metainfo.xml" 0644

    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender.nemo_action" \
        "$BUILD_DIR/usr/share/nemo/actions/io.github.linux_defender.linux-defender.nemo_action" 0644
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender-virustotal.nemo_action" \
        "$BUILD_DIR/usr/share/nemo/actions/io.github.linux_defender.linux-defender-virustotal.nemo_action" 0644
    # All eight native launcher assets ship together so every native format
    # offers the same Nautilus, Nemo, Dolphin, and Thunar actions.
    cp -a "$PROJECT_ROOT/assets/integrations-native/." \
        "$BUILD_DIR/usr/share/linux-defender/integrations/"
    find "$BUILD_DIR/usr/share/linux-defender/integrations" -type f -name '*.sh' -exec chmod 0755 '{}' +

    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender.service.desktop" \
        "$BUILD_DIR/usr/share/kio/servicemenus/io.github.linux_defender.linux-defender.service.desktop" 0644
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender.service.desktop" \
        "$BUILD_DIR/usr/share/kservices5/ServiceMenus/io.github.linux_defender.linux-defender.service.desktop" 0644
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender-virustotal.desktop" \
        "$BUILD_DIR/usr/share/kio/servicemenus/io.github.linux_defender.linux-defender-virustotal.desktop" 0644
    stage_required_file "$PROJECT_ROOT/data/io.github.linux_defender.linux-defender-virustotal.desktop" \
        "$BUILD_DIR/usr/share/kservices5/ServiceMenus/io.github.linux_defender.linux-defender-virustotal.desktop" 0644
    # Debian Policy 12.3: the package copyright file must be installed. The
    # signing key is compiled into the binary, so no runtime copy is staged.
    install -d -m 0755 "$BUILD_DIR/usr/share/doc/linux-defender"
    stage_required_file "$PROJECT_ROOT/LICENSE" \
        "$BUILD_DIR/usr/share/doc/linux-defender/copyright" 0644
}

stage_control_files() {
    sed -e "s/VERSION/$VERSION/g" -e "s/ARCHITECTURE/$ARCHITECTURE/g" \
        "$SCRIPT_DIR/DEBIAN/control" > "$BUILD_DIR/DEBIAN/control"
    chmod 0644 "$BUILD_DIR/DEBIAN/control"

    local script
    for script in postinst prerm postrm; do
        if [ -f "$SCRIPT_DIR/DEBIAN/$script" ]; then
            install -m 0755 "$SCRIPT_DIR/DEBIAN/$script" "$BUILD_DIR/DEBIAN/$script"
        fi
    done
}

build_package() {
    local output="$OUTPUT_DIR/$DEB_FILENAME"
    rm -f "$output"
    # dpkg-sig 0.13 rejects the default zstd members; package both archives as xz.
    dpkg-deb --root-owner-group --uniform-compression -Zxz --build "$BUILD_DIR" "$output"
    log_info "Built $output"
}

main() {
    extract_version
    check_prerequisites
    build_artifacts
    create_package_structure
    stage_native_binaries
    stage_locales
    stage_desktop_assets
    stage_control_files
    build_package

    log_info "Building matching privileged helper package"
    LINUX_DEFENDER_ARTIFACT_DIR="$ARTIFACT_DIR" "$SCRIPT_DIR/build-privileged-helper-deb.sh" "$OUTPUT_DIR"
}

main
