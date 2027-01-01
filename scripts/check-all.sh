#!/usr/bin/env bash
# Fast, comprehensive static check for repository / app / website consistency.
# This is the SINGLE SOURCE OF TRUTH for static checks. It is called by:
#   - scripts/hooks/pre-commit  (blocks any commit that leaves drift behind)
#   - scripts/audit-consistency.sh (full local + CI audit)
#   - .github/workflows/consistency.yml (CI)
# Keep heavy builds/tests in audit-consistency.sh; keep all static checks here.
set -euo pipefail

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PROJECT_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

# Git exports GIT_INDEX_FILE (the commit's temporary index) to pre-commit hooks.
# Checks and the temporary repositories their tests create must read the real
# index instead, or a fixture can commit into this checkout.
unset GIT_INDEX_FILE

fail() { printf 'CHECK FAIL: %s\n' "$*" >&2; exit 1; }
step() { printf '\n== %s ==\n' "$*"; }

step "Broken doc links (dead links)"
python3 scripts/check-doc-links.py || fail "doc links"
python3 scripts/check-site-links.py || fail "a doc links to a page we no longer publish"
python3 scripts/check-site-navigation.py || fail "a site page is unreachable from the sidebar, or the sidebar points at a page that no longer exists"
python3 scripts/check-multiselect-docs.py || fail "the multi-select documentation no longer matches the shipped actions"
python3 scripts/tests/test_multiselect_docs.py >/dev/null || fail "multi-select docs guard tests"
python3 scripts/check-scan-layout.py || fail "the Scan tab buries its actions or its result, or asks the user to decode glyphs"
python3 scripts/tests/test_scan_layout.py >/dev/null || fail "Scan layout guard tests"
python3 scripts/check-audit-hierarchy.py || fail "Audit hierarchy (Deep scans near the top, always-visible category guidance)"
python3 scripts/tests/test_audit_hierarchy.py >/dev/null || fail "Audit hierarchy guard tests"
python3 scripts/check-guide-index.py || fail "Guide index and in-page contents navigation"
python3 scripts/tests/test_guide_index.py >/dev/null || fail "Guide index guard tests"
python3 scripts/check-root-release-docs.py || fail "root release documents, boundaries and skill pointer"
python3 scripts/tests/test_root_release_docs.py >/dev/null || fail "root release document guard tests"
python3 scripts/check-layout-fit.py || fail "the stylesheet no longer fits the window: clipped categories, ragged action rows, mismatched cards, or text-height labels"
python3 scripts/tests/test_layout_fit.py >/dev/null || fail "layout fit guard tests"
python3 scripts/tests/test_site_navigation.py >/dev/null || fail "site navigation guard tests"
python3 scripts/check-parity-matrix.py || fail "the parity matrix is behind the reviewed pin"
python3 scripts/check-changelog-coverage.py || fail "a ledger round never reached the changelog"
python3 scripts/tests/test_changelog_coverage.py >/dev/null || fail "changelog coverage guard tests"
python3 scripts/tests/test_site_links.py >/dev/null || fail "site link guard tests"

step "Orphaned docs/modules/skills (dead files)"
python3 scripts/check-dead-files.py || fail "dead files"
python3 scripts/check-removals.py || fail "removal registry"

step "Cross-layer contracts (IPC / CLI / locales / feature matrix)"
python3 scripts/check-cross-layer.py || fail "cross-layer parity"
python3 scripts/check-unused-code-guard.py || fail "TypeScript unused-code guard"
python3 scripts/check-support-parity.py || fail "cross-service support parity"
python3 scripts/tests/test_support_parity.py >/dev/null || fail "support parity checker tests"
python3 scripts/tests/test_url_list_layout.py >/dev/null || fail "URL list layout checker tests"
python3 scripts/tests/test_upstream_urls.py >/dev/null || fail "Upstream URL fallback tests"
python3 scripts/tests/test_metric_grid_layout.py >/dev/null || fail "metric grid layout checker tests"
python3 scripts/check-ipc-operations.py || fail "frontend calls an IPC action the core cannot serve"
python3 scripts/check-app-controls.py || fail "an app page, shortcut, or operation is unreachable"
python3 scripts/check-app-control-feedback.py || fail "a button is inert, silently does nothing, or is dark without a reason"
python3 scripts/tests/test_app_controls.py >/dev/null || fail "app control guard tests"
python3 scripts/tests/test_skill_twins.py >/dev/null || fail "imported skill twin tests"
python3 scripts/tests/test_describe_capture.py >/dev/null || fail "capture describer tests"

step "Single-branch push guard"
python3 scripts/tests/test_check_push_ref.py >/dev/null || fail "single-branch push guard tests"

step "Repo-wide consistency (versions, app id, workflow/script inventory)"
python3 scripts/check-repo-consistency.py || fail "repo-wide consistency"
python3 scripts/check-repo-state.py || fail "release-safe repo state"
LINUX_DEFENDER_ALLOW_DEV_SERVER="${LINUX_DEFENDER_ALLOW_DEV_SERVER:-}" \
  python3 scripts/check-repo-freshness.py
[ $? -eq 0 ] || fail "this checkout is not at origin/main, a dev server holds the lock, or work is uncommitted (set LINUX_DEFENDER_ALLOW_DEV_SERVER=1 for a deliberate \`bun run tauri dev\`)"
python3 scripts/tests/test_repo_freshness.py >/dev/null || fail "repository freshness guard tests"
python3 scripts/check-workflows.py || fail "workflow parse/name drift"
python3 scripts/check-continue-on-error.py || fail "a workflow step hides its own failure"
python3 scripts/tests/test_continue_on_error.py >/dev/null || fail "continue-on-error guard tests"
python3 scripts/tests/test_upstream_freshness.py >/dev/null || fail "upstream freshness rate-limit tests"
python3 scripts/check-dependabot-config.py || fail "Dependabot group config drift"
python3 scripts/check-action-pins.py --comments-only || fail "pinned action without version comment"
python3 scripts/tests/test_workflow_triggers.py >/dev/null || fail "workflow trigger guard regression tests"
python3 scripts/tests/test_dependabot_config.py >/dev/null || fail "Dependabot config guard regression tests"
python3 scripts/check-badges.py || fail "README workflow badge coverage"
python3 scripts/check-cii-criteria.py || fail "OpenSSF Best Practices criteria still true"
python3 scripts/check-credential-sealing.py || fail "stored credentials are sealed before they reach disk"
python3 scripts/check-frontend-guards.py || fail "a guarded field stays guarded in every view"
python3 scripts/check-scripts-index.py || fail "script index coverage"
python3 scripts/check-python-imports.py || fail "mixed Python import forms (CodeQL py/import-and-import-from)"
python3 scripts/tests/test_python_imports.py >/dev/null || fail "Python import style guard tests"
python3 scripts/check-reuse-compliance.py || fail "REUSE and secret-scan compliance"
python3 scripts/tests/test_reuse_compliance.py >/dev/null || fail "REUSE compliance guard tests"
python3 scripts/check-watchers.py || fail "watcher index coverage"
python3 scripts/check-gate-wiring.py || fail "gate wiring (unwired or dangling checker)"
python3 scripts/check-file-modes.py || fail "file modes (executable bit drift)"

step "Upstream repository inventory (external URLs resolve)"
python3 scripts/tests/test_external_links.py >/dev/null 2>&1 || fail "external link checker tests"

step "All package formats (DEB/RPM/AppImage/Flatpak/Snap/AUR) and Sway wiring"
python3 scripts/check-packaging-consistency.py || fail "packaging consistency"
python3 scripts/tests/test_packaging_consistency.py >/dev/null || fail "packaging consistency guard tests"
python3 scripts/check-nix-packaging.py || fail "nix packaging"
python3 scripts/tests/test_nix_packaging.py >/dev/null || fail "nix packaging guard tests"
python3 scripts/check-packaging-license.py || fail "package license staging"
python3 scripts/check-aur-consistency.py || fail "AUR consistency"
python3 scripts/check-aur-submission-readiness.py || fail "AUR submission readiness"
python3 scripts/tests/test_aur_submission_readiness.py >/dev/null || fail "AUR submission readiness guard tests"
python3 scripts/check-sway-integration.py || fail "Sway integration wiring"
python3 scripts/check-integration-parity.py || fail "integration asset parity"
python3 scripts/check-format-payloads.py || fail "a package format ships a different payload"
python3 scripts/tests/test_format_payloads.py >/dev/null || fail "format payload guard tests"
python3 scripts/check-host-tool-guidance.py || fail "host-tool guidance mismatch"
python3 scripts/check-install-guidance.py || fail "install/download guidance drift"
python3 scripts/tests/test_uninstall_documented.py >/dev/null || fail "uninstall guidance regression tests"
python3 scripts/tests/test_surface_format_parity.py >/dev/null || fail "landing page/app/recommender format parity tests"
python3 scripts/tests/test_cii_criteria.py >/dev/null || fail "OpenSSF criteria guard tests"
python3 scripts/tests/test_credential_sealing.py >/dev/null || fail "credential sealing guard tests"
python3 scripts/tests/test_frontend_guards.py >/dev/null || fail "frontend guard tests"
python3 scripts/check-format-coverage.py || fail "eight-format documentation coverage"
python3 scripts/tests/test_format_coverage.py >/dev/null || fail "format coverage guard tests"

step "Dev/build wiring (tauri dev -> Vite -> dist, graceful stop, vendored glib patch)"
python3 scripts/check-build-wiring.py || fail "build wiring"
python3 scripts/tests/test_dev_shutdown.py >/dev/null || fail "graceful dev shutdown tests"
python3 scripts/check-release-profile.py || fail "release profile"
python3 scripts/tests/test_release_profile.py >/dev/null || fail "release profile guard tests"
python3 scripts/check-url-list-layout.py || fail "custom URL list layout"
python3 scripts/check-metric-grid-layout.py || fail "overview metric grid layout"
python3 scripts/check-narrow-header.py || fail "narrow window page header height"
python3 scripts/tests/test_narrow_header.py >/dev/null || fail "narrow header guard tests"
python3 scripts/check-button-focus-ring.py || fail "filled button focus ring"
python3 scripts/tests/test_button_focus_ring.py >/dev/null || fail "filled button focus ring tests"
python3 scripts/check-wrapping.py || fail "text wrapping for long translations"
python3 scripts/tests/test_wrapping.py >/dev/null || fail "text wrapping guard tests"
python3 scripts/check-nothing-lost.py || fail "nothing-lost inventory"
python3 scripts/tests/test_nothing_lost.py >/dev/null || fail "nothing-lost guard tests"
( cd desktop && bun test ) >/dev/null || fail "desktop unit tests"
( cd ai/mcp/linux-defender-assist && bun install --frozen-lockfile >/dev/null && bun run build && bun run test ) >/dev/null || fail "MCP assist server type-check"

step "Startup diagnostics and site accessibility guards"
python3 scripts/check-website-a11y.py || fail "website accessibility or Lighthouse wiring drift"
python3 scripts/tests/test_website_a11y.py >/dev/null || fail "accessibility wiring guard tests"
python3 scripts/check-boot-diagnostics.py || fail "boot diagnostics contract"
python3 scripts/check-website-a11y.py || fail "website accessibility contract"
python3 scripts/tests/test_ui_guards.py >/dev/null || fail "UI guard regression tests"
python3 scripts/tests/test_mdx_reference.py >/dev/null || fail "MDX reference sync tests"
python3 scripts/tests/test_update_all.py >/dev/null || fail "unified regeneration guard"
python3 scripts/tests/test_provider_loss_guards.py >/dev/null || fail "provider loss guard regression tests"
python3 scripts/check-screenshot-branding.py || fail "screenshot branding"
python3 scripts/tests/test_screenshot_branding.py >/dev/null || fail "screenshot guard tests"
python3 scripts/tests/test_screenshot_freshness.py >/dev/null || fail "screenshot freshness guard tests"
python3 scripts/tests/test_capture_wiring.py >/dev/null || fail "capture wiring tests"
python3 scripts/tests/test_capture_app_window.py >/dev/null || fail "native capture tests"
python3 scripts/tests/test_dead_files.py >/dev/null || fail "dead-file guard tests"
python3 scripts/tests/test_removals.py >/dev/null || fail "removal registry tests"
python3 scripts/check-capture-coverage.py || fail "capture coverage"
python3 scripts/tests/test_capture_coverage.py >/dev/null || fail "capture coverage guard tests"
python3 scripts/tests/test_fleet_fixes.py >/dev/null || fail "fine-comb fleet fixes"
python3 scripts/tests/test_deep_audit.py >/dev/null || fail "deep audit wiring"
python3 scripts/tests/test_fleet2_fixes.py >/dev/null || fail "fine-comb wave 2 fixes"
python3 scripts/tests/test_dev_integrations.py >/dev/null || fail "dev integration installer tests"
python3 scripts/tests/test_adaptive_checks.py >/dev/null || fail "adaptive checks tests"
python3 scripts/tests/test_fleet3_fixes.py >/dev/null || fail "fleet wave 3 fixes"
python3 scripts/tests/test_repo_consistency.py >/dev/null || fail "workflow count guard tests"
python3 scripts/check-yara-boundary.py || fail "YARA boundary"
python3 scripts/tests/test_yara_boundary.py >/dev/null || fail "YARA guard tests"
python3 scripts/check-url-inspection-boundary.py || fail "URL inspection boundary"
python3 scripts/tests/test_url_inspection_boundary.py >/dev/null || fail "URL inspection boundary guard tests"
python3 scripts/check-clamav-upgrade-guidance.py || fail "ClamAV upgrade guidance"
python3 scripts/tests/test_clamav_upgrade_guidance.py >/dev/null || fail "ClamAV upgrade guidance tests"

step "Unused Rust dependencies (cargo machete)"
if command -v cargo-machete >/dev/null 2>&1; then
    machete_ok=0
    for attempt in 1 2 3; do
        if cargo machete 2>&1 | grep -q "didn't find any unused dependencies"; then
            machete_ok=1
            break
        fi
        sleep 1
    done
    [ "$machete_ok" -eq 1 ] || fail "unused Rust dependency (run cargo machete)"
else
    fail "cargo-machete is not installed; install it before running check-all.sh"
fi

step "Host ClamAV signature database (presence, age, EICAR)"
python3 scripts/tests/test_signature_check.py >/dev/null 2>&1 || fail "signature checker tests"
python3 scripts/check-signatures.py || fail "signature database"

step "Gettext current + well-formed"
python3 scripts/generate-translation-review.py --check >/dev/null || fail "translation review report stale"
python3 scripts/tests/test_translation_review.py >/dev/null || fail "translation review report tests"
./scripts/update-pot.sh --check >/dev/null || fail "POT stale"
./scripts/check-potfiles.sh >/dev/null || fail "potfiles coverage"
python3 scripts/check-gettext-sources.py >/dev/null || fail "gettext source extraction"
python3 scripts/tests/test_gettext_sources.py >/dev/null || fail "gettext source extraction guard tests"
./scripts/check-translations.sh >/dev/null || fail "translation catalogs"
python3 scripts/tests/test_merge_catalogs.py >/dev/null || fail "catalog merge helper could overwrite translations"
for po in po/*.po; do
    msgfmt -c --check-format -o /dev/null "$po" 2>/dev/null || fail "msgfmt $po"
    # A draft catalog (po/DRAFT_LINGUAS) legitimately holds untranslated and
    # fuzzy entries; check-translations.sh already treats them as present, and
    # this loop must agree or a tracked draft can never be committed.
    msgcmp_options=()
    if grep -qxF "$(basename "$po" .po)" po/DRAFT_LINGUAS 2>/dev/null; then
        msgcmp_options=(--use-untranslated --use-fuzzy)
    fi
    msgcmp "${msgcmp_options[@]}" "$po" po/linux-defender.pot >/dev/null 2>&1 || fail "msgcmp $po"
done

step "AI enforcement wiring (single source of truth, no duplicated rules)"
python3 scripts/check-ai-enforcement-wiring.py || fail "AI enforcement adapter drift"
python3 scripts/tests/test_ai_enforcement_wiring.py >/dev/null || fail "AI adapter generator guard tests"

step "Skill provenance + skill documentation wiring"
python3 - <<'PY' || fail "skill check"
import hashlib, json, re
from pathlib import Path
lock = json.load(open("skills-lock.json"))["skills"]
for name, meta in lock.items():
    p = Path(f"ai/skills/{name}/SKILL.md")
    if not p.exists():
        raise SystemExit(f"missing imported skill: {name}")
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    if h != meta.get("computedHash"):
        raise SystemExit(f"skill hash mismatch: {name} (lock {meta.get('computedHash')[:12]}, local {h[:12]})")
    # A skill's compiled guide may be reachable under two names (upstream's
    # AGENTS.md and the REFERENCE.md that replaced it upstream). Twin copies
    # must stay byte-identical, or one of them silently rots.
    twins = [alias for alias in (meta.get("aliases") or {}) if (p.parent / alias).exists()]
    canonical = meta.get("canonicalCompiled")
    if canonical:
        src = p.parent / canonical
        if not src.exists():
            raise SystemExit(f"{name}: canonical compiled guide {canonical} is missing")
        for alias in twins:
            if alias == canonical:
                continue
            if (p.parent / alias).read_bytes() != src.read_bytes():
                raise SystemExit(
                    f"{name}: {alias} drifted from {canonical}; regenerate it: "
                    f"cp ai/skills/{name}/{canonical} ai/skills/{name}/{alias}"
                )
# Every local skill must be discoverable from the AI entry-point documents,
# otherwise it is effectively forgotten by future agents/models.
# ...and a prose count of the skills may not drift from the tree. Adding a
# skill once left "Nine skills" behind in AGENTS.md; only sentences that count
# the whole set are checked, so a phrase about three imported skills is free.
WORDS = {3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
         9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
count = len(list(Path("ai/skills").glob("*/SKILL.md")))
expected = WORDS.get(count, str(count))
claims = (
    r"(?P<count>[A-Za-z]+|\d+) skills live in",
    r"AI hub:\*\* (?P<count>[A-Za-z]+|\d+) skills",
)
for doc in ("AGENTS.md", "docs/release/READINESS.md"):
    text = Path(doc).read_text()
    for pattern in claims:
        for found in set(re.findall(pattern, text, re.IGNORECASE)):
            if found.lower() != expected:
                raise SystemExit(f"{doc}: says '{found} skills' but ai/skills holds {expected}")
guides = "\n".join(
    Path(p).read_text() for p in ("AGENTS.md", "CLAUDE.md",
    "website/src/content/docs/docs/contributing/development.md") if Path(p).exists()
)
for skill in sorted(Path("ai/skills").glob("*/SKILL.md")):
    name = skill.parent.name
    if name not in guides:
        raise SystemExit(f"skill not wired into AGENTS.md/CLAUDE.md/dev guide: {name}")
PY

step "Doc indexes, ownership contract, complete map, and known-stale claims"
python3 scripts/check-doc-indexes.py || fail "doc index coverage"
python3 scripts/check-doc-ownership.py || fail "doc ownership contract (folder must declare what it owns)"
python3 scripts/check-revival-scope.py || fail "docs/revival/ has stopped being the ClamTk line and its release decision"
python3 scripts/tests/test_revival_scope.py >/dev/null || fail "revival scope guard tests"
python3 scripts/tests/test_cloud_actions.py >/dev/null || fail "cloud actions trigger tests"
python3 scripts/tests/test_code_scanning.py >/dev/null || fail "code scanning alert judgement tests"
python3 scripts/tests/test_doc_ownership.py >/dev/null || fail "doc ownership guard tests"
python3 scripts/generate-doc-map.py --check || fail "documentation map stale (run generate-doc-map.py)"
python3 scripts/check-stale-phrases.py || fail "stale documentation claim"
python3 scripts/tests/test_stale_phrases.py >/dev/null || fail "stale phrase guard tests"

step "Source invariants (apply path, retired event, CSP)"
python3 scripts/check-dependencies-inventory.py --check || fail "dependency inventory"
python3 scripts/tests/test_dependencies_inventory.py >/dev/null || fail "dependency inventory guard tests"
python3 scripts/check-advisory-policy.py || fail "cargo-deny and osv-scanner policy"
python3 scripts/tests/test_advisory_policy.py >/dev/null || fail "advisory policy guard tests"
python3 scripts/tests/test_zbus_policy.py >/dev/null || fail "zbus fixed-version policy guard tests"
python3 scripts/check-website-version.py || fail "website version"
python3 scripts/check-preview-nav.py || fail "the website preview no longer matches the app navigation"
python3 scripts/tests/test_preview_nav.py >/dev/null || fail "preview navigation guard tests"
python3 scripts/check-button-display.py || fail "button display utilities"
python3 scripts/check-palette-parity.py || fail "app/site palette parity"
python3 scripts/check-release-copy.py || fail "release copy"
python3 scripts/tests/test_release_copy.py >/dev/null || fail "release copy guard tests"
python3 scripts/check-semantic-colors.py || fail "caution states must not use error colours"
python3 scripts/check-rss-feed.py
python3 scripts/check-blog-widgets.py
python3 scripts/check-release-blog.py || fail "release blog posts drifted from the release template"
python3 scripts/tests/test_release_blog.py >/dev/null || fail "release blog guard tests"
python3 scripts/tests/test_verify_release.py >/dev/null || fail "release verifier guard tests"
python3 scripts/check-blog-discussions.py || fail "a blog post has no documented discussion thread"
python3 scripts/tests/test_blog_discussions.py >/dev/null || fail "blog discussion guard tests"
python3 scripts/check-site-security-headers.py || fail "RSS feed"
python3 scripts/check-source-invariants.py || fail "source invariants"
python3 scripts/check-mcp-tool-parity.py || fail "MCP tool parity"

step "Stale brand references"
STALE=$(grep -rniE 'clamui\.com|linx\.systems|clamui@|rooki\.xyz|io\.github\.linx' \
    --include='*.rs' --include='*.ts' --include='*.tsx' --include='*.toml' \
    --include='*.json' --include='*.yml' --include='*.yaml' --include='*.sh' \
    --include='*.md' --include='*.txt' --include='*.py' --include='*.mjs' \
    --include='*.css' --include='*.html' --include='*.awk' . 2>/dev/null \
    | grep -vE '^\./(target|node_modules|\.git|po|\.agents|ai/skills|docs/upstream|docs/revival|docs/clamui-fork)/' \
    | grep -vE '^\./docs/ledger/' \
    | grep -vE '^\./(parity-lock\.json|skills-lock\.json):' \
    | grep -vE '^\./(AGENTS|CHANGELOG|LICENSE)(\.md)?:' \
    | grep -vE '^\./scripts/(audit-consistency|check-all)\.sh:' \
    | grep -viE '\.var/app/io\.github|uninstall\.sh.*remove_file' || true)
[ -z "$STALE" ] || { printf '%s\n' "$STALE" >&2; fail "stale brand references in live files"; }

step "Dead frontend modules"
DEAD=""
for dir in desktop/src desktop/src/pages; do
    for f in "$dir"/*.ts "$dir"/*.tsx; do
        [ -f "$f" ] || continue
        base=$(basename "$f")
        mod=${base%.*}
        case "$mod" in index|main|vite-env|*.test) continue ;; esac
        if ! grep -rq --include='*.ts' --include='*.tsx' --exclude="$base" "\\b$mod\\b" desktop/src 2>/dev/null; then
            DEAD="$DEAD $f"
        fi
    done
done
[ -z "$DEAD" ] || { printf 'Dead modules:%s\n' "$DEAD" >&2; fail "unused frontend modules (wire or remove)"; }

step "Website sidebar + component wiring"
python3 - <<'PY' || fail "sidebar target missing"
import re
from pathlib import Path
cfg = Path("website/astro.config.mjs").read_text()
sidebar_docs = re.findall(r'"(docs(?:/[^"]*)?)"', cfg)
if not sidebar_docs:
    raise SystemExit("sidebar has no documented pages")
for doc_id in sidebar_docs:
    base = Path(f"website/src/content/docs/{doc_id}")
    if not any(p.exists() for p in (base.with_suffix(".md"), base.with_suffix(".mdx"), base / "index.md")):
        raise SystemExit(f"sidebar target missing: {doc_id}")
PY
python3 - <<'PY' || fail "unused website component"
from pathlib import Path
sources = [p.read_text() for p in Path("website/src").rglob("*.astro")]
# MDX docs may import a component directly (Versioned does), which is a real
# consumer even though no .astro file mentions it.
sources += [p.read_text() for p in Path("website/src").rglob("*.mdx")]
# Component overrides can be wired from Astro's config (e.g. Starlight's
# SocialIcons), not only imported by another .astro file.
config = Path("website/astro.config.mjs")
if config.exists():
    sources.append(config.read_text())
src = "\n".join(sources)
components = sorted(Path("website/src/components").glob("*.astro"))
if not components:
    raise SystemExit("website components directory is empty")
for comp in components:
    name = comp.stem
    if not any(name in line and ("import" in line or "components/" in line) for line in src.splitlines()):
        raise SystemExit(f"unused website component: {name}")
PY

printf '\nCHECK OK: all static consistency checks passed.\n'
