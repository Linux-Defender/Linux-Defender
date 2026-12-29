#!/usr/bin/env python3
"""Guard the YARA boundary: no bundled rules, bounded user rules, accurate docs.

YARA rules are user-supplied and ClamAV implements only a subset of YARA. The
product must never bundle third-party rules or treat them as a replacement for
the host signature database, and a local rules directory must stay bounded so
it cannot turn a scan into an unbounded command line.
"""
from __future__ import annotations

import subprocess
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []

    result = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True
    )
    if result.returncode == 0:
        tracked = result.stdout.splitlines()
    else:
        tracked = [
            str(path.relative_to(root))
            for path in root.rglob("*")
            if path.is_file()
        ]
    allowed = "crates/linux-defender-core/assets/yara/linux-defender-default.yar"
    bundled = [
        rel
        for rel in tracked
        if rel.lower().endswith((".yar", ".yara"))
        or ("yara-forge" in rel.lower() and rel.lower().endswith(".zip"))
    ]
    unexpected = [rel for rel in bundled if rel != allowed]
    if unexpected:
        failures.append(f"unexpected YARA rules bundled: {', '.join(unexpected)}")
    default_rule = root / allowed
    if not default_rule.exists():
        failures.append("the single built-in EICAR rule is missing")
    else:
        text = default_rule.read_text(encoding="utf-8")
        if sum(1 for line in text.splitlines() if line.startswith("rule ")) != 1 or "EICAR-STANDARD-ANTIVIRUS-TEST-FILE" not in text:
            failures.append("built-in YARA rule must be the EICAR-only rule")
        if "condition:" not in text or "$eicar" not in text:
            failures.append("built-in YARA rule must use ClamAV-supported plain string syntax")

    settings = root / "crates/linux-defender-core/src/settings.rs"
    if not settings.exists() or '("yara_rules_directory", Value::String("".into()))' not in settings.read_text(encoding="utf-8"):
        failures.append("no default YARA rules directory must be configured")

    scanner = root / "crates/linux-defender-core/src/scanner.rs"
    if scanner.exists():
        text = scanner.read_text(encoding="utf-8")
        for marker in ("MAX_LOCAL_YARA_FILES", "MAX_LOCAL_YARA_FILE_BYTES", "MAX_LOCAL_YARA_TOTAL_BYTES", "provision_default_yara"):
            if marker not in text:
                failures.append(f"local YARA bound {marker} is missing")

    for rel in (
        "website/src/content/docs/docs/reference/scan-backends.md",
        "website/src/content/docs/docs/guides/settings.md",
    ):
        path = root / rel
        if not path.exists():
            failures.append(f"YARA documentation {rel} is missing")
            continue
        text = path.read_text(encoding="utf-8").lower()
        if "subset" not in text or "clamav" not in text:
            failures.append(f"{rel} must explain the ClamAV YARA subset")
        if "database" not in text:
            failures.append(f"{rel} must state YARA does not replace the host database")
        if rel.endswith("scan-backends.md"):
            if "never runs in daemon" in text:
                failures.append(
                    "scan-backends doc must not claim YARA-X skips daemon scans"
                )
            if "regardless of the clamav backend" not in text:
                failures.append(
                    "scan-backends doc must state YARA-X follows ClamAV on every manual backend"
                )

    suggested = root / "desktop/src/suggestedYara.ts"
    if suggested.exists():
        text = suggested.read_text(encoding="utf-8")
        if "Nothing is downloaded or enabled automatically" not in text and "nothing is" not in text.lower():
            failures.append("suggested YARA sources must remain suggestion-only")
    else:
        failures.append("desktop/src/suggestedYara.ts is missing")

    example = root / "assets/yara/linux-defender-examples.yar.example"
    if not example.exists():
        failures.append("vetted YARA example asset is missing")
    else:
        if example.suffix != ".example":
            failures.append("YARA example must use .example so the loader ignores it")
        expected = example.read_text(encoding="utf-8")
        if suggested.exists():
            import json
            source = suggested.read_text(encoding="utf-8")
            match = re.search(r"export const YARA_EXAMPLE_RULES = (\"[\s\S]*?\");", source)
            if not match:
                failures.append("app example rules are not declared in suggestedUrls.ts")
            else:
                try:
                    parsed = json.loads(match.group(1))
                except ValueError:
                    parsed = None
                if parsed != expected:
                    failures.append("app example rules drifted from assets/yara/linux-defender-examples.yar.example")
        docs = root / "website/src/content/docs/docs/reference/scan-backends.md"
        if docs.exists() and "linux-defender-examples.yar.example" not in docs.read_text(encoding="utf-8"):
            failures.append("YARA example is not documented")

    # Optional YARA-X engine: compiled only behind the Cargo feature, off by
    # default, checked against a published digest, bounded, and skipped by
    # scheduled scans even when the binary links it.
    core_manifest = root / "crates/linux-defender-core/Cargo.toml"
    core_text = core_manifest.read_text(encoding="utf-8") if core_manifest.exists() else ""
    if 'yara = ["dep:yara-x"]' not in core_text:
        failures.append("core Cargo.toml must define the optional yara feature")
    if "yara-x = { workspace = true, optional = true }" not in core_text:
        failures.append("core Cargo.toml must keep yara-x as an optional dependency")
    desktop_manifest = root / "desktop/src-tauri/Cargo.toml"
    desktop_text = desktop_manifest.read_text(encoding="utf-8") if desktop_manifest.exists() else ""
    if 'features = ["yara"]' not in desktop_text:
        failures.append("desktop Cargo.toml must enable the core yara feature")
    settings_text = settings.read_text(encoding="utf-8") if settings.exists() else ""
    if '("yara_enabled", Value::Bool(false))' not in settings_text:
        failures.append("YARA-X must default to disabled")
    if '("yara_tier", Value::String("core".into()))' not in settings_text:
        failures.append("YARA-X tier must default to core")

    yara_rs = root / "crates/linux-defender-core/src/yara.rs"
    if not yara_rs.exists():
        failures.append("optional YARA-X engine module crates/linux-defender-core/src/yara.rs is missing")
    else:
        yara_text = yara_rs.read_text(encoding="utf-8")
        for marker in (
            "YARAHQ/yara-forge/releases/latest",
            "digest_verified",
            "MAX_PACKAGE_ZIP",
            "MAX_RULES_SOURCE",
            "MAX_SCAN_FILE",
            "SCAN_TIMEOUT",
            "auto_update",
            "update_due",
        ):
            if marker not in yara_text:
                failures.append(f"YARA-X engine marker {marker} is missing")

    if scanner.exists():
        scanner_text = scanner.read_text(encoding="utf-8")
        if "crate::yara::active_rules" not in scanner_text:
            failures.append("scanner does not load active YARA-X rules")
        if "if request.scheduled" not in scanner_text:
            failures.append("scanner must skip YARA-X for scheduled scans")
        if "outcome.scanned > 0" not in scanner_text:
            failures.append(
                "scanner must claim yara-x only after the pass actually scanned files"
            )
    else:
        failures.append("scanner.rs is missing")

    guide = root / "website/src/content/docs/docs/guides/yara.md"
    if not guide.exists():
        failures.append("YARA-X guide website/src/content/docs/docs/guides/yara.md is missing")
    else:
        guide_text = guide.read_text(encoding="utf-8").lower()
        for marker in (
            "yara forge",
            "sha-256",
            "scheduled scans use clamav only",
            "no yara-x rules are bundled",
            "preferences → yara rules",
            "local clamav yara rules",
        ):
            if marker not in guide_text:
                failures.append(f"YARA-X guide must mention {marker!r}")

    preferences = root / "desktop/src/pages/Preferences.tsx"
    if not preferences.exists():
        failures.append("desktop/src/pages/Preferences.tsx is missing")
    else:
        preferences_text = preferences.read_text(encoding="utf-8")
        if 'id: "yara"' not in preferences_text:
            failures.append("Preferences must keep the combined YARA Rules category")
        if 'id: "yara_x"' in preferences_text:
            failures.append(
                "Preferences must keep YARA-X merged into YARA Rules, not a separate category"
            )
        if "guides/yara/" not in preferences_text:
            failures.append("Preferences YARA Rules category must link the YARA guide")

    settings_preferences = root / "desktop/src/pages/SettingsPreferences.tsx"
    if not settings_preferences.exists():
        failures.append("desktop/src/pages/SettingsPreferences.tsx is missing")
    else:
        settings_preferences_text = settings_preferences.read_text(encoding="utf-8")
        if 'selectedPage === "yara" || selectedPage === "yara_x"' not in settings_preferences_text:
            failures.append(
                "Preferences must route legacy yara_x deep links to the merged YARA Rules page"
            )
        for marker in (
            "yara_rules_directory",
            "yara_enabled",
            "yara_tier",
            "yara.status",
            "yara.update",
            "SUGGESTED_YARA_SOURCES",
            "YARA_EXAMPLE_RULES",
            "Rules Folder",
            "Enable YARA-X Rules",
            "Local ClamAV YARA rules",
            "localRules={localRules}",
            "function YaraXSettings",
            "<YaraXSettings",
            "docs/guides/settings/#local-yara-rules",
            "docs/guides/yara/",
        ):
            if marker not in settings_preferences_text:
                failures.append(f"merged YARA Preferences page lost {marker}")
        local_definition = settings_preferences_text.find("const localRules = (")
        local_return = settings_preferences_text.find('return <div className="settings-preferences">')
        if not (
            0 <= local_definition < local_return
            and "Local ClamAV YARA rules" in settings_preferences_text[local_definition:local_return]
        ):
            failures.append("local ClamAV YARA rules heading must stay in the merged localRules group")
        yara_start = settings_preferences_text.find('title={_("YARA-X")}')
        info_start = settings_preferences_text.find('title={_("Information")}')
        local_slot = settings_preferences_text.find("{localRules}", max(yara_start, 0))
        if not (0 <= yara_start < local_slot < info_start):
            failures.append(
                "YARA-X must lead the merged Preferences card with local ClamAV YARA rules inside it before Information"
            )
        if 'title={_("YARA Rules")}' in settings_preferences_text:
            failures.append(
                "local YARA rules must stay merged into the YARA-X card, not a separate section"
            )

    for rel in (
        "website/src/content/docs/docs/guides/settings.md",
        "website/src/content/docs/docs/troubleshooting.md",
    ):
        path = root / rel
        if not path.exists():
            failures.append(f"YARA documentation {rel} is missing")
            continue
        text = path.read_text(encoding="utf-8").lower()
        if "preferences → yara-x" in text:
            failures.append(
                f"{rel} must point YARA-X to the combined Preferences → YARA Rules page"
            )
    settings_doc = root / "website/src/content/docs/docs/guides/settings.md"
    if settings_doc.exists() and "preferences → yara rules → yara-x" not in settings_doc.read_text(encoding="utf-8").lower():
        failures.append("settings guide must route YARA-X through Preferences → YARA Rules → YARA-X")
    guide_index = root / "website/src/content/docs/docs/guides/guide-index.md"
    if not guide_index.exists():
        failures.append("Guide index documentation is missing")
    else:
        guide_index_text = guide_index.read_text(encoding="utf-8").lower()
        for marker in ("12 categories", "combined yara rules page"):
            if marker not in guide_index_text:
                failures.append(f"Guide index documentation must mention {marker!r}")

    contracts = root / "scripts/cross-layer-contracts.json"
    if not contracts.exists() or '"id": "yara"' not in contracts.read_text(encoding="utf-8"):
        failures.append("yara cross-layer contract is missing")

    return failures


def main() -> int:
    failures = check()
    if failures:
        print("YARA boundary failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("YARA boundary OK: no bundled rules, bounded user rules, accurate docs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
