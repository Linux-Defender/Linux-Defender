"""An imported skill keeps one canonical compiled guide, mirrored under its old name.

Upstream renamed the React skill's compiled guide from `AGENTS.md` to
`REFERENCE.md` and deleted the old file, so a pointer to `AGENTS.md` broke.
This fork keeps both names resolving: `AGENTS.md` stays canonical and
`REFERENCE.md` is a byte-identical twin. `scripts/check-all.sh` fails when the
twins differ; these tests pin the rule so the guard itself cannot be quietly
removed.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

LOCK = ROOT / "skills-lock.json"
SKILL = ROOT / "ai/skills/vercel-react-best-practices"
CHECK_ALL = ROOT / "scripts/check-all.sh"


class SkillTwinTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lock = json.loads(LOCK.read_text(encoding="utf-8"))["skills"]

    def test_the_react_skill_ships_both_compiled_names(self) -> None:
        meta = self.lock["vercel-react-best-practices"]
        self.assertEqual(meta["canonicalCompiled"], "AGENTS.md")
        self.assertEqual(set(meta["aliases"]), {"AGENTS.md", "REFERENCE.md"})
        for name in meta["aliases"]:
            self.assertTrue((SKILL / name).is_file(), f"{name} is missing")

    def test_the_two_names_hold_identical_content(self) -> None:
        digests = {
            name: hashlib.sha256((SKILL / name).read_bytes()).hexdigest()
            for name in ("AGENTS.md", "REFERENCE.md")
        }
        self.assertEqual(
            len(set(digests.values())),
            1,
            "the twins drifted; regenerate with cp AGENTS.md REFERENCE.md",
        )

    def test_the_skill_points_at_both_names(self) -> None:
        skill_text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        # Upstream only names REFERENCE.md; ours must not leave a reader unable
        # to find the file it was generated to.
        self.assertIn("`AGENTS.md`", skill_text)
        self.assertIn("`REFERENCE.md`", skill_text)
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        self.assertIn("__`AGENTS.md`__", readme)
        self.assertIn("__`REFERENCE.md`__", readme)

    def test_the_gate_still_guards_the_twins(self) -> None:
        gate = CHECK_ALL.read_text(encoding="utf-8")
        self.assertIn("canonicalCompiled", gate)
        self.assertIn("drifted from", gate)


if __name__ == "__main__":
    unittest.main()
