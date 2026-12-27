"""Regression tests for the source-checkout file-manager installer.

A `bun run tauri dev` session installs no native launchers, so the helper must
stage all eight actions with the locally built binary and be reversible.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/install-dev-integrations.sh"
ASSETS = ROOT / "assets/integrations-native"


class DevIntegrationsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SCRIPT.read_text(encoding="utf-8")

    def test_script_is_present_and_executable(self) -> None:
        self.assertTrue(SCRIPT.is_file())
        self.assertTrue(SCRIPT.stat().st_mode & 0o111)

    def test_all_native_assets_are_covered(self) -> None:
        for asset in sorted(ASSETS.glob("*")):
            if asset.is_file():
                self.assertIn(asset.name, self.text, asset.name)

    def test_launchers_wait_for_vite_instead_of_a_stale_release_build(self) -> None:
        self.assertNotIn("target/release/linux-defender", self.text)
        self.assertIn("target/debug/linux-defender", self.text)
        self.assertIn("dev-launcher.sh", self.text)
        self.assertIn("127.0.0.1:1420", self.text)
        self.assertIn("curl -fsS -o /dev/null", self.text)
        self.assertIn("Exec=$WRAPPER_ESCAPED", self.text)
        self.assertIn("LAUNCHER='$WRAPPER'", self.text)

    def test_dolphin_actions_are_executable_and_icons_resolve(self) -> None:
        self.assertIn("chmod 755", self.text)
        self.assertIn("icons/io.github.linux_defender.linux-defender.svg", self.text)
        self.assertIn("Icon=$ICON_ESCAPED", self.text)
        self.assertIn("\"$dolphin_target\" yes", self.text)

    def test_dev_actions_are_namespaced_away_from_packaged_actions(self) -> None:
        self.assertIn("ld-dev-", self.text)
        self.assertIn("(source checkout)", self.text)
        self.assertNotIn(
            '"$dolphin_target/io.github.linux_defender.linux-defender.service.desktop"',
            self.text,
        )

    def test_manager_selection_and_removal_are_supported(self) -> None:
        for flag in ("--manager", "dolphin", "--remove"):
            self.assertIn(flag, self.text)

    def test_no_privilege_escalation(self) -> None:
        for line in self.text.splitlines():
            stripped = line.strip()
            self.assertFalse(stripped.startswith("sudo "), stripped)
            self.assertFalse(stripped.startswith("pkexec "), stripped)

    def test_canonical_command_can_set_up_integrations(self) -> None:
        local_run = (ROOT / "scripts/local-run.sh").read_text(encoding="utf-8")
        self.assertIn("--integrations", local_run)
        self.assertNotIn("cargo build --release", local_run)
        self.assertIn("scripts/install-dev-integrations.sh", local_run)

    def test_manager_is_available_in_packaged_builds(self) -> None:
        prefs = (ROOT / "desktop/src/pages/SettingsPreferences.tsx").read_text(encoding="utf-8")
        self.assertIn("isSourceCheckout", prefs)
        self.assertIn("!isSourceCheckout && <Section title={_(\"File Manager Integration\")}", prefs)

    def test_documented_and_cross_layer_wired(self) -> None:
        scripts_index = (ROOT / "docs/documentation/SCRIPTS.md").read_text(encoding="utf-8")
        site_doc = (ROOT / "website/src/content/docs/docs/reference/desktop-integrations.md").read_text(encoding="utf-8")
        contracts = (ROOT / "scripts/cross-layer-contracts.json").read_text(encoding="utf-8")
        self.assertIn("scripts/install-dev-integrations.sh", scripts_index)
        self.assertIn("install-dev-integrations.sh", site_doc)
        self.assertIn("install-dev-integrations", contracts)


if __name__ == "__main__":
    unittest.main()
