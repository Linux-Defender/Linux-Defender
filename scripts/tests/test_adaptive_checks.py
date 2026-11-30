"""Regression tests for the opt-in adaptive VT and audit checks."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class AdaptiveChecksTest(unittest.TestCase):
    def test_settings_default_off(self) -> None:
        settings = (ROOT / "crates/linux-defender-core/src/settings.rs").read_text(encoding="utf-8")
        self.assertIn('"virustotal_auto_hash_check": false', settings)
        self.assertIn('"audit_limited_scan": false', settings)

    def test_core_hash_lookup_never_uploads(self) -> None:
        vt = (ROOT / "crates/linux-defender-core/src/virustotal.rs").read_text(encoding="utf-8")
        self.assertIn('"auto_hash_check" => auto_hash_check(ctx, &args)', vt)
        self.assertIn("VT_AUTO_HASH_MAX_FILES", vt)
        self.assertIn("VT_AUTO_HASH_MAX_BYTES", vt)
        start = vt.index("fn auto_hash_check(")
        end = vt.index("/// Dispatches only the VirusTotal UI operation contract")
        body = vt[start:end]
        self.assertIn("check_file_hash", body)
        self.assertNotIn("upload_file", body)

    def test_frontend_wires_both_opt_ins(self) -> None:
        scan = (ROOT / "desktop/src/pages/Scan.tsx").read_text(encoding="utf-8")
        audit = (ROOT / "desktop/src/pages/Audit.tsx").read_text(encoding="utf-8")
        prefs = (ROOT / "desktop/src/pages/SettingsPreferences.tsx").read_text(encoding="utf-8")
        self.assertIn('request("virustotal.auto_hash_check", { paths })', scan)
        self.assertIn('audit_limited_scan', audit)
        self.assertIn('request("settings.update", { audit_limited_scan: enabled })', audit)
        self.assertIn('saveSetting("virustotal_auto_hash_check", event.target.checked)', prefs)

    def test_documented_and_contracted(self) -> None:
        site = (ROOT / "website/src/content/docs/docs/reference/desktop-integrations.md").read_text(encoding="utf-8")
        docs = (ROOT / "docs/UI-INVENTORY.md").read_text(encoding="utf-8")
        contracts = (ROOT / "scripts/cross-layer-contracts.json").read_text(encoding="utf-8")
        self.assertIn("Automatic VirusTotal hash check", site)
        self.assertIn("Limited local malware scan", site)
        self.assertIn("adaptive-checks", contracts)
        self.assertIn("Adaptive checks", docs)


if __name__ == "__main__":
    unittest.main()
