#!/usr/bin/env python3
"""Fail when the app's layout stops fitting the window it is given.

Four defects were found by measuring the running app, none of them by reading
it: a preferences category wider than its own strip, an action row that left
one button alone on a line, a pair of cards that did not share a height, and
checkbox labels that were only 19px tall to click. Each is a property of the
stylesheet, so each is stated here and checked here.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / "desktop/src/styles.css"
WINDOW_STATE = ROOT / "desktop/src-tauri/src/window_state.rs"


def rules(styles: str, selector: str) -> list[str]:
    """Every declaration of a selector, wherever it sits.

    These selectors are declared several times, inside and outside media
    queries, and the browser merges all of them. Reading only the first (or
    only the last) says nothing about what the window actually gets.
    """
    return re.findall(r"(?<![\w.-])" + re.escape(selector) + r"\s*\{(.*?)\}", styles, re.S)


def declarations(styles: str, selector: str) -> str:
    return "\n".join(rules(styles, selector))


def list_declarations(styles: str, selector: str) -> str:
    """Declarations from selector lists such as ``.a,\n.b { ... }``."""
    found: list[str] = []
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", styles):
        selectors = [part.strip() for part in match.group(1).split(",")]
        if selector in selectors:
            found.append(match.group(2))
    return "\n".join(found)


def base_styles(styles: str) -> str:
    """The stylesheet with every @media block removed, leaving base rules."""
    chunks: list[str] = []
    index = 0
    while index < len(styles):
        if styles.startswith("@media", index):
            brace = styles.find("{", index)
            if brace == -1:
                break
            depth = 0
            cursor = brace
            while cursor < len(styles):
                if styles[cursor] == "{":
                    depth += 1
                elif styles[cursor] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                cursor += 1
            index = cursor + 1
        else:
            chunks.append(styles[index])
            index += 1
    return "".join(chunks)


def media_bodies(styles: str, query: str) -> list[str]:
    """Every body of an @media block matching a literal query fragment."""
    bodies: list[str] = []
    pattern = re.compile(
        r"@media\s*\(\s*" + re.escape(query) + r"\s*\)(?:\s+and\s*\([^)]*\))*\s*\{"
    )
    for match in pattern.finditer(styles):
        depth = 1
        index = match.end()
        while index < len(styles) and depth:
            if styles[index] == "{":
                depth += 1
            elif styles[index] == "}":
                depth -= 1
            index += 1
        if depth == 0:
            bodies.append(styles[match.end() : index - 1])
    return bodies


def main() -> int:
    failures: list[str] = []

    if not STYLES.exists():
        print(f"Layout: {STYLES.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    styles = STYLES.read_text(encoding="utf-8")

    # 1. A preferences category must be able to wrap, or a long category is
    #    only reachable by scrolling a strip sideways.
    group = declarations(styles, ".preferences-group")
    if not group:
        failures.append(".preferences-group has no rule, so a category can outgrow its strip")
    elif "flex-wrap: nowrap" in group and "max-width: 100%" not in group:
        failures.append(
            ".preferences-group is nowrap again; a category wider than the strip is clipped"
        )

    # 2. The scan actions share the row instead of leaving a straggler.
    actions = rules(styles, ".scan-actions")
    if not actions:
        failures.append(".scan-actions has no rule")
    elif not any("display: grid" in block for block in actions):
        failures.append(
            ".scan-actions is not a distributing grid, so a wrapped row can leave one button alone"
        )
    if not any("repeat(4, minmax(0, 1fr))" in block for block in actions):
        failures.append(".scan-actions no longer steps to four equal columns on a wide window")
    if not any("repeat(2, minmax(0, 1fr))" in block for block in actions):
        failures.append(".scan-actions no longer steps to two equal columns on a narrow window")
    if not re.search(
        r"@media \(min-width: 1280px\) \{\s*\.scan-actions \{ grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)",
        styles,
    ):
        failures.append(
            ".scan-actions no longer steps to four columns at 1280px; below that the sidebar "
            "leaves ~640px of content, so four columns clip the button labels"
        )
    scan_labels = rules(styles, ".scan-action > span")
    if not any(
        "white-space: normal" in block and "overflow-wrap: break-word" in block
        for block in scan_labels
    ):
        failures.append(
            "scan action labels must wrap instead of clipping when the fallback font makes the label wider than its column"
        )
    if not any("align-items: stretch" in block for block in actions):
        failures.append(
            "scan action buttons must stretch to one equal row height when a label wraps"
        )

    # 3. The reference cards are a pair and share a height.
    grid = rules(styles, ".scan-after-grid")
    if not any("align-items: stretch" in block for block in grid):
        failures.append("the reference cards no longer share a height (align-items: stretch)")
    if "grid-auto-rows: 1fr" not in styles:
        failures.append("stacked reference cards no longer share a height")

    # 4. A clickable label is at least 24px tall.
    inline = declarations(styles, ".label-inline")
    if not inline:
        failures.append(".label-inline has no rule")
    elif not re.search(r"min-height:\s*(\d+)px", inline):
        failures.append(".label-inline has no min-height, so its checkbox row is text-height only")
    else:
        height = int(re.search(r"min-height:\s*(\d+)px", inline).group(1))
        if height < 24:
            failures.append(f".label-inline is {height}px tall, below the 24px target")

    # 5. The compact On this page bar keeps label, section chooser and Guide
    #    index in one grid row; the outer tracks are max-content so neither the
    #    label nor Guide index can be shrunk or clipped by long chips.
    expected_index_grid = "grid-template-columns: max-content minmax(0, 1fr) max-content"
    index_grid = rules(styles, ".section-index")
    if not any("display: grid" in block and expected_index_grid in block for block in index_grid):
        failures.append(
            ".section-index is not the compact max-content label / section chooser / Guide index grid, so the label or Guide index can be clipped"
        )
    narrow_bodies = media_bodies(styles, "max-width: 720px")
    if not any(
        any(expected_index_grid in block for block in rules(body, ".section-index"))
        for body in narrow_bodies
    ):
        failures.append("the narrow On this page bar no longer keeps max-content label and Guide index tracks")
    if "display: contents" not in declarations(styles, ".section-index-head"):
        failures.append(".section-index-head must group the label and Guide index button")
    guide_rules = rules(styles, ".section-index-link.section-index-all")
    if not any("grid-column: 3" in block for block in guide_rules):
        failures.append("the Guide index button no longer shares the first row of the On this page bar")
    if any("margin-inline-start: auto" in block for block in guide_rules):
        failures.append("the Guide index button still floats right with margin-inline-start: auto")
    if "white-space: nowrap" not in declarations(styles, ".section-index-label"):
        failures.append(".section-index-label must never wrap or clip its text")

    # 5b. Chips either fit completely or give way to one compact selector; they
    #     are never clipped behind the label or Guide index.
    links_rules = rules(styles, ".section-index-links")
    if not any("overflow: hidden" in block and "min-width: 0" in block for block in links_rules):
        failures.append("the section chooser lane must clip its hidden measurement track and allow shrinking")
    track_rules = rules(styles, ".section-index-chip-track")
    if not any(
        "flex: 0 0 auto" in block
        and "flex-wrap: nowrap" in block
        and "inline-size: max-content" in block
        for block in track_rules
    ):
        failures.append(
            "the On this page chip track must keep its natural max-content width in one non-shrinking row"
        )
    compact_track = rules(styles, ".section-index.compact .section-index-chip-track")
    if not any("position: absolute" in block and "visibility: hidden" in block for block in compact_track):
        failures.append("the compact On this page bar must hide the overflowing chip track instead of clipping it")
    select_text = "\n".join(rules(styles, ".section-index-select"))
    if not (
        "inline-size: 100%" in select_text
        and "min-inline-size: 0" in select_text
        and "max-inline-size: 100%" in select_text
        and "appearance: none" in select_text
        and "-webkit-appearance: none" in select_text
        and "text-overflow: ellipsis" in select_text
    ):
        failures.append(
            "the compact section selector must fit its lane with a custom-painted, ellipsized select"
        )
    chip_link_rules = rules(styles, ".section-index-link")
    if not any("flex: 0 0 auto" in block and "white-space: nowrap" in block for block in chip_link_rules):
        failures.append(
            "On this page chips must keep their natural width and wrap internally instead of shrinking"
        )
    narrow_guide = [
        rule
        for body in media_bodies(styles, "max-width: 440px")
        for rule in rules(body, ".section-index-link.section-index-all")
    ]
    if not any("font-size: 0" in block for block in narrow_guide):
        failures.append("the narrow Guide index button must collapse to its icon so the section selector keeps room")

    # 5c. Content-level controls wrap from the available content width instead
    #     of the 720px sidebar breakpoint, so 721-900px cannot crush them.
    if "flex-wrap: wrap" not in declarations(styles, ".scan-profile-row"):
        failures.append("the Scan Profile row must allow its description to wrap below the control")
    profile_field = rules(styles, ".scan-profile-row > .field")
    if not any("flex: 1 1 22rem" in block and "max-inline-size: 34rem" in block for block in profile_field):
        failures.append("the Scan Profile field must reserve a readable flex basis before its select collapses")
    profile_select = "\n".join(rules(styles, ".scan-profile-row > .field > select"))
    if not (
        "width: 100%" in profile_select
        and "min-width: 0" in profile_select
        and "appearance: none" in profile_select
        and "-webkit-appearance: none" in profile_select
        and "text-overflow: ellipsis" in profile_select
    ):
        failures.append("the Scan Profile select must fill a non-shrinking, custom-painted box with ellipsis")
    base = base_styles(styles)
    if "flex-wrap: wrap" not in list_declarations(base, ".preference-row"):
        failures.append("preference rows must wrap wide controls below their copy at narrow content widths")
    preference_control = re.search(
        r"\.preference-row\s*>\s*\.field-control:has\(select[^{]*\{([^{}]*)\}", styles, re.S
    )
    if (
        not preference_control
        or "flex: 1 1 18rem" not in preference_control.group(1)
        or "max-width: min(100%, 26rem)" not in preference_control.group(1)
        or ".setting-row > .field-control:has(select" not in preference_control.group(0)
    ):
        failures.append("preference select and field controls must reserve a flex basis and wrap below copy")
    preferences_source = (ROOT / "desktop/src/pages/Preferences.tsx").read_text(encoding="utf-8")
    if "preferences-category-select" in styles or "preferences-category-select" in preferences_source:
        failures.append(
            "Preferences must keep its wrapped category tabs visible at every width; no compact category dropdown"
        )
    nav_start = preferences_source.find('<nav className="preferences-navigation"')
    nav_end = preferences_source.find("</nav>", nav_start) if nav_start >= 0 else -1
    if nav_start < 0 or nav_end < 0:
        failures.append("Preferences must keep the .preferences-navigation category tab strip")
    elif re.search(r"<select\b", preferences_source[nav_start:nav_end]):
        failures.append(
            "Preferences category navigation must render wrapped tabs, not a dropdown"
        )
    hidden_groups = [
        rule
        for width in ("max-width: 900px", "max-width: 720px")
        for body in media_bodies(styles, width)
        for rule in rules(body, ".preferences-navigation .preferences-group")
    ]
    if any("display: none" in block for block in hidden_groups):
        failures.append(
            "Preferences category groups must stay visible instead of being hidden by a responsive breakpoint"
        )
    nav_base = base_styles(styles)
    if not any(
        "display: flex" in block and "flex-wrap: wrap" in block
        for block in rules(nav_base, ".preferences-navigation")
    ):
        failures.append("Preferences category navigation must remain a wrapped flexible strip at every width")
    if "flex-wrap: wrap" not in declarations(styles, ".result-threat-row"):
        failures.append("result threat rows must wrap their actions below the threat copy before the name is crushed")
    overview_list = rules(styles, ".overview-latest .summary-list")
    if not any("grid-template-columns: minmax(0, 1fr)" in block for block in overview_list):
        failures.append("latest scan threats must be one vertical wrapped list, not the two-column summary grid")
    for row_selector in (".config-path-row", ".integration-row"):
        if "flex-wrap: wrap" not in list_declarations(base, row_selector):
            failures.append(f"{row_selector} must wrap its actions below a long path at narrow content widths")
    two_col = [
        rule
        for body in media_bodies(styles, "min-width: 740px")
        for rule in rules(body, ".scan-actions")
    ]
    if not any("repeat(2, minmax(0, 1fr))" in block for block in two_col):
        failures.append(
            "two-column scan actions must start at 740px, not inside the 721-739px sidebar sliver where labels clip"
        )
    compact_header = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".app-shell:not(.preferences-shell) .header-actions .header-action-label-scan")
    ]
    if not any("display: none" in block for block in compact_header):
        failures.append("compact header must collapse the folder label to its icon at 600px or narrower")
    compact_actions = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".app-shell:not(.preferences-shell) .header-actions")
    ]
    if not any("flex-wrap: nowrap" in block and "min-width: 0" in block for block in compact_actions):
        failures.append("compact header actions must stay on one non-wrapping row at 600px or narrower")
    short_header = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".app-shell:not(.preferences-shell) .header-actions .header-action-label-short")
    ]
    if not any(
        "display: inline" in block
        and "min-width: 0" in block
        and "overflow: hidden" in block
        and "text-overflow: ellipsis" in block
        and "white-space: nowrap" in block
        for block in short_header
    ):
        failures.append(
            "compact header must show the short Quick Scan label at 600px or narrower, ellipsized if a translation is longer"
        )
    compact_shell = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".app-shell .headerbar")
    ]
    if not any(
        "display: grid" in block
        and "grid-template-columns: minmax(0, 1fr) auto" in block
        and "gap: 4px" in block
        for block in compact_shell
    ):
        failures.append(
            "compact header must keep shell title/actions and window controls on one grid row at 600px or narrower"
        )
    compact_preferences = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".preferences-shell .header-title")
    ]
    if not any(
        "grid-column: 1" in block
        and "grid-row: 1" in block
        and "gap: 4px" in block
        and "min-width: 0" in block
        for block in compact_preferences
    ):
        failures.append(
            "compact Preferences header must keep Back/Preferences/Save in the window-controls row at 600px or narrower"
        )
    compact_preferences_buttons = [
        rule
        for body in media_bodies(styles, "max-width: 600px")
        for rule in rules(body, ".preferences-shell .header-title .button")
    ]
    if not any(
        "min-height: 32px" in block and "padding: 5px 6px" in block
        for block in compact_preferences_buttons
    ):
        failures.append(
            "compact Preferences header buttons must stay readable beside the window controls at 600px or narrower"
        )
    native_title = rules(styles, ".app-shell:not(.preferences-shell) .headerbar > .header-title")
    if not any(
        "display: block" in block
        and "overflow: hidden" in block
        and "text-overflow: ellipsis" in block
        and "white-space: nowrap" in block
        for block in native_title
    ):
        failures.append("the native-titlebar header page title must ellipsize instead of painting under the action buttons")
    mid_header = re.search(
        r"@media \(min-width: 721px\) and \(max-width: 880px\) \{\s*"
        r"\.app-shell:not\(\.preferences-shell\) \.header-actions \.header-action-label-scan \{ display: none; \}\s*\}",
        styles,
    )
    if mid_header is None:
        failures.append(
            "the folder action label must collapse to its icon at 721-880px beside the native titlebar sidebar; "
            "stopping at 820px clips the widest page titles under the DejaVu fallback font"
        )

    # 6. Narrow windows: one scrollable sidebar rail, the same one-row On this
    #    page bar, and no duplicate shell title.
    narrow = media_bodies(styles, "max-width: 720px")
    if not any(
        any("flex-direction: row" in block and "overflow-x: auto" in block for block in rules(body, ".sidebar"))
        for body in narrow
    ):
        failures.append("the narrow sidebar must be one horizontally scrollable row instead of clipped stacked strips")
    if not any(
        any("display: contents" in block for block in rules(body, ".section-index-head"))
        for body in narrow
    ):
        failures.append("the narrow On this page bar must keep .section-index-head in the same single row")
    if any(
        any("display: flex" in block for block in rules(body, ".section-index-head"))
        for body in narrow
    ):
        failures.append("the narrow On this page bar must not stack .section-index-head above the chips")
    if not any(
        any("grid-column: 2" in block and "grid-row: 1" in block for block in rules(body, ".section-index-links"))
        for body in narrow
    ):
        failures.append("the narrow On this page chips must stay in the middle lane of the single row")
    if not any(
        any("display: none" in block for block in rules(body, ".app-shell:not(.preferences-shell) .headerbar > .header-title"))
        for body in narrow
    ):
        failures.append("the narrow header must hide the duplicate shell title on non-Preferences pages")

    # 7. Guide index Start here cards: balanced 2x2, four across only with room.
    quick_grid = rules(styles, ".guide-index-quick-grid")
    if not any("repeat(2, minmax(0, 1fr))" in block for block in quick_grid):
        failures.append("the Guide index Start here grid must stay a balanced two-column grid")
    wide_quick = [
        rule
        for body in media_bodies(styles, "min-width: 1100px")
        for rule in rules(body, ".guide-index-quick-grid")
    ]
    if not any("repeat(4, minmax(0, 1fr))" in block for block in wide_quick):
        failures.append("the Guide index Start here grid no longer steps to four columns at 1100px")

    # 7b. Complete ClamAV directive forms: every advanced field is a readable
    #     card, booleans fill that card instead of shrinking inline, and the
    #     Database tool forms are inset with aligned file pickers and actions.
    advanced_grid = rules(styles, ".advanced-config-fields")
    if not any(
        "display: grid" in block and "repeat(auto-fit" in block
        for block in advanced_grid
    ):
        failures.append("advanced config fields must flow as a responsive card grid")
    advanced_card = rules(styles, ".advanced-config-field")
    if not any(
        "border: 1px solid var(--border)" in block and "padding: 9px 10px" in block
        for block in advanced_card
    ):
        failures.append("advanced config fields must be bordered, padded cards")
    advanced_switch = rules(styles, ".advanced-config-field > .preference-row.switch-control")
    if not any(
        "display: flex" in block and "width: 100%" in block and "flex-wrap: nowrap" in block
        for block in advanced_switch
    ):
        failures.append("advanced boolean rows must fill their card instead of shrinking inline")
    field_label = declarations(styles, ".field-label")
    if "flex-wrap: wrap" not in field_label or "min-width: 0" not in field_label:
        failures.append("advanced field labels must wrap their readable label and directive key")
    file_picker = rules(styles, ".file-picker")
    if not any("display: flex" in block and "flex-wrap: wrap" in block for block in file_picker):
        failures.append("Database file pickers must keep path and button on a wrapping row")
    picker_input = rules(styles, ".file-picker > input")
    if not any("flex: 1 1 12rem" in block and "min-width: 0" in block for block in picker_input):
        failures.append("Database selected-file inputs must reserve readable path width")
    form_actions = rules(styles, ".form-actions")
    if not any("align-self: end" in block and "min-height: 32px" in block for block in form_actions):
        failures.append("Database form actions must align to the control baseline")
    grouped_form = rules(styles, ".grouped-list > .form-grid")
    if not any("padding: 0 12px 12px" in block for block in grouped_form):
        failures.append("Database forms inside grouped cards must stay inset from the border")

    # 8. The restored default window and its one-time legacy migration must not
    #    silently drift back to the oversized 1084x700 default or lose the
    #    previous-default migration and maximized-state preservation.
    if "default 1084x700" in styles:
        failures.append("a stale 1084x700 default window comment remains in the stylesheet")
    if "default 900x700" not in styles:
        failures.append("the stylesheet lost its default 900x700 window note")
    if not WINDOW_STATE.exists():
        failures.append(f"{WINDOW_STATE.relative_to(ROOT)} is missing")
    else:
        window = WINDOW_STATE.read_text(encoding="utf-8")
        expected = (
            (
                "pub(crate) const DEFAULT_SIZE: (f64, f64) = (900.0, 700.0);",
                "the restored 900x700 default window is missing",
            ),
            (
                "const LEGACY_MIGRATION_MAX: (f64, f64) = (1120.0, 760.0);",
                "the legacy migration bound for former defaults (1120x760) is missing",
            ),
            (
                "const STATE_REVISION: u32 = 3;",
                "the current-state revision is not 3",
            ),
        )
        for snippet, message in expected:
            if snippet not in window:
                failures.append(message)
        marker = "if stored.revision < STATE_REVISION"
        start = window.find(marker)
        migration = window[start : start + 360] if start != -1 else ""
        for snippet, message in (
            (marker, "legacy saved states are no longer migrated by revision"),
            ("state.width <= LEGACY_MIGRATION_MAX.0", "legacy width migration must use the former-default bound"),
            ("state.height <= LEGACY_MIGRATION_MAX.1", "legacy height migration must use the former-default bound"),
            ("width: DEFAULT_SIZE.0", "legacy migration must open at the restored default width"),
            ("height: DEFAULT_SIZE.1", "legacy migration must open at the restored default height"),
            ("maximized: state.maximized", "legacy migration must preserve the maximized flag"),
        ):
            if snippet not in migration:
                failures.append(message)

    if failures:
        print("The layout no longer fits the window:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Layout OK: categories wrap, actions distribute, card pairs match, labels are tappable, section index/section selectors/scan controls, default 900x700 window and migration stay intact")
    return 0


if __name__ == "__main__":
    sys.exit(main())
