"""Regression tests for the opt-in adaptive VT and audit checks."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class AdaptiveChecksTest(unittest.TestCase):
    def test_settings_default_off(self) -> None:
        settings = (ROOT / "crates/linux-defender-core/src/settings.rs").read_text(encoding="utf-8")
        # Defaults are an explicit `(key, Value)` map, so a key must appear once
        # and must be off. Anything that touches another machine or a third
        # party stays off unless the user turns it on.
        for key in (
            "virustotal_auto_hash_check",
            "audit_limited_scan",
            # Powering a machine off is the most destructive default of all.
            "shutdown_after_scan",
            "shutdown_after_manual_scan",
        ):
            pattern = f'("{key}", Value::Bool(false))'
            self.assertEqual(
                settings.count(pattern),
                1,
                f'{key} must have exactly one default and it must be off',
            )
            self.assertNotIn(f'("{key}", Value::Bool(true))', settings)

    def test_host_power_off_needs_both_opt_ins(self) -> None:
        # The setting defaults off *and* a standard build cannot power off.
        tauri = (ROOT / "desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8")
        core = (ROOT / "crates/linux-defender-core/Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('default = ["custom-protocol"]', tauri)
        self.assertNotIn("host-power-off", tauri.split("default = ", 1)[1].split("\n", 1)[0])
        self.assertIn("host-power-off", core)
        shutdown = (ROOT / "crates/linux-defender-core/src/shutdown.rs").read_text(encoding="utf-8")
        self.assertIn('#[cfg(not(feature = "host-power-off"))]', shutdown)
        self.assertIn('#[cfg(feature = "host-power-off")]', shutdown)

    def test_packaged_builds_enable_host_power_off(self) -> None:
        # The feature stays opt-in for a plain development build, but every
        # shipped package must enable it or the countdown ends without doing
        # anything. A new format must be added here and to its recipe.
        recipes = (
            "debian/build-deb.sh",
            "arch/aur/PKGBUILD",
            "flathub/io.github.linux_defender.linux-defender.yml",
            "flathub/io.github.linux_defender.linux-defender.local.yml",
            "snap/snapcraft.yaml",
            "appimage/build-appimage.sh",
        )
        for recipe in recipes:
            text = (ROOT / recipe).read_text(encoding="utf-8")
            self.assertIn(
                "--features host-power-off",
                text,
                f"{recipe} must build the app with host-power-off enabled",
            )
            self.assertIn("linux-defender", text)

    def test_core_hash_lookup_never_uploads(self) -> None:
        vt = (ROOT / "crates/linux-defender-core/src/virustotal.rs").read_text(encoding="utf-8")
        scanner = (ROOT / "crates/linux-defender-core/src/scanner.rs").read_text(encoding="utf-8")
        self.assertIn('"auto_hash_check" => auto_hash_check(ctx, &args)', vt)
        self.assertIn("VT_AUTO_HASH_MAX_FILES", vt)
        self.assertIn("VT_AUTO_HASH_MAX_BYTES", vt)
        self.assertIn("VT_AUTO_HASH_MAX_TOTAL_BYTES", vt)
        self.assertIn("pub(crate) fn schedule_auto_hash_after_scan", vt)
        self.assertIn("pub(crate) fn wait_for_auto_hash", vt)
        self.assertIn("wait_for_auto_hash", (ROOT / "crates/linux-defender-core/src/cli.rs").read_text(encoding="utf-8"))
        self.assertIn("wait_for_auto_hash", (ROOT / "crates/linux-defender-core/src/scheduler.rs").read_text(encoding="utf-8"))
        self.assertIn("schedule_auto_hash_after_scan(", scanner)
        self.assertIn("wait_for_auto_hash(ctx, &id)", scanner)
        self.assertIn("Arc::clone(&job.cancelled)", scanner)
        self.assertIn("shutdown_requested", scanner)
        self.assertIn("auto_hash_reported_detections", vt)
        self.assertIn("AutoHashCandidateOutcome", vt)
        self.assertIn("auto_hash_progress_payload", vt)
        self.assertIn("hash_cache", vt)
        self.assertIn("virustotal-auto-progress", vt)
        self.assertIn("select_auto_hash_candidates", scanner)
        start = vt.index("fn auto_hash_check_inner(")
        end = vt.index("/// Dispatches only the VirusTotal UI operation contract")
        body = vt[start:end]
        self.assertIn("check_file_hash", body)
        self.assertNotIn("upload_file", body)
        # The adaptive selector deduplicates, bounds traversal and counts skip reasons.
        selection = scanner[scanner.index("pub(crate) fn select_auto_hash_candidates("):]
        for token in ("symlink_cycle", "too_deep", "too_large", "total_size_limit", "file_limit", "duplicate"):
            self.assertIn(token, selection)

    def test_frontend_wires_both_opt_ins(self) -> None:
        scan = (ROOT / "desktop/src/pages/Scan.tsx").read_text(encoding="utf-8")
        results = (ROOT / "desktop/src/pages/Results.tsx").read_text(encoding="utf-8")
        audit = (ROOT / "desktop/src/pages/Audit.tsx").read_text(encoding="utf-8")
        prefs = (ROOT / "desktop/src/pages/SettingsPreferences.tsx").read_text(encoding="utf-8")
        preferences = (ROOT / "desktop/src/pages/Preferences.tsx").read_text(encoding="utf-8")
        settings_sync = (ROOT / "desktop/src/settingsSync.ts").read_text(encoding="utf-8")
        helpers = (ROOT / "desktop/src/virusTotalAuto.ts").read_text(encoding="utf-8")
        self.assertIn('request("virustotal.auto_hash_check", { paths })', scan)
        self.assertIn("request(\"virustotal.auto_hash_check\", {", scan)
        self.assertIn("scan_id: scanId", scan)
        self.assertIn('request<Record<string, unknown>>("settings.update", { [VIRUSTOTAL_AUTO_HASH_CHECK_SETTING]: next })', scan)
        self.assertIn("VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", scan)
        self.assertIn("announceSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", scan)
        self.assertIn("onSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", scan)
        self.assertIn("profile_id: activeProfile?.id", scan)
        self.assertIn("exclusions: activeProfile?.exclusions", scan)
        self.assertIn("Automatic VirusTotal hash check", scan)
        self.assertIn("virustotal-auto-start", scan)
        self.assertIn("virustotal-auto-progress", scan)
        self.assertIn("parseVTAutoProgress", scan)
        self.assertIn("applyVTAutoProgress", scan)
        self.assertIn("virustotal-auto-complete", scan)
        self.assertIn("linux-defender-vt-auto-result", scan)
        self.assertIn("autoHashWaitNote()", scan)
        self.assertIn("autoHashTimeWarning()", scan)
        self.assertIn("4 hash lookups per minute", helpers)
        self.assertIn("500 per day", helpers)
        self.assertIn('navigate("preferences", { section: "virustotal" })', scan)
        self.assertIn("VirusTotal preferences", scan)
        self.assertIn("autoHashMessage", scan)
        self.assertIn("shutdown_requested", scan)
        self.assertIn("Not found on VirusTotal", helpers)
        self.assertIn("No detections", helpers)
        self.assertIn("Automatic VirusTotal hash check", results)
        self.assertIn("Skipped by reason", results)
        self.assertIn("autoHashSkipReasonLabel", helpers)
        self.assertIn("autoHashSummaryText", helpers)
        self.assertIn("autoHashForScan", helpers)
        overview = (ROOT / "desktop/src/pages/Overview.tsx").read_text(encoding="utf-8")
        statistics = (ROOT / "desktop/src/pages/Statistics.tsx").read_text(encoding="utf-8")
        hook = (ROOT / "desktop/src/useLatestScanAuto.ts").read_text(encoding="utf-8")
        logs = (ROOT / "desktop/src/pages/Logs.tsx").read_text(encoding="utf-8")
        for page in (overview, statistics):
            self.assertIn("useLatestScanAuto", page)
            self.assertIn("autoHashStatusKind(autoSummary)", page)
            self.assertIn("autoHashSummaryText(autoSummary)", page)
        self.assertIn('"linux-defender-vt-auto-result"', hook)
        self.assertIn('"virustotal-auto-complete"', hook)
        self.assertIn('resultStore.recall(', hook)
        self.assertIn('log_type: filter', logs)
        self.assertIn('"virustotal-auto-complete"', logs)
        self.assertIn('logTypeLabel(entry.type)', logs)
        self.assertIn("AUDIT_LIMITED_SCAN_SETTING", audit)
        self.assertIn('settings.update", { [AUDIT_LIMITED_SCAN_SETTING]: enabled })', audit)
        self.assertIn("shutdown_after: false", audit)
        self.assertIn('resultStore.remember("scan", limited)', audit)
        self.assertIn('"linux-defender-scan-result"', audit)
        self.assertIn('threats > 0 ? "warning" : "info"', audit)
        self.assertIn("onSettingChange(AUDIT_LIMITED_SCAN_SETTING", audit)
        self.assertIn("announceSettingChange(AUDIT_LIMITED_SCAN_SETTING", audit)
        self.assertIn("Could not save the limited scan preference", audit)
        self.assertIn('Include limited local malware scan', overview)
        self.assertIn("AUDIT_LIMITED_SCAN_SETTING", overview)
        self.assertIn("onSettingChange(AUDIT_LIMITED_SCAN_SETTING", overview)
        self.assertIn("announceSettingChange(AUDIT_LIMITED_SCAN_SETTING", overview)
        self.assertIn("Could not save the limited scan preference", overview)
        self.assertIn('saveSetting(AUDIT_LIMITED_SCAN_SETTING, event.target.checked)', prefs)
        self.assertIn('Include limited local malware scan', prefs)
        self.assertIn("Off by default. During the security audit, also scan top-level files in /etc, /home, and /tmp", prefs)
        self.assertIn('VIRUSTOTAL_AUTO_HASH_CHECK_SETTING', prefs)
        self.assertIn('saveSetting(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING, event.target.checked)', prefs)
        self.assertIn("autoHashWaitNote()", prefs)
        self.assertIn("autoHashTimeWarning()", prefs)
        self.assertIn("The same option is on the Scan page.", prefs)
        self.assertIn("VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", preferences)
        self.assertIn("onSettingChange(VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", preferences)
        self.assertIn("including Quick Scan, custom targets, and custom profiles", prefs)
        self.assertIn("100 files, 100 MiB per file, and 512 MiB total", prefs)
        self.assertIn("announceSettingChange(key, durableValue, \"preferences\")", preferences)
        self.assertIn("onSettingChange(AUDIT_LIMITED_SCAN_SETTING", preferences)
        self.assertIn("linux-defender-settings-changed", settings_sync)
        self.assertIn("announceSettingChange", settings_sync)
        self.assertIn("onSettingChange", settings_sync)
        self.assertIn('| "scan"', settings_sync)
        self.assertIn('"scan"', settings_sync)
        self.assertIn("VIRUSTOTAL_AUTO_HASH_CHECK_SETTING", (ROOT / "desktop/src/settingsKeys.ts").read_text(encoding="utf-8"))

    def test_documented_and_contracted(self) -> None:
        site = (ROOT / "website/src/content/docs/docs/reference/desktop-integrations.md").read_text(encoding="utf-8")
        guides = (ROOT / "website/src/content/docs/docs/guides/security-audit.md").read_text(encoding="utf-8")
        overview = (ROOT / "website/src/content/docs/docs/guides/overview.md").read_text(encoding="utf-8")
        settings = (ROOT / "website/src/content/docs/docs/guides/settings.md").read_text(encoding="utf-8")
        config = (ROOT / "website/src/content/docs/docs/reference/configuration.md").read_text(encoding="utf-8")
        docs = (ROOT / "docs/UI-INVENTORY.md").read_text(encoding="utf-8")
        contracts = (ROOT / "scripts/cross-layer-contracts.json").read_text(encoding="utf-8")
        self.assertIn("Automatic VirusTotal hash check", site)
        self.assertIn("VirusTotal preferences", site)
        self.assertIn("**Automatic hash check** switch", site)
        self.assertIn("warn", site)
        self.assertIn("100 files, 100 MiB per file and 512 MiB total", site)
        self.assertIn("Limited local malware scan", site)
        self.assertIn("Preferences → Behavior → Scan Behavior", site)
        self.assertIn("Overview Quick actions header", site)
        self.assertIn("never triggers Shut Down When Done", site)
        self.assertIn("Include limited local malware scan", guides)
        self.assertIn("Preferences → Behavior → Scan Behavior", guides)
        self.assertIn("Quick actions", guides)
        self.assertIn("Shut Down When Done", guides)
        self.assertIn("Include limited local malware scan", overview)
        self.assertIn("Quick actions", overview)
        self.assertIn("Preferences → Behavior → Scan Behavior", settings)
        self.assertIn("audit_limited_scan", config)
        self.assertIn("Quick actions", config)
        self.assertIn("adaptive-checks", contracts)
        self.assertIn("AUDIT_LIMITED_SCAN_SETTING", contracts)
        self.assertIn("useLatestScanAuto", contracts)
        self.assertIn("Adaptive checks", docs)
        self.assertIn("512 MiB total", docs)
        self.assertIn("settingsSync.ts", docs)
        self.assertIn("VirusTotal preferences", docs)
        self.assertIn("Automatic hash check", docs)
        self.assertIn("same option is on the Scan page", docs)
        self.assertIn("shutdown_after: false", docs)


if __name__ == "__main__":
    unittest.main()
