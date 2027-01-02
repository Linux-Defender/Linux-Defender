#!/usr/bin/env python3
"""Fail when repo-wide declarations drift: versions, identity, or inventories.

Checks that the application version agrees across the workspace manifest, the
Tauri crate, the desktop package, AppStream metadata, the Flatpak release notes,
and both AUR PKGBUILDs; that every package format uses the public app id; and
that every workflow and maintenance script is referenced somewhere so none is
forgotten.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = "io.github.linux_defender.linux-defender"
OLD_APP_ID = "io.github.linuxdefender.linuxdefender"
# Flathub derives a GitHub app ID from the repository URL: lowercase owner and
# repository, with hyphens in the owner replaced by underscores. Keep this
# pinned to the repository so a future rename cannot silently pick an ID that
# points at a different or nonexistent GitHub repository.
REPOSITORY_OWNER = "Linux-Defender"
REPOSITORY_NAME = "Linux-Defender"
EXPECTED_APP_ID = (
    f"io.github.{REPOSITORY_OWNER.lower().replace('-', '_')}.{REPOSITORY_NAME.lower()}"
)
# Tauri's config schema allows only ASCII alphanumerics, '-' and '.'; underscore
# is invalid, so tauri.conf.json uses the hyphenated build identifier while
# runtime.rs overrides config.identifier with APP_ID before the GTK app starts.
EXPECTED_TAURI_BUNDLE_IDENTIFIER = (
    f"io.github.{REPOSITORY_OWNER.lower()}.{REPOSITORY_NAME.lower()}"
)
TAURI_BUNDLE_IDENTIFIER = "io.github.linux-defender.linux-defender"
# Historical records and the 0.8.4 migration notes may name the old ID as a
# previous identity; no active code, package, site or guide may keep using it.
LEGACY_APP_ID_ALLOWED_FILES = {
    "scripts/check-repo-consistency.py",
    "REBRAND.md",
    "docs/clamui-fork/REBRAND.md",
    "docs/clamui-fork/PARITY-MATRIX.md",
    "docs/clamui-fork/STATUS.md",
    "docs/ledger/HISTORY.md",
    "docs/ledger/REQUESTS.md",
    "docs/release/READINESS.md",
    "docs/release/NOTES-0.8.4.md",
    "docs/release/NOTES-0.8.5.md",
    "docs/release/STORES.md",
    "CHANGELOG.md",
    "RELEASE_NOTES.md",
    "flathub/RELEASE_NOTES.md",
    "website/src/content/docs/blog/2026-12-22-linux-defender-0-8-1.md",
    "website/src/content/docs/blog/2026-12-26-linux-defender-0-8-4.md",
    "website/src/content/docs/blog/2026-12-29-linux-defender-0-8-5.md",
    "README.md",
    "flathub/README.md",
    "scripts/check-install-guidance.py",
    "website/src/content/docs/docs/installation.md",
    "website/src/content/docs/docs/troubleshooting.md",
    "website/mdx-reference/troubleshooting.mdx",
    "website/src/content/docs/docs/download.md",
    "website/src/content/docs/docs/guides/faq.md",
    "website/mdx-reference/installation.mdx",
    "website/mdx-reference/guides_faq.mdx",
}
EXPECTED_WORKFLOWS = {
    "a11y-desktop.yml", "auto-assign.yml", "build-all.yml", "build-appimage.yml", "build-arch.yml", "build-aur.yml", "build-deb.yml",
    "build-flatpak.yml", "build-rpm.yml", "build-sbom.yml", "build-snap.yml", "codeql.yml",
    "consistency.yml", "dependabot-refresh.yml", "dependency-audit.yml",
    "dependency-review.yml", "deploy-website.yml", "doc-links.yml", "i18n.yml",
    "fuzz.yml", "lint.yml", "main-health.yml", "nix.yml", "osv-scan.yml", "packages.yml", "packaging-sync.yml",
    "proof-html.yml", "release.yml", "reuse.yml", "scorecard.yml", "secret-scan.yml",
    "sign-release-tag.yml",
    "signature-database.yml", "test.yml", "upstream-freshness.yml", "website.yml",
    "zizmor.yml",
}
EXPECTED_CHECKS = {
    "check-all.sh", "check-ai-enforcement-wiring.py", "check-aur-consistency.py", "check-badges.py", "check-website-a11y.py",
    "check-build-wiring.py", "check-built-links.py", "check-cross-layer.py",
    "check-dead-files.py", "check-doc-indexes.py", "check-doc-links.py",
    "check-external-links.py", "check-host-tool-guidance.py", "check-integration-parity.py", "check-packaging-consistency.py",
    "check-packaging-freshness.py", "check-potfiles.sh", "check-repo-consistency.py",
    "check-signature-feeds.py", "check-signatures.py", "check-stale-phrases.py",
    "check-sway-integration.py", "check-translations.sh",
    "check-scripts-index.py", "check-watchers.py", "check-upstream-freshness.py", "check-upstream-urls.py", "check-workflows.py",
    "generate-doc-map.py", "generate-translation-review.py", "release-readiness.py",
    "check-compiled-catalogs.ts", "check-dependabot-config.py", "check-file-modes.py", "check-gate-wiring.py",
    "check-ipc-operations.py", "check-source-invariants.py",
    "check-support-parity.py", "check-url-list-layout.py", "check-repo-state.py",
    "check-boot-diagnostics.py", "check-clamav-upgrade-guidance.py", "check-format-coverage.py",
    "check-release-profile.py", "check-screenshot-branding.py",
    "check-unused-code-guard.py", "check-install-guidance.py", "check-packaging-license.py",
    "check-reuse-compliance.py", "check-advisory-policy.py", "sync-ai-adapters.py",
}


def read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def match(pattern: str, text: str, label: str, failures: list[str]) -> str:
    found = re.search(pattern, text, re.M)
    if not found:
        failures.append(f"cannot read {label}")
        return ""
    return found.group(1)


def tracked_texts() -> dict[str, str]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    texts: dict[str, str] = {}
    for rel in out.stdout.splitlines():
        p = ROOT / rel
        if not p.is_file():
            continue
        try:
            texts[rel] = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            texts[rel] = ""
    return texts


def main() -> int:
    failures: list[str] = []

    # Version agreement across every production and published surface. The
    # website constant and Tauri config are included here so a release bump
    # cannot update the Cargo workspace while stranding a packaged or site
    # version; check-website-version.py separately rejects stale prose versions.
    versions = {
        "workspace Cargo.toml": match(r'^version\s*=\s*"([^"]+)"', read("Cargo.toml"), "workspace version", failures),
        "Tauri Cargo.toml": match(r'^version\s*=\s*"([^"]+)"', read("desktop/src-tauri/Cargo.toml"), "Tauri version", failures),
        "Tauri config": match(r'"version"\s*:\s*"([^"]+)"', read("desktop/src-tauri/tauri.conf.json"), "Tauri config version", failures),
        "desktop package.json": match(r'"version"\s*:\s*"([^"]+)"', read("desktop/package.json"), "desktop version", failures),
        "MCP package.json": match(r'"version"\s*:\s*"([^"]+)"', read("ai/mcp/linux-defender-assist/package.json"), "MCP package version", failures),
        "Enforcement plugin": match(r'"version"\s*:\s*"([^"]+)"', read("ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json"), "enforcement plugin version", failures),
        "AppStream release": match(r'<release\s+version="([^"]+)"', read(f"data/{APP_ID}.metainfo.xml"), "AppStream release", failures),
        "Flatpak release notes": match(r"^# Linux Defender ([0-9.]+) release description", read("flathub/RELEASE_NOTES.md"), "Flatpak release notes", failures),
        "AUR app": match(r"^pkgver=([0-9.]+)$", read("arch/aur/PKGBUILD"), "AUR app version", failures),
        "AUR helper": match(r"^pkgver=([0-9.]+)$", read("arch/aur/linux-defender-privileged-helper/PKGBUILD"), "AUR helper version", failures),
        "website DOCUMENTED_VERSION": match(r'export const DOCUMENTED_VERSION = "([^"]+)"', read("website/src/content/latest-release.ts"), "website documented version", failures),
    }
    distinct = {v for v in versions.values() if v}
    if len(distinct) > 1:
        failures.append(f"version mismatch across layers: {versions}")

    # The MCP server must derive its reported version from package.json (which
    # is pinned above), never from a hand-maintained literal that can go stale.
    mcp_index = read("ai/mcp/linux-defender-assist/src/index.ts")
    if (
        'new URL("../package.json", import.meta.url)' not in mcp_index
        or "version: SERVER_VERSION" not in mcp_index
    ):
        failures.append("MCP server must read its version from package.json instead of hard-coding one")
    if re.search(r'new McpServer\(\{[^}]*version:\s*"', mcp_index):
        failures.append("MCP server declaration must not hard-code a semantic version")

    # Active desktop harness mocks must show the real app version, or visual and
    # accessibility checks regress against a version users never see. ClamAV
    # component versions (1.x) are intentionally separate.
    workspace_version = versions.get("workspace Cargo.toml", "")
    if workspace_version:
        for rel in (
            "desktop/a11y/mock-ipc.ts",
            "desktop/a11y/flows.mjs",
            "desktop/visual-harness.html",
        ):
            for found in re.findall(r'(?:app_)?version:\s*"(0\.\d+\.\d+)"', read(rel)):
                if found != workspace_version:
                    failures.append(
                        f"{rel} active app version {found} does not match workspace version {workspace_version}"
                    )

    # CI pins Bun 1.3.14, which reads lockfileVersion 1. A newer local Bun can
    # silently write v2 and break frozen installs in CI, so guard every tracked
    # Bun lockfile (desktop, desktop/a11y, website and the MCP assistant).
    bun_locks = (
        "ai/mcp/linux-defender-assist/bun.lock",
        "desktop/a11y/bun.lock",
        "desktop/bun.lock",
        "website/bun.lock",
    )
    for rel in bun_locks:
        lock = read(rel)
        if '"lockfileVersion": 1' not in lock:
            failures.append(f"{rel} is not lockfileVersion 1 (CI pins Bun 1.3.14)")

    # Public app identity in every package format.
    if APP_ID != EXPECTED_APP_ID:
        failures.append(
            f"public app id {APP_ID!r} does not match the Flathub GitHub mapping {EXPECTED_APP_ID!r}"
        )
    identity_files = [
        f"data/{APP_ID}.desktop",
        f"data/{APP_ID}.metainfo.xml",
        f"flathub/{APP_ID}.yml",
        f"flathub/{APP_ID}.local.yml",
    ]
    for rel in identity_files:
        if APP_ID not in read(rel):
            failures.append(f"public app id missing or wrong in {rel}")
    policy = read(f"data/{APP_ID}.policy")
    if f'<action id="{APP_ID}.apply-preferences">' not in policy:
        failures.append("Polkit action id does not match the public app id")
    if f"<icon_name>{APP_ID}</icon_name>" not in policy:
        failures.append("Polkit icon name does not match the public app id")
    tauri_conf = read("desktop/src-tauri/tauri.conf.json")
    if TAURI_BUNDLE_IDENTIFIER != EXPECTED_TAURI_BUNDLE_IDENTIFIER:
        failures.append(
            f"Tauri bundle identifier {TAURI_BUNDLE_IDENTIFIER!r} does not map to the repository "
            f"({EXPECTED_TAURI_BUNDLE_IDENTIFIER!r})"
        )
    if not re.fullmatch(r"[A-Za-z0-9.-]+", TAURI_BUNDLE_IDENTIFIER):
        failures.append(
            "Tauri bundle identifier uses characters rejected by the Tauri config schema "
            "(only ASCII letters, digits, '-' and '.' are allowed)"
        )
    tauri_identifier = match(
        r'"identifier"\s*:\s*"([^"]+)"',
        tauri_conf,
        "Tauri bundle identifier",
        failures,
    )
    if tauri_identifier and tauri_identifier != TAURI_BUNDLE_IDENTIFIER:
        failures.append(
            f"Tauri bundle identifier is {tauri_identifier!r}, expected "
            f"{TAURI_BUNDLE_IDENTIFIER!r} (Tauri-valid build id)"
        )
    if f"icons/{APP_ID}.png" not in tauri_conf:
        failures.append("Tauri config icon path does not use the public app id")
    runtime = read("desktop/src-tauri/src/runtime.rs")
    if f'const CANONICAL_LINUX_APPLICATION_ID: &str = "{APP_ID}";' not in runtime:
        failures.append("runtime.rs does not pin the canonical public app id")
    if "tauri_context.config_mut().identifier = CANONICAL_LINUX_APPLICATION_ID.into();" not in runtime:
        failures.append("runtime.rs does not override Tauri's config identifier with the public app id")

    # Additive-only guarantee: every individual workflow and check entry point
    # must remain present. Unification must not silently remove an old check.
    present_workflows = {p.name for p in (ROOT / ".github/workflows").glob("*.yml")}
    for name in sorted(EXPECTED_WORKFLOWS - present_workflows):
        failures.append(f"expected workflow was removed: {name}")
    for name in sorted(EXPECTED_CHECKS):
        if not (ROOT / "scripts" / name).exists():
            failures.append(f"expected check entry point was removed: scripts/{name}")
    build_all = read(".github/workflows/build-all.yml")
    for name in ("build-deb.yml", "build-rpm.yml", "build-arch.yml", "build-appimage.yml",
                 "build-flatpak.yml", "build-snap.yml", "build-aur.yml"):
        if name not in build_all:
            failures.append(f"build-all.yml no longer calls {name}")

    # CodeQL must scan every language the tree actually ships. Dropping one
    # from the matrix does not fail anything: it just stops producing alerts for
    # it, so the Security tab goes quiet while the gap widens. The job name is
    # checked too, because a name that lists fewer languages than the matrix
    # reads as proof of coverage that does not exist.
    codeql = read(".github/workflows/codeql.yml")
    codeql_config_path = ".github/codeql/codeql-config.yml"
    if codeql.count(f"config-file: {codeql_config_path}") < 2:
        failures.append(
            f"codeql.yml must pass config-file: {codeql_config_path} to both init steps "
            "(generated build output under target/ otherwise becomes code-scanning alerts)"
        )
    codeql_config = read(codeql_config_path)
    if not codeql_config:
        failures.append(f"missing CodeQL config: {codeql_config_path}")
    else:
        if "paths-ignore:" not in codeql_config or '"target/**"' not in codeql_config:
            failures.append(
                f"{codeql_config_path} must ignore target/** so CodeQL does not scan generated Cargo output"
            )
        if '"vendor/**"' not in codeql_config:
            failures.append(
                f"{codeql_config_path} must ignore vendor/** so CodeQL does not report third-party crate findings as project alerts"
            )
    matrix = re.search(r"^\s*languages:\s*(\S[^\n]*)$", codeql, re.M)
    if not matrix:
        failures.append("codeql.yml declares no languages matrix")
    else:
        scanned = {item.strip() for item in matrix.group(1).split(",") if item.strip()}
        shipped = {"actions": True}
        shipped["javascript-typescript"] = (ROOT / "desktop/src").is_dir()
        shipped["python"] = any((ROOT / "scripts").glob("*.py"))
        shipped["rust"] = (ROOT / "Cargo.toml").exists()
        for language, present in shipped.items():
            if present and language not in scanned:
                failures.append(
                    f"codeql.yml does not scan '{language}' although the tree ships it"
                )
        for language in sorted(scanned - {name for name, present in shipped.items() if present}):
            failures.append(f"codeql.yml scans '{language}', which this tree does not ship")
        title = re.search(r"^    name: Analyze (.+)$", codeql, re.M)
        if title:
            for language, present in shipped.items():
                if not present:
                    continue
                label = {"javascript-typescript": "JavaScript/TypeScript", "python": "Python",
                         "rust": "Rust", "actions": "actions"}[language]
                if label.lower() not in title.group(1).lower():
                    failures.append(
                        f"codeql.yml job name does not mention '{label}' although it is scanned"
                    )

    # The universal guide must state the real workflow counts: a stale number
    # here is exactly the kind of quiet drift the audit exists to catch.
    workflow_files = sorted((ROOT / ".github/workflows").glob("*.yml"))
    scheduled = sum(
        1 for p in workflow_files if "schedule:" in p.read_text(encoding="utf-8", errors="replace")
    )
    agents = read("AGENTS.md")
    claimed_workflows = match(r"All (\d+) workflows are badged", agents, "AGENTS.md workflow count", failures)
    claimed_scheduled = match(r"(\d+) scheduled workflows", agents, "AGENTS.md scheduled workflow count", failures)
    if claimed_workflows and int(claimed_workflows) != len(workflow_files):
        failures.append(f"AGENTS.md claims {claimed_workflows} workflows; found {len(workflow_files)}")
    if claimed_scheduled and int(claimed_scheduled) != scheduled:
        failures.append(f"AGENTS.md claims {claimed_scheduled} scheduled workflows; found {scheduled}")

    refresh = read(".github/workflows/dependabot-refresh.yml")
    for branch in ("dependabot/cargo/**", "dependabot/bun/**", "dependabot/npm_and_yarn/**"):
        if f"      - '{branch}'\n" not in refresh:
            failures.append(f"dependabot-refresh.yml lost the Dependabot push trigger {branch}")
    if not re.search(r"^concurrency:\n(?:  #[^\n]*\n)*  group: dependabot-refresh\s*$", refresh, re.M):
        failures.append(
            "dependabot-refresh.yml concurrency group must serialize push and manual runs "
            "so they cannot race publishing to the same branch"
        )
    if "sender.login == 'dependabot[bot]'" not in refresh:
        failures.append("dependabot-refresh.yml push trigger lost the Dependabot sender guard")
    if "eligible=false" not in refresh or "if: needs.generate.outputs.eligible == 'true'" not in refresh:
        failures.append("dependabot-refresh.yml lost the skipped-update eligibility gate")
    for expected in ("refs/heads/main", '.base.ref == "main"'):
        if expected not in refresh:
            failures.append(f"dependabot-refresh.yml no longer targets main: {expected}")
    nix_workflow = read(".github/workflows/nix.yml")
    if "bash scripts/check-nix-yarn-hash.sh" not in nix_workflow:
        failures.append("nix.yml no longer runs scripts/check-nix-yarn-hash.sh")
    if "expected_sha:" not in nix_workflow or "Verify dispatched commit" not in nix_workflow:
        failures.append("nix.yml lost the dispatched expected_sha guard used by Dependabot refresh")
    if not re.search(
        r'if ! git diff --quiet "\$BASE_SHA" "\$HEAD_SHA" -- desktop/yarn\.lock; then\n'
        r'(?:.*\n)*?\s+dispatch_workflow nix\.yml',
        refresh,
    ):
        failures.append(
            "dependabot-refresh.yml no longer dispatches nix.yml when desktop/yarn.lock changes"
        )
    if "dispatch_workflow()" not in refresh or "produced no run on $HEAD_SHA" not in refresh:
        failures.append(
            "dependabot-refresh.yml must poll each dispatched workflow and fail when no run is created"
        )
    if not re.search(r"for workflow in [^\n]*osv-scan\.yml[^\n]*; do", refresh):
        failures.append("dependabot-refresh.yml no longer dispatches osv-scan.yml")
    main_health = read(".github/workflows/main-health.yml")
    if '17,47 * * * *' not in main_health:
        failures.append("main-health.yml must sweep twice an hour")
    for conclusion in ('"failure"', '"timed_out"', '"startup_failure"', '"cancelled"'):
        if f'.conclusion == {conclusion}' not in main_health:
            failures.append(f"main-health.yml must track main runs ending in {conclusion}")

    # A workflow must not reason about a trigger it no longer declares. This is
    # how `dependabot-refresh.yml` kept a dead `EVENT_NAME == pull_request_target`
    # branch and an always-empty `github.event.pull_request.head.sha` after its
    # trigger was removed: a condition that can never be true, which reads as a
    # live guard to anyone auditing it.
    event_payloads = {
        "pull_request": "pull_request",
        "pull_request_target": "pull_request_target",
        "issue": "issues",
        "issues": "issues",
        "release": "release",
        "schedule": "schedule",
        "workflow_run": "workflow_run",
        "discussion": "discussion",
        "comment": "issue_comment",
    }
    for path in workflow_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        declared = set(re.findall(r"^ {2}([A-Za-z_]+):", text, re.M))
        for literal in set(re.findall(
                r"""(?:github\.event_name|EVENT_NAME|GITHUB_EVENT_NAME)[\s"']*(?:==|!=)[\s"']*([a-z_]+)""",
                text)):
            if literal not in declared:
                failures.append(
                    f"{path.name}: compares the event name to '{literal}', which it does not declare"
                )
        # `${{ github.event.pull_request.number || inputs.pr_number }}` is a
        # deliberate fallback for a dispatch-only workflow, so a payload read
        # inside an expression that has a `||` alternative is fine.
        for expression in re.findall(r"\$\{\{([^}]*)\}\}", text):
            if "||" in expression:
                continue
            for payload in set(re.findall(r"github\.event\.([a-z_]+)\.", expression)):
                expected = event_payloads.get(payload)
                if expected and expected not in declared:
                    failures.append(
                        f"{path.name}: reads github.event.{payload}.* but does not declare '{expected}'"
                    )


    texts = tracked_texts()
    corpus = "\n".join(texts.values())

    # Retired identity guard: only named historical/migration records may
    # mention the pre-0.8.4 app ID or policy action. This catches a missed
    # desktop file, package recipe, website guide or script after the rename.
    legacy_action = "io.github.linux_defender.linuxdefender"
    for rel, text in texts.items():
        if rel in LEGACY_APP_ID_ALLOWED_FILES:
            continue
        if OLD_APP_ID in text or legacy_action in text:
            failures.append(f"legacy app id remains in active file: {rel}")

    # Every workflow must be discoverable by filename or by its `name:` value.
    for p in sorted((ROOT / ".github/workflows").glob("*.yml")):
        rel = p.relative_to(ROOT).as_posix()
        external = "\n".join(text for path, text in texts.items() if path != rel)
        name_match = re.search(r"^name:\s*(.+)$", p.read_text(encoding="utf-8"), re.M)
        names = {p.name}
        if name_match:
            names.add(name_match.group(1).strip().strip("\"'"))
        if not any(n in external for n in names):
            failures.append(f"workflow not referenced in docs or tooling: {rel}")

    # Every maintenance script must be referenced by a doc, workflow, or manifest.
    for p in sorted((ROOT / "scripts").glob("*")):
        if not p.is_file() or p.suffix not in {".sh", ".py", ".ts"}:
            continue
        rel = p.relative_to(ROOT).as_posix()
        if p.name not in corpus:
            failures.append(f"maintenance script not referenced anywhere: {rel}")

    # A manual update must restart the freshclam service, not signal its PID.
    # freshclam can exit when SIGUSR1 arrives during a download, which leaves
    # the machine with no update service at all, and a bare PID can also be
    # stale by the time it is signalled.
    updater = read("crates/linux-defender-core/src/updater.rs")
    if not updater:
        failures.append("cannot read crates/linux-defender-core/src/updater.rs")
    else:
        # `terminate_group` legitimately sends signals to a scan's process
        # group, so only the freshclam wake-up signal is banned here. Prose may
        # still explain why it is gone.
        if re.search(r'"SIGUSR1"(?!\s+(?:in|arrives))', updater):
            failures.append(
                "updater.rs still sends SIGUSR1; manual updates must restart the "
                "resolved freshclam unit instead of signalling a PID"
            )
        if "fn restart_service(" not in updater:
            failures.append("updater.rs lost restart_service, the freshclam restart path")
        elif '"--no-block"' not in updater:
            failures.append("the freshclam restart must use --no-block so it does not wait on the unit")
        if "service_confirmed" not in updater:
            failures.append("a freshclam service update must still confirm the database changed")
        if "service_database_current" not in updater:
            failures.append("a freshclam service update must report an already-current database")
        tray = read("desktop/src-tauri/src/tray.rs")
        if "fn update_outcome(" not in tray or "service_database_current" not in tray:
            failures.append("the tray must classify confirmed, current and unconfirmed service updates")
        database_ui = read("desktop/src/pages/Database.tsx")
        if "service_database_current" not in database_ui:
            failures.append("the Database page must explain an already-current service update")

        # A failed custom signature source must stay structured, credential-safe
        # and wired to the Preferences database row. Each layer is checked here
        # because a renamed field or dropped button otherwise compiles cleanly
        # while the user loses the only path to the failing source.
        source_struct = re.search(
            r"pub struct FailedCustomSource \{(?P<body>.*?)\n\}", updater, re.S
        )
        if not source_struct:
            failures.append("updater.rs lost the FailedCustomSource struct")
        else:
            fields = set(re.findall(r"\bpub\s+([a-z_]+)\s*:", source_struct.group("body")))
            if fields != {"origin", "fingerprint", "http_status"}:
                failures.append(
                    "FailedCustomSource fields must stay origin/fingerprint/http_status "
                    f"(raw URLs or secrets must never be serialized): {sorted(fields)}"
                )
        for required in (
            "CUSTOM_URL_ABORT",
            "fn failed_custom_source(",
            "pub failed_custom_source: Option<FailedCustomSource>",
            "FreshClam could not update a custom signature database from {origin}",
            "sha256_hex(url)",
        ):
            if required not in updater:
                failures.append(f"updater.rs lost failed custom-source contract: {required}")
        # CodeQL's rust/cleartext-logging rule treats Rust assertion failure
        # output as a log sink. Never interpolate a failed-source message or
        # serialized result into an assert! format string; assert on the value
        # and keep the failure message static.
        secret_bearing_assertion = re.compile(
            r'"(?:[^"\\]|\\.)*\{(?:message|masked|json|parsed_json)[^}]*\}"'
        )
        leaked_assertion = secret_bearing_assertion.search(updater)
        if leaked_assertion:
            failures.append(
                "updater.rs interpolates potentially secret-bearing data into assertion "
                f"output ({leaked_assertion.group(0)}); CodeQL treats assertion failure "
                "messages as log sinks (rust/cleartext-logging), so keep them static"
            )
        # Live update results must redact before localizing: the reverse order
        # replaces the promised safe https origin with [REDACTED_URL].
        live_updater = updater.split("#[cfg(test)]", 1)[0]
        localized_count = len(re.findall(r"localize_result\(ctx, &mut result\);", live_updater))
        ordered_count = len(re.findall(
            r"redact_result\(&mut result\);\s*localize_result\(ctx, &mut result\);",
            live_updater,
        ))
        if localized_count < 3 or ordered_count != localized_count:
            failures.append(
                "updater.rs must redact update results before localizing failed-source "
                f"messages (localize {localized_count}, ordered {ordered_count})"
            )

        failed_source_ui = read("desktop/src/pages/Database.tsx")
        for required in (
            "failed_custom_source?: FailedCustomSource",
            "function isFailedCustomSource(",
            "Open database settings",
            "database-failed-source",
            "onOpenCustomSources(failedSource.fingerprint)",
        ):
            if required not in failed_source_ui:
                failures.append(f"Database.tsx lost failed custom-source UI contract: {required}")
        if "FailedCustomSource" in failed_source_ui and re.search(
            r"type FailedCustomSource = \{(?P<body>.*?)\n\};", failed_source_ui, re.S
        ):
            ui_fields = set(re.findall(
                r"\b([a-z_]+)\??:",
                re.search(r"type FailedCustomSource = \{(?P<body>.*?)\n\};", failed_source_ui, re.S).group("body"),
            ))
            if ui_fields != {"origin", "fingerprint", "http_status"}:
                failures.append(
                    "frontend FailedCustomSource must stay origin/fingerprint/http_status only "
                    f"(do not render raw URLs): {sorted(ui_fields)}"
                )
        app_ui = read("desktop/src/App.tsx")
        if "customSource: fingerprint" not in app_ui or "setCustomSourceRequest" not in app_ui:
            failures.append("App.tsx lost Preferences custom-source navigation state")
        preferences_ui = read("desktop/src/pages/Preferences.tsx")
        if "customSourceRequest" not in preferences_ui or "failedSourceFingerprint" not in preferences_ui:
            failures.append("Preferences.tsx lost failed-source forwarding to Database config")
        config_ui = read("desktop/src/pages/ConfigPreferences.tsx")
        for required in (
            "failedSourceFingerprint",
            "freshclamStringValue(url)",
            'crypto.subtle.digest("SHA-256"',
            "visibleCustomUrlsForFailedSource(",
            "<mark ref={failedSourceMark}>",
            'scrollIntoView({ block: "nearest" })',
            "const source = freshclamStringValue(url) ?? url;",
            "isUrlhausFeed(source)",
            "moveVisibleEntry(values, visible, item, -1)",
            "moveVisibleEntry(values, visible, item, 1)",
            "failedSourceRow.current?.focus({ preventScroll: true })",
            "document.activeElement === failedSourceRow.current",
            "frame = window.requestAnimationFrame(focusFailedSource);",
            "ref={highlighted ? failedSourceRow : undefined}",
            "tabIndex={highlighted ? -1 : undefined}",
            'aria-current={highlighted ? "true" : undefined}',
            "visibleIndex === 0",
            "visibleIndex === visible.length - 1",
        ):
            if required not in config_ui:
                failures.append(f"ConfigPreferences.tsx lost failed-source highlighting contract: {required}")
        suggested_ui = read("desktop/src/suggestedUrls.ts")
        for required in (
            "import { freshclamStringValue } from \"./configDraft\"",
            "export function visibleCustomUrlsForFailedSource(",
            "function effectiveUrl(url: string): string",
            "const source = effectiveUrl(url)",
            "return freshclamStringValue(url) ?? url;",
            "isUrlhausFeed(source)",
            "includes(source)",
        ):
            if required not in suggested_ui:
                failures.append(f"suggestedUrls.ts lost FailedSource provider normalization contract: {required}")
        path_list_ui = read("desktop/src/pathList.ts")
        if "export function moveVisibleEntry" not in path_list_ui or "visibleIndex + offset" not in path_list_ui:
            failures.append("pathList.ts lost moveVisibleEntry for visible-row moves around hidden feeds")
        draft_ui = read("desktop/src/configDraft.ts")
        for required in (
            "export function freshclamStringValue(",
            "lastIndexOf('\"')",
            'indexOf("#")',
        ):
            if required not in draft_ui:
                failures.append(f"configDraft.ts lost ClamAV optparser parity contract: {required}")
        # Current release state and reviewed upstream pin must stay truthful
        # for the v0.8.5 release line, following v0.8.4.
        current_version = versions.get("workspace Cargo.toml", "")
        if current_version in {"0.8.4", "0.8.5"}:
            release_notes = read("RELEASE_NOTES.md")
            for required in (
                f"# Linux Defender {current_version}",
                "Release status:",
                f"`v{current_version}` is the latest published release, following "
                + ("`v0.8.4`" if current_version == "0.8.5" else "`v0.8.3`"),
                "Flatpak has no Flathub listing yet",
            ):
                if required not in release_notes:
                    failures.append(f"RELEASE_NOTES.md lost published-release status contract: {required}")
            for stale in (
                "prepared for signing and publication",
                "prepared for release",
                "not yet tagged or published",
                "remains the latest published release",
            ):
                if stale in release_notes:
                    failures.append(f"RELEASE_NOTES.md still contains stale prepared-state claim: {stale}")
            prior_version = "0.8.4" if current_version == "0.8.5" else "0.8.3"
            for rel in (
                "README.md",
                "SECURITY.md",
                "appimage/README.md",
                "flathub/README.md",
                "website/src/content/docs/docs/index.md",
                "website/mdx-reference/index.mdx",
                "website/src/content/docs/docs/installation.md",
                "website/mdx-reference/installation.mdx",
                "website/src/content/docs/docs/download.md",
                "website/src/content/docs/docs/getting-started.md",
                "website/src/content/docs/docs/guides/faq.md",
                "website/mdx-reference/guides_faq.mdx",
                "website/src/content/docs/docs/guides/scanning.md",
                "website/mdx-reference/guides_scanning.mdx",
                "website/src/content/docs/docs/troubleshooting.md",
                "website/mdx-reference/troubleshooting.mdx",
                "website/src/content/docs/docs/contributing/development.md",
                "website/src/content/docs/docs/contributing/security.md",
                "website/src/content/docs/docs/contributing/signing.md",
                "website/mdx-reference/contributing_signing.mdx",
                "website/src/content/docs/docs/reference/configuration.md",
            ):
                text = read(rel)
                if prior_version not in text or current_version not in text:
                    failures.append(f"{rel} must distinguish published v{current_version} from prior v{prior_version}")
                cur = re.escape(current_version)
                for pattern, label in (
                    (rf"v?{cur}`? is (?:still )?(?:prepared|unpublished|not yet)", f"claims v{current_version} is still prepared/unpublished"),
                    (rf"v?{cur}`? (?:GitHub )?release (?:will|is expected to) (?:attach|publish|provide)", f"describes published v{current_version} assets in future tense"),
                    (rf"v?{cur}`? tag is not published", f"claims v{current_version} tag is not published"),
                    (rf"when `?v?{cur}`? is published", f"claims v{current_version} is not yet published"),
                    (rf"when published, the `?v?{cur}", f"claims v{current_version} is not yet published"),
                ):
                    if re.search(pattern, text):
                        failures.append(f"{rel} {label} while v{current_version} is published")
            if f"**{current_version} is the latest published release**" not in read("README.md"):
                failures.append(f"README.md lost the published v{current_version} release marker")
            if f"currently `v{current_version}`, following `v{prior_version}`" not in read("SECURITY.md"):
                failures.append(f"SECURITY.md lost the published v{current_version} release marker")
            if current_version == "0.8.5":
                blog = read("website/src/content/docs/blog/2026-12-29-linux-defender-0-8-5.md")
                for required in (
                    "Linux Defender 0.8.5 is available from the",
                    "latest published release, following `v0.8.4`",
                    "`c725ffed`",
                    "2,140/2,140-message catalog",
                ):
                    if required not in blog:
                        failures.append(f"release blog lost published-state/upstream contract: {required}")
                for stale in (
                    "Release status: prepared",
                    "prepared for signing and publication",
                    "not yet tagged or published",
                    "When published, Linux Defender 0.8.5",
                ):
                    if stale in blog:
                        failures.append(f"release blog still contains stale prepared-state claim: {stale}")
                for rel in (
                    "docs/release/NOTES-0.8.5.md",
                    "CHANGELOG.md",
                    "parity-lock.json",
                    "docs/clamui-fork/PARITY-MATRIX.md",
                    "docs/clamui-fork/STATUS.md",
                    "docs/translations/README.md",
                ):
                    if "2,140" not in read(rel):
                        failures.append(f"{rel} lost the current 2,140-message catalog count")
                if "/blog/2026-12-29-linux-defender-0-8-5/" not in read("website/scripts/axe.mjs"):
                    failures.append("website axe matrix lost the current 0.8.5 release blog post")
                if "/blog/2026-12-29-linux-defender-0-8-5/index.html" not in read("website/lighthouserc.cjs"):
                    failures.append("Lighthouse coverage lost the current 0.8.5 release blog post")
            lock = read("parity-lock.json")
            if '"commit": "17b492b04cc23bab13c622b1a87b7b826cd0ba41"' not in lock:
                failures.append("parity-lock.json lost the reviewed ClamUI commit 17b492b0")
        troubleshooting = read("website/src/content/docs/docs/troubleshooting.md")
        if "Open database settings" not in troubleshooting or "without exposing API keys" not in troubleshooting:
            failures.append("troubleshooting.md lost the failed custom-source jump guidance")

    # Quitting must never silently cancel a running scan. The window close and
    # the in-app Quit ask first; tray Quit used to call force_exit directly and
    # killed scans without a word. Every quit entry point has to reach the same
    # confirmation, so the tray path is pinned to it here.
    runtime = read("desktop/src-tauri/src/runtime.rs")
    tray_quit = re.search(r'if event == "quit" \{(?P<body>.*?)\n                \} else if', runtime, re.S)
    if not tray_quit:
        failures.append("cannot find the tray quit handler in runtime.rs")
    else:
        body = tray_quit.group("body")
        if "scan_active()" not in body:
            failures.append("tray quit no longer checks whether a scan is running")
        if "close-requested" not in body:
            failures.append(
                "tray quit must ask for confirmation through 'close-requested' "
                "instead of quitting a running scan"
            )
        if "force_exit(app)" in body and "else" not in body:
            failures.append("tray quit must only exit directly when no scan is running")
    app = read("desktop/src/App.tsx")
    if re.search(r'event\.event === "close-requested"', app) and 'intent === "quit"' not in app:
        failures.append(
            "the close-requested handler must honour the intent so a confirmed "
            "tray quit actually quits instead of minimising"
        )

    try:
        lock_doc = json.loads(read("parity-lock.json"))
        lazaret = lock_doc.get("sources", {}).get("lazaret", {})
        if lazaret.get("source") != "wvhulle/lazaret":
            failures.append("parity-lock.json lost the wvhulle/lazaret mirror source")
        if lazaret.get("commit") != "b3827bedab04940958e36d290a0a17bfb7493191":
            failures.append("parity-lock.json lost the reviewed Lazaret commit b3827bed")
        lazaret_release = lazaret.get("release")
        if (
            not isinstance(lazaret_release, dict)
            or lazaret_release.get("tag") is not None
            or lazaret_release.get("digest") is not None
        ):
            failures.append(
                "the Lazaret GitHub mirror must stay release-less; Codeberg owns its releases"
            )
    except Exception as exc:
        failures.append(f"parity-lock.json cannot be parsed for the Lazaret pin: {exc}")

    if failures:
        print("Repository consistency failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} repository consistency failure(s)", file=sys.stderr)
        return 1
    print(f"Repository consistency OK: version {versions['workspace Cargo.toml']}, "
          f"id {APP_ID}, workflows and scripts all referenced")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
