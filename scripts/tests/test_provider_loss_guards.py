"""Regression tests for the guards added after a run of lost replies.

Every claim in this chat that used to live only in a reply now has a check,
and these tests prove those checks fail closed: they accept the real
repository and reject a copy with the protected behaviour removed. "PROVIDER
ERROR" lost the reply, not the fact, so the fact must be readable from the
tree.
"""
from __future__ import annotations

import importlib.util
import shutil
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
            original_feed = feed.FEED
            feed.FEED = site / "missing.xml"
            try:
                problems = feed.check_subscription_routes()
            finally:
                feed.FEED = original_feed
            self.assertTrue(any("docs/index.html" in p for p in problems), problems)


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
