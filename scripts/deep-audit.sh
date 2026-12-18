#!/usr/bin/env bash
# Canonical deep audit for Linux Defender: one command that regenerates-checks
# every derived artifact, runs every static and full gate, verifies parity,
# signatures, images, packaging and CI, then prints a fleet brief so any AI
# assistant or human can repeat the exhaustive review.
#
#   ./scripts/deep-audit.sh            # full: static + builds + tests + CI status
#   ./scripts/deep-audit.sh --quick       # static checks only (MCP/plugin safe)
#   ./scripts/deep-audit.sh --fleet       # print the agent-fleet brief only
#   ./scripts/deep-audit.sh --no-report   # stream only, write nothing (read-only)
#
# The report uses a fixed path outside the repository (no generated files in
# git). --no-report streams to stdout only, so MCP stays truly read-only.
set -uo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"
NO_REPORT=0
FLEET_ONLY=0
QUICK_ONLY=0
ARGS=()
for arg in "$@"; do
    case "$arg" in
        --no-report) NO_REPORT=1 ;;
        --fleet) FLEET_ONLY=1 ;;
        --quick) QUICK_ONLY=1 ;;
        *) ARGS+=("$arg") ;;
    esac
done
set -- "${ARGS[@]}"
umask 077
if [ "$NO_REPORT" -eq 1 ]; then
    REPORT=/dev/null
else
    REPORT=/tmp/opencode/linux-defender-deep-audit.md
    mkdir -p "$(dirname "$REPORT")"
    if ! : > "$REPORT" 2>/dev/null; then
        printf 'DEEP AUDIT FAIL: cannot write report %s\n' "$REPORT" >&2
        exit 1
    fi
fi

failures=0
step() { printf '\n== %s ==\n' "$*" | tee -a "$REPORT"; }
run() {
    local label="$1"; shift
    printf '\n--- %s ---\n' "$label" | tee -a "$REPORT"
    if "$@" >>"$REPORT" 2>&1; then
        printf 'OK: %s\n' "$label" | tee -a "$REPORT"
    else
        printf 'FAIL: %s\n' "$label" | tee -a "$REPORT"
        failures=$((failures + 1))
    fi
}

fleet_brief() {
    cat <<'EOF'
Agent fleet brief — spawn read-only agents for these domains when a deeper
manual review is requested. Each agent must report file:line, severity, and a
concrete fix; no agent edits, commits, or pushes.

1 Rust core security 2 Tauri runtime/IPC 3 React frontend/a11y 4 Website/CSS
5 Gettext/locales 6 Native packaging (DEB/RPM/AppImage) 7 Sandbox packaging
(Flatpak/Snap/AUR) 8 Workflows/guards 9 Docs/stale refs 10 ClamUI upstream
11 ClamTk/Lenspect upstream 12 Dependency advisories 13 Images/captures
14 CLI/data compatibility 15 Scheduler/privacy 16 Test coverage
17 MCP server 18 Install guidance 19 License/provenance 20 Release readiness
21 Cross-layer contracts 22 Universal entry/format parity 23 Final reconciliation.

Reports: docs/ledger/REQUESTS.md (one row per ask + proof),
docs/clamui-fork/PARITY-MATRIX.md (parity + deferrals),
docs/release/READINESS.md (release evidence),
docs/DOC-MAP.md (all docs), docs/documentation/SCRIPTS.md (all tooling).
EOF
}

if [ "$FLEET_ONLY" -eq 1 ]; then
    fleet_brief
    exit 0
fi

step "Repository state"
printf 'HEAD %s origin %s\n' "$(git rev-parse --short HEAD)" "$(git rev-parse --short origin/main)" | tee -a "$REPORT"
printf 'dirty files %s\n' "$(git status --short | wc -l)" | tee -a "$REPORT"

step "Generated artifacts and static gates"
run "update-all.sh --check" bash scripts/update-all.sh --check
run "check-all.sh" bash scripts/check-all.sh

step "Parity and maintenance guards"
for checker in check-format-coverage check-screenshot-branding check-boot-diagnostics \
               check-website-a11y check-release-profile check-ipc-operations \
               check-support-parity check-upstream-freshness check-signatures \
               check-signature-feeds check-external-links check-upstream-urls \
               check-gate-wiring check-scripts-index check-file-modes; do
    run "$checker" python3 "scripts/$checker.py"
done

if [ "$QUICK_ONLY" -ne 1 ]; then
    step "Full audit: builds, tests, clippy, git/CI sync"
    run "audit-consistency.sh" env -u GITHUB_ACTIONS SKIP_SELF_CI=1 bash scripts/audit-consistency.sh

    step "GitHub Actions status on HEAD"
    # The cloud gate is the authoritative one: it requires a green run for the
    # exact tip for every workflow that runs on every push to main, and treats
    # queued, cancelled, skipped, and requestable runs as not green.
    run "check-cloud-actions.py" python3 scripts/check-cloud-actions.py

    step "CodeQL alerts on HEAD"
    # Workflows being green says nothing about the Security tab: an alert can
    # stay open for months while every local check passes. This asks directly.
    run "check-code-scanning.py" python3 scripts/check-code-scanning.py
    if command -v gh >/dev/null 2>&1 && [ -z "${GITHUB_ACTIONS:-}" ]; then
        SHA="$(git rev-parse HEAD)"
        CI_OUT=$(gh api "repos/Linux-Defender/Linux-Defender/actions/runs?head_sha=$SHA&per_page=100" \
            --jq '([.workflow_runs[] | select(.status!="completed" or .conclusion!="success") | .name] | join(", ")) as $bad | if (.workflow_runs|length)==0 then "CI FAIL: no workflow runs found" elif $bad=="" then "CI OK: all workflows green" else "CI PENDING/FAIL: " + $bad end' 2>&1)
        printf '%s\n' "$CI_OUT" >>"$REPORT"
        case "$CI_OUT" in
            "CI OK: all workflows green") ;;
            *) failures=$((failures + 1)) ;;
        esac
    else
        printf 'CI status skipped (CI context)\n' >>"$REPORT"
    fi
fi

step "Agent fleet brief"
fleet_brief | tee -a "$REPORT"

printf '\nDEEP AUDIT %s: %s failure(s). Report: %s\n' \
    "$([ "$failures" -eq 0 ] && echo OK || echo FAIL)" "$failures" "$REPORT"
[ "$failures" -eq 0 ]
