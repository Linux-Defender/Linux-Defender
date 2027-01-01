"""Tests for the cross-format payload guard.

A format that forgets an icon or the AppStream metadata still builds, so the
guard is the only thing that notices. Each test removes one payload kind and
asserts the guard names it.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-format-payloads.py"

spec = importlib.util.spec_from_file_location("check_format_payloads", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

ID = "io.github.linux_defender.linux-defender"


def gui_manifest(variable: str = "_id", declare: str = 'readonly _id="io.github.linux_defender.linux-defender"') -> str:
    return f'''\
{declare}
  install -Dm644 "data/${variable}.desktop" dest.desktop
  install -Dm644 "icons/${variable}.svg" dest.svg
  install -Dm644 "icons/${variable}.png" dest.png
  install -Dm644 "data/${variable}.metainfo.xml" dest.xml
  install -Dm644 LICENSE dest/LICENSE
  cp -a assets/integrations-native/. dest/integrations/
'''


HELPER = '''\
BuildRequires: polkit
%files
/usr/bin/linux-defender-apply-preferences
/usr/share/polkit-1/actions/io.github.linux_defender.linux-defender.policy
%license LICENSE
'''


class PayloadTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.formats = {
            "AUR": "arch/aur/PKGBUILD",
            "DEB": "debian/build-deb.sh",
            "AppImage": "appimage/build-appimage.sh",
            "Flatpak": "flathub/io.github.linux_defender.linux-defender.yml",
            "Nix": "nix/package.nix",
            "Snap": "snap/snapcraft.yaml",
        }
        for label, relative in self.formats.items():
            text = gui_manifest()
            if label == "Flatpak":
                text = text.replace("assets/integrations-native",
                                    "crates/linux-defender-core/assets/integrations")
            self.write(relative, text)
        self.write("rpm/linux-defender-privileged-helper.spec", HELPER)
        self.write(
            "crates/linux-defender-core/src/platform.rs",
            'const INTEGRATIONS: &str = "assets/integrations";\n',
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_guard(self) -> tuple[int, str]:
        err = io.StringIO()
        with (
            mock.patch.object(checker, "ROOT", self.root),
            mock.patch.object(checker, "GUI_FORMATS", self.formats),
            mock.patch.object(checker, "HELPER_FORMATS", {"RPM": "rpm/linux-defender-privileged-helper.spec"}),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_a_complete_payload_passes(self) -> None:
        code, err = self.run_guard()
        self.assertEqual(code, 0, err)

    def test_nix_missing_embedded_integrations_is_named(self) -> None:
        self.write("crates/linux-defender-core/src/platform.rs", "// integration assets removed\n")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("Nix core does not embed assets/integrations", err)

    def test_nix_missing_raster_icon_is_named(self) -> None:
        path = self.root / self.formats["Nix"]
        path.write_text(path.read_text().replace("icons/$_id.png", "icons/removed.png"), encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("Nix does not install the raster icon", err)

    def test_a_missing_raster_icon_is_named(self) -> None:
        path = self.root / self.formats["AUR"]
        path.write_text(path.read_text().replace(f"icons/$_id.png", "icons/removed.png"), encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("AUR does not install the raster icon", err)

    def test_a_missing_desktop_entry_is_named(self) -> None:
        path = self.root / self.formats["Snap"]
        path.write_text(path.read_text().replace("data/$_id.desktop", "data/other.desktop"), encoding="utf-8")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("Snap does not install the desktop entry", err)

    def test_an_unresolvable_app_id_variable_is_caught(self) -> None:
        self.write("appimage/build-appimage.sh", gui_manifest("_id", 'readonly APP_ID="something-else"'))
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("AppImage does not install the desktop entry", err)

    def test_a_helper_that_starts_shipping_the_app_is_caught(self) -> None:
        self.write(
            "rpm/linux-defender-privileged-helper.spec",
            HELPER + f"/usr/share/applications/{ID}.desktop\n",
        )
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("helper-only", err)

    def test_a_helper_missing_its_policy_is_caught(self) -> None:
        self.write(
            "rpm/linux-defender-privileged-helper.spec",
            HELPER.replace("/usr/share/polkit-1/actions/io.github.linux_defender.linux-defender.policy", ""),
        )
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("does not ship the polkit policy", err)


if __name__ == "__main__":
    main()
