"""A shipped uninstaller nobody is told about is a shipped uninstaller nobody uses.

`uninstall.sh` removes a local native install and keeps every byte of user data,
but it was mentioned nowhere in the published guide, so a reader who installed by
hand had no documented way back. `scripts/check-install-guidance.py` now requires
the removal section; these tests pin the facts it states.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "website" / "src" / "content" / "docs" / "docs" / "installation.md"
SCRIPT = ROOT / "uninstall.sh"
BOXES = {
    "protected": ROOT / "scripts" / "check-install-guidance.py",
}


class UninstallDocumentedTest(unittest.TestCase):
    def setUp(self) -> None:
        self.guide = GUIDE.read_text(encoding="utf-8")
        self.script = SCRIPT.read_text(encoding="utf-8")

    def test_the_guide_documents_removal_for_every_format(self) -> None:
        self.assertIn("## Remove Linux Defender", self.guide)
        for command in (
            "apt remove linux-defender",
            "flatpak uninstall io.github.linux_defender.linux-defender",
            "snap remove linux-defender",
            "./uninstall.sh",
            "sudo ./uninstall.sh --system",
        ):
            self.assertIn(command, self.guide, f"removal guide is missing: {command}")

    def test_the_documented_flags_exist_in_the_script(self) -> None:
        self.assertIn("--system", self.script)
        self.assertIn("--help", self.script)
        for name in re.findall(r"remove_file \"\$\{BIN_DIR\}/([a-z-]+)\"", self.script):
            self.assertTrue(name.startswith("linux-defender") or name.startswith("clamui"),
                            f"unexpected binary removed by the script: {name}")

    def test_the_script_keeps_user_data_and_says_so(self) -> None:
        # The promise the guide makes must be the one the script keeps.
        self.assertIn("never removes settings, profiles", self.script)
        self.assertIn("Your Linux Defender settings and data were retained", self.script)
        self.assertIn("never deletes your settings", self.guide)

    def test_the_gate_requires_the_removal_section(self) -> None:
        gate = (ROOT / "scripts" / "check-install-guidance.py").read_text(encoding="utf-8")
        self.assertIn("Remove Linux Defender", gate)


if __name__ == "__main__":
    unittest.main()
