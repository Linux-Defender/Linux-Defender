#!/usr/bin/env python3
"""Fail-closed guard for live workflow counts in the universal guide."""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


class RepoConsistencyWorkflowCountTests(unittest.TestCase):
    def run_checker(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/check-repo-consistency.py")],
            cwd=ROOT, capture_output=True, text=True,
        )

    def workflow_without_pull_request(self) -> Path:
        """A workflow that declares neither pull_request trigger.

        Mutating a workflow that *does* declare `pull_request` would be
        legitimate, so the negative tests need one that does not.
        """
        candidates = [
            path
            for path in sorted((ROOT / ".github/workflows").glob("*.yml"))
            if "pull_request" not in path.read_text(encoding="utf-8", errors="replace").split("jobs:")[0]
            and "    steps:" in path.read_text(encoding="utf-8", errors="replace")
        ]
        if not candidates:
            self.skipTest("no workflow without a pull_request trigger")
        return candidates[0]

    def test_workflow_counts_match_the_tree(self) -> None:
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_legacy_app_id_fails_closed_in_active_file(self) -> None:
        """A missed old app id in a live package/config surface must fail."""
        target = ROOT / "desktop/src-tauri/tauri.conf.json"
        original = target.read_text(encoding="utf-8")
        current = "io.github.linux_defender.linux-defender"
        legacy = "io.github.linuxdefender" + ".linuxdefender"
        self.assertIn(current, original)
        try:
            target.write_text(original.replace(current, legacy, 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("legacy app id remains in active file", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_tauri_identifier_is_cli_valid_and_runtime_uses_public_id(self) -> None:
        """Tauri rejects underscores, so config and runtime ids have distinct roles."""
        target = ROOT / "desktop/src-tauri/tauri.conf.json"
        original = target.read_text(encoding="utf-8")
        identifier = re.search(r'"identifier"\s*:\s*"([^"]+)"', original)
        self.assertIsNotNone(identifier)
        self.assertNotIn("_", identifier.group(1))
        self.assertEqual(identifier.group(1), "io.github.linux-defender.linux-defender")
        try:
            target.write_text(
                original.replace(
                    '"identifier": "io.github.linux-defender.linux-defender"',
                    '"identifier": "io.github.linux_defender.linux-defender"',
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Tauri bundle identifier", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_runtime_override_of_public_app_id_fails_closed(self) -> None:
        """The GTK/Flatpak runtime identity must stay pinned to the public app id."""
        target = ROOT / "desktop/src-tauri/src/runtime.rs"
        original = target.read_text(encoding="utf-8")
        marker = 'const CANONICAL_LINUX_APPLICATION_ID: &str = "io.github.linux_defender.linux-defender";'
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(
                    marker,
                    'const CANONICAL_LINUX_APPLICATION_ID: &str = "io.github.other.app";',
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("runtime.rs does not pin the canonical public app id", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_version_surface_mismatch_fails_closed(self) -> None:
        """Every bumped release surface is checked, not just the Cargo workspace."""
        manifest = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
        version = re.search(r'^version = "([^"]+)"', manifest, re.M)
        self.assertIsNotNone(version)
        current = version.group(1)
        surfaces = (
            "desktop/src-tauri/tauri.conf.json",
            "ai/mcp/linux-defender-assist/package.json",
            "ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json",
            "website/src/content/latest-release.ts",
        )
        for rel in surfaces:
            with self.subTest(surface=rel):
                target = ROOT / rel
                original = target.read_text(encoding="utf-8")
                self.assertIn(current, original)
                try:
                    target.write_text(original.replace(current, "9.9.9", 1), encoding="utf-8")
                    result = self.run_checker()
                    self.assertNotEqual(result.returncode, 0, f"{rel} mismatch did not fail")
                    self.assertIn("version mismatch across layers", result.stderr)
                finally:
                    target.write_text(original, encoding="utf-8")

    def test_mcp_server_version_must_come_from_package_json(self) -> None:
        target = ROOT / "ai/mcp/linux-defender-assist/src/index.ts"
        original = target.read_text(encoding="utf-8")
        marker = "version: SERVER_VERSION"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, 'version: "0.7.6"', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("MCP server must read its version from package.json", result.stderr)
            self.assertIn("MCP server declaration must not hard-code a semantic version", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_active_harness_version_must_match_workspace(self) -> None:
        target = ROOT / "desktop/a11y/mock-ipc.ts"
        original = target.read_text(encoding="utf-8")
        current = re.search(r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(encoding="utf-8"), re.M)
        self.assertIsNotNone(current)
        marker = f'version: "{current.group(1)}"'
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, 'version: "0.6.1"', 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("active app version 0.6.1 does not match workspace version", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_bun_lockfiles_must_use_the_ci_compatible_version(self) -> None:
        """Every tracked bun.lock must stay readable by CI's pinned Bun 1.3.14."""
        lockfiles = (
            "ai/mcp/linux-defender-assist/bun.lock",
            "desktop/a11y/bun.lock",
            "desktop/bun.lock",
            "website/bun.lock",
        )
        for rel in lockfiles:
            with self.subTest(lockfile=rel):
                target = ROOT / rel
                original = target.read_text(encoding="utf-8")
                self.assertIn('"lockfileVersion": 1', original)
                try:
                    target.write_text(
                        original.replace('"lockfileVersion": 1', '"lockfileVersion": 2', 1),
                        encoding="utf-8",
                    )
                    result = self.run_checker()
                    self.assertNotEqual(result.returncode, 0, f"{rel} v2 did not fail")
                    self.assertIn(f"{rel} is not lockfileVersion 1", result.stderr)
                finally:
                    target.write_text(original, encoding="utf-8")

    def test_wrong_workflow_count_fails_closed(self) -> None:
        target = ROOT / "AGENTS.md"
        original = target.read_text(encoding="utf-8")
        live = len(list((ROOT / ".github/workflows").glob("*.yml")))
        wrong = live - 1
        try:
            target.write_text(
                original.replace(f"All {live} workflows", f"All {wrong} workflows"),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"AGENTS.md claims {wrong} workflows", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_wrong_scheduled_count_fails_closed(self) -> None:
        target = ROOT / "AGENTS.md"
        original = target.read_text(encoding="utf-8")
        live = sum(
            1 for p in (ROOT / ".github/workflows").glob("*.yml")
            if "schedule:" in p.read_text(encoding="utf-8", errors="replace")
        )
        wrong = live - 1
        try:
            target.write_text(
                original.replace(f"{live} scheduled workflows", f"{wrong} scheduled workflows"),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"AGENTS.md claims {wrong} scheduled workflows", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_unclassified_service_update_fails_closed(self) -> None:
        target = ROOT / "desktop/src/pages/Database.tsx"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(original.replace("service_database_current", "service_unknown"), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("already-current service update", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_expected_workflow_removal_fails_closed(self) -> None:
        """A workflow dropped from the additive-only inventory must fail."""
        target = ROOT / ".github/workflows/sign-release-tag.yml"
        backup = target.with_name(target.name + ".bak")
        original = target.read_text(encoding="utf-8")
        try:
            target.rename(backup)
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("expected workflow was removed: sign-release-tag.yml", result.stderr)
        finally:
            if backup.exists():
                backup.rename(target)
            if not target.exists():
                target.write_text(original, encoding="utf-8")

    def test_declared_triggers_are_the_only_ones_referenced(self) -> None:
        """A workflow must not reason about a trigger it no longer declares.

        `dependabot-refresh.yml` kept a dead `pull_request_target` branch and an
        always-empty `github.event.pull_request.head.sha` for months after its
        trigger was removed; both read as live guards.
        """
        target = self.workflow_without_pull_request()
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace(
                    "    steps:",
                    "    env:\n      HEAD: ${{ github.event.pull_request.head.sha }}\n    steps:",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("github.event.pull_request", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dead_event_name_comparison_fails_closed(self) -> None:
        target = self.workflow_without_pull_request()
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace(
                    "    steps:",
                    "    if: github.event_name == 'pull_request_target'\n    steps:",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("pull_request_target", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_payload_read_with_a_fallback_is_allowed(self) -> None:
        """`|| inputs.x` is the documented dispatch fallback, not dead code."""
        result = self.run_checker()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_codeql_must_scan_every_language_the_tree_ships(self) -> None:
        """A language dropped from the matrix stops producing alerts silently."""
        target = ROOT / ".github/workflows/codeql.yml"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace(
                    "languages: actions,javascript-typescript,python,rust",
                    "languages: actions,javascript-typescript,rust",
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not scan 'python'", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_codeql_job_name_must_name_what_it_scans(self) -> None:
        target = ROOT / ".github/workflows/codeql.yml"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace(
                    "name: Analyze actions, JavaScript/TypeScript, Python, and Rust",
                    "name: Analyze Rust and TypeScript",
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("job name does not mention", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_codeql_must_use_the_config_that_excludes_build_output(self) -> None:
        target = ROOT / ".github/workflows/codeql.yml"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace(
                    "          config-file: .github/codeql/codeql-config.yml\n",
                    "",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("config-file", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_codeql_config_must_ignore_vendored_third_party_crates(self) -> None:
        target = ROOT / ".github/codeql/codeql-config.yml"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace('  - "vendor/**"\n', ""),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ignore vendor/**", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_codeql_config_must_ignore_cargo_target_output(self) -> None:
        target = ROOT / ".github/codeql/codeql-config.yml"
        original = target.read_text(encoding="utf-8")
        try:
            target.write_text(
                original.replace('  - "target/**"\n', ""),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ignore target/**", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_custom_source_struct_cannot_expose_a_raw_url(self) -> None:
        target = ROOT / "crates/linux-defender-core/src/updater.rs"
        original = target.read_text(encoding="utf-8")
        marker = "pub struct FailedCustomSource {\n    pub origin: String,"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, "pub struct FailedCustomSource {\n    pub url: String,\n    pub origin: String,", 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("FailedCustomSource fields must stay", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_source_assertions_cannot_interpolate_secret_bearing_messages(self) -> None:
        target = ROOT / "crates/linux-defender-core/src/updater.rs"
        original = target.read_text(encoding="utf-8")
        marker = '"failed source message wrongly redacted its safe origin"'
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, '"{message}"', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("rust/cleartext-logging", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_custom_source_button_cannot_disappear(self) -> None:
        target = ROOT / "desktop/src/pages/Database.tsx"
        original = target.read_text(encoding="utf-8")
        self.assertIn('_("Open database settings")', original)
        try:
            target.write_text(
                original.replace('_("Open database settings")', '_("Database settings")', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Database.tsx lost failed custom-source UI contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_source_highlighting_and_reveal_cannot_disappear(self) -> None:
        target = ROOT / "desktop/src/pages/ConfigPreferences.tsx"
        original = target.read_text(encoding="utf-8")
        self.assertIn("visibleCustomUrlsForFailedSource(", original)
        try:
            target.write_text(
                original.replace("visibleCustomUrlsForFailedSource(", "visibleCustomUrls(", 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ConfigPreferences.tsx lost failed-source highlighting contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_updater_must_redact_before_localizing_live_results(self) -> None:
        target = ROOT / "crates/linux-defender-core/src/updater.rs"
        original = target.read_text(encoding="utf-8")
        marker = "                redact_result(&mut result);\n                localize_result(ctx, &mut result);"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(
                    marker,
                    "                localize_result(ctx, &mut result);\n                redact_result(&mut result);",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must redact update results before localizing", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_source_focus_contract_cannot_disappear(self) -> None:
        target = ROOT / "desktop/src/pages/ConfigPreferences.tsx"
        original = target.read_text(encoding="utf-8")
        marker = 'aria-current={highlighted ? "true" : undefined}'
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, 'aria-current={undefined}', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ConfigPreferences.tsx lost failed-source highlighting contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_failed_source_focus_retry_cannot_latch_before_row_is_focusable(self) -> None:
        target = ROOT / "desktop/src/pages/ConfigPreferences.tsx"
        original = target.read_text(encoding="utf-8")
        marker = "frame = window.requestAnimationFrame(focusFailedSource);"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, "frame = 0;", 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ConfigPreferences.tsx lost failed-source highlighting contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_visible_row_move_must_preserve_hidden_rows(self) -> None:
        target = ROOT / "desktop/src/pages/ConfigPreferences.tsx"
        original = target.read_text(encoding="utf-8")
        marker = "onChange(moveVisibleEntry(values, visible, item, -1))"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(
                    marker,
                    "onChange(moveEntry(values, values.indexOf(item), values.indexOf(item) - 1))",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("ConfigPreferences.tsx lost failed-source highlighting contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_quoted_provider_normalization_cannot_be_dropped(self) -> None:
        target = ROOT / "desktop/src/suggestedUrls.ts"
        original = target.read_text(encoding="utf-8")
        marker = "return freshclamStringValue(url) ?? url;"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, "return url;", 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("suggestedUrls.ts lost FailedSource provider normalization contract", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_release_status_claim_must_stay_published(self) -> None:
        target = ROOT / "README.md"
        original = target.read_text(encoding="utf-8")
        marker = "**0.8.5 is the latest published release**"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(marker, "**0.8.5 is prepared for release**", 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("claims v0.8.5 is still prepared/unpublished", result.stderr)
            self.assertIn("lost the published v0.8.5 release marker", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dependabot_refresh_concurrency_cannot_race_push_and_manual(self) -> None:
        target = ROOT / ".github/workflows/dependabot-refresh.yml"
        original = target.read_text(encoding="utf-8")
        marker = "  group: dependabot-refresh\n"
        self.assertIn(marker, original)
        try:
            target.write_text(
                original.replace(
                    marker,
                    "  group: dependabot-refresh-${{ github.event_name == 'push' && github.ref_name || inputs.pr_number }}\n",
                    1,
                ),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("concurrency group must serialize push and manual runs", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dependabot_push_triggers_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/dependabot-refresh.yml"
        original = target.read_text(encoding="utf-8")
        marker = "      - 'dependabot/cargo/**'\n"
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("lost the Dependabot push trigger dependabot/cargo/**", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dependabot_push_sender_guard_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/dependabot-refresh.yml"
        original = target.read_text(encoding="utf-8")
        marker = " && github.event.sender.login == 'dependabot[bot]'"
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("lost the Dependabot sender guard", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_nix_yarn_hash_check_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/nix.yml"
        original = target.read_text(encoding="utf-8")
        marker = "        run: bash scripts/check-nix-yarn-hash.sh\n"
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("nix.yml no longer runs scripts/check-nix-yarn-hash.sh", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_nix_dispatched_sha_guard_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/nix.yml"
        original = target.read_text(encoding="utf-8")
        marker = "      - name: Verify dispatched commit\n"
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "      - name: Check commit sha\n", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("nix.yml lost the dispatched expected_sha guard", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_lazaret_mirror_pin_and_release_less_state_are_guarded(self) -> None:
        target = ROOT / "parity-lock.json"
        original = target.read_text(encoding="utf-8")
        commit = '"commit": "b3827bedab04940958e36d290a0a17bfb7493191"'
        self.assertIn(commit, original)
        try:
            target.write_text(
                original.replace(commit, '"commit": "0000000000000000000000000000000000000000"', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("lost the reviewed Lazaret commit b3827bed", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")
        release_less = '"tag": null,\n        "digest": null'
        self.assertIn(release_less, original)
        try:
            target.write_text(
                original.replace(release_less, '"tag": "v0.4.0",\n        "digest": null', 1),
                encoding="utf-8",
            )
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("GitHub mirror must stay release-less", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dependabot_dispatch_polling_and_osv_scan_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/dependabot-refresh.yml"
        original = target.read_text(encoding="utf-8")
        marker = "          dispatch_workflow() {\n"
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "          run_workflow() {\n", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must poll each dispatched workflow", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")
        osv = "codeql.yml dependency-audit.yml osv-scan.yml build-all.yml"
        self.assertIn(osv, original)
        try:
            target.write_text(original.replace(osv, "codeql.yml dependency-audit.yml build-all.yml", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no longer dispatches osv-scan.yml", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_main_health_schedule_and_conclusions_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/main-health.yml"
        original = target.read_text(encoding="utf-8")
        marker = '    - cron: "17,47 * * * *"\n'
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, '    - cron: "23 */2 * * *"\n', 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("main-health.yml must sweep twice an hour", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")
        marker = ' or .conclusion == "timed_out"'
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, "", 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("must track main runs ending in", result.stderr)
        finally:
            target.write_text(original, encoding="utf-8")

    def test_dependabot_refresh_nix_dispatch_cannot_disappear(self) -> None:
        target = ROOT / ".github/workflows/dependabot-refresh.yml"
        original = target.read_text(encoding="utf-8")
        marker = '          if ! git diff --quiet "$BASE_SHA" "$HEAD_SHA" -- desktop/yarn.lock; then\n'
        self.assertIn(marker, original)
        try:
            target.write_text(original.replace(marker, '          if false; then\n', 1), encoding="utf-8")
            result = self.run_checker()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(
                "dependabot-refresh.yml no longer dispatches nix.yml when desktop/yarn.lock changes",
                result.stderr,
            )
        finally:
            target.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()

