#!/usr/bin/env python3
"""Guard accurate host-ClamAV upgrade guidance.

Claims about engine upgrades must stay technically precise: the engine is
host-owned, 1.5.5 is a security/maintenance patch (not a detection upgrade),
signatures are independent, and the daemon may need a restart. No frontend
installs or bundles an engine.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def check(root: Path = ROOT) -> list[str]:
    doc = root / "website/src/content/docs/docs/troubleshooting.md"
    if not doc.exists():
        return ["host-ClamAV upgrade guidance is missing"]
    text = doc.read_text(encoding="utf-8")
    section = text.split("## Upgrading the host ClamAV engine", 1)
    text = "## Upgrading the host ClamAV engine" + section[1].split("\n## ", 1)[0] if len(section) > 1 else ""
    failures: list[str] = []
    required = (
        "## Upgrading the host ClamAV engine",
        "1.5.5",
        "patch",
        "does **not** claim a higher malware detection rate",
        "clamscan --version",
        "clamd --version",
        "freshclam --version",
        "systemctl restart clamav-daemon",
        "releases/tag/clamav-1.5.5",
        "never installs packages",
    )
    for marker in required:
        if marker not in text:
            failures.append(f"upgrade guidance lost {marker!r}")
    lowered = text.lower()
    for bad in ("higher detection rate", "detects more malware", "auto-installs the engine"):
        if bad in lowered:
            failures.append(f"unsupported claim {bad!r}")

    # Signature updates stay the distribution's job: the app offers a manual
    # update but must never claim or ship a competing automatic updater, and
    # the documentation has to say so where a user looks for it.
    install_doc = root / "website/src/content/docs/docs/installation.md"
    if not install_doc.exists():
        failures.append("installation doc is missing")
    else:
        install = install_doc.read_text(encoding="utf-8")
        for marker in (
            "The distribution owns signature updates",
            "never runs one on its own",
            "never schedules a competing updater",
        ):
            if marker not in install:
                failures.append(f"installation doc no longer states {marker!r}")
        anchored = install.split("## Host ClamAV", 1)
        scope = "## Host ClamAV" + anchored[1].split("\n## ", 1)[0] if len(anchored) > 1 else ""
        if "The distribution owns signature updates" not in scope:
            failures.append("the default-update statement must sit in the Host ClamAV section")
        if "freshclam" not in install:
            failures.append("installation doc stopped naming freshclam")

    # The rebrand review names the reviewed upstream release too; keep it from
    # drifting back to an older version while the site guidance says 1.5.5.
    rebrand = root / "docs/clamui-fork/REBRAND.md"
    if not rebrand.exists():
        failures.append("docs/clamui-fork/REBRAND.md is missing")
    else:
        review = rebrand.read_text(encoding="utf-8")
        if "current ClamAV upstream release checked was [1.5.5]" not in review:
            failures.append("docs/clamui-fork/REBRAND.md does not record ClamAV 1.5.5 as reviewed")
        if "current ClamAV upstream release checked was [1.5.4]" in review:
            failures.append("docs/clamui-fork/REBRAND.md still claims ClamAV 1.5.4 is current")
    return failures


def main() -> int:
    failures = check()
    if failures:
        print("ClamAV upgrade guidance failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("ClamAV upgrade guidance OK: host-owned engine, patch-only claims, signatures separate, updates stay the distribution\'s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
