#!/usr/bin/env python3
"""Negative tests for scripts/check-stale-phrases.py."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts/check-stale-phrases.py"

spec = importlib.util.spec_from_file_location("check_stale_phrases", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class StalePhraseTests(TestCase):
    def run_checker(self, root: Path, tracked: list[str]) -> tuple[int, str]:
        err = io.StringIO()
        fake = SimpleNamespace(stdout="\n".join(tracked) + "\n")
        with (
            mock.patch.object(checker, "ROOT", root),
            mock.patch.object(checker.subprocess, "run", return_value=fake),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_a_known_stale_claim_fails(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-stale-") as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/page.md").write_text(
                "The integration manager exists only in the Flatpak build.\n",
                encoding="utf-8",
            )
            code, err = self.run_checker(root, ["docs/page.md"])
            self.assertEqual(code, 1)
            self.assertIn("exists only in the Flatpak build", err)

    def test_a_wrapped_stale_claim_fails(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-stale-") as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/page.md").write_text(
                "The integration manager exists only in the\nFlatpak build.\n",
                encoding="utf-8",
            )
            code, err = self.run_checker(root, ["docs/page.md"])
            self.assertEqual(code, 1)
            self.assertIn("exists only in the Flatpak build", err)

    def test_each_new_claim_is_in_the_denylist(self) -> None:
        for phrase in (
            "never rebased",
            "42-route",
            "seven of them are installable paths for the app",
            "e912fb49",
            "260 across 26 components",
            "152 frontend tests",
            "five GUI formats",
            "five app packages",
            "sandboxing or store updates",
            "assertion and publisher",
            "Open Security Audit shortcut",
            "and **Open Security Audit**)",
            "deep scans sit in a dedicated bottom section",
            "Deep scans card sits below Optional hardening",
            "description and compact **Learn more** link withheld until opened",
            "attention and actionable categories open by default",
            "20 UI flow tests",
            "The page never installs or starts anything",
            "ClamTk data migration remains incomplete",
            "Importing ClamTk preferences, history, schedules, and quarantine is",
            "Sway behavior still needs a real desktop validation pass",
            "Full system security check",
            "Full System Security Check",
            "Under **After the Scan**",
            "choose **Copy or Export** to place the displayed details",
            "between **Copy or Export** and **Close**",
            "delete or quarantine the resulting EICAR item",
            "or a Quick Scan shortcut",
            "the aarch64 build ships from the next release",
            "Until a signed Linux Defender release includes those assets",
            "Linux Defender is a fork at 0.7.6",
            "`v0.7.6` release is the latest published release",
            "0.8.4 is prepared for release",
            "`v0.8.4` is prepared for signing and publication",
            "`v0.8.4` is not yet tagged or published",
            "`v0.8.4` release will attach",
            "`v0.8.4` release will publish",
            "`v0.8.4` release will provide",
            "`v0.8.4` GitHub release will attach",
            "`v0.8.4` GitHub release will publish",
            "#686 remains open/unmerged",
            "#686 remains open",
            "No Turkish catalog was imported",
            "current ClamUI pin is `b0844db8`",
            "pinned at `b0844db8`",
            "2,136/2,136-message catalog",
            "`v0.8.4` remains untagged",
            "v0.8.4 remains untagged",
            "No `v0.8.4` tag or release was created",
            "no `v0.8.4` tag or release was created",
            "No `v0.8.4` tag/release was created",
            "no `v0.8.4` tag/release was created",
            "No `v0.8.4` tag or release exists",
            "no `v0.8.4` tag or release exists",
            "No `v0.8.4` tag, release or store upload exists",
            "no `v0.8.4` tag, release or store upload exists",
            "`v0.8.3` remains the latest published release",
            "v0.8.3 remains the latest published release",
            "`v0.8.3` remains latest",
            "v0.8.3 remains latest",
            "(`v0.8.3` includes both classic Snaps)",
            "The previous published release is `v0.8.3`.",
            "while their source commit and checksum",
            "no tag or release created",
            "No tag or release created",
            "`v0.8.4` is the latest published release",
            "`v0.8.4` remains the latest published release",
            "0.8.5 is prepared for release",
            "`v0.8.5` is prepared for signing and publication",
            "`v0.8.5` is not yet tagged or published",
            "`v0.8.5` release will attach",
            "`v0.8.5` release will publish",
            "`v0.8.5` release will provide",
            "`v0.8.5` GitHub release will attach",
            "`v0.8.5` GitHub release will publish",
            "`v0.8.5` remains untagged",
            "v0.8.5 remains untagged",
        ):
            self.assertIn(phrase, checker.STALE)

    def test_ledger_records_may_quote_the_stale_wording(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-stale-") as tmp:
            root = Path(tmp)
            (root / "docs/ledger").mkdir(parents=True)
            (root / "docs/ledger/HISTORY.md").write_text(
                "The old text claimed five app packages.\n", encoding="utf-8"
            )
            code, err = self.run_checker(root, ["docs/ledger/HISTORY.md"])
            self.assertEqual(code, 0, err)

    def test_the_real_tree_passes(self) -> None:
        result = subprocess.run(
            ["python3", str(CHECKER)], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    main()
