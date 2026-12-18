#!/usr/bin/env bash
# Full local audit: heavy builds/tests + all static checks + git/CI sync.
# Static checks live in scripts/check-all.sh (single source of truth) and are
# also enforced by the pre-commit hook. Exits non-zero on first failure.
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

fail() { printf 'AUDIT FAIL: %s\n' "$*" >&2; exit 1; }
step() { printf '\n== %s ==\n' "$*"; }

step "Frontend type-check / build / tests (needed before clippy: generate_context! embeds dist)"
bun run --cwd desktop check >/dev/null || fail "desktop check (tsc)"
bun run --cwd desktop build >/dev/null || fail "desktop build"
( cd desktop && bun test >/dev/null ) || fail "desktop tests"

step "Rust format"
cargo fmt --check --all || fail "cargo fmt --check --all"

step "Rust clippy (-D warnings)"
cargo clippy --workspace --all-targets --locked -- -D warnings >/dev/null || fail "cargo clippy"

step "Rust tests"
cargo test --workspace --locked || fail "cargo test --workspace"

step "Website check / build / built-site links"
bun run --cwd website check >/dev/null || fail "website check"
bun run --cwd website build >/dev/null || fail "website build"
python3 scripts/check-built-links.py website/dist >/dev/null || fail "built-site links"

step "Shipped screenshots still show the app"
# Pixels are only comparable on the machine that captured the set: CI's Chromium
# laid text out differently and every image differed by 3-37%. So the gates run
# the portable half - the screenshots must be at least as new as the visual
# surface - and `--capture --serve` is the local tool for refreshing them.
python3 scripts/check-screenshot-freshness.py --provenance || fail "shipped screenshots are older than the UI they show"

step "All static consistency checks (scripts/check-all.sh)"
bash scripts/check-all.sh || fail "static consistency checks"

# Network checks are advisory here: the dedicated doc-links workflow and the
# weekly watchers own them, so a transient GitHub/registry hiccup cannot fail
# this commit gate. Each checker still fails on a real dead link.
step "External documentation links (all Markdown/MDX, advisory)"
python3 scripts/check-external-links.py || echo "ADVISORY: external link check reported failures; see the doc-links workflow" >&2

step "Action pins (advisory locally; blocking in Workflow Audit)"
python3 scripts/check-action-pins.py || echo "ADVISORY: action pin check reported a moved tag; see the Workflow Audit job" >&2

step "Upstream URLs (advisory locally; blocking in Doc Links)"
python3 scripts/check-upstream-urls.py || echo "ADVISORY: upstream URL check reported failures; see the Doc Links workflow" >&2

step "Git sync"
LOCAL=$(git rev-parse HEAD)
if [ -n "${GITHUB_ACTIONS:-}" ] || [ -n "${SKIP_GIT_SYNC:-}" ]; then
    echo "skipping local-vs-origin sync check (CI or pre-push)"
else
    REMOTE=$(git rev-parse origin/main)
    [ "$LOCAL" = "$REMOTE" ] || fail "local HEAD $LOCAL differs from origin/main $REMOTE"
    [ -z "$(git status --short)" ] || fail "working tree is dirty"
fi

step "GitHub Actions on HEAD"
if [ -n "${GITHUB_ACTIONS:-}" ] || [ -n "${SKIP_GIT_SYNC:-}" ] || [ -n "${SKIP_SELF_CI:-}" ]; then
    echo "skipping self-CI check (CI or pre-push; workflows cannot have run yet)"
elif command -v gh >/dev/null 2>&1; then
    set +e
    CI_JSON=$(gh run list --commit "$LOCAL" --limit 60 --json conclusion,status,name,event 2>&1)
    CI_RC=$?
    set -e
    [ "$CI_RC" -eq 0 ] || fail "could not query GitHub Actions status: $CI_JSON"
    # Tab-delimited so workflow names containing spaces stay in one field.
    # A workflow_run run is queued by another run's completion, and a newer one
    # replaces a pending one even with cancel-in-progress: false, so those
    # cancellations say nothing about the commit. The limit is 60 because one
    # watchdog on every completion can otherwise fill the whole window and push
    # the push-triggered runs out of it.
    CI_STATUS=$(printf '%s' "$CI_JSON" | python3 -c 'import json,sys; runs=json.load(sys.stdin); bad=[r for r in runs if not (r.get("event")=="workflow_run" and r.get("conclusion")=="cancelled") and (r.get("status")!="completed" or r.get("conclusion")!="success")]; print(f"{len(runs)}\t{len(bad)}\t" + ", ".join(r.get("name","?") for r in bad))')
    IFS=$'\t' read -r CI_TOTAL CI_BAD CI_NAMES <<< "$CI_STATUS"
    [ "$CI_TOTAL" -gt 0 ] || fail "no CI runs found for HEAD"
    [ "$CI_BAD" -eq 0 ] || fail "$CI_BAD workflow(s) failed/pending on HEAD: $CI_NAMES"
else
    echo "gh not available; skipping CI check"
fi

printf '\nAUDIT OK: all consistency checks passed.\n'
