"""Tests for the release-copy and store-claim guard."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-release-copy.py"

spec = importlib.util.spec_from_file_location("check_release_copy", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class ReleaseCopyTests(TestCase):
    def run_main(self, root: Path) -> tuple[int, str]:
        err = io.StringIO()
        with (
            mock.patch.object(checker, "ROOT", root),
            mock.patch.object(checker, "SEARCH", [root / "docs"]),
            mock.patch.object(checker, "RELEASE_NOTES", root / "RELEASE_NOTES.md"),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_negated_store_claim_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/page.md").write_text(
                "No Flathub listing is published and it is not submitted to the AUR.\n",
                encoding="utf-8",
            )
            (root / "RELEASE_NOTES.md").write_text(
                "# Linux Defender 0.7.6\n\n`v0.7.6` is the latest published release, following `v0.7.5`.\n",
                encoding="utf-8",
            )
            code, err = self.run_main(root)
            self.assertEqual(code, 0, err)

    def test_positive_store_claim_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/page.md").write_text(
                "Linux Defender is now published on the Snap Store.\n",
                encoding="utf-8",
            )
            (root / "RELEASE_NOTES.md").write_text("# Linux Defender 0.7.6\n", encoding="utf-8")
            code, err = self.run_main(root)
            self.assertEqual(code, 1)
            self.assertIn("unverified store claim", err)

    def test_self_referential_release_notes_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "RELEASE_NOTES.md").write_text(
                "# Linux Defender 0.7.6\n\n"
                "Linux Defender 0.7.6 is a release on top of the signed 0.7.6 release.\n"
                "`v0.7.6` is the latest published release, following `v0.7.6`.\n",
                encoding="utf-8",
            )
            code, err = self.run_main(root)
            self.assertEqual(code, 1)
            self.assertEqual(err.count("references its own version 0.7.6"), 2)


class ProductionReleaseCopyTests(TestCase):
    def test_production_copy_is_clean(self) -> None:
        result = __import__("subprocess").run(
            [sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    main()
