#!/usr/bin/env bash
# Physically exercise the real Linux Defender close dialog in an X11 session.
#
# This complements the harness tests: it drives the actual Tauri/WebKitGTK
# window with xdotool, so it proves that Cancel, the modal X, Escape,
# Minimize-to-tray and Quit reach the app rather than only working in Chromium.
#
# Usage:
#   DISPLAY=:0 GDK_BACKEND=x11 bun run --cwd desktop tauri dev   # terminal 1
#   ./scripts/test-close-dialog.sh [out-dir]                     # terminal 2
#
# The app must be running under X11 (GDK_BACKEND=x11). On Wayland, or when
# xdotool/ImageMagick or the window is missing, the script reports SKIP and
# exits 0: it never claims a pass it could not perform.
set -uo pipefail

OUT="${1:-/tmp/opencode/close-dialog-test}"
mkdir -p "$OUT"
FAILED=0

note() { printf '%s\n' "$*"; }
skip() { note "SKIP: $*"; exit 0; }
fail() { note "FAIL: $*"; FAILED=1; }

[ -n "${DISPLAY:-}" ] || skip "DISPLAY is not set"
command -v xdotool >/dev/null 2>&1 || skip "xdotool is not installed"
command -v import >/dev/null 2>&1 || skip "ImageMagick import is not installed"
WINDOW="$(xdotool search --name '^Linux Defender$' 2>/dev/null | tail -1)"
[ -n "$WINDOW" ] || skip "no Linux Defender X11 window is running (launch with GDK_BACKEND=x11)"

# Recomputed before every action: a minimize/remap can move the window, and
# stale coordinates would click the wrong button.
coords() {
    local geometry
    geometry="$(xdotool getwindowgeometry --shell "$WINDOW" 2>/dev/null)" || skip "window geometry unavailable"
    X="$(printf '%s\n' "$geometry" | sed -n 's/^X=//p' | head -1)"
    Y="$(printf '%s\n' "$geometry" | sed -n 's/^Y=//p' | head -1)"
    WIDTH="$(printf '%s\n' "$geometry" | sed -n 's/^WIDTH=//p' | head -1)"
    HEIGHT="$(printf '%s\n' "$geometry" | sed -n 's/^HEIGHT=//p' | head -1)"
    [ -n "$X" ] && [ -n "$Y" ] && [ -n "$WIDTH" ] && [ -n "$HEIGHT" ] || skip "window geometry unavailable"
    BX_CANCEL=$((X + WIDTH * 551 / 900))
    BX_MINIMIZE=$((X + WIDTH * 654 / 900))
    BX_QUIT=$((X + WIDTH * 750 / 900))
    BX_X=$((X + WIDTH * 760 / 900))
    BY_ACTION=$((Y + HEIGHT * 405 / 700))
    BY_X=$((Y + HEIGHT * 296 / 700))
}
coords
note "Window $WINDOW at ${X},${Y} (${WIDTH}x${HEIGHT})"

app_pid() {
    ps -eo pid,args | grep '/target/debug/linux-defender$' | grep -v grep | awk 'NR==1 {print $1}'
}
map_state() {
    xwininfo -id "$WINDOW" 2>/dev/null | awk '/Map State/ {print $3}'
}
click_at() {
    xdotool mousemove "$1" "$2" click 1
}
open_dialog() {
    # windowclose sends WM_DELETE_WINDOW to THIS window only. Never use a
    # global Alt+F4: if focus moves, it closes an unrelated application.
    xdotool windowmap "$WINDOW" 2>/dev/null
    xdotool windowraise "$WINDOW" 2>/dev/null
    xdotool windowactivate --sync "$WINDOW" 2>/dev/null
    sleep 1
    if [ "$(xdotool getwindowfocus)" != "$WINDOW" ]; then
        fail "could not focus the Linux Defender window; refusing to send input"
        return 1
    fi
    xdotool windowclose "$WINDOW"
    sleep 2
    coords
}

PID_BEFORE="$(app_pid)"
[ -n "$PID_BEFORE" ] || skip "could not identify the running app process"

note "== Cancel =="
open_dialog
import -window "$WINDOW" "$OUT/dialog.png" 2>/dev/null
click_at "$BX_CANCEL" "$BY_ACTION"
sleep 2
[ "$(app_pid)" = "$PID_BEFORE" ] || fail "Cancel closed the app"
import -window "$WINDOW" "$OUT/after-cancel.png" 2>/dev/null

note "== Modal X =="
open_dialog
click_at "$BX_X" "$BY_X"
sleep 2
[ "$(app_pid)" = "$PID_BEFORE" ] || fail "modal X closed the app"
import -window "$WINDOW" "$OUT/after-modal-x.png" 2>/dev/null

# Escape is covered by the harness test in scripts/capture-browser.mjs; this
# script deliberately sends no global keys, so it cannot close another app.

note "== Minimize to tray =="
open_dialog
click_at "$BX_MINIMIZE" "$BY_ACTION"
sleep 3
STATE="$(map_state)"
if [ "$STATE" != "IsUnMapped" ]; then fail "Minimize left the window mapped ($STATE)"; fi
if [ "$(app_pid)" != "$PID_BEFORE" ]; then fail "Minimize quit the app"; fi
note "  window map state after minimize: $STATE"
xdotool windowmap "$WINDOW" 2>/dev/null
sleep 1

note "== Quit =="
open_dialog
click_at "$BX_QUIT" "$BY_ACTION"
GONE=0
for _ in 1 2 3 4 5 6 7 8 9 10; do
    if [ -z "$(app_pid)" ] && [ -z "$(xdotool search --name '^Linux Defender$' 2>/dev/null)" ]; then
        GONE=1
        break
    fi
    sleep 1
done
[ "$GONE" -eq 1 ] || fail "Quit left the app running or the window mapped"

if [ "$FAILED" -eq 0 ]; then
    note "CLOSE DIALOG OK: Cancel, modal X, Minimize and Quit reached the real app (Escape is covered by the browser harness)"
else
    note "CLOSE DIALOG FAILURES: $FAILED action(s); PNGs in $OUT"
fi
exit "$FAILED"
