#!/usr/bin/env python3
"""Every format must ship the same user-visible payload.

The eight formats are not identical by design: the RPM and the Arch Linux helper
package are the privileged helper only, Flatpak uses its own sandboxed launcher actions, and Nix gets the
integration actions from the core's embedded assets instead of staging them.
Everything else should be the same app. A format that quietly forgets the icon, the AppStream metadata,
or the file-manager actions still builds, still passes its tests, and only looks
wrong once someone installs it.

This check reads each format's own manifest and resolves the shell variables it
uses for the app id, so `data/$APP_ID.desktop` and `data/$_id.desktop` count as
what they are: the canonical desktop entry. Then it requires the same payload
kinds from every GUI format and the helper payload from the helper-only formats.

The variables are the trap: a naive literal search reports AUR and AppImage as
missing every asset even though both install all of them.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = "io.github.linux_defender.linux-defender"

GUI_FORMATS = {
    "AUR": "arch/aur/PKGBUILD",
    "DEB": "debian/build-deb.sh",
    "AppImage": "appimage/build-appimage.sh",
    "Flatpak": "flathub/io.github.linux_defender.linux-defender.yml",
    "Nix": "nix/package.nix",
    "Snap": "snap/snapcraft.yaml",
}
HELPER_FORMATS = {
    "RPM": "rpm/linux-defender-privileged-helper.spec",
    "Arch helper": "arch/PKGBUILD",
}

# Declarations may be `_id=...`, `readonly APP_ID="..."`, or `export APP_ID=...`.
DECLARATION_RE = re.compile(
    r'^\s*(?:(?:readonly|export|local)\s+)*(\w+)=["\']?([^"\'\s]+)', re.MULTILINE
)

GUI_PAYLOAD = {
    "desktop entry": f"data/{APP_ID}.desktop",
    "scalable icon": f"icons/{APP_ID}.svg",
    "raster icon": f"icons/{APP_ID}.png",
    "AppStream metadata": f"data/{APP_ID}.metainfo.xml",
    "license": "LICENSE",
}
HELPER_PAYLOAD = {
    "helper binary": "linux-defender-apply-preferences",
    "polkit policy": "io.github.linux_defender.linux-defender.policy",
    "license": "LICENSE",
}
INTEGRATIONS = {
    "AUR": "assets/integrations-native",
    "DEB": "assets/integrations-native",
    "AppImage": "assets/integrations-native",
    "Snap": "assets/integrations-native",
    "Flatpak": "crates/linux-defender-core/assets/integrations",
}
EMBEDDED_INTEGRATIONS = {
    "Nix": ("crates/linux-defender-core/src/platform.rs", "assets/integrations"),
}


def resolve(text: str) -> str:
    """Substitute the app-id variable each manifest declares for the real id."""
    declared = dict(DECLARATION_RE.findall(text))
    for name, value in declared.items():
        if value == APP_ID:
            text = text.replace(f"${{{name}}}", APP_ID).replace(f"${name}", APP_ID)
    return text


def main() -> int:
    failures: list[str] = []

    for label, relative in GUI_FORMATS.items():
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"{label}: {relative} is missing")
            continue
        text = resolve(path.read_text(encoding="utf-8", errors="replace"))
        for kind, token in GUI_PAYLOAD.items():
            if token not in text:
                failures.append(f"{label} does not install the {kind} ({token})")
        if label in INTEGRATIONS:
            integration = INTEGRATIONS[label]
            if integration not in text:
                failures.append(f"{label} does not stage {integration}")
        elif label in EMBEDDED_INTEGRATIONS:
            source_rel, token = EMBEDDED_INTEGRATIONS[label]
            source = ROOT / source_rel
            if not source.is_file() or token not in source.read_text(encoding="utf-8", errors="replace"):
                failures.append(f"{label} core does not embed {token} from {source_rel}")
        else:
            failures.append(f"{label} has no integration asset mapping")

    for label, relative in HELPER_FORMATS.items():
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"{label}: {relative} is missing")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for kind, token in HELPER_PAYLOAD.items():
            if token not in text:
                failures.append(f"{label} does not ship the {kind} ({token})")
        # These packages are the helper only; shipping the app desktop entry would
        # make them look like full packages and contradict the installation guide.
        if f"{APP_ID}.desktop" in text:
            failures.append(f"{label} is helper-only but installs the application desktop entry")

    if failures:
        print("Format payload failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print(
        f"Format payload OK: {len(GUI_FORMATS)} GUI formats ship the same "
        f"{len(GUI_PAYLOAD)} payload kinds (Nix embeds integration assets), "
        f"{len(HELPER_FORMATS)} helper formats ship its {len(HELPER_PAYLOAD)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
