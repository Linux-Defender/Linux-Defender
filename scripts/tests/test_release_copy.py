"""Tests for the release-copy and store-claim guard."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import re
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
    def run_main(self, root: Path, search: list[Path] | None = None) -> tuple[int, str]:
        err = io.StringIO()
        with (
            mock.patch.object(checker, "ROOT", root),
            mock.patch.object(checker, "SEARCH", search if search is not None else [root / "docs"]),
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

    def test_unqualified_stale_flatpak_signing_copy_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs/page.md").write_text(
                "The release bundles are not GPG-signed, so verify SHA256SUMS before installing.\n",
                encoding="utf-8",
            )
            (root / "RELEASE_NOTES.md").write_text("# Linux Defender 0.7.6\n", encoding="utf-8")
            code, err = self.run_main(root)
            self.assertEqual(code, 1)
            self.assertIn("stale signing claim", err)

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

    def test_root_security_and_changelog_are_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "SECURITY.md").write_text(
                "Linux Defender is published on the Snap Store.\n", encoding="utf-8"
            )
            (root / "CHANGELOG.md").write_text(
                "Linux Defender is still in development.\n", encoding="utf-8"
            )
            (root / "RELEASE_NOTES.md").write_text("# Linux Defender 0.7.6\n", encoding="utf-8")
            code, err = self.run_main(
                root,
                search=[
                    root / "SECURITY.md",
                    root / "CHANGELOG.md",
                    root / "docs",
                ],
            )
            self.assertEqual(code, 1)
            self.assertIn("SECURITY.md", err)
            self.assertIn("CHANGELOG.md", err)

    def test_draft_notes_cannot_reference_their_own_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs/release").mkdir(parents=True)
            (root / "docs/release/NOTES-0.8.0.md").write_text(
                "# Linux Defender 0.8.0 — draft\n\n"
                "Linux Defender 0.8.0 is built on top of 0.8.0.\n",
                encoding="utf-8",
            )
            (root / "RELEASE_NOTES.md").write_text("# Linux Defender 0.7.6\n", encoding="utf-8")
            code, err = self.run_main(root, search=[])
            self.assertEqual(code, 1)
            self.assertIn("NOTES-0.8.0.md", err)
            self.assertIn("references its own version 0.8.0", err)

    def test_all_release_note_drafts_cannot_reference_their_own_version(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs/release").mkdir(parents=True)
            (root / "docs/release/NOTES-0.8.0.md").write_text(
                "# Linux Defender 0.8.0 — historical\n\nPrepared from 0.8.0.\n",
                encoding="utf-8",
            )
            (root / "docs/release/NOTES-0.8.1.md").write_text(
                "# Linux Defender 0.8.1 — draft\n\nBuilt on top of 0.8.1.\n",
                encoding="utf-8",
            )
            (root / "RELEASE_NOTES.md").write_text("# Linux Defender 0.8.1\n", encoding="utf-8")
            code, err = self.run_main(root, search=[])
            self.assertEqual(code, 1)
            self.assertIn("NOTES-0.8.1.md", err)
            self.assertIn("references its own version 0.8.1", err)
            self.assertNotIn("NOTES-0.8.0.md", err)

    def test_production_release_copy_includes_all_surfaces(self) -> None:
        version = re.search(
            r'^version = "([^"]+)"', (ROOT / "Cargo.toml").read_text(encoding="utf-8"), re.M
        ).group(1)  # type: ignore[union-attr]
        for surface in ("SECURITY.md", "CHANGELOG.md", "RELEASE_NOTES.md", "CONTRIBUTING.md"):
            self.assertIn(checker.ROOT / surface, checker.SEARCH)
        for draft in (f"NOTES-{version}.md", "NOTES-0.8.1.md", "NOTES-0.8.0.md"):
            self.assertTrue((checker.ROOT / "docs/release" / draft).is_file())


class ProductionReleaseCopyTests(TestCase):
    def test_production_copy_is_clean(self) -> None:
        result = __import__("subprocess").run(
            [sys.executable, str(CHECKER)], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    main()
