#!/usr/bin/env bash
# Read-only host ClamAV report for every supported distro and package format.
# Shows installed engine versions, what the distro repository offers, daemon
# state and signature-database health. No sudo, downloads or package changes.
# Works on native installs, Flatpak/Snap hosts and AppImage systems: it only
# inspects whatever host tools are visible from the current environment.
set -uo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

echo "== Installed host tools =="
for tool in clamscan clamdscan clamd freshclam clamonacc sigtool clamsubmit clamconf clamdtop; do
    if command -v "$tool" >/dev/null 2>&1; then
        case "$tool" in
            clamonacc)
                # clamonacc initializes fanotify before handling --version, so
                # read its help banner instead of failing unprivileged.
                version="$("$tool" --help 2>&1 | awk 'NF {print; exit}')"
                ;;
            clamsubmit)
                # clamsubmit accepts -v; --version is an error.
                version="$("$tool" -v 2>&1 | head -n 1)"
                ;;
            *)
                version="$("$tool" --version 2>&1 | head -n 1)"
                ;;
        esac
        printf '%-10s %s\n' "$tool" "$version"
    else
        printf '%-10s not visible here (sandbox or not installed)\n' "$tool"
    fi
done

echo "== Repository version =="
installed=""
available=""
export LC_ALL=C
if command -v pacman >/dev/null 2>&1; then
    installed="$(pacman -Q clamav 2>/dev/null | awk '{print $2}')"
    available="$(pacman -Si clamav 2>/dev/null | awk -F': ' '/^Version/{print $2; exit}')"
elif command -v apt-cache >/dev/null 2>&1 && command -v dpkg-query >/dev/null 2>&1; then
    installed="$(dpkg-query -W -f='${Version}' clamav 2>/dev/null || true)"
    available="$(apt-cache policy clamav 2>/dev/null | awk '/Candidate:/{print $2; exit}')"
elif command -v dnf >/dev/null 2>&1; then
    installed="$(rpm -q --qf '%{VERSION}-%{RELEASE}' clamav 2>/dev/null || true)"
    available="$(dnf -q list --available clamav 2>/dev/null | awk 'NR>1 && $1 ~ /^clamav\./ {print $2; exit}')"
elif command -v zypper >/dev/null 2>&1; then
    installed="$(rpm -q --qf '%{VERSION}-%{RELEASE}' clamav 2>/dev/null || true)"
    available="$(zypper -q info clamav 2>/dev/null | awk -F': ' '/^Version/{print $2; exit}')"
else
    echo "unknown package manager (source build, container, or unsupported distro)"
fi
if [ -n "$installed" ] || [ -n "$available" ]; then
    printf 'installed=%s available=%s\n' "${installed:-unknown}" "${available:-unknown}"
    if [ -n "$installed" ] && [ -n "$available" ] && [ "$installed" != "$available" ]; then
        newer=""
        compared=""
        if command -v vercmp >/dev/null 2>&1; then
            compared="yes"
            vercmp "$available" "$installed" >/dev/null 2>&1 && return_code=$? || return_code=$?
            [ "$return_code" -eq 1 ] && newer="yes"
        elif command -v dpkg >/dev/null 2>&1 && dpkg --compare-versions "$available" gt "$installed" 2>/dev/null; then
            compared="yes"
            newer="yes"
        elif printf '%s\n%s\n' "$installed" "$available" | sort -V -C 2>/dev/null; then
            compared="yes"
            [ "$installed" != "$available" ] && newer="yes"
        fi
        if [ -n "$newer" ]; then
            echo "Upgrade available from the distribution repository."
        elif [ -n "$compared" ]; then
            echo "Repository version is not newer than installed."
        else
            echo "Versions differ (native comparison unavailable); check your package manager."
        fi
    elif [ -n "$available" ]; then
        echo "No repository upgrade detected."
    else
        echo "Repository version unknown; cannot determine upgrade."
    fi
fi

echo "== Daemon =="
daemon_active=""
if command -v systemctl >/dev/null 2>&1; then
    for unit in clamav-daemon clamd@scan clamd; do
        if [ "$(systemctl is-active "$unit" 2>/dev/null)" = "active" ]; then
            daemon_active="$unit"
            break
        fi
    done
fi
if [ -n "$daemon_active" ]; then
    printf 'active daemon unit: %s\n' "$daemon_active"
else
    echo "no active daemon unit found (daemon scans may be unavailable)"
fi

echo "== On-access scanner =="
onaccess_state="not active"
if command -v systemctl >/dev/null 2>&1; then
    for unit in clamav-clamonacc clamonacc; do
        if [ "$(systemctl is-active "$unit" 2>/dev/null)" = "active" ]; then
            onaccess_state="active ($unit)"
            break
        elif [ "$(systemctl is-enabled "$unit" 2>/dev/null)" = "enabled" ] && [ "$onaccess_state" = "not active" ]; then
            onaccess_state="enabled but inactive ($unit)"
        fi
    done
fi
if command -v pgrep >/dev/null 2>&1 && pgrep -x clamonacc >/dev/null 2>&1; then
    onaccess_state="running process (clamonacc)"
fi
printf 'clamonacc: %s\n' "$onaccess_state"

echo "== Signatures =="
if [ -x scripts/check-signatures.py ]; then
    python3 scripts/check-signatures.py 2>&1 | tail -n 1
fi

echo "Official downloads: https://www.clamav.net/downloads"
echo "Linux Defender never installs or bundles the engine or signatures; a human applies distro upgrades."
