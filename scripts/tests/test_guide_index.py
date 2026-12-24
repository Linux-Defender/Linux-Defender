"""Mutation tests for the Guide index static guard."""
from __future__ import annotations

import importlib.util
import shutil
import tempfile
from pathlib import Path
from unittest import TestCase, main

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("check_guide_index", ROOT / "scripts/check-guide-index.py")
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class GuideIndexTests(TestCase):
    def fixture(self) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="ld-guide-index-")
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel in (
            "desktop/src/App.tsx",
            "desktop/src/pageId.ts",
            "desktop/src/appIndex.ts",
            "desktop/src/SectionIndex.tsx",
            "desktop/src/pages",
            "website/astro.config.mjs",
            "website/src/content/docs/docs",
        ):
            source = ROOT / rel
            destination = root / rel
            if source.is_dir():
                shutil.copytree(source, destination)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
        return root

    def test_baseline_passes(self) -> None:
        root = self.fixture()
        self.assertEqual(checker.check(root), [])

    def test_missing_in_page_contents_fails(self) -> None:
        root = self.fixture()
        page = root / "desktop/src/pages/Overview.tsx"
        page.write_text(page.read_text(encoding="utf-8").replace('<SectionIndex page="overview" />', ""), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("renders SectionIndex 0 time" in item for item in failures), failures)

    def test_missing_section_anchor_fails(self) -> None:
        root = self.fixture()
        page = root / "desktop/src/pages/Audit.tsx"
        page.write_text(page.read_text(encoding="utf-8").replace('id="deep-scans-heading"', 'id="moved-heading"'), encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("audit#deep-scans-heading" in item for item in failures), failures)

    def test_docs_order_and_path_drift_fails(self) -> None:
        root = self.fixture()
        index = root / "desktop/src/appIndex.ts"
        source = index.read_text(encoding="utf-8")
        source = source.replace('{ path: "guides/scanning/",', '{ path: "guides/missing/",')
        index.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("missing docs page" in item for item in failures), failures)

    def test_missing_section_index_head_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        source = source.replace('className="section-index-head"', 'className="section-index-meta"')
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("group the On this page label" in item for item in failures), failures)

    def test_guide_index_button_moved_back_into_links_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        button = """        <button aria-label={_("Open the guide index")} className="section-index-link section-index-all" type="button" onClick={() => navigate("index")}>
          <Icon name="book" />{_("Guide index")}
        </button>
"""
        self.assertIn(button, source)
        source = source.replace(button, "", 1)
        source = source.replace(
            '      <div className="section-index-links">\n',
            '      <div className="section-index-links">\n' + button,
            1,
        )
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("keep the Guide index button aligned" in item for item in failures), failures)

    def test_missing_compact_section_selector_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        source = source.replace('className="section-index-select"', 'className="section-index-choice"', 1)
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("render one compact selector" in item for item in failures), failures)

    def test_missing_compact_overflow_measurement_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        source = source.replace(
            "track.getBoundingClientRect().width > lane.getBoundingClientRect().width + 0.05",
            "track.scrollWidth > 0",
            1,
        )
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("measure chip overflow in subpixels" in item for item in failures), failures)

    def test_compact_selector_missing_visible_sections_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        source = source.replace(
            "{visibleSections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}",
            "{sections.map((section) => <option key={section.id} value={section.id}>{section.label}</option>)}",
            1,
        )
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("list every visible section" in item for item in failures), failures)

    def test_compact_selector_without_accessible_name_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        needle = '            className="section-index-select"\n            aria-label={_("On this page")}'
        assert needle in source
        source = source.replace(needle, '            className="section-index-select"', 1)
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("label the compact section selector" in item for item in failures), failures)

    def test_missing_latest_scan_reveal_fails(self) -> None:
        root = self.fixture()
        page = root / "desktop/src/pages/Scan.tsx"
        source = page.read_text(encoding="utf-8")
        source = source.replace('target.scrollIntoView({ block: "center" })', 'target.scrollIntoView({ block: "start" })', 1)
        page.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("scroll the Latest scan card into view" in item for item in failures), failures)

    def test_rendering_absent_section_chips_fails(self) -> None:
        root = self.fixture()
        bar = root / "desktop/src/SectionIndex.tsx"
        source = bar.read_text(encoding="utf-8")
        source = source.replace("{visibleSections.map((section) => (", "{sections.map((section) => (", 1)
        bar.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("render only sections present" in item for item in failures), failures)

    def test_unmounting_logs_tabs_fails(self) -> None:
        root = self.fixture()
        logs = root / "desktop/src/pages/Logs.tsx"
        source = logs.read_text(encoding="utf-8")
        source = source.replace(' hidden={tab !== "daemon"}', "", 1)
        logs.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("Logs daemon panel mounted" in item for item in failures), failures)

    def test_scan_section_jump_that_always_switches_tabs_fails(self) -> None:
        root = self.fixture()
        scan = root / "desktop/src/pages/Scan.tsx"
        source = scan.read_text(encoding="utf-8")
        source = source.replace(
            'if (detail.args.section !== "scan-summary-heading") setScanMode("files");',
            'setScanMode("files");',
            1,
        )
        scan.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("keep Website URL selected" in item for item in failures), failures)

    def test_missing_preferences_focus_target_fails(self) -> None:
        root = self.fixture()
        prefs = root / "desktop/src/pages/Preferences.tsx"
        source = prefs.read_text(encoding="utf-8")
        source = source.replace(' id={selected}', "", 1)
        prefs.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("Preferences category a focus target" in item for item in failures), failures)

    def test_eicar_counted_as_yara_match_fails(self) -> None:
        root = self.fixture()
        results = root / "desktop/src/pages/Results.tsx"
        source = results.read_text(encoding="utf-8")
        source = source.replace(
            "const ruleMatches = selfTest ? 0 : threats.length - clamavThreats.length;",
            "const ruleMatches = threats.length - clamavThreats.length;",
            1,
        )
        results.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("EICAR self-test as a YARA" in item for item in failures), failures)

    def test_silent_missing_section_fails(self) -> None:
        root = self.fixture()
        app = root / "desktop/src/App.tsx"
        source = app.read_text(encoding="utf-8")
        source = source.replace(
            'notify(_("This section is not available on the current page."), "info")',
            'notify(_("Missing"), "info")',
            1,
        )
        app.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("visible notice when a section target is missing" in item for item in failures), failures)

    def test_missing_preference_guide_fails(self) -> None:
        root = self.fixture()
        prefs = root / "desktop/src/pages/Preferences.tsx"
        source = prefs.read_text(encoding="utf-8")
        source = source.replace(
            'guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/settings/#global-scan-exclusions"',
            "",
        )
        prefs.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(any("12 categories" in item for item in failures), failures)

    def test_separate_yara_x_category_fails(self) -> None:
        root = self.fixture()
        prefs = root / "desktop/src/pages/Preferences.tsx"
        source = prefs.read_text(encoding="utf-8")
        needle = '      { id: "yara", label: () => _("YARA Rules"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/yara/" },'
        self.assertIn(needle, source)
        source = source.replace(
            needle,
            needle
            + '\n      { id: "yara_x", label: () => _("YARA-X"), guide: "https://linux-defender.github.io/Linux-Defender/docs/guides/yara/" },',
            1,
        )
        prefs.write_text(source, encoding="utf-8")
        failures = checker.check(root)
        self.assertTrue(
            any("YARA-X merged into YARA Rules, not a separate category" in item for item in failures),
            failures,
        )


if __name__ == "__main__":
    main()
