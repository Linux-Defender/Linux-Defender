#!/usr/bin/env bash
# Capture the REAL Linux Defender Tauri/WebKitGTK window for visual inspection.
#
# The browser visual harness (desktop/visual-harness.html) renders the same React
# components in Chromium, but native form controls and WebKitGTK rendering can
# differ. This script captures the actual desktop window so an agent or human
# can read the PNG and see what users really see.
#
# Usage:
#   bash scripts/capture-app-window.sh [out.png]              # window already open
#   bash scripts/capture-app-window.sh [out.png] --launch     # open it, capture it, close it
#   bash scripts/capture-app-window.sh [out.png] --xvfb       # no display: run under Xvfb
#   bash scripts/capture-app-window.sh [out.png] --launch --xvfb --wait=30
#   bash scripts/capture-app-window.sh [out.png] --wait=20    # wait longer for the window
#
# The original two-step way still works, and is the shortest:
#   bun run --cwd desktop tauri dev          # in another terminal
#   bash scripts/capture-app-window.sh [out.png]
#   # Then: read <out.png> with your image-capable tool.
#
# Works with any Linux Defender build (native, AppImage, Flatpak, Snap, RPM):
# it captures a window, not a package. Supports KDE/Wayland (Spectacle),
# GNOME (gnome-screenshot), wlroots/Sway/Hyprland (grim), and X11
# (ImageMagick import / scrot / ffmpeg), with graceful failure if none exists.
#
# Focus the Linux Defender window first when you use --active-window or
# --allow-screen, which read the focused window or the whole screen. The
# default title lookup needs no focus (Wayland clients cannot be focused with
# xdotool), so an open window is enough.
#
# The window is found by title (xdotool), which covers X11 and Wayland sessions
# through XWayland: no focus needed, and only that window is read. A stale id
# from a dead process is rejected, and the captured file is checked against the
# window's real geometry - a whole-screen fallback would photograph the rest of
# the desktop, so it is opt-in:
#
#   --active-window  native-Wayland client: read the focused window instead
#                    (Spectacle/gnome-screenshot). Check the PNG is the app.
#   --allow-screen   last resort: screenshot the whole screen (grim/root
#                    window/ffmpeg). Never used implicitly.
#   --xvfb           when DISPLAY is empty, re-exec inside `xvfb-run` with
#                    software GL and compositing disabled, so the native window
#                    can be captured on a headless CI runner or over SSH. Combine
#                    it with --launch, which starts the built app on that display.
#
# --launch needs a built app at target/debug/linux-defender (or
# $LINUX_DEFENDER_BIN):
#   bun run --cwd desktop tauri build --debug --no-bundle
set -uo pipefail

OUT=""
launch=0
active=0
allow_screen=0
xvfb=0
wait_for=10
for arg in "$@"; do
    case "$arg" in
        --launch) launch=1 ;;
        --active-window) active=1 ;;
        --allow-screen) allow_screen=1 ;;
        --xvfb) xvfb=1 ;;
        --wait=*) wait_for="${arg#--wait=}" ;;
        --help)
            # Every leading comment line, however long the header grows.
            awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
            exit 0
            ;;
        -*) echo "ERROR: unknown option $arg" >&2; exit 2 ;;
        *) if [ -z "$OUT" ]; then OUT="$arg"; fi ;;
    esac
done
# A headless host has no DISPLAY, so the native window cannot exist yet. Re-run
# the whole script inside Xvfb; --launch then starts the app on that display.
if [ "$xvfb" -eq 1 ] && [ -z "${DISPLAY:-}" ]; then
    if ! command -v xvfb-run >/dev/null 2>&1; then
        echo "ERROR: --xvfb needs xvfb-run; install xvfb (Debian: apt install xvfb)." >&2
        exit 1
    fi
    forwarded=()
    for arg in "$@"; do
        [ "$arg" = "--xvfb" ] || forwarded+=("$arg")
    done
    export LIBGL_ALWAYS_SOFTWARE=1
    export WEBKIT_DISABLE_COMPOSITING_MODE=1
    export WEBKIT_DISABLE_DMABUF_RENDERER=1
    exec xvfb-run -a -s "-screen 0 1680x1050x24" "$0" ${forwarded[@]+"${forwarded[@]}"}
fi

OUT="${OUT:-/tmp/opencode/linux-defender-window.png}"
mkdir -p "$(dirname -- "$OUT")"
captured=0
app_pgid=""

# First *live* window titled Linux Defender. A dead process can keep its id
# around long enough for `xdotool search` to return it; `import` then fails or
# returns black, which is how an earlier version fell through to a screen grab.
window_id() {
    command -v xdotool >/dev/null 2>&1 || return 0
    local id
    for id in $(xdotool search --name "Linux Defender" 2>/dev/null); do
        if [ -n "$(xdotool getwindowname "$id" 2>/dev/null)" ] &&
           xdotool getwindowgeometry "$id" >/dev/null 2>&1; then
            printf '%s\n' "$id"
            return 0
        fi
    done
    return 0
}

if [ "$launch" -eq 1 ]; then
    root="$(cd "$(dirname "$0")/.." && pwd)"
    bin="${LINUX_DEFENDER_BIN:-$root/target/debug/linux-defender}"
    if [ ! -x "$bin" ]; then
        echo "ERROR: no built app at $bin." >&2
        echo "Build it first: bun run --cwd desktop tauri build --debug --no-bundle" >&2
        exit 1
    fi
    echo "Launching $bin with the X11 backend..."
    # Own session so the whole app (and its WebKit children) can be stopped
    # without touching any instance someone else started.
    GDK_BACKEND="${GDK_BACKEND:-x11}" setsid nohup "$bin" >/tmp/linux-defender-capture.log 2>&1 &
    app_pgid=$!
    trap '[ -n "$app_pgid" ] && kill -TERM -- -"$app_pgid" 2>/dev/null' EXIT
    for _ in $(seq 1 $((wait_for * 2))); do
        if [ -n "$(window_id)" ]; then break; fi
        sleep 0.5
    done
    # Let WebKit paint the first frame before the window is read.
    sleep 2
fi

wid="$(window_id)"
if [ -n "$wid" ]; then
    echo "Capturing window $wid by title with ImageMagick import..."
    if import -window "$wid" "$OUT" >/dev/null 2>&1 && [ -s "$OUT" ]; then
        # The file must be the window, not the screen: compare its size with
        # the geometry X11 reports for that id.
        want="$(xdotool getwindowgeometry --shell "$wid" 2>/dev/null | awk -F= '/^WIDTH=/{w=$2} /^HEIGHT=/{h=$2} END{if (w && h) print w"x"h}')"
        got="$(identify -format '%wx%h' "$OUT" 2>/dev/null || true)"
        if [ -n "$want" ] && [ -n "$got" ] && [ "$want" != "$got" ]; then
            echo "ERROR: captured $got but window $wid is $want; refusing a mismatched image" >&2
            rm -f "$OUT"
        else
            captured=1
        fi
    fi
fi

if [ "$captured" -eq 0 ] && [ "$active" -eq 1 ]; then
    echo "Reading the focused window (--active-window)..."
    # Every tool below reads "whatever is focused", so make the app focused
    # first when the session allows it. No app window, no windowactivate.
    if [ -n "${DISPLAY:-}" ] && command -v xdotool >/dev/null 2>&1; then
        fid="$(window_id)"
        if [ -n "$fid" ]; then xdotool windowactivate "$fid" >/dev/null 2>&1 || true; sleep 1; fi
    fi
    if command -v spectacle >/dev/null 2>&1; then
        if spectacle -b -n -a -d 1200 -o "$OUT" >/dev/null 2>&1; then captured=1; fi
    fi
    if [ "$captured" -eq 0 ] && command -v scrot >/dev/null 2>&1 && [ -n "${DISPLAY:-}" ]; then
        echo "Capturing focused window with scrot (X11)..."
        if scrot -u "$OUT" >/dev/null 2>&1; then captured=1; fi
    fi
    if [ "$captured" -eq 0 ] && command -v gnome-screenshot >/dev/null 2>&1; then
        if gnome-screenshot -w -f "$OUT" >/dev/null 2>&1; then captured=1; fi
    fi
fi

if [ "$captured" -eq 0 ] && [ "$allow_screen" -eq 1 ]; then
    echo "Screenshotting the whole screen (--allow-screen)..."
    if command -v grim >/dev/null 2>&1 && [ -n "${WAYLAND_DISPLAY:-}" ]; then
        if grim "$OUT" >/dev/null 2>&1; then captured=1; fi
    fi
    if [ "$captured" -eq 0 ] && [ -n "${DISPLAY:-}" ]; then
        if command -v import >/dev/null 2>&1; then
            if import -window root "$OUT" >/dev/null 2>&1; then captured=1; fi
        elif command -v ffmpeg >/dev/null 2>&1; then
            if ffmpeg -y -loglevel quiet -f x11grab -video_size "$(xrandr 2>/dev/null | grep -m1 '\*' | awk '{print $1}' || echo '1920x1080')" -i "$DISPLAY" -frames:v 1 "$OUT" >/dev/null 2>&1; then captured=1; fi
        fi
    fi
fi

if [ -n "$app_pgid" ]; then kill -TERM -- -"$app_pgid" 2>/dev/null; app_pgid=""; fi

if [ "$captured" -eq 0 ]; then
    echo "ERROR: no Linux Defender window found (searched by title)." >&2
    echo "Open the app ('bun run --cwd desktop tauri dev', or --launch with a debug build)," >&2
    echo "or accept another target explicitly: --active-window / --allow-screen." >&2
    exit 1
fi

if [ ! -s "$OUT" ]; then
    echo "ERROR: capture tool ran but produced no file at $OUT" >&2
    exit 1
fi
if command -v file >/dev/null 2>&1 && ! file "$OUT" | grep -q "PNG image data"; then
    echo "ERROR: capture at $OUT is not a PNG image" >&2
    exit 1
fi

echo "CAPTURED: $OUT"
file "$OUT"
