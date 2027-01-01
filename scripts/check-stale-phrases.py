#!/usr/bin/env python3
"""Fail when known-stale claims resurface in live documentation.

These phrases were true in older snapshots but are now wrong: they contradict
the shipped translations, compatibility contracts, or the reviewed project set.
This is a small, explicit denylist for regressions the link/file checkers
cannot detect. Add a pattern here whenever a stale statement is corrected.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {".git", "node_modules", "target", "dist", ".astro", "vendor", "__pycache__"}

STALE = {
    "ClamTK": "use the upstream project's own spelling, ClamTk",
    "Lensorreview": "misspelled/nonexistent project name in parity docs",
    "de done, others English fallback": "every shipped catalog is maintained",
    "ClamUI was deprecated upstream": "upstream status claim is no longer made",
    "Dashboard.tsx`, `ScanOverview.tsx`, new modules": "superseded pages were removed",
    "docs/clamui-fork/REPOS.md": "inventory moved to docs/upstream/REPOSITORIES.md",
    "update-pot.sh --check fails": "POT is current and all checks pass",
    "32 missing in all 10": "all catalogs contain every source message",
    "Blocked on: translations of those 32": "historical gap is closed",
    "all 23 workflows": "workflow count grew; use non-numeric wording",
    "all 60 tracked documents": "doc map count grew; use non-numeric wording",
    "261 external URLs": "link count grew; use non-numeric wording",
    "Four scheduled workflows": "more scheduled workflows were added",
    "leaves both copies untouched": "legacy directories are merged and renamed .migrated",
    "refuses to merge": "legacy directories are merged and renamed .migrated",
    "all 10 workflows green": "all workflows are now checked, without a fixed count",
    "11 workflows": "the gate checks every workflow a main push can start; never state a count",
    "no CachyOS/Arch package definition": "AUR recipes now exist in arch/aur/",
    "(README, REPOS, STATUS)": "REPOS was moved to docs/upstream/REPOSITORIES.md",
    "docs/revival/UPSTREAM-REPOSITORIES.md": "external research moved to docs/upstream/",
    "docs/revival/UPSTREAM-CHANGELOG.md": "external research moved to docs/upstream/CHANGELOG.md",
    "docs/revival/CLAMTK-RESEARCH.md": "ClamTk research lives in docs/revival/clamtk/RESEARCH.md",
    "docs/revival/CLAMTK-ISSUE-PR-TRACKER.md": "ClamTk issues live in docs/revival/clamtk/ISSUES.md",
    "docs/upstream/CLAMTK-RESEARCH.md": "ClamTk is dead ancestry; its research lives in docs/revival/clamtk/RESEARCH.md",
    "docs/upstream/CLAMTK-ISSUES.md": "ClamTk is dead ancestry; its issues live in docs/revival/clamtk/ISSUES.md",
    "docs/revival/LENSPECT-REVIEW.md": "external research moved to docs/upstream/LENSPECT.md",
    "external research lives in docs/revival": "external research lives in docs/upstream; release records in docs/release; proof in docs/ledger",
    "docs/revival/RELATED-PROJECT-REVIEW.md": "the parity matrix is docs/clamui-fork/PARITY-MATRIX.md",
    "docs/revival/REBRAND-AUDIT.md": "the rebrand audit is docs/clamui-fork/REBRAND.md",
    "docs/revival/FINAL-REPORT.md": "the release-readiness report is docs/release/READINESS.md",
    "docs/revival/CHAT-AND-PROJECT-AUDIT.md": "the dated history is docs/ledger/HISTORY.md",
    "docs/revival/REQUEST-LEDGER.md": "the request answer sheet is docs/ledger/REQUESTS.md",
    "Releases from `v0.7.7`": "no v0.7.7 exists; the current release workflow attaches snap assets from the next release onward",
    "Giscus remains opt-in and off": "giscus is enabled against the project-owned discussions repository",
    "Giscus stays off": "giscus is enabled against the project-owned discussions repository",
    "release readiness + `ledger/`": "release records live in docs/release; proof lives in docs/ledger",
    "our decisions in [`../revival/`]": "release records live in docs/release",
    "still holds only the ClamTk line and the release decision": "revival holds only the dead ClamTk line",
    "decisions and evidence in `docs/revival/`": "release records live in docs/release; evidence in docs/ledger",
    "docs/revival/ledger/": "evidence of the work lives in docs/ledger/, never inside docs/revival/",
    "revival/ledger": "the ledger is a top-level folder: docs/ledger/",
    "docs/revival/SESSION-LOSS-LOG.md": "the loss log is docs/ledger/SESSION-LOSS-LOG.md",
    "docs/revival/SOURCE-CONSOLIDATION.md": "the source record is docs/ledger/SOURCE-CONSOLIDATION.md",
    "docs/revival/CACHYOS-TEST-SETUP.md": "host setup is docs/documentation/CACHYOS-TEST-SETUP.md",
    "Six formats share this codebase": "six app formats plus two helper-only packages; never count them as six equal formats",
    "Seven formats share this codebase": "eight formats now ship: six app formats plus RPM and Arch helper packages",
    "All seven formats": "eight formats now ship: DEB, RPM helper, Arch helper, AppImage, Flatpak, Snap, AUR and Nix",
    "seven package formats": "eight package formats now ship, including the Arch helper package",
    "Six app packages plus one helper package": "six app packages plus two helper-only packages (RPM and Arch helper)",
    "supported only on Debian and Fedora hosts": "automatic helper installation also supports Arch Linux hosts through pacman",
    "not available on Arch": "the Arch helper package is supported on x86_64 Arch Linux hosts",
    "the seventh format is the helper-only RPM": "six app formats ship; RPM and Arch helper are helper-only",
    "privileged-helper test failures": "the full Rust workspace suite now passes",
    "CLI integration hangs": "the full Rust workspace suite now passes",
    "blocked by sandbox filesystem/tool assumptions": "the full Rust workspace suite now passes",
    "1,434": "catalog size is checked against the real catalogs in docs/translations/README.md",
    "ten shipped gettext catalogs": "twelve shipped catalogs exist (plus en and the Japanese draft); list them instead of counting",
    "ten active catalogs": "twelve shipped catalogs exist (plus en and the Japanese draft); list them instead of counting",
    "9 translated catalogs": "twelve shipped catalogs exist; list them instead of counting",
    "all 10 active catalogs": "twelve shipped catalogs exist (plus en and the Japanese draft); list them instead of counting",
    "in all 10 catalogs": "twelve shipped catalogs exist (plus en and the Japanese draft); list them instead of counting",
    "all 10 catalogs": "twelve shipped catalogs exist (plus en and the Japanese draft); list them instead of counting",
    "ten translated catalogs": "twelve shipped catalogs exist; list them instead of counting",
    "URLhaus feed added to the draft and applied automatically": "the URLhaus feed is written only by an explicit Save & Apply",
    "Suggested adds the RFXN signatures": "Suggested only reveals provider rows; it does not change the draft",
    "full unfiltered workspace test run is not clean": "the current workspace suite passes; two tests are environment-gated",
    "Suggested still fills": "all six feeds are pre-added; Suggested only shows or hides rows",
    "Suggested button still fills": "all six feeds are pre-added; Suggested only shows or hides rows",
    "suggested list now fills": "all six feeds are pre-added; Suggested only shows or hides rows",
    "Suggested only populates the draft": "Suggested only shows or hides rows; feeds are pre-added",

    "2 open and 11 closed": "Lenspect is at 0 open issues at the 2026-11-25 recheck",
    "one open and 24 closed": "Lenspect is at 0 open PRs at the 2026-11-25 recheck",
    "Preferences / About / Quit": "About is a direct header button; the menu holds Preferences/Quit",
    "remain temporarily": "legacy identifiers are completed, tested compatibility contracts",
    "while migration is designed": "identity migration is complete",
    "cannot be read, automatic updates": "security-audit sentence grammar regressed",
    "4 existing helper tests": "the full Rust workspace suite now passes",
    "stalled in CLI subprocess tests": "the full Rust workspace suite now passes",
    "tests were stopped": "the full Rust workspace suite now passes",
    "development snapshot without a published security-response SLA or a published release": (
        "the v0.7.6 release is published; describe the current release state instead"
    ),
    "Flatpak and Snap are built and verified by CI but are not attached as signed release assets": (
        "releases publish Flatpak bundles; current workflow also attaches Snap packages"
    ),
    "No Linux Defender release packages are currently published": (
        "the v0.7.6 release publishes packages; describe the real asset set"
    ),
    "Snap remains a CI preview": (
        "current release workflow attaches Snap packages; no Snap Store publication exists"
    ),
    "Snap remains a CI artifact": (
        "current release workflow attaches Snap packages; no Snap Store publication exists"
    ),
    "no snap is attached to a release": (
        "v0.7.6 predates Snap release assets; current workflow attaches both snaps"
    ),
    "No Linux Defender signed installer packages are published": (
        "the v0.6.0 release publishes signed Debian, RPM, and AppImage assets; "
        "describe the release instead of denying it exists"
    ),
    "it is not the upstream ClamUI release and has no signed Linux Defender packages": (
        "the public v0.6.0 release publishes signed local packages"
    ),
    "run still failed AppImage signing and produced no release": (
        "the v0.6.0 release now exists with signed assets"
    ),
    "no signed release assets are published yet": (
        "the v0.6.0 release publishes signed assets; distinguish the prepared v0.7.0 candidate"
    ),
    "no signed release packages are published yet": (
        "the v0.6.0 release publishes signed packages; distinguish the prepared v0.7.0 candidate"
    ),
    "no published Linux Defender release": (
        "v0.6.0 is published; describe the prepared v0.7.0 candidate instead"
    ),
    "tag did not produce a release": (
        "the v0.6.0 tag has published assets"
    ),
    "published no release assets": (
        "the v0.6.0 release publishes signed assets"
    ),
    "development snapshot · 0.6.0": (
        "the live site presents 0.7.0 as a release candidate"
    ),
    "linux defender 0.6.0 is a development snapshot": (
        "the current candidate is 0.7.0; historical release details stay dated"
    ),
    "Linux Defender 0.6.0 is a development snapshot": (
        "v0.6.0 is a published signed release, not a development snapshot"
    ),
    "Signed Linux Defender release packages are not available yet": (
        "the v0.6.0 release publishes signed packages; historical metadata must say so"
    ),
    "Flatpak, AppImage, Snap, and distribution packages do not share it": (
        "native packages, the AppImage, and the classic Snap share the normal "
        "per-user history store; only Flatpak is sandboxed"
    ),
    "AppImage, Flatpak, Snap, and distribution packages keep separate histories": (
        "native packages, the AppImage, and the classic Snap share the normal "
        "per-user history store; only Flatpak is sandboxed"
    ),
    "AppImage, Flatpak, Snap, DEB/RPM, and AUR installations do not merge history": (
        "native packages, the AppImage, and the classic Snap share the normal "
        "per-user history store; only Flatpak is sandboxed"
    ),
    "exists only in the Flatpak build": "the integration manager is available in every packaged build",
    "never rebased": "Dependabot keeps PRs rebased with rebase-strategy: auto",
    "42-route": "the documentation mesh has eight folders and 56 routes",
    "Four pairs were silent": "every owning folder index now names every other one",
    "seven of them are installable paths for the app": "six app formats install the GUI; RPM and Arch helper are helper-only",
    "e912fb49": "the reviewed ClamUI pin is recorded in parity-lock.json; do not hard-code an old pin",
    "260 across 26 components": "do not hard-code the app-control count; the feedback guard derives it",
    "54 page runs": "do not hard-code the accessibility sweep count",
    "152 frontend tests": "do not hard-code the frontend test count",
    "five GUI formats": "six GUI formats ship",
    "five app packages": "six app packages ship",
    "sandboxing or store updates": "Flatpak is sandboxed; Snap is classic and has no store listing yet",
    "store updates when available": "no Flathub or Snap Store listing exists yet",
    "assertion and publisher": "release Snap packages are local bundles with no store assertion",
    "via Flathub once published": "state that no Flathub listing exists yet",
    "and the release decision": "release records live in docs/release; docs/revival holds only the dead ClamTk line",
    "Open Security Audit shortcut": "Components has no Audit cross-link; setup actions replace the copy-only guidance",
    "and **Open Security Audit**)": "Components has no Audit cross-link; setup actions replace the copy-only guidance",
    "per-component ClamAV manual links and an **Open Security Audit**": "Components has no Audit cross-link; setup actions replace the copy-only guidance",
    "deep scans sit in a dedicated bottom section": "the Deep scans card sits directly below the status card with folded results",
    "Deep scans card sits below Optional hardening": "Deep scans sits directly below the status card, before Essentials",
    "description and compact **Learn more** link withheld until opened": "collapsed hardening categories keep their description, count, status and guide link visible",
    "attention and actionable categories open by default": "every hardening category starts collapsed; attention is only sorted first",
    "20 UI flow tests": "do not hard-code the UI flow count; the Playwright suite covers every flow",
    "The page never installs or starts anything": "Components offers explicit Install {name} and Start/Stop clamd actions with administrator authorization, plus the manual fallback command",
    "ClamTk data migration remains incomplete": "ClamUI data migrates automatically; ClamTk data is not imported automatically",
    "Importing ClamTk preferences, history, schedules, and quarantine is": "state that ClamTk data is not imported automatically and requires a manual backup/reconfigure",
    "Sway behavior still needs a real desktop validation pass": "Sway wiring is checked and an initial pass is recorded; pointer interaction is a documented human boundary",
    "Full system security check": "the Scan card is named Full System Check",
    "Full System Security Check": "the Scan card is named Full System Check",
    "Under **After the Scan**": "the Scan card is named Shut Down When Done",
    "choose **Copy or Export** to place the displayed details": "the Scan details dialog button is Copy",
    "between **Copy or Export** and **Close**": "the Scan details dialog button is Copy",
    "delete or quarantine the resulting EICAR item": "the EICAR self-test file is temporary and its result offers no quarantine action",
    "or a Quick Scan shortcut": "Scan uses the header Scan System (Quick Scan) button or the Quick Scan profile",
    "the aarch64 build ships from the next release": (
        "the current release attaches both x86_64 and aarch64 AppImages with .sig and .zsync metadata"
    ),
    "Until a signed Linux Defender release includes those assets": (
        "signed releases include both AppImage architectures and their .sig/.zsync files"
    ),
    "Linux Defender is a fork at 0.7.6": (
        "the current release line is 0.8.5; compare current release status"
    ),
    "`v0.7.6` release is the latest published release": (
        "the 0.8.5 release line is current; v0.7.6 is historical"
    ),
    "**Both services** is the default": (
        "Website URL inspection now runs automatically with the best available configured services; provider choice is only in Advanced"
    ),
    "**Both services** mode by default": (
        "Website URL inspection now runs automatically with the best available configured services; provider choice is only in Advanced"
    ),
    "or choose one service explicitly": (
        "Website URL inspection runs available providers automatically; single-provider choice is an optional Advanced override"
    ),
    "or select one provider explicitly": (
        "Website URL inspection runs available providers automatically; single-provider choice is an optional Advanced override"
    ),
    "0.8.4 is prepared for release": (
        "v0.8.4 is published; use released wording and point to the live release"
    ),
    "`v0.8.4` is prepared for signing and publication": (
        "v0.8.4 is published; use released wording and point to the live release"
    ),
    "`v0.8.4` is not yet tagged or published": (
        "v0.8.4 is published; use released wording and point to the live release"
    ),
    "`v0.8.4` release will attach": (
        "v0.8.4 is published; describe attached release assets in present tense"
    ),
    "`v0.8.4` release will publish": (
        "v0.8.4 is published; describe published release assets in present tense"
    ),
    "`v0.8.4` release will provide": (
        "v0.8.4 is published; describe provided release assets in present tense"
    ),
    "`v0.8.4` GitHub release will attach": (
        "v0.8.4 is published; describe attached release assets in present tense"
    ),
    "`v0.8.4` GitHub release will publish": (
        "v0.8.4 is published; describe published release assets in present tense"
    ),
    "#686 remains open/unmerged": (
        "PR #686 was merged and its Turkish catalog was ported"
    ),
    "#686 remains open": (
        "PR #686 was merged and its Turkish catalog was ported"
    ),
    "No Turkish catalog was imported": (
        "the reviewed Turkish catalog is shipped with 2,140/2,140 messages"
    ),
    "current ClamUI pin is `b0844db8`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "pinned at `b0844db8`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "current ClamUI pin is `7d64cfb3`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "pinned at `7d64cfb3`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "current ClamUI pin is `ff71a83a`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "pinned at `ff71a83a`": (
        "the reviewed ClamUI pin is 72dd8ab4"
    ),
    "PR #682 retains the deliberate explicit-dispatch workflow": (
        "PR #682 merged as ff71a83a and the push-triggered refresh is ported with one serialized concurrency group"
    ),
    "#682 retains the deliberate explicit-dispatch workflow": (
        "PR #682 merged as ff71a83a and the push-triggered refresh is ported with one serialized concurrency group"
    ),
    "2,136/2,136-message catalog": (
        "the current fork catalog is 2,140/2,140; 2,136 was the Turkish port baseline"
    ),
    "`v0.8.4` remains untagged": (
        "v0.8.4 is published; use released wording and point to the live release"
    ),
    "v0.8.4 remains untagged": (
        "v0.8.4 is published; use released wording and point to the live release"
    ),
    "No `v0.8.4` tag or release was created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "no `v0.8.4` tag or release was created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "No `v0.8.4` tag/release was created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "no `v0.8.4` tag/release was created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "No `v0.8.4` tag or release exists": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "no `v0.8.4` tag or release exists": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "No `v0.8.4` tag, release or store upload exists": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "no `v0.8.4` tag, release or store upload exists": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "`v0.8.3` remains the latest published release": (
        "v0.8.4 is the latest published release; use past-tense checkpoint wording"
    ),
    "`v0.8.3` remains latest": (
        "v0.8.4 is the latest published release; use past-tense checkpoint wording"
    ),
    "v0.8.3 remains latest": (
        "v0.8.4 is the latest published release; use past-tense checkpoint wording"
    ),
    "v0.8.3 remains the latest published release": (
        "v0.8.4 is the latest published release; use past-tense checkpoint wording"
    ),
    "(`v0.8.3` includes both classic Snaps)": (
        "v0.8.4 includes both classic Snaps in the published release proof"
    ),
    "The previous published release is `v0.8.3`.": (
        "v0.8.4 is the latest published release; describe history without calling v0.8.3 previous"
    ),
    "while their source commit and checksum": (
        "AUR recipes are re-pinned to v0.8.4 after publication; use current pin facts"
    ),
    "no tag or release created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "No tag or release created": (
        "v0.8.4 is published; historical checkpoints must use past-tense pre-release wording"
    ),
    "`v0.8.4` is the latest published release": (
        "v0.8.5 is the latest published release; use released wording"
    ),
    "`v0.8.4` remains the latest published release": (
        "v0.8.5 is the latest published release; use past-tense checkpoint wording"
    ),
    "0.8.5 is prepared for release": (
        "v0.8.5 is the current release line; use released wording"
    ),
    "`v0.8.5` is prepared for signing and publication": (
        "use the v0.8.5 release wording instead of prepared-state claims"
    ),
    "`v0.8.5` is not yet tagged or published": (
        "use the v0.8.5 release wording instead of pre-release claims"
    ),
    "`v0.8.5` release will attach": (
        "describe the v0.8.5 release assets in present tense"
    ),
    "`v0.8.5` release will publish": (
        "describe the v0.8.5 release assets in present tense"
    ),
    "`v0.8.5` release will provide": (
        "describe the v0.8.5 release assets in present tense"
    ),
    "`v0.8.5` GitHub release will attach": (
        "describe the v0.8.5 release assets in present tense"
    ),
    "`v0.8.5` GitHub release will publish": (
        "describe the v0.8.5 release assets in present tense"
    ),
    "`v0.8.5` remains untagged": (
        "use the v0.8.5 release wording"
    ),
    "v0.8.5 remains untagged": (
        "use the v0.8.5 release wording"
    ),
    "does not install, enable or start clamonacc": (
        "Components and Preferences now install, show status, and explicitly start/stop clamonacc"
    ),
    "does not show clamonacc's detections": (
        "Logs now has an On-Access tab showing clamonacc log output and detections"
    ),
    "does not expose `OnAccessMountPath`": (
        "OnAccessMountPath is now exposed in Preferences and validated by the core"
    ),
    "Reported from the host | Yes, configured in Preferences": (
        "Linux Defender manages clamonacc status, explicit Start/Stop, and detection logs"
    ),
    "Not every ClamAV config directive has a form field": (
        "Preferences exposes every safe clamd.conf/freshclam.conf directive and keeps hooks/identities read-only"
    ),
    "The app exposes a curated allowlist for common scanner/database/on-access settings": (
        "Preferences now exposes every safe ClamAV config directive plus read-only hooks"
    ),
    "sigtool`, `clamsubmit`, `clamconf`, `clamdtop` | **No** — not called anywhere in the app": (
        "all four tools are now wired through GUI operations with explicit guards"
    ),
}


def main() -> int:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True)
    files = [ROOT / p for p in out.stdout.splitlines()
             if (p.endswith((".md", ".mdx")) or p.endswith("metainfo.xml"))
             and not any(part in SKIP_PARTS for part in Path(p).parts)]
    hits: list[str] = []
    def normalize(value: str) -> str:
        return " ".join(value.split())

    for path in files:
        text = normalize(path.read_text(encoding="utf-8", errors="replace"))
        for phrase, reason in STALE.items():
            if normalize(phrase) in text:
                hits.append(f"{path.relative_to(ROOT)}: {phrase!r} ({reason})")
    # The ledger records the history of these fixes, not the stale wording
    # itself; it is excluded explicitly so the record can describe the change.
    # REQUESTS.md is the same kind of record: a row names the path it replaced
    # ("this used to live in docs/revival/ledger/"), which is proof, not drift.
    # REMOVALS.md is the same kind of record: it must name the path it retired,
    # otherwise the removal cannot be checked.
    RECORDS = (
        "docs/ledger/HISTORY.md",
        "docs/ledger/REQUESTS.md",
        "docs/ledger/REMOVALS.md",
    )
    hits = [h for h in hits if not h.startswith(RECORDS)]
    if hits:
        print("Stale documentation phrases:", file=sys.stderr)
        for hit in hits:
            print(f"  {hit}", file=sys.stderr)
        print(f"{len(hits)} stale phrase(s)", file=sys.stderr)
        return 1
    print(f"Stale phrases OK: {len(STALE)} known-bad claims absent from {len(files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
