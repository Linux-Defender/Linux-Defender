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
        self.assertTrue(any("13 categories" in item for item in failures), failures)


if __name__ == "__main__":
    main()
