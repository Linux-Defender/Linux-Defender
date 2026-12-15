"""Documentation entries must point at the record that owns the fact.

`docs/` is split by ownership, not by topic. Every folder index states what its
folder owns, and this guard fails when a folder disappears, when its index stops
declaring an owner, or when the assistant-facing layout skill drifts from what
the indexes say. That keeps a human and an AI answering "where does this live?"
the same way, and keeps a fact from being copied into two places.

Each case builds a throwaway repository tree, runs the real script against it,
and asserts on the real message, so this suite proves the guard rather than
merely exercising it.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def run(script: str, root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(root / "scripts" / script)],
        cwd=root,
        capture_output=True,
        text=True,
    )


class DocOwnershipGuardTest(unittest.TestCase):

    def build(self, layout: dict[str, str]) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "scripts").mkdir()
        for script in ("check-doc-ownership.py",):
            copied = root / "scripts" / script
            copied.write_text((ROOT / "scripts" / script).read_text(encoding="utf-8"), encoding="utf-8")
        (root / "ai/skills/linux-defender-docs").mkdir(parents=True)
        (root / "ai/skills/linux-defender-docs/SKILL.md").write_text(
            (ROOT / "ai/skills/linux-defender-docs/SKILL.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        for rel, text in layout.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return root

    def healthy_layout(self) -> dict[str, str]:
        """The real contract in miniature: each index states its owner and
        routes to the folders it must reach. Mirrors docs/*/README.md."""
        return {
            "docs/README.md": "# docs\n\n" + " ".join(f"[{f}]({f}/)" for f in ("upstream", "revival", "ledger", "clamui-fork", "documentation", "translations", "ai-tooling")) + "\n",
            "docs/upstream/README.md": "# upstream\n\nexternal research on live projects we did not write lives here.\n\n- [revival](../revival/README.md)\n- [ledger](../ledger/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [documentation](../documentation/README.md)\n- [translations](../translations/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/revival/README.md": "# revival\n\nrevival decisions and release evidence plus the dead line lives here.\n\n- [upstream](../upstream/README.md)\n- [ledger](../ledger/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [documentation](../documentation/README.md)\n- [translations](../translations/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/ledger/README.md": "# ledger\n\nrequest proof, losses and the source of truth lives here.\n\n- [upstream](../upstream/README.md)\n- [revival](../revival/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [documentation](../documentation/README.md)\n- [translations](../translations/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/clamui-fork/README.md": "# clamui-fork\n\nthe fork relationship and porting status lives here.\n\n- [upstream](../upstream/README.md)\n- [revival](../revival/README.md)\n- [ledger](../ledger/README.md)\n- [documentation](../documentation/README.md)\n- [translations](../translations/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/documentation/README.md": "# documentation\n\ncontributor operations and host setup lives here.\n\n- [upstream](../upstream/README.md)\n- [revival](../revival/README.md)\n- [ledger](../ledger/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [translations](../translations/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/translations/README.md": "# translations\n\ntranslation and catalog review workflow lives here.\n\n- [upstream](../upstream/README.md)\n- [revival](../revival/README.md)\n- [ledger](../ledger/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [documentation](../documentation/README.md)\n- [ai-tooling](../ai-tooling/README.md)\n",
            "docs/ai-tooling/README.md": "# ai-tooling\n\nassistant adapters, skills and tooling lives here.\n\n- [upstream](../upstream/README.md)\n- [revival](../revival/README.md)\n- [ledger](../ledger/README.md)\n- [clamui-fork](../clamui-fork/README.md)\n- [documentation](../documentation/README.md)\n- [translations](../translations/README.md)\n",
            "docs/upstream/REPOSITORIES.md": "# Repositories\n",
            "docs/revival/RELEASE-READINESS.md": "# Release readiness\n",
            "docs/clamui-fork/STATUS.md": "# Status\n",
            "docs/documentation/SCRIPTS.md": "# Scripts\n",
            "docs/translations/REVIEW.md": "# Review\n",
            "docs/ai-tooling/NOTES.md": "# Notes\n",
        }

    def test_healthy_layout_passes(self) -> None:
        root = self.build(self.healthy_layout())
        result = run("check-doc-ownership.py", root)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Doc ownership OK", result.stdout)

    def test_owner_folder_must_exist(self) -> None:
        layout = self.healthy_layout()
        del layout["docs/clamui-fork/README.md"]
        del layout["docs/clamui-fork/STATUS.md"]
        root = self.build(layout)
        result = run("check-doc-ownership.py", root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("docs/clamui-fork/README.md is missing", result.stderr)

    def test_index_must_declare_its_owner(self) -> None:
        layout = self.healthy_layout()
        layout["docs/upstream/README.md"] = "# Upstream\n\n- [REPOSITORIES.md](REPOSITORIES.md)\n"
        root = self.build(layout)
        result = run("check-doc-ownership.py", root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not declare", result.stderr)

    def test_an_index_that_cannot_reach_another_is_rejected(self) -> None:
        layout = self.healthy_layout()
        before = layout["docs/ledger/README.md"]
        layout["docs/ledger/README.md"] = "# Ledger\n\nRequest proof, the dated history and the source of truth.\n"
        self.assertNotIn("revival/", layout["docs/ledger/README.md"], "the test's own edit did not apply")
        self.assertIn("revival/", before)
        root = self.build(layout)
        result = run("check-doc-ownership.py", root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("never names docs/revival/", result.stderr)

    def test_a_dead_end_index_is_rejected(self) -> None:
        layout = self.healthy_layout()
        # Every folder but the hub links to it; dropping one must fail.
        before = layout["docs/upstream/README.md"]
        layout["docs/upstream/README.md"] = before.replace("ai-tooling/", "the assistant rules")
        self.assertNotEqual(layout["docs/upstream/README.md"], before, "the test's own edit did not apply")
        root = self.build(layout)
        result = run("check-doc-ownership.py", root)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("never names docs/ai-tooling/", result.stderr)

    def test_unindexed_document_is_rejected(self) -> None:
        layout = self.healthy_layout()
        layout["docs/revival/ORPHAN.md"] = "# Nobody links me\n"
        root = self.build(layout)
        # The index-coverage rule lives in check-doc-indexes.py; copy it in so
        # this case proves the pair rejects an orphaned document.
        (root / "scripts/check-doc-indexes.py").write_text(
            (ROOT / "scripts/check-doc-indexes.py").read_text(encoding="utf-8"), encoding="utf-8"
        )
        result = run("check-doc-indexes.py", root)
        self.assertEqual(result.returncode, 1)
        self.assertIn("ORPHAN.md is not linked from docs/revival/README.md", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
