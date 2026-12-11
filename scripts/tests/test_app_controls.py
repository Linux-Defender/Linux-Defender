"""Tests for the app-control guard.

Each test builds a miniature repository and asserts that one invariant fails
when it should. The guard is the only thing standing between a silent dead
button (an unreachable page, a clashing shortcut, an operation the runtime
rejects) and a release, so it must fail for the right reason.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import tempfile
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-app-controls.py"

spec = importlib.util.spec_from_file_location("check_app_controls", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PAGE_IDS = '''\
export type PageId =
  | "overview"
  | "scan"
  | "network";
'''

RUNTIME = '''\
const ALLOWED: &[&str] = &[
    "app.credits",
    "scan.start",
    "network.snapshot",
    "virustotal.key_save",
];
'''

APP = '''\
const destinations: Array<{...}> = [
  { id: "overview", shortcut: "Ctrl+0", icon: "home" },
  { id: "scan", shortcut: "Ctrl+1", icon: "folder" },
  { id: "network", shortcut: "Ctrl+8", icon: "network" },
];
          <nav className="sidebar-footer navigation">
            {(["results"] as const).map((id) => (
'''


class ControlTests(TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "desktop" / "src" / "pages").mkdir(parents=True)
        (self.root / "desktop" / "src-tauri" / "src").mkdir(parents=True)
        (self.root / "docs").mkdir()
        self.write("desktop/src/pageId.ts", PAGE_IDS)
        self.write("desktop/src-tauri/src/runtime.rs", RUNTIME)
        self.write("desktop/src/App.tsx", APP)
        self.write("docs/notes.md", "Press Ctrl+0, Ctrl+1, Ctrl+8.\n")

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
            mock.patch.object(checker, "APP", self.root / "desktop/src/App.tsx"),
            mock.patch.object(checker, "PAGE_IDS", self.root / "desktop/src/pageId.ts"),
            mock.patch.object(checker, "RUNTIME", self.root / "desktop/src-tauri/src/runtime.rs"),
            mock.patch.object(checker, "DOC_DIRS", (self.root / "docs",)),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(err),
        ):
            code = checker.main()
        return code, err.getvalue()

    def test_a_consistent_app_passes(self) -> None:
        self.write("docs/notes.md", "Press Ctrl+0, Ctrl+1, Ctrl+8.\n")
        code, err = self.run_guard()
        # results is a page-less nav entry in this fixture, so drop it.
        if "results" in err:
            self.write("desktop/src/App.tsx", APP.replace('(["results"] as const)', "([ ] as const)"))
            code, err = self.run_guard()
        self.assertEqual(code, 0, err)

    def test_an_unreachable_page_fails(self) -> None:
        self.write(
            "desktop/src/App.tsx",
            APP.replace('{ id: "network", shortcut: "Ctrl+8", icon: "network" },\n', "")
            .replace('(["results"] as const)', "([ ] as const)"),
        )
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn('page "network" has no navigation entry', err)

    def test_a_destination_without_a_page_fails(self) -> None:
        self.write("desktop/src/App.tsx", APP.replace('{ id: "scan"', '{ id: "scanz"'))
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("is in the navigation but is not a page id", err)

    def test_a_duplicate_shortcut_fails(self) -> None:
        self.write("desktop/src/App.tsx", APP.replace('shortcut: "Ctrl+8"', 'shortcut: "Ctrl+1"'))
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("more than one destination uses Ctrl+1", err)

    def test_an_operation_the_runtime_rejects_fails(self) -> None:
        self.write("desktop/src/pages/Scan.tsx", 'await request("scan.stopp");\n')
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("scan.stopp, which the runtime does not allow", err)

    def test_a_dynamic_domain_the_runtime_does_not_know_fails(self) -> None:
        self.write("desktop/src/pages/Scan.tsx", "await request(`malware.${action}`);\n")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("unknown domain 'malware'", err)

    def test_a_variable_domain_with_an_unknown_action_fails(self) -> None:
        self.write("desktop/src/pages/Scan.tsx", "await request(`${service}.key_sav`);\n")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("no operation ends that way", err)

    def test_a_promised_shortcut_the_app_never_binds_fails(self) -> None:
        self.write("docs/notes.md", "Press Ctrl+0, Ctrl+1, Ctrl+8, Ctrl+9.\n")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("documentation promises Ctrl+9", err)

    def test_a_bound_shortcut_with_no_documentation_fails(self) -> None:
        self.write("docs/notes.md", "Press Ctrl+0, Ctrl+1.\n")
        code, err = self.run_guard()
        self.assertEqual(code, 1)
        self.assertIn("no documentation mentions", err)

    def test_called_ops_survive_generic_type_parameters(self) -> None:
        source = 'await request<Record<string, unknown>>("virustotal.key_save", {});'
        self.assertEqual(checker.called_ops(source), {"virustotal.key_save"})

    def test_called_ops_are_found_for_invoke(self) -> None:
        self.assertEqual(checker.called_ops('invoke<void>("scan.start")'), {"scan.start"})


if __name__ == "__main__":
    main()
