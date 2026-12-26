#!/usr/bin/env python3
"""Fail when the Scan tab buries its result, or hides its actions behind glyphs.

The Scan tab once put four 32px icon-only buttons at the very bottom, below two
reference cards, with the latest result under all of it. Nothing caught it
because nothing stated the expectation. This gate states it: inside the Files
panel the Scan overview card comes first, the action row precedes the result,
and both stay above the reference cards; the opt-in automatic VirusTotal hash
check setting lives with those post-scan reference cards instead of pushing the
result down and uses the same Automatic hash check wording, wait note, slow
warning and VirusTotal preferences shortcut as Preferences; every scan action
must carry visible text. A finished scan must also focus and scroll the Latest
scan card into view without moving it from that accepted place.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "desktop/src/pages/Scan.tsx"
PANEL = ROOT / "desktop/src/ScanProgressPanel.tsx"
STYLES = ROOT / "desktop/src/styles.css"


def main() -> int:
    failures: list[str] = []

    if not PAGE.exists():
        print(f"Scan layout: {PAGE.relative_to(ROOT)} is missing", file=sys.stderr)
        return 1
    page = PAGE.read_text(encoding="utf-8")

    # The order is what tells the reader where to look: actions, then the
    # result they produced, then the reference material.
    anchors = {
        "the action row": page.find('className="actions scan-actions"'),
        "the latest result": page.find('className="scan-result-summary grouped-list"'),
        "the reference cards": page.find('className="scan-after-grid"'),
    }
    for label, index in anchors.items():
        if index < 0:
            failures.append(f"{label} is missing from the Scan page")
    if not failures:
        positions = list(anchors.values())
        if positions != sorted(positions):
            order = sorted(anchors, key=anchors.get)
            failures.append(
                "the Scan tab must read actions, then the latest result, then the "
                f"reference cards; found {' -> '.join(order)}"
            )

    # Automatic VirusTotal hash check is a post-scan preference: it belongs with
    # the Shut Down When Done / Full System Check cards, below Latest scan, not
    # between the action row and the result it would otherwise push down.
    auto_card = page.find('className="preference-section scan-after-card scan-auto-hash-card"')
    if auto_card < 0:
        failures.append("the automatic VirusTotal hash check card is missing from the post-scan cards")
    elif not failures and not (
        anchors["the latest result"] < auto_card < anchors["the reference cards"]
    ):
        failures.append(
            "the automatic VirusTotal hash check card must sit below the Latest scan result "
            "and directly above the post-scan reference cards, not between the action row and the result"
        )
    if auto_card >= 0:
        auto_end = page.find("</section>", auto_card)
        auto_block = page[auto_card:auto_end] if auto_end >= 0 else ""
        card_markers = (
            ('className="button scan-auto-preferences"', "link to VirusTotal preferences"),
            ('onClick={() => navigate("preferences", { section: "virustotal" })}', "link to VirusTotal preferences"),
            ('_("Automatic hash check")', "label the toggle Automatic hash check, matching Preferences"),
            ("autoHashWaitNote()", "explain that every scan waits for the hash check"),
            ("autoHashTimeWarning()", "warn that automatic hash checks can take a while"),
        )
        for needle, description in card_markers:
            if needle not in auto_block:
                failures.append(f"the automatic hash check card must {description}")

    # The summary belongs directly under On this page, above the mode tabs, so
    # Files & Folders / Website URL live beneath Scan overview like the other
    # tab values, and before any transient notice or profile/target controls.
    reading = {
        "the On this page bar": page.find('<SectionIndex page="scan" />'),
        "the Scan overview card": page.find('id="scan-summary-heading"'),
        "the Scan type tab list": page.find('className="tab-list scan-mode-tabs"'),
        "the Files & Folders tab": page.find('id="scan-files-tab"'),
        "the status notice": page.find("{notice && <div"),
        "the profile section": page.find('id="scan-profile-title"'),
        "the target section": page.find('id="scan-targets-title"'),
    }
    missing_reading = [label for label, index in reading.items() if index < 0]
    if missing_reading:
        failures.append(f"missing from the Scan page: {', '.join(missing_reading)}")
    elif list(reading.values()) != sorted(reading.values()):
        order = sorted(reading, key=reading.get)
        failures.append(
            "Scan overview must sit directly under On this page, above the Files & Folders "
            "and Website URL tabs and then the status notice, profile and targets; "
            f"found {' -> '.join(order)}"
        )

    # A completed (or Quick) scan focuses and reveals Latest scan once, without
    # moving the card out of its accepted place below the action row.
    for needle, description in (
        ("export default function Scan({ active = true }", "accept the active page state"),
        ("const latestScanRef", "bind a ref to the Latest scan card"),
        ("revealedResultRef.current === result", "reveal each new result once"),
        ('ref={latestScanRef} tabIndex={-1}', "make the Latest scan card focusable"),
        ("target.focus({ preventScroll: true })", "focus the Latest scan card"),
        ('target.scrollIntoView({ block: "center" })', "scroll the Latest scan card into view"),
    ):
        if needle not in page:
            failures.append(f"Scan.tsx must {description} after a scan finishes")
    required_switches = (
        ('if (pending.start) {\n      setScanMode("files");', "profile starts"),
        ('setScanMode("files");\n      if (typeof payload?.profile_id === "string")', "opened targets"),
        ('setScanMode("files");\n      addPaths(requested);', "dropped targets"),
        ('onClick={() => setScanMode("files")}', "the Files & Folders tab"),
    )
    missing_switches = [label for needle, label in required_switches if needle not in page]
    if missing_switches:
        failures.append(
            "Scan.tsx must switch to Files & Folders for profile starts, opened targets, dropped targets, and the tab; missing "
            + ", ".join(missing_switches)
        )

    # A row of nameless glyphs is not an interface. Every action needs text.
    actions = re.search(
        r'className="actions scan-actions"(.*?)\n    </div>', page, re.S
    )
    if actions is None:
        failures.append("the action row is no longer a single block, so it cannot be checked")
    else:
        block = actions.group(1)
        buttons = re.findall(r"<button\b.*?</button>", block, re.S)
        if len(buttons) < 4:
            failures.append(
                f"the action row holds {len(buttons)} button(s); Start Scan, EICAR, "
                "Check File and Check Folder are all expected"
            )
        for button in buttons:
            # The visible name is the span after the icon; the handler may also
            # call _() for its own messages, so only the span is evidence.
            span = re.search(r"<span>\{(?:[^}]*?_\()", button)
            if span is None:
                label = re.search(r'aria-label=\{?\s*[_("]+([^")]+)', button)
                failures.append(
                    f"a scan action renders no visible text ({label.group(1) if label else 'unnamed'}); "
                    "add a <span> so the button says what it does"
                )
            if 'aria-label=' in button:
                failures.append(
                    "a scan action still relies on aria-label alone; the visible "
                    "text should carry the name"
                )

    # The row must be allowed to breathe instead of collapsing to 32px glyphs.
    if STYLES.exists():
        styles = STYLES.read_text(encoding="utf-8")
        if ".scan-action" not in styles:
            failures.append(".scan-action has no styling, so the labelled buttons are unstyled")
        else:
            rule = re.search(r"\.scan-action\s*\{(.*?)\}", styles, re.S)
            if rule and "min-height" not in rule.group(1):
                failures.append(".scan-action has no min-height, so the row can shrink below a tap target")
        if ".scan-after-grid" not in styles:
            failures.append("the reference-card grid has no styling")
    else:
        failures.append("desktop/src/styles.css is missing")

    # Live progress must stay visible and truthful: a valid approximate estimate
    # keeps a determinate bar with an adjustment note, while unknown or exceeded
    # estimates use an animated class instead of a blank platform progress bar.
    if not PANEL.exists():
        failures.append("desktop/src/ScanProgressPanel.tsx is missing")
    else:
        panel = PANEL.read_text(encoding="utf-8")
        for needle, description in (
            ('progress-indeterminate', "mark unknown/exceeded progress with the animated indeterminate class"),
            ('"File estimate is approximate; progress may adjust as scanning continues."', "explain that a valid approximate estimate may adjust"),
            ('"File estimate is approximate; progress is indeterminate."', "keep the indeterminate explanation for unknown estimates"),
            ('estimateIndeterminate || computedPercent === null', "keep valid approximate estimates determinate"),
            ('role="progressbar"', "expose the custom progress bar to assistive technology"),
            ('className="progress-fill"', "render a transform-driven determinate fill"),
            ('className="progress-segment"', "render a transform-driven indeterminate segment"),
            ('aria-valuenow={scanPercent}', "announce the determinate progress value"),
            ('scaleX(${scanPercent / 100})', "drive the determinate fill with a compositor transform"),
        ):
            if needle not in panel:
                failures.append(f"ScanProgressPanel must {description}")
    if STYLES.exists():
        styles = STYLES.read_text(encoding="utf-8")
        if ".progress.progress-indeterminate" not in styles:
            failures.append("styles.css must style the indeterminate progress bar")
        fill_rule = re.search(r"\.progress-fill\s*\{([^}]*)\}", styles, re.S)
        if fill_rule is None or not re.search(r"transition:\s*transform\b", fill_rule.group(1)):
            failures.append("styles.css must ease the determinate progress fill with a transform transition")
        if not re.search(r"\.progress-segment\s*\{([^}]*)\}", styles, re.S):
            failures.append("styles.css must style the indeterminate progress segment")
        if not re.search(r"animation:\s*progress-indeterminate\b", styles):
            failures.append("styles.css must animate the indeterminate progress bar")
        if not re.search(r"@keyframes\s+progress-indeterminate\s*\{[^}]*transform:", styles, re.S):
            failures.append("styles.css must animate the indeterminate progress bar")
        reduced = re.search(r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{(.*)\}", styles, re.S)
        if reduced is None or ".progress.progress-indeterminate" not in reduced.group(1) or ".progress-segment" not in reduced.group(1) or "animation: none" not in reduced.group(1):
            failures.append("styles.css must preserve a reduced-motion progress state")
    else:
        failures.append("desktop/src/styles.css is missing")

    if failures:
        print("Scan tab layout is out of step with what the page should read like:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("Scan layout OK: overview above tabs, actions, result focus/reveal, auto-hash setting with post-scan cards; every action is labelled")
    return 0


if __name__ == "__main__":
    sys.exit(main())
