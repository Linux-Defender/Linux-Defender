#!/usr/bin/env python3
"""Fail when the root release/design guides drift or their boundaries are lost.

`RELEASING.md` is the canonical operator release procedure and `DESIGN.md` owns
the visual identity at the repository root (like README/CONTRIBUTING). This
guard keeps both reachable from README, keeps every human-only boundary row
present, keeps the signer's explicit Release dispatch (a GITHUB_TOKEN tag push
does not trigger workflows), and rejects the old `docs/DESIGN.md` path or the
stale 17-asset count from returning.
"""
from __future__ import annotations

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

    for rel in ("README.md", "RELEASING.md", "DESIGN.md", "AGENTS.md"):
        read(rel)

    readme = read("README.md")
    for rel in ("RELEASING.md", "DESIGN.md"):
        if rel not in readme:
            failures.append(f"README.md does not link to {rel}")
        if f"]({rel})" not in readme:
            failures.append(f"README.md does not use a markdown link to {rel}")

    releasing = read("RELEASING.md")
    required_releasing = (
        "## Live verification boundaries",
        "20 assets",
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
        "docs/release/BLOG-POST-TEMPLATE.md",
        "docs/release/STORES.md",
        "docs/upstream/FRESHNESS.md",
        "docs/release/READINESS.md#human-only-boundaries",
    )
    for phrase in required_releasing:
        if phrase not in releasing:
            failures.append(f"RELEASING.md lost required release procedure text: {phrase}")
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

    notes = read("docs/release/NOTES-0.8.0.md")
    if "20-asset" not in notes:
        failures.append("0.8.0 notes draft no longer records the 20-asset release set")
    if "17-asset" in notes or "17 assets" in notes:
        failures.append("0.8.0 notes draft still names the stale 17-asset count")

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
