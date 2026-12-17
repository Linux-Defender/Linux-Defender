#!/usr/bin/env bash
# Capture every Linux Defender surface in one pass: the real Tauri/WebKitGTK
# window (native rendering), every React view through the visual harness, and
# the production site in both color schemes. Outputs PNGs to one directory for
# review with an image-capable tool.
#
#   ./scripts/capture-all.sh [out-dir] [--verify] [--agent] [--launch]
#
#   --verify  run the same static/type checks the gates use before capturing.
#   --agent   also record an agent-desktop accessibility snapshot of the real
#             app (when the CLI is installed). WebKitGTK content may be hidden
#             on Wayland; the JSON then records that honestly instead of
#             pretending the tree was read.
#   --launch  open the built app for the native shot instead of requiring one
#             already running (needs target/debug/linux-defender).
#
# Prerequisites: `bun run --cwd desktop tauri dev` (or --launch) for the native shot,
# `bun run --cwd desktop dev` for the harness, a local site preview for the site
# shots, and frozen website dependencies installed for Playwright. Missing
# sources are skipped with a message rather than failing the whole review.
set -uo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
VERIFY=0
AGENT=0
LAUNCH=0
for arg in "$@"; do
    case "$arg" in
        --verify) VERIFY=1 ;;
        --agent) AGENT=1 ;;
        --launch) LAUNCH=1 ;;
        -*) ;;
        *) if [ -z "${OUT:-}" ]; then OUT="$arg"; fi ;;
    esac
done
OUT="${OUT:-/tmp/opencode/captures}"
CAPTURE_FAILED=0
mkdir -p "$OUT"

if [ "$VERIFY" -eq 1 ]; then
    echo "== Pre-capture verification =="
    if ! bash "$SCRIPT_DIR/check-all.sh"; then CAPTURE_FAILED=1; fi
    if ! (cd "$PROJECT_ROOT" && bun run --cwd desktop check); then CAPTURE_FAILED=1; fi
    if ! (cd "$PROJECT_ROOT" && bun run --cwd website check); then CAPTURE_FAILED=1; fi
fi

echo "== Real Tauri/WebKitGTK window =="
# -x, not -f: a -f pattern also matches the shell running this script, which
# once sent the review down the wrong branch.
if pgrep -x linux-defender >/dev/null 2>&1; then
    if ! bash "$SCRIPT_DIR/capture-app-window.sh" "$OUT/real-app.png"; then
        CAPTURE_FAILED=1
    fi
elif [ "$LAUNCH" -eq 1 ]; then
    if ! bash "$SCRIPT_DIR/capture-app-window.sh" "$OUT/real-app.png" --launch; then
        echo "WARN: no native window captured; build it with 'bun run --cwd desktop tauri build --debug --no-bundle'"
        CAPTURE_FAILED=1
    fi
else
    echo "SKIP: no window open. Run 'bun run --cwd desktop tauri dev', or pass --launch (needs a debug build)."
fi

# The shipped screenshot set has its own entry point: capture-screenshots.mjs
# writes the exact 900x700 files AppStream pins, while this script produces a
# review directory. Run it separately when refreshing the published images.
echo "== React views + website =="
HARNESS_URL="${HARNESS_URL:-http://127.0.0.1:1420/visual-harness.html}"
SITE_URL="${SITE_URL:-http://127.0.0.1:4321/Linux-Defender/}"
if curl -fsS -o /dev/null "$HARNESS_URL"; then
    if [ -d "$PROJECT_ROOT/website/node_modules/playwright" ]; then
        SITE_FOR_CAPTURE=""
        if curl -fsS -o /dev/null "$SITE_URL"; then
            SITE_FOR_CAPTURE="$SITE_URL"
        else
            echo "SKIP: start 'bun run --cwd website preview' for site captures"
        fi
        if ! ( cd "$PROJECT_ROOT" && bun scripts/capture-browser.mjs "$OUT" "$HARNESS_URL" "$SITE_FOR_CAPTURE" ); then
            echo "WARN: some browser captures failed"
            CAPTURE_FAILED=1
        fi
    else
        echo "SKIP: install website dependencies for Playwright browser captures"
    fi
else
    echo "SKIP: start 'bun run --cwd desktop dev' to serve the visual harness"
fi

if [ "$AGENT" -eq 1 ]; then
    echo "== agent-desktop accessibility snapshot =="
    AD_BIN=""
    for candidate in "${AGENT_DESKTOP_BIN:-}" agent-desktop ${HOME}/.bun/bin/agent-desktop /home/kiras/.bun/bin/agent-desktop; do
        if [ -n "$candidate" ] && command -v "$candidate" >/dev/null 2>&1; then AD_BIN="$candidate"; break; fi
        if [ -n "$candidate" ] && [ -x "$candidate" ]; then AD_BIN="$candidate"; break; fi
    done
    if [ -n "$AD_BIN" ]; then
        if ! { bun "$AD_BIN" status; bun "$AD_BIN" snapshot --app linux-defender -i --compact; } >"$OUT/agent-desktop.json" 2>&1; then
            echo "WARN: agent-desktop snapshot failed; see $OUT/agent-desktop.json"
        fi
    else
        printf '{"skipped":"agent-desktop is not installed"}\n' >"$OUT/agent-desktop.json"
        echo "SKIP: agent-desktop is not installed"
    fi
fi

printf "CAPTURE ALL %s: %s (%s PNGs)\n" "$([ "$CAPTURE_FAILED" -eq 0 ] && echo OK || echo FAIL)" "$OUT" "$(find "$OUT" -type f -name '*.png' | wc -l)"
exit "$CAPTURE_FAILED"
