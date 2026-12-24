"""Fail-closed tests for the Website URL inspection boundary guard."""
from __future__ import annotations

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
            ),
            "desktop/src/pages/Urlscan.tsx": (
                'const [mode, setMode] = useState<InspectionMode>("auto");\n'
                "const modeTargets = modeProviders(mode);\n"
                "const submittedTargets = activeProviders(mode, availability);\n"
                "const missingTargets = missingProviders(mode, availability);\n"
                "const targets = activeProviders(mode, availability);\n"
                "Promise.allSettled(targets.map(task));\n"
                "function openKeyEntry() {}\n"
                '<button>{_("Add urlscan API key")}</button>\n'
                '<button>{_("Add VirusTotal API key")}</button>\n'
                '<strong>{_("Combined assessment — Partial")}</strong>\n'
                '<summary>{_("Advanced: choose one service")}</summary>\n'
                '<details className="preference-section form-section url-advanced">\n'
                '<div aria-label={_("URL scan service")} />\n'
                "</details>\n"
                '<div className="url-service-readiness" />\n'
                "urlscan.io will be skipped because its API key is not configured; the result will be partial.\n"
                "VirusTotal will be skipped because its API key is not configured; the result will be partial.\n"
            ),
            "desktop/a11y/flows.mjs": (
                "automatic mode submits both services once\n"
                "automatic mode runs the configured service, marks the result partial\n"
                "automatic mode with no configured keys\n"
                "advanced single-service choice stays available but opt-in\n"
                "advanced explicit missing-key guidance still follows saved settings\n"
                "Combined assessment — Partial\n"
            ),
            "desktop/tests/urlInspection.test.ts": (
                "missingProviders\n"
                "automatic mode targets both services and filters by configured keys\n"
                "an automatic check with one missing key is partial even when VirusTotal is clean\n"
            ),
            "website/src/content/docs/docs/guides/scanning.md": (
                "best available services automatically marked **Partial** inline **Add … API key** action Advanced: choose one service\n"
            ),
            "website/src/content/docs/docs/guides/settings.md": (
                "automatically with both VirusTotal and urlscan marked **Partial** Add … API key Advanced: choose one service\n"
            ),
            "website/mdx-reference/guides_settings.mdx": (
                "automatically with both VirusTotal and urlscan marked **Partial** Add … API key Advanced: choose one service\n"
            ),
            "website/src/content/docs/docs/guides/faq.md": (
                "automatically checks the URL with both VirusTotal and urlscan marked **Partial** Advanced: choose one service\n"
            ),
            "website/mdx-reference/guides_faq.mdx": (
                "automatically checks the URL with both VirusTotal and urlscan marked **Partial** Advanced: choose one service\n"
            ),
            "docs/UI-INVENTORY.md": (
                "Automatic best-available Website URL inspection inline add-key guidance optional Advanced\n"
            ),
            "docs/clamui-fork/PARITY-MATRIX.md": (
                "best available, one confirmation optional **Advanced: choose one service** partial missing-key guidance\n"
            ),
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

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
