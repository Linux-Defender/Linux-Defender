#!/usr/bin/env bash
# local-run.sh - Build and run the Rust/Tauri Linux Defender application from source.
# This script never installs OS packages or requests root privileges.
#
# Usage:
#   ./scripts/local-run.sh                      # Canonical local dev: sync deps, free port 1420, start Tauri
#   ./scripts/local-run.sh --pull               # One merged command: git pull --ff-only, then local dev
#   ./scripts/local-run.sh --run -- /path/file  # Same, passing startup targets to the app
#   ./scripts/local-run.sh --verify             # Every local build/test/format/static gate (full matrix)
#   ./scripts/local-run.sh --audit              # Canonical deep audit (quick static gates)
#   ./scripts/local-run.sh --deps               # Sync locked Bun dependencies only
#   ./scripts/local-run.sh --pull --integrations # Pull, install file-manager actions, dev run
#
# From any directory: ./scripts/local-run.sh is the single documented replacement for
# `cd desktop && bun run tauri dev` and `bun run --cwd desktop tauri dev`.

set -euo pipefail

DEPS_ONLY=false
SKIP_CHECKS=false
VERIFY=false
AUDIT=false
PULL=false
INTEGRATIONS=false
APP_ARGS=()

while [ "$#" -gt 0 ]; do
    case "$1" in
        --deps)
            DEPS_ONLY=true
            ;;
        --run)
            SKIP_CHECKS=true
            ;;
        --verify)
            VERIFY=true
            ;;
        --audit)
            AUDIT=true
            ;;
        --pull)
            PULL=true
            ;;
        --integrations)
            INTEGRATIONS=true
            ;;
        --)
            shift
            APP_ARGS+=("$@")
            break
            ;;
        --help|-h)
            sed -n '1,10p' "$0"
            exit 0
            ;;
        *)
            APP_ARGS+=("$1")
            ;;
    esac
    shift
done

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

check_prerequisites() {
    local command
    for command in bun cargo; do
        if ! command -v "$command" >/dev/null 2>&1; then
            printf 'Error: required command not found: %s\n' "$command" >&2
            return 1
        fi
    done

    if [ ! -f "$PROJECT_ROOT/Cargo.toml" ]; then
        printf 'Error: Cargo workspace manifest not found: %s/Cargo.toml\n' "$PROJECT_ROOT" >&2
        return 1
    fi
    if [ ! -f "$PROJECT_ROOT/desktop/package.json" ]; then
        printf 'Error: frontend manifest not found: %s/desktop/package.json\n' "$PROJECT_ROOT" >&2
        return 1
    fi
}

if [ "$SKIP_CHECKS" = false ]; then
    check_prerequisites
fi

cd "$PROJECT_ROOT"

if [ "$PULL" = true ]; then
    if [ -d .git ]; then
        printf 'Pulling latest main with fast-forward only...\n'
        git pull --ff-only
    else
        printf 'Warning: no .git directory; skipping pull.\n' >&2
    fi
fi

if [ "$AUDIT" = true ]; then
    exec bash scripts/deep-audit.sh --quick
fi

if [ "$VERIFY" = true ]; then
    echo "== Full local verification: all builds, tests, formats and gates =="
    cargo fmt --check --all
    cargo test --workspace --locked
    cargo clippy --workspace --all-targets --locked -- -D warnings
    ( cd desktop && bun install --frozen-lockfile && bun run check && bun run build && bun test )
    ( cd website && bun install --frozen-lockfile && bun run check && bun run build )
    ( cd ai/mcp/linux-defender-assist && bun install --frozen-lockfile && bun run build )
    python3 -m unittest discover -s scripts/tests -p 'test_*.py'
    bash scripts/check-all.sh
    python3 scripts/check-upstream-freshness.py
    python3 scripts/check-support-parity.py
    # Deliberately redundant with deep-audit.sh, and with each other: a verify is
    # where a person decides to push, so the guards deep-audit treats as its own
    # parity step run here too. A checker that only ever runs inside one path is
    # one refactor away from running nowhere. Each of these defers loudly when
    # the network is unreachable, so a hiccup never fails the verify.
    for checker in check-cloud-actions check-code-scanning check-gate-wiring \
                   check-scripts-index check-file-modes check-signature-feeds; do
        python3 "scripts/$checker.py" || exit 1
    done
    echo "FULL LOCAL VERIFICATION OK"
    exit 0
fi

printf 'Syncing locked Bun dependencies...\n'
( cd "$PROJECT_ROOT/desktop" && bun install --frozen-lockfile )

if [ "$DEPS_ONLY" = true ]; then
    exit 0
fi

if [ "$INTEGRATIONS" = true ]; then
    printf 'Installing file-manager actions into your user XDG directories...\n'
    "$PROJECT_ROOT/scripts/install-dev-integrations.sh"
fi

# A stale Vite dev server on 1420 makes `tauri dev` fail. Only kill our own
# repo's Vite process, never an unrelated service using that port.
if command -v ss >/dev/null 2>&1 && ss -ltnp 2>/dev/null | grep -q ':1420'; then
    stale_pids=()
    while read -r pid command; do
        case "$command" in
            *"$PROJECT_ROOT/desktop/node_modules/.bin/vite"*)
                if [ -r "/proc/$pid/cmdline" ] && tr '\0' ' ' <"/proc/$pid/cmdline" | grep -Fq "$PROJECT_ROOT/desktop/node_modules/.bin/vite"; then
                    stale_pids+=("$pid")
                fi
                ;;
        esac
    done < <(ps -eo pid=,args=)
    if [ "${#stale_pids[@]}" -gt 0 ]; then
        printf 'Freeing port 1420 from stale Linux Defender Vite process(es): %s\n' "${stale_pids[*]}"
        kill -- "${stale_pids[@]}" 2>/dev/null || true
        sleep 1
    fi
fi

printf 'Starting Linux Defender development runtime...\n'
exec bun run --cwd "$PROJECT_ROOT/desktop" tauri dev -- "${APP_ARGS[@]}"
