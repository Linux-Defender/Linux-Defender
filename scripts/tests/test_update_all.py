"""Guard the single regeneration entry point against losing a step."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/update-all.sh"


class UpdateAllTests(unittest.TestCase):
    def test_regenerates_every_derived_artifact(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        for step in (
            "./scripts/update-pot.sh",
            "python3 scripts/merge-catalogs.py",
            "python3 scripts/generate-translation-review.py",
            "python3 scripts/generate-doc-map.py",
        ):
            self.assertIn(step, text)

    def test_full_mode_refreshes_packaging_pins(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("--full", text)
        self.assertIn("scripts/generate-flatpak-sources.sh", text)
        self.assertIn("scripts/refresh-dependabot-sources.sh", text)

    def test_check_mode_verifies_only(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('if [ "${1:-}" != "--check" ]; then', text)
        self.assertIn("generate-translation-review.py --check", text)

    def test_full_mode_uses_a_staged_snapshot(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('mktemp -d "${TMPDIR:-/tmp}/ld-dependabot-snapshot.XXXXXX"', text)
        self.assertIn('refresh-dependabot-sources.sh "$SNAPSHOT_DIR"', text)
        self.assertIn('trap \'rm -rf "$SNAPSHOT_DIR"\' EXIT', text)
        hooks = (ROOT / "scripts/hooks/install-hooks.sh").read_text(encoding="utf-8")
        self.assertIn("ln -sfn", hooks)
        self.assertIn('[ ! -L "$GIT_HOOKS_DIR/pre-commit" ]', hooks)

    def test_always_verifies_after_regeneration(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("bash scripts/check-all.sh", text)
        self.assertIn("set -euo pipefail", text)

    def test_update_pot_aligns_headers_before_merging_inputs(self) -> None:
        text = (ROOT / "scripts/update-pot.sh").read_text(encoding="utf-8")
        merge = text.index('msgcat --output="$TMPDIR/merged-linux-defender.pot"')
        self.assertLess(text.index("RUST_CREATION_LINE="), merge)
        self.assertIn("POT-Creation-Date:", text)
        self.assertIn("unresolved msgcat conflict marker", text)
        self.assertLess(merge, text.index("grep -qF '#-#-#-#-#'"))
        self.assertIn("--no-wrap", text)


if __name__ == "__main__":
    unittest.main()
