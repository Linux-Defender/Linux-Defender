#!/usr/bin/env python3
"""Fail when a hard-won behavior or security contract is silently reverted.

These are small, explicit source-level invariants that no generic linter can
see and that unit tests do not cover (the affected code is a React effect or a
Tauri config value). Each entry records *why* it exists so a future change can
either keep it or deliberately update this file with a reviewed decision.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {"node_modules", "target", "dist", ".git", ".astro"}

# (name, roots, suffixes, pattern, reason)
FORBIDDEN = (
    (
        "URLhaus feed written without an explicit apply",
        ("desktop/src",),
        (".ts", ".tsx"),
        re.compile(r"urlhausApplyPending"),
        "the feed is added to the freshclam draft only; Save & Apply is the single write path",
    ),
    (
        "URLhaus notification claims automatic application",
        ("desktop/src", "po"),
        (".ts", ".tsx", ".po"),
        re.compile(r"URLhaus feed added to the draft and applied automatically"),
        "the draft is not applied until the user chooses Save & Apply",
    ),
    (
        "retired event channel",
        ("desktop/src", "desktop/src-tauri", "crates"),
        (".ts", ".tsx", ".rs"),
        re.compile(r"clamui-event"),
        "the core emits linux-defender-event; clamui-event is retired",
    ),
    (
        "blanket Flatpak filesystem grant",
        ("flathub",),
        (".yml",),
        re.compile(r"--filesystem=host\b"),
        "host access must go through flatpak-spawn and the document portal",
    ),
    (
        "internal CLI binary shown on the website",
        ("website/src/components",),
        (".astro",),
        re.compile(r"linux-defender-cli"),
        "visitors must copy the product command linux-defender",
    ),
    (
        "global close key in the GUI test",
        ("scripts/test-close-dialog.sh",),
        (".sh",),
        re.compile(r"xdotool key\s+.*(?:alt\+F4|Escape)"),
        "a global key can close an unrelated application; use windowclose",
    ),
    (
        "unquoted eval in a maintenance script",
        ("scripts",),
        (".sh",),
        re.compile(r'eval\s+"\$\('),
        "eval of tool output executes untrusted text; parse geometry with sed",
    ),
    (
        "global key sent by the close-dialog test",
        ("scripts/test-close-dialog.sh",),
        (".sh",),
        re.compile(r'xdotool\s+key\s+[^\n]*(?:alt\+F4|Escape)'),
        "a global key can close another application; use windowclose",
    ),
    (
        "auto-opened external page in Scan dialog",
        ("desktop/src/pages/Scan.tsx",),
        (".tsx",),
        re.compile(r'if \(action === "open_website"\) \{[\s\S]{0,300}await\s+openExternal\(VT_UPLOAD_URL\)'),
        "external navigation must be an explicit user action",
    ),
    (
        "fast-changing progress live region",
        ("desktop/src/ScanProgressPanel.tsx",),
        (".tsx",),
        re.compile(r'aria-live="polite"'),
        "per-file progress must not be announced continuously",
    ),
    (
        "stale dev command on the website",
        ("website/src/components/InstallTabs.astro",),
        (".astro",),
        re.compile(r'bun run tauri dev'),
        "the canonical local command is ./scripts/local-run.sh --pull",
    ),
    (
        "functional syntax on a plain pseudo-class",
        ("desktop/src", "website/src"),
        (".css",),
        re.compile(r":(?:active|hover|focus|focus-visible|focus-within|checked|disabled|enabled|visited|link|target|first-child|last-child|only-child|empty|root)\("),
        "plain pseudo-classes take no arguments; one malformed selector makes the browser discard the whole rule",
    ),
    (
        "modal inerting its own container",
        ("desktop/src/Modal.tsx",),
        (".tsx",),
        re.compile(r'querySelector[^\n]*\.app-shell|\.inert\s*=\s*true'),
        "the dialog lives inside .app-shell; inerting that container makes every close-dialog button dead",
    ),
)

# The Tauri CSP must stay restrictive; these substrings are the reviewed policy.
CSP_FILE = ROOT / "desktop/src-tauri/tauri.conf.json"
PROOF_WORKFLOW = ROOT / ".github/workflows/proof-html.yml"
CODEQL_WORKFLOW = ROOT / ".github/workflows/codeql.yml"

# proof-html v2 renamed inputs and the old broad base-path rewrite also broke
# absolute GitHub repository URLs. A Dependabot action bump silently changed
# both, so keep the reviewed configuration explicit.
PROOF_FORBIDDEN = (
    (re.compile(r"url_ignore_re"), "v2 uses ignore_url_re / disable_external"),
    (re.compile(r"empty_alt_ignore"), "v2 uses ignore_empty_alt"),
    (re.compile(r"s\|/Linux-Defender/\|/\|g"), "the broad rewrite corrupts github.com/Linux-Defender/... URLs"),
    (re.compile(r"check_css:\s*true"), "v2's CSS validator rejects modern @property syntax"),
)
PROOF_REQUIRED = (
    "check_html: false",
    "check_css: false",
    "ignore_empty_alt: true",
    "disable_external: true",
)
CSP_REQUIRED = (
    "default-src 'self'",
    "connect-src 'self' ipc: http://ipc.localhost",
    "script-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
    "form-action 'none'",
)
CSP_FORBIDDEN = (
    re.compile(r"connect-src[^;\"]*\*"),
    re.compile(r"script-src[^;\"]*'unsafe-(?:inline|eval)'"),
    re.compile(r"style-src[^;\"]*'unsafe-inline'"),
    re.compile(r"'unsafe-eval'"),
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def iter_files(roots: tuple[str, ...], suffixes: tuple[str, ...]):
    for root in roots:
        base = ROOT / root
        candidates = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in candidates:
            if not path.is_file() or path.suffix not in suffixes:
                continue
            if SKIP_PARTS & set(path.relative_to(ROOT).parts):
                continue
            yield path


def main() -> int:
    failures: list[str] = []

    for name, roots, suffixes, pattern, reason in FORBIDDEN:
        for path in iter_files(roots, suffixes):
            text = path.read_text(encoding="utf-8", errors="replace")
            for number, line in enumerate(text.splitlines(), start=1):
                if line.lstrip().startswith("#~"):
                    continue  # obsolete gettext entries are history, not behavior
                if pattern.search(line):
                    failures.append(
                        f"{path.relative_to(ROOT)}:{number}: {name} — {reason}"
                    )

    csp = read(CSP_FILE)
    for required in CSP_REQUIRED:
        if required not in csp:
            failures.append(
                f"{CSP_FILE.relative_to(ROOT)}: CSP lost '{required}' "
                "(reviewed Tauri policy; update deliberately, not by accident)"
            )
    for pattern in CSP_FORBIDDEN:
        match = pattern.search(csp)
        if match:
            failures.append(
                f"{CSP_FILE.relative_to(ROOT)}: CSP allows {match.group(0)!r} "
                "(inline/eval script is never permitted)"
            )

    proof = read(PROOF_WORKFLOW)
    for pattern, reason in PROOF_FORBIDDEN:
        if pattern.search(proof):
            failures.append(
                f"{PROOF_WORKFLOW.relative_to(ROOT)} uses {pattern.pattern!r}: {reason}"
            )
    for required in PROOF_REQUIRED:
        if required not in proof:
            failures.append(
                f"{PROOF_WORKFLOW.relative_to(ROOT)} lost '{required}' "
                "(reviewed proof-html v2 configuration)"
            )

    release = read(ROOT / ".github/workflows/release.yml")
    for required in (
        "debs/* rpms/* archs/* appimages/* flatpaks/*",
        "sha256sum -- * > SHA256SUMS",
        "files: release-assets/*",
        "pattern: appimage-package-*",
        "linux-defender-x86_64.flatpak.asc",
        "release-assets/SHA256SUMS.asc",
        "inputs.dry_run != true",
    ):
        if required not in release:
            failures.append(f"release.yml lost packaged release asset/checksum coverage: {required}")

    appimage = read(ROOT / "appimage/build-appimage.sh")
    for required in (
        "libwebkit2gtk-*.so*",
        "libgtk-3.so*",
        # A dangling root product-name desktop symlink makes the AppImage
        # runtime crash in getdelim() before the app's AppRun can start.
        r"\( -type f -o -type l \) -name '*.desktop' -delete",
        "x86_64|aarch64",
        'ARCH="$HOST_ARCH"',
        "--runtime-file",
        "${HOST_ARCH}.AppImage",
    ):
        if required not in appimage:
            failures.append(f"AppImage build/verification lost {required}")

    appimage_workflow = read(ROOT / ".github/workflows/build-appimage.yml")
    for required in (
        "--detach-sign",
        "--passphrase-fd 0",
        "--output \"$signature\"",
        "gpgv --keyring \"$keyring\"",
        "ubuntu-22.04-arm",
        "Verify runner architecture",
        "RUNTIME_SHA256",
        "APPIMAGE_RUNTIME=$GITHUB_WORKSPACE",
        "--appimage-extract-and-run",
        "--runtime-file",
        'ARCH="$ARCHITECTURE"',
        "name: appimage-package-${{ matrix.architecture }}",
    ):
        if required not in appimage_workflow:
            failures.append(f"AppImage release verification lost {required}")

    # The AppImage launch-directory fix restores the caller's cwd at startup.
    # WebKitGTK's bundled helper path is relative to $APPDIR/usr, so the GUI
    # must return there after single-instance plugin setup and before the
    # webview is created, or it cannot spawn WebKitNetworkProcess.
    common = read(ROOT / "crates/linux-defender-core/src/common.rs")
    runtime = read(ROOT / "desktop/src-tauri/src/runtime.rs")
    for required in ("pub fn appimage_gui_cwd(", "pub fn restore_appimage_gui_cwd("):
        if required not in common:
            failures.append(f"common.rs lost AppImage GUI cwd helper: {required}")
    build_at = runtime.find(".build(tauri_context)")
    gui_cwd_at = runtime.find("restore_appimage_gui_cwd()")
    run_at = runtime.find("app.run(move |handle, event|")
    if build_at == -1 or gui_cwd_at == -1 or run_at == -1 or not build_at < gui_cwd_at < run_at:
        failures.append(
            "runtime.rs must restore the AppImage GUI working directory after "
            "builder.build (single-instance setup) and before app.run (webview creation)"
        )

    extract_step = appimage_workflow.find("Extract AppImage for signing")
    key_step = appimage_workflow.find("Import GPG key")
    if extract_step == -1 or key_step == -1 or extract_step >= key_step:
        failures.append("AppImage signing must extract the output before importing the GPG key")

    claude = read(ROOT / ".claude/settings.json")
    if "CLAUDE_PROJECT_DIR" not in claude:
        failures.append("Claude Code Stop hook lost the absolute project path")

    runtime = read(ROOT / "desktop/src-tauri/src/runtime.rs")
    # tauri-plugin-notification's injected init script asks
    # plugin:notification|is_permission_granted before the app mounts. Refusing
    # it with an ACL error raises an unhandled rejection that briefly renders
    # the boot-failure placeholder over the UI, so the read-only probe is granted.
    if "tauri_plugin_notification::init()" in runtime and (
        "notification:allow-is-permission-granted"
        not in read(ROOT / "desktop/src-tauri/capabilities/main.json")
    ):
        failures.append(
            "capabilities/main.json lost notification:allow-is-permission-granted "
            "(the notification plugin startup probe rejects without it)"
        )
    if "fn app_restart" not in runtime:
        failures.append("runtime.rs lost the app_restart command")
    if "fn app_restart" in runtime:
        match = re.search(r"fn app_restart[^{]*\{(.*?)\n\}", runtime, re.S)
        body = match.group(1) if match else ""
        for required in ("state.active_jobs.has_active()", 'Err("scan_active"', "state.restarting.store", "app.restart()"):
            if required not in body:
                failures.append(f"app_restart lost {required}")
        if "allow-app-restart" not in read(ROOT / "desktop/src-tauri/capabilities/main.json"):
            failures.append("app_restart capability grant was lost")
        if '"app_restart"' not in read(ROOT / "desktop/src-tauri/build.rs"):
            failures.append("app_restart command is missing from build.rs ACL")
        if "restart" not in read(ROOT / "website/src/content/docs/docs/contributing/architecture.md"):
            failures.append("architecture guide no longer documents the restart command")
    if "sidebar-footer" not in read(ROOT / "desktop/src/App.tsx"):
        failures.append("App.tsx lost the sidebar footer navigation")
    if "sidebar-footer" in read(ROOT / "desktop/src/App.tsx"):
        start = read(ROOT / "website/src/content/docs/docs/getting-started.md")
        for term in ("Results", "Profiles", "Preferences", "About"):
            if term not in start:
                failures.append(f"getting-started guide lost the {term} sidebar/header term")
    if "auto-scan skipped:" not in read(ROOT / "crates/linux-defender-core/src/platform.rs"):
        failures.append("device auto-scan skip diagnostics were removed")
    if "auto-scan skipped:" in read(ROOT / "crates/linux-defender-core/src/platform.rs"):
        guides = "".join(
            p.read_text(encoding="utf-8") for p in (ROOT / "website/src/content/docs/docs/guides").glob("*.md")
        )
        if "auto-scan skipped:" not in guides:
            failures.append("device-scan skip diagnostics are undocumented")
    app_source = read(ROOT / "desktop/src/App.tsx")
    if "if (scanJobIdRef.current) {\n      setScanCloseOpen(true);\n      return;" not in app_source:
        failures.append("requestQuit lost its early active-scan branch (closeInFlight can stick)")
    if app_source.count("await flushPreferencesBeforeClose();") < 4:
        failures.append("a close/restart path lost its privileged-edit flush")
    if "parsed.username || parsed.password" not in read(ROOT / "desktop/src/api.ts"):
        failures.append("openExternal lost its credential rejection")
    host_src = read(ROOT / "crates/linux-defender-core/src/host.rs")
    for required in ("MAX_HOST_OUTPUT_BYTES", ".take(MAX_HOST_OUTPUT_BYTES + 1)"):
        if required not in host_src:
            failures.append(f"host.rs lost bounded host read: {required}")
    if "u64::MAX as u128" not in read(ROOT / "crates/linux-defender-core/src/scanner.rs"):
        failures.append("scanner size limits are unbounded again")
    if "$pkgver" not in read(ROOT / "arch/aur/PKGBUILD"):
        failures.append("AUR helper dependency is not derived from pkgver")
    faq = read(ROOT / "website/src/content/docs/docs/guides/faq.md")
    for stale in ("## Is quarantine safe? See", "## Can I scan USB, external, or network drives? See"):
        if stale in faq:
            failures.append("FAQ headings carry markdown links again")
    if "<h3" in read(ROOT / "website/src/components/WhyLinuxAV.astro"):
        failures.append("summary still contains a heading")
    if "state.completed = true" not in read(ROOT / "desktop/src-tauri/src/scan_progress.rs"):
        failures.append("scan-complete no longer marks state completed before finish")

    design = read(ROOT / "DESIGN.md")
    for required in ("2026-12e", "Number stepper", "focus-visible", "social-preview"):
        if required.lower() not in design.lower():
            failures.append(f"DESIGN.md lost {required} guidance")
    manifest = read(ROOT / "scripts/screenshot-manifest.json")
    for required in ("website/src/assets/social-preview.png", "website/public/og-image.png", "website/src/assets/social-preview.svg"):
        if required not in manifest:
            failures.append(f"screenshot manifest lost social asset {required}")

    landing = read(ROOT / "website/src/components/InstallTabs.astro")
    for stale in ("Build Linux Defender on CachyOS", "transitional Linux Defender", "signed release packages are still being completed"):
        if stale in landing:
            failures.append(f"landing page retains stale claim: {stale}")
    for required in ("any desktop", "All distributions", "Per-distro prerequisites", "eight package formats"):
        if required not in landing:
            failures.append(f"landing page lost universal install guidance: {required}")
    for stale in ("transitional Linux Defender", "while migration is designed", "transitional launch, helper, and data identifiers"):
        for rel in ("README.md", "website/src/content/docs/docs/download.md", "website/src/content/docs/docs/installation.md"):
            if stale in read(ROOT / rel):
                failures.append(f"{rel} retains stale identity claim: {stale}")
    troubleshooting_doc = read(ROOT / "website/src/content/docs/docs/troubleshooting.md")
    for required in ("ClamAV daemon uses high CPU or memory", "clamdscan --ping 1", "another product's data path"):
        if required not in troubleshooting_doc:
            failures.append(f"troubleshooting.md lost daemon-resource guidance: {required}")

    getting = read(ROOT / "website/src/content/docs/docs/getting-started.md")
    for stale in ("the CachyOS build steps", "on CachyOS, use the system FreshClam"):
        if stale in getting:
            failures.append(f"getting-started.md retains Arch-only guidance: {stale}")
    if "universal source-build steps" not in getting:
        failures.append("getting-started.md lost the universal source-build link")
    install_text = read(ROOT / "website/src/content/docs/docs/installation.md")
    for required in ("SHA256SUMS", "linux-defender-x86_64.flatpak", "linux-defender-aarch64.flatpak"):
        if required not in install_text:
            failures.append(f"installation.md does not document the release verification/Flatpak asset: {required}")
    if "gh attestation verify" in install_text:
        failures.append("installation.md documents an attestation the release workflow does not produce")
    report = read(ROOT / "docs/release/READINESS.md")
    if "Universal install guidance" not in report or "2026-11-30" not in report:
        failures.append("READINESS.md does not record the universal install re-verification")
    for required in (
        "AI and contributor handoff map",
        "docs/UI-INVENTORY.md",
        "docs/ledger/REQUESTS.md",
        "check-all.sh",
    ):
        if required not in report:
            failures.append(f"READINESS.md handoff map lost {required}")
    # Prose is hard-wrapped, so compare on collapsed whitespace: rewrapping a
    # paragraph must not be able to fail an invariant about its wording.
    if "ClamUI identity/data migration is complete" not in " ".join(
        read(ROOT / "README.md").split()
    ):
        failures.append("README.md migration claim is ambiguous about ClamTk import")

    docs_root = ROOT / "website/src/content/docs/docs"
    doc_checks = {
        "guides/faq.md": ("Does Linux Defender protect in real time?", "Ubuntu 22.04"),
        "guides/overview.md": ("About and credits",),
        "guides/settings.md": ("Entering numeric values", "Diagnostics and system information"),
        "guides/history.md": ("Query history from the CLI",),
        "troubleshooting.md": ("Restart Now does nothing",),
        "contributing/signing.md": ("gh attestation verify", "Verify published release assets by format"),
    }
    for rel, markers in doc_checks.items():
        text = read(docs_root / rel)
        for marker in markers:
            if marker not in text:
                failures.append(f"{rel} lost documented feature {marker}")
    fuzz_root = ROOT / "fuzz"
    for rel in ("Cargo.toml", "README.md", "fuzz_targets/scan_output.rs", "fuzz_targets/clamav_config.rs", "fuzz_targets/freshclam_output.rs", "seeds/clamav_config/clamd.conf.json", "seeds/freshclam_output/rate-limit.txt", "seeds/scan_output/clamdscan-found.txt"):
        if not (fuzz_root / rel).is_file():
            failures.append(f"fuzz harness lost {rel}")
    core = read(ROOT / "crates/linux-defender-core/Cargo.toml")
    if "fuzzing = [" not in core:
        failures.append("core lost the fuzzing feature used by the fuzz targets")
    if "dependencies.txt" not in read(ROOT / "SECURITY.md"):
        failures.append("dependency inventory is no longer documented")

    if "focus-visible:ring-guard-forest" in "".join(
        p.read_text(encoding="utf-8") for p in (ROOT / "website/src").rglob("*.astro")
    ):
        failures.append("website uses an off-palette focus ring token")


    if runtime.count("app.exit(0)") > runtime.count("force_exit(") - 1:
        failures.append("an exit site in runtime.rs bypasses force_exit and the exiting guard")

    config_prefs = read(ROOT / "desktop/src/pages/ConfigPreferences.tsx")
    if "function NumberField" not in config_prefs:
        failures.append("ConfigPreferences.tsx lost NumberField")
    if "function NumberField" in config_prefs and "onBlur={(event) => commit(event.target.value)}" not in config_prefs:
        failures.append("NumberField lost its blur-committed draft and can coerce an empty input to 0")
    if "window.dispatchEvent(new CustomEvent(\"linux-defender-restart\"))" not in read(
        ROOT / "desktop/src/pages/SettingsPreferences.tsx"
    ):
        failures.append("Restart Now no longer routes through the App-level privileged flush")

    css = read(ROOT / "website/src/styles/global.css")
    if "a:focus-visible" not in css or "outline-offset" not in css:
        failures.append("website focus-visible ring was lost")

    config = read(ROOT / "website/astro.config.mjs")
    if "starlight.css" not in config:
        failures.append("website no longer loads starlight.css")

    modal = read(ROOT / "desktop/src/Modal.tsx")
    for required in ('sibling.setAttribute("inert", "")', 'element.removeAttribute("inert")'):
        if required not in modal:
            failures.append(
                "desktop/src/Modal.tsx lost sibling-only inert handling: "
                "siblings must be inert, never the dialog's own ancestor"
            )

    codeql = read(CODEQL_WORKFLOW)
    for required in ("languages: actions,javascript-typescript,python,rust", "queries: +security-and-quality"):
        if required not in codeql:
            failures.append(
                f"{CODEQL_WORKFLOW.relative_to(ROOT)} lost '{required}' "
                "(CodeQL must cover workflows, frontend, scripts, and core with quality queries)"
            )

    if failures:
        print("Source invariant failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print(
        f"Source invariants OK: {len(FORBIDDEN)} behavior rules, "
        f"{len(CSP_REQUIRED)} CSP rules, {len(PROOF_FORBIDDEN)} forbidden and "
        f"{len(PROOF_REQUIRED)} required workflow rules"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
