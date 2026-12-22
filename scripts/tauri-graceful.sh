#!/usr/bin/env bash
# tauri-graceful.sh - run the Tauri CLI with a clean shutdown for `tauri dev`.
#
# Tauri's beforeDevCommand owns Vite while cargo runs the app. A terminal or
# IDE stop signal (Ctrl+C/SIGTERM/SIGHUP) normally reaches every process at
# once, so Bun reports `script "dev" exited with code 143` and Tauri reports a
# non-zero beforeDevCommand. For `dev`, run the CLI in its own session and
# translate any stop signal into one SIGINT for that session; Tauri then stops
# Vite itself and the wrapper exits 0 instead of surfacing an error.
#
# Non-dev commands (build, bundle, --version, ...) pass straight through.

set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
TAURI_JS="$PROJECT_ROOT/desktop/node_modules/@tauri-apps/cli/tauri.js"

if [ ! -f "$TAURI_JS" ]; then
    printf 'Error: Tauri CLI not found at %s\n' "$TAURI_JS" >&2
    printf 'Run `bun install --frozen-lockfile` in desktop/ first.\n' >&2
    exit 1
fi

if [ "${1:-}" != "dev" ]; then
    exec bun "$TAURI_JS" "$@"
fi

if ! command -v setsid >/dev/null 2>&1; then
    printf 'Warning: setsid is unavailable; dev stop signals may be reported as errors.\n' >&2
    exec bun "$TAURI_JS" "$@"
fi

setsid bun "$TAURI_JS" "$@" &
child=$!
stop_requested=0
stop_signals=0

forward_stop() {
    stop_requested=1
    stop_signals=$((stop_signals + 1))
    if [ "$stop_signals" -eq 1 ]; then
        printf 'Stopping Linux Defender development session...\n' >&2
        kill -INT -- "-$child" 2>/dev/null || kill -INT "$child" 2>/dev/null || true
    elif [ "$stop_signals" -eq 2 ]; then
        kill -TERM -- "-$child" 2>/dev/null || kill -TERM "$child" 2>/dev/null || true
    else
        kill -KILL -- "-$child" 2>/dev/null || kill -KILL "$child" 2>/dev/null || true
    fi
}
trap forward_stop INT TERM HUP

status=0
while :; do
    set +e
    wait "$child"
    status=$?
    set -e
    if kill -0 "$child" 2>/dev/null; then
        # wait was interrupted by a trapped signal while the session is alive.
        continue
    fi
    break
done

# Tauri stops its own beforeDevCommand, and the SIGINT above reaches cargo and
# rustc in the same session. Wait for that session to drain, then make sure a
# stopped build cannot leave an orphan compiler or Vite process behind.
drain_group() {
    local attempts=0
    while kill -0 -- "-$child" 2>/dev/null && [ "$attempts" -lt 30 ]; do
        sleep 0.1
        attempts=$((attempts + 1))
    done
    if kill -0 -- "-$child" 2>/dev/null && [ "$stop_requested" -eq 1 ]; then
        kill -TERM -- "-$child" 2>/dev/null || true
        attempts=0
        while kill -0 -- "-$child" 2>/dev/null && [ "$attempts" -lt 10 ]; do
            sleep 0.1
            attempts=$((attempts + 1))
        done
    fi
    if kill -0 -- "-$child" 2>/dev/null; then
        kill -KILL -- "-$child" 2>/dev/null || true
    fi
}
drain_group

if [ "$stop_requested" -eq 1 ]; then
    exit 0
fi
exit "$status"
