"""Regression tests for the app control-feedback guard.

Each test recreates a bug Kira actually hit and proves the guard fails on it,
so a future edit cannot reintroduce a button that lies:
  * Save & Apply returned silently while the page believed it had edits,
  * Detect treated a found-but-unreadable file as "not found" (dead button),
  * a conditionally disabled button with no reason on screen,
  * an inert <button> with no handler at all,
  * an awaited request with no failure handling.
"""

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GUARD = ROOT / "scripts" / "check-app-control-feedback.py"
SRC = ROOT / "desktop" / "src"


def run_guard(root: Path) -> tuple[int, str]:
    """Run the guard with its repository root pointed at a fixture tree.

    LD_GUARD_ROOT is honoured only when it exists, which is exactly the
    fixture case; a normal run derives the root from the script's own path.
    """
    # The guard never writes, so running its source directly with the
    # fixture root in the environment cannot leave anything behind.
    env = {**os.environ, "LD_GUARD_ROOT": str(root)}
    result = subprocess.run([sys.executable, str(GUARD)], capture_output=True, text=True, env=env)
    return result.returncode, result.stdout + result.stderr


class AppControlFeedbackGuardTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "desktop" / "src").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, body: str) -> None:
        (self.root / "desktop" / "src" / name).write_text(textwrap.dedent(body), encoding="utf-8")

    def test_healthy_page_passes(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              const save = useCallback(async () => {
                if (!ready) { notify(_("Still loading"), "info"); return; }
                try { await request<Result>("config.apply", {}); notify(_("Saved"), "success"); }
                catch (error) { notify(String(error), "error"); }
              }, [ready]);
              return <div>
                <button type="button" onClick={() => void save()}>{_("Save & Apply")}</button>
                <button type="button" disabled title={_("Nothing to open")} onClick={() => void open()}>{_("Open")}</button>
              </div>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 0, out)

    def test_ownerless_auto_flush_with_no_changes_is_allowed(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              const saveAndApply = useCallback(async (includeSeeded = true) => {
                if (!includeSeeded && changes.length === 0) return;
                if (changes.length === 0) { notify(_("No changes to apply."), "info"); return; }
              }, []);
              return <button type="button" onClick={() => void saveAndApply()}>{_("Save & Apply")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 0, out)

    def test_save_that_returns_silently_fails(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              const saveAndApply = useCallback(async () => {
                const validation = await request<Validation>("config.validate", { kind });
                if (!validation.valid) { return; }
                await request<Result>("config.apply", {});
              }, []);
              return <button type="button" onClick={() => void saveAndApply()}>{_("Save & Apply")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("returns without telling the user why", out)

    def test_inert_button_fails(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              return <button type="button">{_("Detect")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("button has no onClick", out)

    def test_disabled_without_reason_fails(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              return <button type="button" disabled={!preferencesSaveStatus.dirty} onClick={() => void flush()}>{_("Save")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("no visible reason", out)

    def test_busy_guard_is_allowed(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              return <button type="button" disabled={busy || loading} onClick={() => void save()}>{busy ? _("Saving…") : _("Save")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 0, out)

    def test_awaited_request_without_catch_fails(self) -> None:
        self.write("Page.tsx", """
            export function Page() {
              const run = useCallback(async () => {
                await request<Status>("updater.status", {});
              }, []);
              return <button type="button" onClick={() => void run()}>{_("Refresh")}</button>;
            }
        """)
        code, out = run_guard(self.root)
        self.assertEqual(code, 1, out)
        self.assertIn("no catch in its handler", out)

    def test_real_sources_pass(self) -> None:
        code, out = run_guard(ROOT)
        self.assertEqual(code, 0, out)
        self.assertIn("button(s) across", out)


class DetectUnreadableConfigTest(unittest.TestCase):
    """Detect must open a config that exists but is not readable yet."""

    def test_detect_does_not_treat_unreadable_as_missing(self) -> None:
        source = (SRC / "pages" / "ConfigPreferences.tsx").read_text(encoding="utf-8")
        start = source.index("const detectConfig = useCallback(")
        body = source[start: source.index("}, [selectConfig]);", start)]
        self.assertIn("if (!detected.exists)", body)
        self.assertNotIn("!detected.path || !detected.exists", body)
        # A readable-only gate would hide the very file Authorize read exists for.
        self.assertNotIn("!detected.readable", body)
        self.assertIn("Authorize read", body)


class DiscardDialogWordingTest(unittest.TestCase):
    """The safe choice must not be labelled Cancel."""

    def test_safe_choice_is_labelled_keep_edits(self) -> None:
        source = (SRC / "pages" / "ConfigPreferences.tsx").read_text(encoding="utf-8")
        start = source.index("{pendingConfigSelection && <Modal")
        modal = source[start: source.index("</Modal>}", start)]
        self.assertIn('_("Keep edits")', modal)
        self.assertIn('_("Discard edits and open")', modal)
        self.assertNotIn('_("Cancel")', modal)


if __name__ == "__main__":
    unittest.main()
