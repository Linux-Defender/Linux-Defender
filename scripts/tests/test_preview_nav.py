"""Tests for the website interface-preview navigation guard.

The guard exists because the homepage illustration silently drifted from the
app: it listed eight destinations, dropped Components and Statistics, and
promoted Preferences out of the "more views" group. Each test below pins one
half of that contract so the guard cannot pass for the wrong reason.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
from unittest import TestCase, main, mock

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "check-preview-nav.py"

spec = importlib.util.spec_from_file_location("check_preview_nav", CHECKER)
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

APP = """\
const destinations: Array<{...}> = [
  { id: "overview", shortcut: "Ctrl+0", icon: "home" },
  { id: "scan", shortcut: "Ctrl+1", icon: "folder" },
  { id: "network", shortcut: "Ctrl+8", icon: "network" },
];
"""

APP_WITH_FOOTER = APP + """\
          <nav className="sidebar-footer navigation" aria-label={_("More views")}>
            {(["results", "profiles", "preferences"] as const).map((id) => (
"""

LABELS = """\
function pageLabel(page: PageId): string {
  switch (page) {
    case "overview":
      return _("Overview");
    case "scan":
      return _("Scan");
    case "network":
      return _("Network");
    case "preferences":
      return _("Preferences");
    case "profiles":
      return _("Profiles");
    case "results":
      return _("Results");
  }
}
"""


def page(items: list[str], divider_after: int | None = None) -> str:
    rows = []
    for index, name in enumerate(items):
        if divider_after is not None and index == divider_after:
            rows.append('<div class="mt-2 border-t border-white/10 pt-2" aria-hidden="true"></div>')
        rows.append(f'<div class="px-3 py-2">{name}</div>')
    if divider_after is not None and divider_after >= len(items):
        rows.append('<div class="mt-2 border-t border-white/10 pt-2" aria-hidden="true"></div>')
    return (
        '<aside class="p-3" aria-label="Illustrative navigation">\n'
        + "\n".join(rows)
        + "\n      </aside>"
    )


class ParsingTests(TestCase):
    def test_primary_and_footer_destinations_are_read_in_order(self) -> None:
        self.assertEqual(checker.primary_ids(APP_WITH_FOOTER), ["overview", "scan", "network"])
        self.assertEqual(checker.footer_ids(APP_WITH_FOOTER), ["results", "profiles", "preferences"])

    def test_labels_come_from_the_single_switch(self) -> None:
        self.assertEqual(
            checker.labels(LABELS),
            {
                "overview": "Overview",
                "scan": "Scan",
                "network": "Network",
                "preferences": "Preferences",
                "profiles": "Profiles",
                "results": "Results",
            },
        )

    def test_items_and_divider_position_are_recovered(self) -> None:
        items, divider_at = checker.preview_items(page(["Overview", "Scan", "Results"], 2))
        self.assertEqual(items, ["Overview", "Scan", "Results"])
        self.assertEqual(divider_at, 2)

    def test_a_commented_out_row_is_ignored(self) -> None:
        markup = (
            '<aside aria-label="Illustrative navigation">'
            '<!-- <div class="px-3 py-2">Ghost</div> -->'
            '<div class="px-3 py-2">Overview</div>'
            "</aside>"
        )
        items, _ = checker.preview_items(markup)
        self.assertEqual(items, ["Overview"])


class GuardTests(TestCase):
    def run_guard(self, markup: str, app: str = APP + LABELS) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(checker, "APP", Path("/nonexistent/App.tsx")),
            mock.patch.object(checker, "PREVIEW", Path("/nonexistent/Preview.astro")),
            mock.patch.object(Path, "read_text", autospec=True) as read,
        ):
            read.side_effect = lambda self, *a, **k: app if "App.tsx" in str(self) else markup
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = checker.main()
        return code, out.getvalue(), err.getvalue()

    def test_an_exact_match_passes(self) -> None:
        code, _, _ = self.run_guard(page(["Overview", "Scan", "Network"]))
        self.assertEqual(code, 0)

    def test_a_missing_destination_fails(self) -> None:
        code, _, err = self.run_guard(page(["Overview", "Scan"]))
        self.assertEqual(code, 1)
        self.assertIn("missing from the preview: Network", err)

    def test_an_invented_destination_fails(self) -> None:
        code, _, err = self.run_guard(page(["Overview", "Scan", "Network", "Billing"]))
        self.assertEqual(code, 1)
        self.assertIn("shown but not in the app: Billing", err)

    def test_a_reordered_list_fails(self) -> None:
        code, _, err = self.run_guard(page(["Scan", "Overview", "Network"]))
        self.assertEqual(code, 1)
        self.assertIn("different order", err)

    def test_the_more_views_group_must_be_separated(self) -> None:
        app = APP_WITH_FOOTER + LABELS
        # Correct order but no divider at all.
        code, _, err = self.run_guard(
            page(["Overview", "Scan", "Network", "Results", "Profiles", "Preferences"]), app
        )
        self.assertEqual(code, 1)
        self.assertIn("separate", err)

    def test_a_divider_in_the_wrong_place_fails(self) -> None:
        app = APP_WITH_FOOTER + LABELS
        code, _, err = self.run_guard(
            page(["Overview", "Scan", "Network", "Results", "Profiles", "Preferences"], 1), app
        )
        self.assertEqual(code, 1)
        self.assertIn("separate", err)

    def test_the_footer_group_must_all_be_present(self) -> None:
        app = APP_WITH_FOOTER + LABELS
        code, _, err = self.run_guard(page(["Overview", "Scan", "Network", "Results"], 3), app)
        self.assertEqual(code, 1)
        self.assertIn("Profiles", err)


if __name__ == "__main__":
    main()
