"""Regression tests for the guards added after a run of lost replies.

Every claim in this chat that used to live only in a reply now has a check,
and these tests prove those checks fail closed: they accept the real
repository and reject a copy with the protected behaviour removed. "PROVIDER
ERROR" lost the reply, not the fact, so the fact must be readable from the
tree.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SubscriptionRouteTests(unittest.TestCase):
    def test_guard_accepts_the_real_tree(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check-rss-feed.py")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_guard_rejects_a_borrowed_destination(self) -> None:
        feed = load("check_rss_feed", ROOT / "scripts/check-rss-feed.py")
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            page = site / "docs" / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text(
                '<body><a href="https://linux-defender.github.io/Linux-Defender/blog/rss.xml">feed</a></body>',
                encoding="utf-8",
            )
            feed.FEED = site / "blog" / "rss.xml"
            # A directory whose name ends in .html must be skipped, not read:
            # temp trees can contain extracted docs with such directory names.
            (site / "docs" / "not-a-page.html").mkdir(parents=True)
            problems = feed.check_subscription_routes()
            self.assertTrue(any("docs/index.html" in p for p in problems), problems)



    def test_guard_rejects_a_reader_page_canonical_drift(self) -> None:
        feed = load("check_rss_feed", ROOT / "scripts/check-rss-feed.py")
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp)
            reader = site / "blog" / "feed" / "index.html"
            reader.parent.mkdir(parents=True)
            reader.write_text(
                '<link rel="canonical" href="https://linux-defender.github.io/'
                'Linux-Defender/blog/">',
                encoding="utf-8",
            )
            feed.FEED = site / "blog" / "rss.xml"
            problems = feed.check_subscription_routes()
            self.assertTrue(any("canonical" in p for p in problems), problems)


class LocaleEnumerationTests(unittest.TestCase):
    """A newly shipped catalog must never hide behind "ten" in the docs.

    Swedish shipped with only one long untranslated string, so nothing else
    noticed that `po/LINGUAS`, the contributor guides, the parity skill and the
    MCP locale schema all still spelled out the older list.
    """

    def setUp(self) -> None:
        self.cross_layer = load("check_cross_layer", ROOT / "scripts/check-cross-layer.py")
        self.linguas = [
            line.strip()
            for line in (ROOT / "po/LINGUAS").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    def test_the_real_tree_lists_every_shipped_catalog(self) -> None:
        catalogs = sorted(self.catalogs())
        for rel in self.cross_layer.LOCALE_ENUMERATIONS:
            text = " ".join((ROOT / rel).read_text(encoding="utf-8").split())
            missing = [code for code in catalogs if not self.cross_layer.code_present(code, text)]
            self.assertEqual(missing, [], f"{rel} is missing {missing}")

    def catalogs(self) -> list[str]:
        """Shipped catalogs only: a tracked draft is not a locale to document."""
        drafts = {
            line.strip()
            for line in (ROOT / "po/DRAFT_LINGUAS").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        return [p.stem for p in (ROOT / "po").glob("*.po")
                if p.stem != "en" and p.stem not in drafts]

    def test_a_single_backticked_run_counts_as_a_list(self) -> None:
        present = self.cross_layer.code_present
        self.assertTrue(present("sv", "catalogs `de es fr hu it nb pt_BR sv vi zh_CN`."))
        self.assertTrue(present("zh_CN", "choose `de`, `en`, or `zh_CN`."))
        # Words that merely contain a code must not satisfy the guard.
        self.assertFalse(present("de", "Linux Defender is a desktop frontend."))
        self.assertFalse(present("sv", "svenska is a language name, not a code"))
        self.assertFalse(present("it", "Italian is the display name, not a code"))
        self.assertFalse(present("de", "desktop/ is where the app lives"))

    def test_the_mcp_schema_derives_from_linguas(self) -> None:
        source = (ROOT / "ai/mcp/linux-defender-assist/src/index.ts").read_text(encoding="utf-8")
        self.assertIn('runFile("cat", ["po/LINGUAS"]', source)
        self.assertNotIn('z.enum(["de", "es"', source)
        # AGENTS.md requires every new code to carry display name and date format;
        # both tables must panic or fall back rather than silently miss a catalog.
        build_rs = (ROOT / "crates/linux-defender-core/build.rs").read_text(encoding="utf-8")
        i18n_rs = (ROOT / "crates/linux-defender-core/src/i18n.rs").read_text(encoding="utf-8")
        for code in self.linguas:
            self.assertIn(f'"{code}" =>', build_rs, f"build.rs has no display name for {code}")
            self.assertIn(f'"{code}"', i18n_rs, f"i18n.rs has no date format for {code}")

class AptSourceTests(unittest.TestCase):
    def test_installer_never_points_at_a_regional_mirror(self) -> None:
        text = (ROOT / ".github/workflows/install-ubuntu-build-deps.sh").read_text(encoding="utf-8")
        self.assertNotIn("tu-chemnitz", text)
        self.assertIn("archive.ubuntu.com", text)
        # ubuntu-ports is its own host; /ubuntu-ports under the amd64 archive 404s.
        self.assertIn("ports.ubuntu.com", text)


class TerminalBoxTests(unittest.TestCase):
    def test_long_commands_cannot_stretch_the_page(self) -> None:
        css = (ROOT / "website/src/styles/global.css").read_text(encoding="utf-8")
        self.assertIn(".term code { max-width: 100%; }", css)
        self.assertIn("overflow-wrap: anywhere", css)




class SkillFrontmatterTests(unittest.TestCase):
    def load(self):
        return load("check_ai_wiring", ROOT / "scripts/check-ai-enforcement-wiring.py")

    def test_every_skill_parses_today(self) -> None:
        wiring = self.load()
        self.assertEqual(wiring.check_skill_frontmatter(ROOT / "ai/skills"), [])

    def test_an_unquoted_colon_fails_closed(self) -> None:
        wiring = self.load()
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "demo"
            skill.mkdir()
            path = skill / "SKILL.md"
            path.write_text("---\nname: demo\ndescription: ship it: now\n---\nbody\n", encoding="utf-8")
            problems = wiring.check_skill_frontmatter(Path(tmp))
            self.assertTrue(any("invalid YAML" in p for p in problems), problems)
            path.write_text("---\nname: demo\ndescription: 'ship it: now'\n---\nbody\n", encoding="utf-8")
            self.assertEqual(wiring.check_skill_frontmatter(Path(tmp)), [])

    def test_a_name_mismatch_fails_closed(self) -> None:
        wiring = self.load()
        with tempfile.TemporaryDirectory() as tmp:
            skill = Path(tmp) / "demo"
            skill.mkdir()
            (skill / "SKILL.md").write_text("---\nname: other\ndescription: x\n---\n", encoding="utf-8")
            self.assertTrue(wiring.check_skill_frontmatter(Path(tmp)))

if __name__ == "__main__":
    unittest.main()
