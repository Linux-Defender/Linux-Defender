"""Fail-closed tests for the Website URL inspection boundary guard."""
from __future__ import annotations

import ast
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_url_inspection", ROOT / "scripts/check-url-inspection-boundary.py")
guard = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(guard)


class UrlInspectionBoundaryTests(unittest.TestCase):
    def _fixture(self, root: Path) -> None:
        files = {
            "desktop/src/urlInspection.ts": (
                'export type InspectionMode = "auto" | UrlProvider;\n'
                'export function modeProviders(mode: InspectionMode) { return mode === "auto" ? ["urlscan", "virustotal"] : [mode]; }\n'
                "export function activeProviders(mode: InspectionMode, availability?: ProviderAvailability) {\n"
                "  const targets = modeProviders(mode);\n"
                "  return availability ? targets.filter((service) => availability[service] === true) : targets;\n"
                "}\n"
                "export function missingProviders(mode: InspectionMode, availability: ProviderAvailability) {\n"
                "  return modeProviders(mode).filter((service) => availability[service] !== true);\n"
                "}\n"
                "export function combinedVerdict(urlscan, virustotal, providers) {\n"
                '  if (providers.length === 0) return "unavailable";\n'
                '  if (!providers.includes("virustotal")) return urlscan ? "partial" : "unavailable";\n'
                '  if (!virustotal) return urlscan ? "partial" : "unavailable";\n'
                '  if (virustotal.status === "detected") return "detected";\n'
                '  if (virustotal.status === "pending") return "pending";\n'
                '  if (virustotal.status !== "clean") return "partial";\n'
                '  if (providers.includes("urlscan") && !urlscan) return "partial";\n'
                '  return "clean";\n'
                "}\n"
                'export function urlInspectionTimeWarning() { return "URL checks can take a while — especially VirusTotal analysis and urlscan processing. Keep Linux Defender open while a check runs; a cancelled or pending check is never a clean result."; }\n'
                "type InspectionIdentity = { sha256: string; duration: number };\n"
            ),
            "desktop/src/pages/Urlscan.tsx": (
                'const [mode, setMode] = useState<InspectionMode>("auto");\n'
                "const modeTargets = modeProviders(mode);\n"
                "const submittedTargets = activeProviders(mode, availability);\n"
                "const missingTargets = missingProviders(mode, availability);\n"
                "const targets = activeProviders(mode, availability);\n"
                "Promise.allSettled(targets.map(task));\n"
                "function openKeyEntry() {}\n"
                "providerKeyHint(service) providerKeyError(service) providerKeyPlaceholder(service)\n"
                "providerKeyStatusDetail(status) providerKeyStatusDetail(blocked) providerKeyStorageDescription() isValidProviderKey(service, key)\n"
                '<button>{_("Add urlscan API key")}</button>\n'
                '<button>{_("Add VirusTotal API key")}</button>\n'
                '<strong>{_("Combined assessment — Partial")}</strong>\n'
                "combined-assessment-summary combined-result-grid\n"
                '<article className="combined-result-card">\n'
                '<strong>{_("Submission accepted")}</strong>\n'
                'p>{_("Visibility: {visibility}")}</p>\n'
                'p>{_("{detections} of {total} URL engines reported suspicious or malicious")}</p>\n'
                "function virusTotalResultTitle() {}\n"
                "function visibilityLabel() {}\n"
                'errorMessage(outcome.reason)\n'
                '<button>{_("Open urlscan result")}</button>\n'
                '<button>{_("Open VirusTotal analysis")}</button>\n'
                '<article className="combined-result-card">\n'
                '<summary>{_("Advanced: choose one service")}</summary>\n'
                '<details className="preference-section form-section url-advanced">\n'
                '<div aria-label={_("URL scan service")} />\n'
                "</details>\n"
                '<div className="url-service-readiness" />\n'
                "urlscan.io will be skipped because its API key is not configured; the result will be partial.\n"
                "VirusTotal will be skipped because its API key is not configured; the result will be partial.\n"
                "function isBlockedKeyStatus() {}\n"
                "function skippedProviderNotice() {}\n"
                "providerKeyStatusDetail(serviceStatus)\n"
                "hasSubmissionOutcome attempted && !busy && hasSubmissionOutcome\n"
                "missingTargets.map((service) => { skippedProviderNotice(service, status) })\n"
                'placeholder="https://example.org/" disabled={busy}\n'
                '<select value={visibility} disabled={busy} onChange={setVisibility}\n'
                'disabled={busy} aria-pressed={mode === "auto"}\n'
                'disabled={busy} aria-pressed={mode === "urlscan"}\n'
                'disabled={busy} aria-pressed={mode === "virustotal"}\n'
                "disabled={busy} onClick={() => void refreshKeys()}\n"
                "disabled={busy} onClick={() => openKeyEntry(service)}\n"
                "disabled={busy} disabled={busy}\n"
                "urlInspectionTimeWarning()\n"
                "function inspectionDuration(seconds: number) { return String(seconds); }\n"
                "const copyHash = (hash: string) => copyText(hash);\n"
                '"URL SHA-256"\n'
                '"Duration"\n'
                '"Copy Hash"\n'
                "result.sha256 result.duration\n"
            ),
            "desktop/src/providerKeys.ts": (
                'export type ApiKeyProvider = "virustotal" | "urlscan";\n'
                "export function isValidProviderKey(provider, value) { return true; }\n"
                "export function providerKeyHint(provider) {\n"
                '  return provider === "virustotal" ? "Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters." : "Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.";\n'
                "}\n"
                "export function providerKeyError(provider) {\n"
                '  return provider === "virustotal" ? "The VirusTotal API key must be exactly 64 hexadecimal characters." : "The urlscan API key must be at least 16 characters and contain no spaces.";\n'
                "}\n"
                "export function providerKeyPlaceholder(provider) { return provider; }\n"
                'export function providerKeyStorageDescription() { return "Keys are stored safely"; }\n'
                "export function providerKeyStatusDetail(status) { return status; }\n"
            ),
            "desktop/src/urlValidation.ts": (
                "export function isVirusTotalApiKey(value: string): boolean {\n"
                "  return /^[a-fA-F0-9]{64}$/.test(value.trim());\n"
                "}\n"
            ),
            "desktop/src/pages/SettingsPreferences.tsx": (
                "function ProviderApiKeySection() {}\n"
                '<ProviderApiKeySection provider="virustotal" />\n'
                '<ProviderApiKeySection provider="urlscan" />\n'
                "providerKeyHint(provider) providerKeyError(provider) providerKeyPlaceholder(provider)\n"
                "providerKeyStorageDescription() isValidProviderKey(provider, key)\n"
                '{_("Get an API key")}\n'
            ),
            "desktop/tests/providerKeys.test.ts": (
                "provider key guidance parity\n"
                "both provider hints name the account source and the exact format\n"
                "validators enforce the same formats as the Rust core\n"
            ),
            "desktop/a11y/flows.mjs": (
                "automatic mode submits both services once\n"
                "automatic mode runs the configured service, marks the result partial\n"
                "automatic mode with no configured keys\n"
                "advanced single-service choice stays available but opt-in\n"
                "advanced explicit missing-key guidance still follows saved settings\n"
                "Combined assessment — Partial\n"
                "describe(\"urlscan.io key\"\n"
                "inline account setup shows shared storage and format guidance for both providers\n"
                "automatic mode with only urlscan configured runs urlscan alone and warns about VirusTotal\n"
                "automatic mode keeps a clean VirusTotal result partial when urlscan fails\n"
                "automatic mode shows a VirusTotal failure beside the urlscan result\n"
                "automatic mode waits for the configured service and cancels only that job\n"
                "a locked or unavailable keyring is named while the other service still runs\n"
                "automatic mode names an unavailable keyring when no service is usable\n"
                "advanced locked-key guidance names the keyring instead of asking for a key\n"
                "advanced explicit urlscan check submits only urlscan and opens its result\n"
                "advanced missing VirusTotal guidance still follows saved settings\n"
                "adding a missing API key upgrades the next automatic check to both services\n"
                "URL checks can take a while — especially VirusTotal analysis and urlscan processing.\n"
                "URL SHA-256: 8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0\n"
                "Copy Hash\n"
                "assert.match(details, /Duration: 0\\.8 s/);\n"
                'app.calls("copy_text")\n'
                'app.calls("open_external")\n'
                "manual VirusTotal file scan shows hash, duration, copy action, report link and slow warning\n"
                "manual VirusTotal folder scan shows per-file hash, duration, copy action, report link and slow warning\n"
                "Automatic VirusTotal hash checks can take a while\n"
                "VirusTotal file lookups and uploads can take a while\n"
                "Folder checks send files one at a time and can take a while\n"
            ),
            "desktop/tests/urlInspection.test.ts": (
                "missingProviders\n"
                "automatic mode targets both services and filters by configured keys\n"
                "an automatic check with one missing key is partial even when VirusTotal is clean\n"
                "every provider and failure combination stays conservative\n"
                "URL slow-check guidance mentions both services and never treats pending as clean\n"
            ),
            "website/src/content/docs/docs/guides/scanning.md": (
                "best available services automatically marked **Partial** inline **Add … API key** action Advanced: choose one service\n"
                "one detailed card per service Open urlscan result Open VirusTotal analysis locked or unavailable keyring\n"
                "URL SHA-256 Copy Hash Duration URL checks can take a while URLSCAN LOG\n"
            ),
            "website/src/content/docs/docs/guides/settings.md": (
                "automatically with both VirusTotal and urlscan marked **Partial** Add … API key Advanced: choose one service\n"
                "one detailed card per service Open urlscan result Open VirusTotal analysis locked or unavailable keyring\n"
                "VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces\n"
                "URL SHA-256 Copy Hash Duration URL checks can take a while URLSCAN LOG\n"
            ),
            "website/mdx-reference/guides_settings.mdx": (
                "automatically with both VirusTotal and urlscan marked **Partial** Add … API key Advanced: choose one service\n"
                "one detailed card per service Open urlscan result Open VirusTotal analysis locked or unavailable keyring\n"
                "VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces\n"
                "URL SHA-256 Copy Hash Duration URL checks can take a while URLSCAN LOG\n"
            ),
            "website/src/content/docs/docs/reference/configuration.md": (
                "VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces\n"
            ),
            "website/src/content/docs/docs/contributing/security.md": (
                "stores VirusTotal and urlscan.io API keys in the system keyring where available\n"
            ),
            "website/src/content/docs/docs/guides/faq.md": (
                "automatically checks the URL with both VirusTotal and urlscan marked **Partial** Advanced: choose one service\n"
                "one detailed card per service open-report button locked or unavailable keyring\n"
                "URL SHA-256 Copy Hash URL checks can take a while URLSCAN LOG\n"
            ),
            "website/mdx-reference/guides_faq.mdx": (
                "automatically checks the URL with both VirusTotal and urlscan marked **Partial** Advanced: choose one service\n"
                "one detailed card per service open-report button locked or unavailable keyring\n"
                "URL SHA-256 Copy Hash URL checks can take a while URLSCAN LOG\n"
            ),
            "website/src/content/docs/docs/troubleshooting.md": (
                "locked or unavailable keyring failed service shows its error on its card combined assessment **Partial**\n"
                "URL SHA-256 Copy Hash URL checks can take a while URLSCAN LOG\n"
            ),
            "website/mdx-reference/troubleshooting.mdx": (
                "locked or unavailable keyring failed service shows its error on its card combined assessment **Partial**\n"
                "URL SHA-256 Copy Hash URL checks can take a while URLSCAN LOG\n"
            ),
            "website/src/content/docs/docs/guides/history.md": (
                "urlscan.io URLSCAN LOG URL SHA-256 `--type` accepts `scan`, `update`, `virustotal`, and `urlscan`\n"
            ),
            "website/mdx-reference/guides_history.mdx": (
                "urlscan.io URLSCAN LOG URL SHA-256 `--type` accepts `scan`, `update`, `virustotal`, and `urlscan`\n"
            ),
            "docs/UI-INVENTORY.md": (
                "Automatic best-available Website URL inspection inline add-key guidance optional Advanced\n"
                "one detailed result card per service Open urlscan result Open VirusTotal analysis\n"
                "locked/unavailable keyring warnings and per-service failure cards\n"
                "VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces\n"
                "URL SHA-256 Copy Hash Duration slow-check warnings URLSCAN LOG urlscan-complete URL hash prefix\n"
            ),
            "docs/clamui-fork/PARITY-MATRIX.md": (
                "best available, one confirmation optional **Advanced: choose one service** partial missing-key guidance detailed result card per service locked/unavailable keyrings and per-service failure cards\n"
                "URL SHA-256 Copy Hash slow-check warning URLSCAN LOG history --type urlscan\n"
            ),
            "desktop/src/pages/Logs.tsx": (
                'if (type === "urlscan") return _("urlscan.io");\n'
                'if (type === "urlscan") return _("URLSCAN LOG");\n'
                'type LogTypeFilter = "all" | "scan" | "update" | "virustotal" | "urlscan";\n'
                '"urlscan-complete"\n'
                '["urlscan", _("urlscan.io")]\n'
                "entry.sha256\n"
            ),
            "desktop/src/pages/Results.tsx": (
                "auto-vt-row result.sha256 result.duration\n"
                '"SHA-256" "Copy Hash" "Duration" "View on VirusTotal"\n'
            ),
            "desktop/src/pages/Scan.tsx": (
                'providerKeyHint("virustotal") providerKeyError("virustotal")\n'
                'providerKeyPlaceholder("virustotal") isValidProviderKey("virustotal", key)\n'
                "autoHashTimeWarning()\n"
                "VirusTotal file lookups and uploads can take a while\n"
                "Folder checks send files one at a time and can take a while\n"
                "item.sha256 item.duration\n"
                '"Copy Hash" "View on VirusTotal"\n'
            ),
            "desktop/src/virusTotalAuto.ts": (
                "export function autoHashTimeWarning() { return _('Automatic VirusTotal hash checks can take a while — especially with many eligible files or a slow network.'); }\n"
                "export function autoHashForScan() {}\n"
            ),
            "crates/linux-defender-core/src/virustotal.rs": (
                "pub sha256: String,\n"
                "fn save_url_log() { tr(ctx, \"VirusTotal URL: Clean scan\"); sha256_hex(url); }\n"
                "let permalink = (sha256.len() == 64 && sha256.bytes().all(|b| b.is_ascii_hexdigit())).then(|| format!(\"x\"));\n"
            ),
            "crates/linux-defender-core/src/urlscan.rs": (
                "pub sha256: String,\n"
                "pub duration: f64,\n"
                "fn save_submission_log() {}\n"
                "fn save_submission_failure_log() {}\n"
                "let hash = sha256_hex(&normalized);\n"
                '"type": "urlscan"\n'
            ),
            "crates/linux-defender-core/src/logs.rs": (
                'if !matches!(log_type, "virustotal" | "urlscan") { return; }\n'
                '"urlscan" => translate("URLSCAN LOG"),\n'
            ),
            "crates/linux-defender-core/src/cli.rs": (
                '"Usage: linux-defender history [--limit N] [--type scan|update|virustotal|urlscan] [--json]"\n'
                'matches!(value, "scan" | "update" | "virustotal" | "urlscan");\n'
                'matches!(value.as_str(), "scan" | "update" | "virustotal" | "urlscan");\n'
            ),
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def test_fixture_has_no_duplicate_dict_keys(self) -> None:
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        duplicates: list[tuple[int, str]] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            seen: set[str] = set()
            for key in node.keys:
                if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                    continue
                if key.value in seen:
                    duplicates.append((node.lineno, key.value))
                seen.add(key.value)
        self.assertEqual(duplicates, [], f"duplicate dict keys in boundary fixture: {duplicates}")

    def test_real_repository_passes(self) -> None:
        self.assertEqual(guard.check(), [])

    def test_retired_manual_default_wording_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            self.assertEqual(guard.check(root), [])
            page = root / "website/src/content/docs/docs/guides/settings.md"
            page.write_text(page.read_text() + "**Both services** mode by default.\n")
            failures = guard.check(root)
            self.assertTrue(any("stale manual-provider wording" in f for f in failures), failures)

    def test_provider_choice_outside_advanced_disclosure_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            text = page.read_text()
            page.write_text('<div aria-label={_("URL scan service")} />\n' + text)
            failures = guard.check(root)
            self.assertTrue(any("inside the collapsed advanced disclosure" in f for f in failures), failures)

    def test_partial_verdict_label_and_guidance_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace("Combined assessment — Partial", "Combined assessment"))
            failures = guard.check(root)
            self.assertTrue(any("Combined assessment — Partial" in f for f in failures), failures)

    def test_provider_key_descriptions_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            settings = root / "desktop/src/pages/SettingsPreferences.tsx"
            settings.write_text(settings.read_text().replace('Get an API key', 'Get a free API key'))
            failures = guard.check(root)
            self.assertTrue(any("unmerged provider-key phrase" in f for f in failures), failures)

    def test_provider_key_format_docs_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            configuration = root / "website/src/content/docs/docs/reference/configuration.md"
            configuration.write_text(configuration.read_text().replace(guard.KEY_FORMAT, "key formats unspecified"))
            failures = guard.check(root)
            self.assertTrue(any("shared provider key format guidance" in f for f in failures), failures)

    def test_combined_result_details_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace('{detections} of {total} URL engines reported suspicious or malicious', 'engine summary'))
            failures = guard.check(root)
            self.assertTrue(any("engine summary" in f or "URL engines" in f for f in failures), failures)

    def test_raw_service_error_prefix_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace("errorMessage(outcome.reason)", "String(outcome.reason)"))
            failures = guard.check(root)
            self.assertTrue(any("errorMessage()" in f for f in failures), failures)

    def test_locked_keyring_warning_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace("providerKeyStatusDetail(serviceStatus)", "missing ? _('Not configured') : _('')"))
            failures = guard.check(root)
            self.assertTrue(any("providerKeyStatusDetail(serviceStatus)" in f for f in failures), failures)

    def test_busy_stale_assessment_regression_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace("attempted && !busy && hasSubmissionOutcome", "attempted && (urlscanResult || virusTotalResult || Object.keys(serviceErrors).length > 0 || missingTargets.length > 0)"))
            failures = guard.check(root)
            self.assertTrue(any("stale combined assessment" in f for f in failures), failures)

    def test_missing_url_hash_or_copy_action_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            page = root / "desktop/src/pages/Urlscan.tsx"
            page.write_text(page.read_text().replace("const copyHash =", "const copyHashRemoved ="))
            failures = guard.check(root)
            self.assertTrue(any("const copyHash =" in f for f in failures), failures)

    def test_missing_slow_check_warning_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            helper = root / "desktop/src/urlInspection.ts"
            helper.write_text(helper.read_text().replace("URL checks can take a while", "URL checks run"))
            failures = guard.check(root)
            self.assertTrue(any("URL checks can take a while" in f for f in failures), failures)

    def test_missing_urlscan_log_identity_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            logs = root / "desktop/src/pages/Logs.tsx"
            logs.write_text(logs.read_text().replace('if (type === "urlscan") return _("URLSCAN LOG");', ""))
            failures = guard.check(root)
            self.assertTrue(any("URLSCAN LOG" in f for f in failures), failures)

    def test_missing_cli_urlscan_filter_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            cli = root / "crates/linux-defender-core/src/cli.rs"
            cli.write_text(cli.read_text().replace('matches!(value, "scan" | "update" | "virustotal" | "urlscan")', 'matches!(value, "scan" | "update" | "virustotal")'))
            failures = guard.check(root)
            self.assertTrue(any("CLI urlscan history filter" in f for f in failures), failures)

    def test_non_conservative_verdict_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            helper = root / "desktop/src/urlInspection.ts"
            helper.write_text(
                helper.read_text().replace(
                    'if (providers.includes("urlscan") && !urlscan) return "partial";',
                    'if (providers.includes("urlscan") && !urlscan) return "clean";',
                )
            )
            failures = guard.check(root)
            self.assertTrue(any("combinedVerdict" in f or "urlscan" in f for f in failures), failures)


if __name__ == "__main__":
    unittest.main()
