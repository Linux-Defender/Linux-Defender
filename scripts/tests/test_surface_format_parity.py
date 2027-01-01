"""The landing page, the app and the recommender must state the same formats.

Nix shipped while the hero still listed six and
offered no chip, the install cards had no Nix card, the app's About dialog named
no formats at all, and `recommend-format.sh` had no NixOS branch and still said
"all six". Nothing read those surfaces, so every guard stayed green.

`scripts/check-install-guidance.py` now covers them. These tests pin the rules by
mutating copies of the real files, because a rule that cannot fail is not a rule.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "scripts" / "check-install-guidance.py"
SURFACES = (
    "website/src/components/Hero.astro",
    "website/src/components/InstallTabs.astro",
    "desktop/src/App.tsx",
    "scripts/recommend-format.sh",
)


class SurfaceFormatParityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.hero = (ROOT / "website/src/components/Hero.astro").read_text(encoding="utf-8")
        self.tabs = (ROOT / "website/src/components/InstallTabs.astro").read_text(encoding="utf-8")
        self.about = (ROOT / "desktop/src/App.tsx").read_text(encoding="utf-8")
        self.recommend = (ROOT / "scripts/recommend-format.sh").read_text(encoding="utf-8")

    def test_every_shipped_format_has_a_hero_chip_and_a_card(self) -> None:
        """A format with no chip and no card is invisible on the landing page."""
        for fmt, card in (
            ("Flatpak", "install-flatpak"),
            (".deb", "install-deb"),
            ("Arch Linux", "install-arch"),
            ("AppImage", "install-appimage"),
            ("Snap", "install-snap"),
            ("Nix", "install-nix"),
            ("RPM helper", "install-rpm"),
        ):
            self.assertIn(f'label: "{fmt}"', self.hero, f"hero has no {fmt} chip")
            self.assertIn(f'id: "{card}"', self.tabs, f"no install card for {card}")
            self.assertIn(f'href: "#{card}"', self.hero, f"{fmt} chip does not link to {card}")

    def test_hero_lists_all_eight_formats(self) -> None:
        self.assertIn(
            "DEB · RPM helper · Arch helper · AppImage · Flatpak · Snap · AUR · Nix", self.hero
        )

    def test_install_cards_state_eight_formats(self) -> None:
        self.assertIn("eight package formats", self.tabs)
        # The app-package count must match the formats that ship a GUI.
        self.assertIn("Six app packages plus two helper packages", self.tabs)

    def test_about_dialog_carries_the_hero_facts(self) -> None:
        for fact in ("Host ClamAV, never bundled", "GTK 3 + WebKitGTK 4.1, or the host toolkit", "Formats"):
            self.assertIn(fact, self.about, f"About dialog lost {fact}")
        self.assertIn(
            "DEB · RPM helper · Arch helper · AppImage · Flatpak · Snap · AUR · Nix", self.about
        )

    def test_recommender_knows_nixos(self) -> None:
        self.assertIn("nixos)", self.recommend)
        self.assertIn("All eight formats", self.recommend)

    def test_recommender_does_not_promise_unpublished_stores(self) -> None:
        self.assertNotIn("sandboxing or store updates", self.recommend)
        self.assertNotIn("via Flathub once published", self.recommend)
        self.assertIn("Flathub listing not published yet", self.recommend)
        self.assertIn("no Snap Store listing yet", self.recommend)

    def test_install_cards_cover_both_appimage_arches_and_helper_boundary(self) -> None:
        self.assertIn("Both x86_64 and aarch64", self.tabs)
        self.assertIn("x86_64", self.tabs)
        self.assertIn("aarch64", self.tabs)
        self.assertIn("privileged helper", self.tabs)
        self.assertIn("Polkit", self.tabs)
        self.assertIn("Nothing installs or starts", self.tabs)
        self.assertNotIn("ships from the next release", self.tabs)
        self.assertNotIn('badge: "Preview"', self.tabs)

    def test_format_readmes_keep_helper_boundary_guidance(self) -> None:
        for rel in ("appimage/README.md", "flathub/README.md", "snap/README.md"):
            text = " ".join((ROOT / rel).read_text(encoding="utf-8").split()).lower()
            for token in ("privileged helper", "polkit", "nothing installs or starts"):
                self.assertIn(token, text, f"{rel} lost {token}")

    def test_guard_fails_when_a_hero_chip_is_deleted(self) -> None:
        """Prove the rule by removing Nix from a copy of the real hero."""
        with tempfile.TemporaryDirectory(prefix="ld-surface-") as tmp:
            copy = Path(tmp)
            shutil.copytree(ROOT / "scripts", copy / "scripts")
            shutil.copytree(ROOT / "website", copy / "website")
            shutil.copytree(ROOT / "po", copy / "po")
            (copy / "desktop/src").mkdir(parents=True)
            shutil.copy(ROOT / "desktop/src/App.tsx", copy / "desktop/src/App.tsx")
            for rel in ("README.md", "uninstall.sh", "debian", "rpm", "arch", "appimage", "flathub", "snap", "aur", "nix"):
                src = ROOT / rel
                if src.is_dir():
                    shutil.copytree(src, copy / rel, dirs_exist_ok=True)
                elif src.exists():
                    shutil.copy(src, copy / rel)
            hero = copy / "website/src/components/Hero.astro"
            hero.write_text(
                hero.read_text(encoding="utf-8").replace('  { label: "Nix", href: "#install-nix" },\n', ""),
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(GUARD)],
                capture_output=True,
                text=True,
                env={**os.environ, "LD_AUDIT_ROOT": str(copy)},
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, "the guard did not notice a missing Nix chip")
            self.assertIn("has no format chip for Nix", output)

    def test_guard_fails_when_stale_appimage_next_release_note_returns(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ld-surface-") as tmp:
            copy = Path(tmp)
            shutil.copytree(ROOT / "scripts", copy / "scripts")
            shutil.copytree(ROOT / "website", copy / "website")
            shutil.copytree(ROOT / "po", copy / "po")
            (copy / "desktop/src").mkdir(parents=True)
            shutil.copy(ROOT / "desktop/src/App.tsx", copy / "desktop/src/App.tsx")
            for rel in ("README.md", "uninstall.sh", "debian", "rpm", "arch", "appimage", "flathub", "snap", "aur", "nix"):
                src = ROOT / rel
                if src.is_dir():
                    shutil.copytree(src, copy / rel, dirs_exist_ok=True)
                elif src.exists():
                    shutil.copy(src, copy / rel)
            tabs = copy / "website/src/components/InstallTabs.astro"
            tabs.write_text(
                tabs.read_text(encoding="utf-8") + "\n// ships from the next release\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(GUARD)],
                capture_output=True,
                text=True,
                env={**os.environ, "LD_AUDIT_ROOT": str(copy)},
            )
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 1, "the guard did not notice the stale AppImage note")
            self.assertIn("regressed to preview or next-release", output)


if __name__ == "__main__":
    unittest.main()
