"""Fail-closed tests for the eight-format documentation guard."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_format_coverage", ROOT / "scripts/check-format-coverage.py"
)
guard = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(guard)


class FormatCoverageTests(unittest.TestCase):
    def test_real_repository_passes(self) -> None:
        self.assertEqual(guard.check(), [])

    def test_universal_entry_is_discoverable(self) -> None:
        download = ROOT / "website/src/content/docs/docs/download.md"
        self.assertTrue(download.exists())
        self.assertIn("docs/download", (ROOT / "website/astro.config.mjs").read_text())
        # The landing page must carry one obvious universal entry point. The
        # wording moved to "Install Linux Defender" when the hero became
        # install-first, so accept either label but never neither.
        hero = (ROOT / "website/src/components/Hero.astro").read_text()
        self.assertTrue(
            any(label in hero for label in ("Get Linux Defender", "Install Linux Defender")),
            "Hero.astro is missing a universal install entry point",
        )
        self.assertIn('href="#install"', hero)
        self.assertIn("docs/download/", (ROOT / "README.md").read_text())

    def test_universal_format_chooser_is_linked(self) -> None:
        self.assertTrue((ROOT / "scripts/recommend-format.sh").exists())
        self.assertIn("scripts/recommend-format.sh", (ROOT / "docs/documentation/SCRIPTS.md").read_text())
        self.assertIn("scripts/recommend-format.sh", (ROOT / "README.md").read_text())
        self.assertIn("scripts/recommend-format.sh", (ROOT / "website/src/content/docs/docs/installation.md").read_text())

    def test_integration_note_must_include_appimage(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes; Configure Integration staging includes AppImage\n")
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "README.md").write_text("Configure Integration manager is Flatpak-only; native packages install actions.\n")
            failures = guard.check(root)
            self.assertTrue(any("README.md integration note omits AppImage" in f for f in failures))

    def test_missing_format_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("all eight: deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage\n")
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            self.assertEqual(guard.check(root), [])
            security = root / "SECURITY.md"
            security.write_text(security.read_text().replace("snap", ""))
            failures = guard.check(root)
            self.assertTrue(any("SECURITY.md does not mention: snap" in f for f in failures))

    def test_nix_and_arch_helper_are_required_formats(self) -> None:
        """Nix and the Arch helper were added after the original guard existed.

        The guard must require all eight formats and their packaging folders.
        """
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("all eight: deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage\n")
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            self.assertEqual(guard.check(root), [])
            self.assertIn("nix", guard.FORMATS)
            self.assertIn("arch", guard.FORMATS)
            self.assertEqual(guard.PACKAGING["nix"], "nix/")
            self.assertEqual(guard.PACKAGING["arch"], "arch/")
            notes = root / "RELEASE_NOTES.md"
            notes.write_text(notes.read_text().replace("nix", ""))
            failures = guard.check(root)
            self.assertTrue(any("RELEASE_NOTES.md does not mention: nix" in f for f in failures))
            notes.write_text(
                "deb rpm appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            notes.write_text(notes.read_text() + " arch helper\n")
            self.assertEqual(guard.check(root), [])
            notes.write_text(notes.read_text().replace("arch helper", ""))
            failures = guard.check(root)
            self.assertTrue(any("RELEASE_NOTES.md does not mention: arch" in f for f in failures))

    def test_a_count_that_disagrees_with_the_list_fails(self) -> None:
        """Naming every format is not enough when the sentence counts them.

        download.md listed seven formats and then called them six, and the
        name-presence rule saw nothing wrong because every name was present.
        """
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging "
                    "includes AppImage\n"
                )
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            self.assertEqual(guard.check(root), [])
            doc = root / guard.MASTER_DOCS[1]
            doc.write_text(doc.read_text() + "All six formats share this codebase.\n")
            failures = guard.check(root)
            self.assertTrue(
                any("says \"All six formats\" but 8 formats ship" in f for f in failures),
                failures,
            )

    def test_six_app_formats_is_a_true_subset_claim(self) -> None:
        """Six app formats plus the two helper-only packages is eight, and both are true."""
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging "
                    "includes AppImage\n"
                )
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            doc = root / guard.MASTER_DOCS[1]
            doc.write_text(doc.read_text() + "All six app formats ship the same actions.\n")
            self.assertEqual(guard.check(root), [])

    def test_seven_app_paths_is_rejected(self) -> None:
        """Only six of the eight formats install the GUI; RPM and Arch helper are helper-only."""
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging "
                    "includes AppImage\n"
                )
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            doc = root / guard.MASTER_DOCS[1]
            doc.write_text(doc.read_text() + "Seven of them are installable paths for the app.\n")
            failures = guard.check(root)
            self.assertTrue(
                any("6 app packages ship" in f for f in failures),
                failures,
            )

    def test_wrong_app_package_count_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-format-") as tmp:
            root = Path(tmp)
            for rel in (*guard.MASTER_DOCS, *guard.COUNT_ONLY_DOCS):
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging "
                    "includes AppImage\n"
                )
            for directory in guard.PACKAGING.values():
                (root / directory).mkdir(parents=True, exist_ok=True)
            (root / "RELEASE_NOTES.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; signed; built and verified by CI; source recipes\n"
            )
            (root / "website/src/content/docs/docs/troubleshooting.md").write_text(
                "deb rpm arch helper appimage flatpak snap aur nix; Configure Integration staging includes AppImage and Snap\n"
            )
            doc = root / guard.MASTER_DOCS[1]
            doc.write_text(doc.read_text() + "Five app packages ship.\n")
            failures = guard.check(root)
            self.assertTrue(
                any("6 app packages ship" in f for f in failures),
                failures,
            )

    def test_new_public_guides_are_required_master_docs(self) -> None:
        for rel in (
            "website/src/content/docs/docs/guides/faq.md",
            "website/src/content/docs/docs/guides/history.md",
            "website/src/content/docs/docs/contributing/signing.md",
            "website/src/content/docs/docs/reference/desktop-integrations.md",
            "website/src/content/docs/docs/troubleshooting.md",
        ):
            self.assertIn(rel, guard.MASTER_DOCS)


if __name__ == "__main__":
    unittest.main()
