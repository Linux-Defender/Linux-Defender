"""Regression tests for the boot-diagnostics and website-a11y guards.

These prove the guards are fail-closed: they accept the real repository and
reject a copy with the protected behavior removed.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import re
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


boot = load("check_boot_diagnostics", ROOT / "scripts/check-boot-diagnostics.py")
a11y = load("check_website_a11y", ROOT / "scripts/check-website-a11y.py")
blog_widgets = load("check_blog_widgets", ROOT / "scripts/check-blog-widgets.py")

BOOT_FILES = (
    "desktop/index.html",
    "desktop/public/boot-diagnostics.js",
    "desktop/tests/bootDiagnostics.test.ts",
    "desktop/src-tauri/src/model.rs",
    "desktop/src/api.ts",
    "desktop/src-tauri/src/runtime.rs",
    "scripts/inspect-blank-window.py",
    "docs/documentation/SCRIPTS.md",
    "website/src/content/docs/docs/troubleshooting.md",
)
A11Y_FILES = (
    "website/astro.config.mjs",
    "website/src/styles/global.css",
    "website/src/styles/starlight.css",
    "website/src/layouts/Base.astro",
    "website/src/components/Comments.astro",
)


def fixture(test: unittest.TestCase, files: tuple[str, ...]) -> Path:
    tmp = tempfile.TemporaryDirectory(prefix="ld-ui-guard-")
    test.addCleanup(tmp.cleanup)
    root = Path(tmp.name)
    for rel in files:
        src = ROOT / rel
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
    return root


class UIGuardTests(unittest.TestCase):
    def test_real_repository_passes(self) -> None:
        self.assertEqual(boot.check(), [])
        self.assertEqual(a11y.check(), [])

    def test_empty_repository_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertTrue(boot.check(root))
            self.assertTrue(a11y.check(root))

    def test_boot_guard_rejects_early_error_regression(self) -> None:
        root = fixture(self, BOOT_FILES)
        self.assertEqual(boot.check(root), [])
        script = root / "desktop/public/boot-diagnostics.js"
        script.write_text(script.read_text(encoding="utf-8").replace("sawPlaceholder", "placeholderFlag"))
        failures = boot.check(root)
        self.assertTrue(any("sawPlaceholder" in failure for failure in failures))

    def test_boot_guard_rejects_unsafe_dom_write(self) -> None:
        root = fixture(self, BOOT_FILES)
        script = root / "desktop/public/boot-diagnostics.js"
        script.write_text(script.read_text(encoding="utf-8") + "\n// innerHTML\n")
        failures = boot.check(root)
        self.assertTrue(any("innerHTML" in failure for failure in failures))

    def test_boot_guard_rejects_hardcoded_native_log_path_in_js(self) -> None:
        root = fixture(self, BOOT_FILES)
        script = root / "desktop/public/boot-diagnostics.js"
        script.write_text(
            script.read_text(encoding="utf-8").replace("debugLogPath()", "NATIVE_LOG_PATH")
        )
        failures = boot.check(root)
        self.assertTrue(any("debugLogPath()" in failure for failure in failures))

    def test_a11y_guard_rejects_search_label_regression(self) -> None:
        root = fixture(self, A11Y_FILES)
        self.assertEqual(a11y.check(root), [])
        config = root / "website/astro.config.mjs"
        config.write_text(config.read_text(encoding="utf-8").replace("astro:page-load", "page-load"))
        failures = a11y.check(root)
        self.assertTrue(any("astro:page-load" in failure for failure in failures))

    def test_a11y_guard_rejects_light_mode_contrast_regression(self) -> None:
        root = fixture(self, A11Y_FILES)
        css = root / "website/src/styles/global.css"
        css.write_text(
            css.read_text(encoding="utf-8").replace(
                'html.light .product-preview [class~="text-guard-sage"]',
                "html.light .product-preview [class~=unused]",
            )
        )
        failures = a11y.check(root)
        self.assertTrue(any("text-guard-sage" in failure for failure in failures))

    def test_a11y_guard_rejects_accent_tint_regression(self) -> None:
        root = fixture(self, A11Y_FILES)
        css = root / "website/src/styles/global.css"
        css.write_text(
            css.read_text(encoding="utf-8").replace(
                'html.light [class~="text-guard-sage/80"]',
                'html.light [class~="text-guard-sage/79"]',
            )
        )
        failures = a11y.check(root)
        self.assertTrue(any("text-guard-sage/80" in failure for failure in failures))

    def test_a11y_guard_rejects_starlight_header_contrast_regression(self) -> None:
        root = fixture(self, A11Y_FILES)
        starlight = root / "website/src/styles/starlight.css"
        starlight.write_text(
            starlight.read_text(encoding="utf-8").replace(
                ':root[data-theme="light"] .sl-blog-header-link,',
                ":root[data-theme=light] .sl-blog-header-link,",
            )
        )
        failures = a11y.check(root)
        self.assertTrue(any("Starlight light header contrast" in failure for failure in failures))

    def test_a11y_guard_rejects_giscus_pathname_mapping(self) -> None:
        root = fixture(self, A11Y_FILES)
        comments = root / "website/src/components/Comments.astro"
        comments.write_text(
            comments.read_text(encoding="utf-8").replace('mapping="specific"', 'mapping="pathname"')
        )
        failures = a11y.check(root)
        self.assertTrue(any("pathname" in failure for failure in failures))

    def test_a11y_guard_rejects_duplicate_base_script(self) -> None:
        root = fixture(self, A11Y_FILES)
        base = root / "website/src/layouts/Base.astro"
        base.write_text(base.read_text(encoding="utf-8") + "\n// syncSearchLabel\n")
        failures = a11y.check(root)
        self.assertTrue(any("Base.astro duplicates" in failure for failure in failures))


class BlogWidgetGuardTests(unittest.TestCase):
    """Numbered blog pagination pages are listings, not posts, and carry no widgets."""

    def test_numbered_pagination_is_not_treated_as_a_post(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            post = dist / "blog/2026-12-22-linux-defender-0-8-0/index.html"
            post.parent.mkdir(parents=True)
            post.write_text(
                '<share-button></share-button><giscus-widget></giscus-widget>',
                encoding="utf-8",
            )
            pagination = dist / "blog/2/index.html"
            pagination.parent.mkdir(parents=True)
            pagination.write_text("listing only", encoding="utf-8")
            docs = dist / "docs/index.html"
            docs.parent.mkdir(parents=True)
            docs.write_text("docs page", encoding="utf-8")
            with (
                unittest.mock.patch.object(blog_widgets, "DIST", dist),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(blog_widgets.main(), 0)


class LatestScanOverviewTests(unittest.TestCase):
    """The latest-scan strip must explain a missing or count-only target instead of a bare dash."""

    def test_missing_target_has_a_translated_fallback(self) -> None:
        overview = (ROOT / "desktop/src/pages/Overview.tsx").read_text(encoding="utf-8")
        protection = (ROOT / "desktop/src/protection.ts").read_text(encoding="utf-8")
        css = (ROOT / "desktop/src/styles.css").read_text(encoding="utf-8")
        self.assertIn("latestScanTarget(latestScan)", overview)
        self.assertIn('_("No target recorded")', protection)
        self.assertIn('dd.path-fallback { color: var(--muted)', css)
        pot = (ROOT / "po/linux-defender.pot").read_text(encoding="utf-8")
        self.assertIn('msgid "No target recorded"', pot)


class WebsiteParityTests(unittest.TestCase):
    """The upstream site parity additions stay shared and covered."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ROOT / "website"
        cls.blog = cls.root / "src/content/docs/blog"

    def test_shared_links_drive_every_report_issue_action(self) -> None:
        links = (self.root / "src/content/links.ts").read_text(encoding="utf-8")
        self.assertIn("https://github.com/Linux-Defender/Linux-Defender/issues/new/choose", links)
        self.assertIn("export const REPORT_ISSUE_URL", links)
        for path in (
            "src/components/Nav.astro",
            "src/components/Hero.astro",
            "src/components/StarlightSocialIcons.astro",
        ):
            text = (self.root / path).read_text(encoding="utf-8")
            self.assertIn("REPORT_ISSUE_URL", text, path)
        nav = (self.root / "src/components/Nav.astro").read_text(encoding="utf-8")
        self.assertIn("Report issue", nav)
        social = (self.root / "src/components/StarlightSocialIcons.astro").read_text(encoding="utf-8")
        self.assertIn("href={`${base}/`}", social, "docs header must link back to the landing page")

    def test_every_blog_post_has_an_existing_cover(self) -> None:
        posts = sorted(self.blog.glob("*.md"))
        self.assertGreaterEqual(len(posts), 5)
        for post in posts:
            text = post.read_text(encoding="utf-8")
            self.assertIn("cover:", text, post.name)
            self.assertRegex(text, r"cover:\s*\n\s*alt:", post.name)
            match = re.search(r"image:\s*(\.\./\.\./\.\./assets/blog/[^\s]+)", text)
            self.assertIsNotNone(match, post.name)
            assert match is not None
            self.assertTrue((self.blog / match.group(1)).is_file(), f"{post.name}: {match.group(1)}")
        latest = (self.root / "src/components/LatestPosts.astro").read_text(encoding="utf-8")
        self.assertIn("coverAlt", latest)
        self.assertIn("<Image", latest)

    def test_terminal_caret_blinks_and_respects_reduced_motion(self) -> None:
        demo = (self.root / "src/components/TerminalDemo.astro").read_text(encoding="utf-8")
        css = (self.root / "src/styles/global.css").read_text(encoding="utf-8")
        self.assertIn("term-caret", demo)
        self.assertIn('aria-hidden="true"', demo)
        self.assertIn("caret-blink 1.1s steps(1) infinite", css)
        self.assertIn(".term-caret", css)
        self.assertRegex(
            css,
            r"@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.term-caret\s*\{\s*animation: none !important;\s*opacity: 1 !important;",
            "the caret must be visible but static under reduced motion",
        )

    def test_upstream_parity_feature_cards_remain(self) -> None:
        features = (self.root / "src/content/features.ts").read_text(encoding="utf-8")
        for title in (
            "Scan profiles and entry points",
            "History and scan statistics",
            "Host-aware preferences",
            "Multiple signatures, local YARA, and YARA-X",
        ):
            self.assertIn(title, features)


if __name__ == "__main__":
    unittest.main()
