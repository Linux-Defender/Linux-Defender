#!/usr/bin/env python3
"""Fail when the root release/design guides drift or their boundaries are lost.

`RELEASING.md` is the canonical operator release procedure and `DESIGN.md` owns
the visual identity at the repository root (like README/CONTRIBUTING). This
guard keeps both reachable from README, keeps every human-only boundary row
present, keeps the signer's explicit Release dispatch (a GITHUB_TOKEN tag push
does not trigger workflows), and rejects the old `docs/DESIGN.md` path or the
stale 17-asset count from returning, requires the release procedure to match
its 25-asset release set, and keeps the Release README badge on the
workflow_dispatch event instead of the retired main-push failure.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOUNDARY_ROWS = (
    "Live privileged/Polkit helper and graphical authorization",
    "Actual package installation",
    "Live service changes (systemd user units, timers, FreshClam/clamd)",
    "Live desktop pointer/tray/portal interaction",
    "Live external submissions (VirusTotal, urlscan, store uploads, IndexNow)",
    "Real malware samples",
    "Native-speaker translation review",
    "Upstream-unavailable feature (`ClamUI #375`)",
    "External store/release-upload accounts",
)
SKIP_PARTS = {".git", "node_modules", "target", "dist", ".astro", ".lighthouseci", "vendor", "__pycache__"}


def check(root: Path) -> list[str]:
    failures: list[str] = []

    def read(rel: str) -> str:
        path = root / rel
        if not path.is_file():
            failures.append(f"missing root release document: {rel}")
            return ""
        return path.read_text(encoding="utf-8", errors="replace")

    for rel in ("README.md", "RELEASING.md", "DESIGN.md", "AGENTS.md", "RELEASE_NOTES.md"):
        read(rel)

    readme = read("README.md")
    release_badge = "actions/workflows/release.yml/badge.svg?event=workflow_dispatch"
    if release_badge not in readme:
        failures.append(
            "README.md Release badge must filter event=workflow_dispatch so it shows the latest manual release run"
        )
    for rel in ("RELEASING.md", "DESIGN.md"):
        if rel not in readme:
            failures.append(f"README.md does not link to {rel}")
        if f"]({rel})" not in readme:
            failures.append(f"README.md does not use a markdown link to {rel}")

    releasing = " ".join(read("RELEASING.md").split())
    required_releasing = (
        "## Live verification boundaries",
        "25 assets",
        "SHA256SUMS.asc",
        "scripts/verify-release.sh vX.Y.Z",
        "docs/release/KEY-LIFECYCLE.md",
        "ai/mcp/linux-defender-assist/package.json",
        "ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json",
        "desktop/src-tauri/tauri.conf.json",
        "linux-defender_X.Y.Z_amd64.snap",
        "Never create, push, force-update, or delete a release tag locally.",
        "`GITHUB_TOKEN`",
        "gh workflow run sign-release-tag.yml",
        "gh workflow run release.yml --ref vX.Y.Z -f tag=vX.Y.Z",
        "gh workflow run deploy-website.yml",
        "scripts/release-readiness.py --check-ci",
        "scripts/check-release-blog.py",
        "scripts/pin-aur-release.py vX.Y.Z",
        "python3 scripts/check-packaging-consistency.py",
        "releases/latest",
        "docs/release/BLOG-POST-TEMPLATE.md",
        "format and privileged-helper guidance",
        "live verification boundary",
        "docs/release/STORES.md",
        "docs/upstream/FRESHNESS.md",
        "docs/release/READINESS.md#human-only-boundaries",
    )
    for phrase in required_releasing:
        if phrase not in releasing:
            failures.append(f"RELEASING.md lost required release procedure text: {phrase}")
    for bad, message in (
        (
            "bash scripts/check-packaging-consistency.py",
            "RELEASING.md runs the Python packaging check with bash instead of python3",
        ),
        (
            "--json tagName,isDraft,isLatest",
            "RELEASING.md requests the invalid gh release view field isLatest",
        ),
    ):
        if bad in releasing:
            failures.append(message)
    for label in BOUNDARY_ROWS:
        if f"| {label} |" not in releasing:
            failures.append(f"RELEASING.md is missing human-only boundary row: {label}")

    design = read("DESIGN.md")
    if "UI screenshots" not in design:
        failures.append("DESIGN.md lost the UI screenshots section")
    if (root / "docs/DESIGN.md").exists():
        failures.append("docs/DESIGN.md exists again; DESIGN.md belongs at the repository root")

    skill = read("ai/skills/linux-defender-release/SKILL.md")
    if "../../../RELEASING.md" not in skill:
        failures.append("release skill no longer points at root RELEASING.md")
    if "yk the drill" not in skill:
        failures.append("release skill lost its activation phrase")
    if "17 assets" in skill or "17-asset" in skill:
        failures.append("release skill still names the stale 17-asset count")

    manifest = read("Cargo.toml")
    version_match = re.search(r'^version\s*=\s*"([^"]+)"', manifest, re.M)
    if not version_match:
        failures.append("Cargo.toml has no workspace version for the current release notes draft")
    else:
        current_notes_rel = f"docs/release/NOTES-{version_match.group(1)}.md"
        current_notes = read(current_notes_rel)
        if not current_notes:
            failures.append(f"current release notes draft is missing: {current_notes_rel}")
        elif not any(token in current_notes for token in ("20-asset", "25-asset")):
            failures.append(
                f"{current_notes_rel} does not record the current release-asset set "
                "(20-asset for published v0.8.5 or 25-asset for the next cut)"
            )
        if "privileged helper" not in current_notes or "Release automation does not run live privileged/Polkit actions" not in current_notes:
            failures.append(
                f"{current_notes_rel} misses privileged-helper or live-verification boundary guidance"
            )

    release_notes = read("RELEASE_NOTES.md")
    if (
        "privileged helper" not in release_notes
        or "Release automation does not run live privileged/Polkit actions" not in release_notes
    ):
        failures.append(
            "RELEASE_NOTES.md misses privileged-helper or live-verification boundary guidance"
        )

    notes_dir = root / "docs/release"
    if notes_dir.is_dir():
        for notes_path in sorted(notes_dir.glob("NOTES-*.md")):
            notes_text = notes_path.read_text(encoding="utf-8", errors="replace")
            if "17-asset" in notes_text or "17 assets" in notes_text:
                failures.append(
                    f"{notes_path.relative_to(root)} still names the stale 17-asset count"
                )

    readiness = read("docs/release/READINESS.md")
    if "RELEASING.md#live-verification-boundaries" not in readiness:
        failures.append("READINESS.md does not link the canonical live-verification boundaries")
    if "## Human-only boundaries" not in readiness:
        failures.append("READINESS.md lost its Human-only boundaries section")

    # The old nested design path must not reappear in live guidance. Ledgers and
    # the changelog may quote history; historical rows are exempt.
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in {".md", ".mdx", ".py", ".sh", ".mjs", ".ts", ".tsx"}:
            continue
        rel = path.relative_to(root).as_posix()
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        if rel.startswith(("docs/ledger/", "docs/revival/")) or rel in {"CHANGELOG.md", "scripts/check-root-release-docs.py", "scripts/tests/test_root_release_docs.py"}:
            continue
        if "docs/DESIGN.md" in path.read_text(encoding="utf-8", errors="ignore"):
            failures.append(f"{rel} still points at the moved docs/DESIGN.md path")

    return failures


def main() -> int:
    failures = check(ROOT)
    if failures:
        print("Root release document failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Root release documents OK: RELEASING.md, DESIGN.md, skill pointer and boundaries wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
