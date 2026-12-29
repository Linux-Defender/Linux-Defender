"""Fail-closed tests for the YARA boundary guard."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_yara", ROOT / "scripts/check-yara-boundary.py")
guard = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(guard)


class YaraBoundaryTests(unittest.TestCase):
    @staticmethod
    def _add_default_rule(root: Path) -> None:
        directory = root / "crates/linux-defender-core/assets/yara"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "linux-defender-default.yar").write_text(
            'rule LinuxDefender_Default_EICAR_Test {\n'
            '    strings:\n        $eicar = "EICAR-STANDARD-ANTIVIRUS-TEST-FILE"\n'
            '    condition:\n        $eicar\n}\n'
        )

    def _fixture(self, root: Path) -> None:
        self._add_default_rule(root)
        core = root / "crates/linux-defender-core/src"
        core.mkdir(parents=True)
        (root / "crates/linux-defender-core/Cargo.toml").write_text(
            'yara = ["dep:yara-x"]\n'
            "yara-x = { workspace = true, optional = true }\n"
        )
        desktop = root / "desktop/src"
        desktop.mkdir(parents=True, exist_ok=True)
        (root / "desktop/src-tauri").mkdir(parents=True)
        (root / "desktop/src-tauri/Cargo.toml").write_text(
            'linux-defender-core = { path = "../../crates/linux-defender-core", features = ["yara"] }\n'
        )
        # Mirrors the real defaults entries, so the guard is proven against
        # the shape settings.rs actually uses.
        (core / "settings.rs").write_text(
            '("yara_rules_directory", Value::String("".into())),\n'
            '("yara_enabled", Value::Bool(false)),\n'
            '("yara_tier", Value::String("core".into())),\n'
        )
        (core / "scanner.rs").write_text(
            "MAX_LOCAL_YARA_FILES MAX_LOCAL_YARA_FILE_BYTES MAX_LOCAL_YARA_TOTAL_BYTES provision_default_yara\n"
            "crate::yara::active_rules(ctx); if request.scheduled {}\n"
            "if outcome.scanned > 0 {}\n"
        )
        (core / "yara.rs").write_text(
            "// https://api.github.com/repos/YARAHQ/yara-forge/releases/latest\n"
            "digest_verified MAX_PACKAGE_ZIP MAX_RULES_SOURCE MAX_SCAN_FILE SCAN_TIMEOUT\n"
            "fn auto_update(ctx) {} fn update_due(ctx) {}\n"
        )
        for rel in (
            "website/src/content/docs/docs/reference/scan-backends.md",
            "website/src/content/docs/docs/guides/settings.md",
        ):
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "ClamAV subset and host database are required.\n"
                + (
                    "Use Preferences → YARA Rules → YARA-X for the optional engine.\n"
                    if rel.endswith("settings.md")
                    else ""
                )
            )
        guide = root / "website/src/content/docs/docs/guides/yara.md"
        guide.write_text(
            "Use Preferences → YARA Rules with YARA Forge rules after a SHA-256 check. "
            "No YARA-X rules are bundled.\n"
            "Local ClamAV YARA rules stay separate. Scheduled scans use ClamAV only.\n"
        )
        (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
            "Check Preferences → YARA Rules → YARA-X for YARA-X status.\n"
        )
        (root / "website/src/content/docs/docs/guides/guide-index.md").write_text(
            "Preferences has 12 categories including the combined YARA Rules page.\n"
        )
        pages = desktop / "pages"
        pages.mkdir(parents=True, exist_ok=True)
        (pages / "Preferences.tsx").write_text(
            'const item = { id: "yara", label: () => _("YARA Rules"), guide: "https://example.test/docs/guides/yara/" };\n'
        )
        (pages / "SettingsPreferences.tsx").write_text(
            'if (selectedPage === "yara" || selectedPage === "yara_x") return <YaraPage />;\n'
            "yara_rules_directory yara_enabled yara_tier yara.status yara.update\n"
            "SUGGESTED_YARA_SOURCES YARA_EXAMPLE_RULES Rules Folder Enable YARA-X Rules\n"
            "const localRules = (\n"
            '<div className="yara-rule-group"><h3>Local ClamAV YARA rules</h3></div>\n'
            ");\n"
            'return <div className="settings-preferences"><YaraXSettings localRules={localRules} /></div>;\n'
            'function YaraXSettings() { return <><Section title={_("YARA-X")}>{localRules}</Section>'
            '<Section title={_("Information")} /></>; }\n'
            "docs/guides/settings/#local-yara-rules docs/guides/yara/\n"
        )
        (desktop / "suggestedYara.ts").write_text(
            "SUGGESTED_YARA_SOURCES; nothing is downloaded or enabled automatically\n"
        )
        example_dir = root / "assets/yara"
        example_dir.mkdir(parents=True, exist_ok=True)
        example = example_dir / "linux-defender-examples.yar.example"
        example.write_text('rule ok { strings: $a = "x" condition: $a }\n')
        docs = root / "website/src/content/docs/docs/reference/scan-backends.md"
        docs.write_text(
            "linux-defender-examples.yar.example; ClamAV subset and host database are required.\n"
            "The optional YARA-X pass follows ClamAV regardless of the ClamAV backend.\n"
        )
        source = desktop / "suggestedYara.ts"
        source.write_text(
            source.read_text(encoding="utf-8")
            + "\nexport const YARA_EXAMPLE_RULES = "
            + json.dumps(example.read_text(encoding="utf-8"))
            + ";\n"
        )
        (root / "scripts").mkdir()
        (root / "scripts/cross-layer-contracts.json").write_text('{"id": "yara"}')

    def test_real_repository_passes(self) -> None:
        self.assertEqual(guard.check(), [])

    def test_bundled_rule_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            (root / "rules.yar").write_text("rule x { condition: true }")
            failures = guard.check(root)
            self.assertTrue(any("unexpected YARA rules bundled" in f for f in failures))

    def test_missing_bound_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            self.assertEqual(guard.check(root), [])
            core = root / "crates/linux-defender-core/src"
            (core / "scanner.rs").write_text(
                "crate::yara::active_rules(ctx); if request.scheduled {}\n"
            )
            failures = guard.check(root)
            self.assertTrue(any("MAX_LOCAL_YARA_FILES" in f for f in failures))

    def test_yara_daemon_doc_and_engine_claim_guards_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            self.assertEqual(guard.check(root), [])
            docs = root / "website/src/content/docs/docs/reference/scan-backends.md"
            original = docs.read_text(encoding="utf-8")
            docs.write_text(
                original.replace(
                    "regardless of the ClamAV backend",
                    "never runs in daemon scans",
                )
            )
            failures = guard.check(root)
            self.assertTrue(
                any("must not claim YARA-X skips daemon scans" in f for f in failures),
                failures,
            )
            self.assertTrue(
                any("must state YARA-X follows ClamAV on every manual backend" in f for f in failures),
                failures,
            )

            self._fixture(Path(tmp) / "second")
            root = Path(tmp) / "second"
            scanner = root / "crates/linux-defender-core/src/scanner.rs"
            scanner.write_text(
                scanner.read_text(encoding="utf-8").replace("outcome.scanned > 0", "true")
            )
            failures = guard.check(root)
            self.assertTrue(
                any("must claim yara-x only after the pass actually scanned files" in f for f in failures),
                failures,
            )

    def test_yara_x_feature_defaults_and_gate_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            self.assertEqual(guard.check(root), [])
            desktop = root / "desktop/src-tauri/Cargo.toml"
            desktop.write_text('linux-defender-core = { path = "../../crates/linux-defender-core" }\n')
            failures = guard.check(root)
            self.assertTrue(any("desktop Cargo.toml must enable" in f for f in failures))

            self._fixture(Path(tmp) / "second")
            root = Path(tmp) / "second"
            scanner = root / "crates/linux-defender-core/src/scanner.rs"
            text = scanner.read_text()
            scanner.write_text(text.replace("if request.scheduled", "if false"))
            failures = guard.check(root)
            self.assertTrue(any("must skip YARA-X for scheduled scans" in f for f in failures))

    def test_yara_x_defaults_and_guide_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            settings = root / "crates/linux-defender-core/src/settings.rs"
            settings.write_text(
                settings.read_text().replace(
                    '("yara_enabled", Value::Bool(false)),',
                    '("yara_enabled", Value::Bool(true)),',
                )
            )
            failures = guard.check(root)
            self.assertTrue(any("YARA-X must default to disabled" in f for f in failures))

            self._fixture(Path(tmp) / "second")
            root = Path(tmp) / "second"
            guide = root / "website/src/content/docs/docs/guides/yara.md"
            guide.unlink()
            failures = guard.check(root)
            self.assertTrue(any("YARA-X guide" in f for f in failures))

    def test_merged_yara_preferences_retain_both_features(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            self.assertEqual(guard.check(root), [])
            settings_preferences = root / "desktop/src/pages/SettingsPreferences.tsx"
            settings_preferences.write_text(
                settings_preferences.read_text().replace("yara_enabled", "yara_removed")
            )
            failures = guard.check(root)
            self.assertTrue(
                any("merged YARA Preferences page lost yara_enabled" in f for f in failures),
                failures,
            )

    def test_local_rules_outside_top_yara_x_card_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            settings_preferences = root / "desktop/src/pages/SettingsPreferences.tsx"
            settings_preferences.write_text(
                settings_preferences.read_text().replace(
                    '<Section title={_("YARA-X")}>{localRules}</Section>',
                    '<Section title={_("YARA-X")}></Section>'
                    '<Section title={_("YARA Rules")}>{localRules}</Section>',
                )
            )
            failures = guard.check(root)
            self.assertTrue(
                any("merged into the YARA-X card" in f for f in failures),
                failures,
            )

    def test_yara_x_must_lead_the_merged_card(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            settings_preferences = root / "desktop/src/pages/SettingsPreferences.tsx"
            settings_preferences.write_text(
                settings_preferences.read_text().replace(
                    '<Section title={_("YARA-X")}>{localRules}</Section>',
                    '<Section title={_("Information")} /></>; }\n'
                    '<Section title={_("YARA-X")}>{localRules}</Section>',
                )
            )
            failures = guard.check(root)
            self.assertTrue(
                any("YARA-X must lead the merged Preferences card" in f for f in failures),
                failures,
            )

    def test_separate_yara_x_category_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            preferences = root / "desktop/src/pages/Preferences.tsx"
            preferences.write_text(
                preferences.read_text().replace(
                    'const item = { id: "yara",',
                    'const item = { id: "yara_x", label: () => _("YARA-X"), guide: "x" };\n'
                    'const merged = { id: "yara",',
                )
            )
            failures = guard.check(root)
            self.assertTrue(
                any("YARA-X merged into YARA Rules, not a separate category" in f for f in failures),
                failures,
            )

    def test_legacy_yara_x_route_alias_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            settings_preferences = root / "desktop/src/pages/SettingsPreferences.tsx"
            settings_preferences.write_text(
                settings_preferences.read_text().replace(
                    'selectedPage === "yara" || selectedPage === "yara_x"',
                    'selectedPage === "yara"',
                )
            )
            failures = guard.check(root)
            self.assertTrue(
                any("legacy yara_x deep links" in f for f in failures),
                failures,
            )

    def test_live_docs_stale_yara_x_tab_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            troubleshooting = root / "website/src/content/docs/docs/troubleshooting.md"
            troubleshooting.write_text("Check Preferences → YARA-X for status.\n")
            failures = guard.check(root)
            self.assertTrue(
                any("combined Preferences → YARA Rules page" in f for f in failures),
                failures,
            )


if __name__ == "__main__":
    unittest.main()
