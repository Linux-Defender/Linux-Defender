#!/usr/bin/env python3
"""Guard the site fixes found by the production-preview Lighthouse audit.

The regressions guarded here:

  * Starlight's search button shows "Search documentation Ctrl K" but ships a
    static aria-label of only "Search documentation". On every navigation the
    head script must realign the accessible name with the visible label, and
    hide the keyboard badge from assistive technology.
  * The light-header hover utilities are overridden by the blanket light-mode
    rules, so scoped hover colors must stay present or the nav becomes hard to
    read on light backgrounds.
  * Light mode must not repaint the intentionally-dark terminal/preview with
    dark ink. Both the sage and the amber token need their dark-surface colour
    there; deep-amber on the dark terminal measured only 3.14:1. Small secondary
    text and FAQ number bubbles must keep AA contrast too. These were found by
    light-mode Lighthouse runs and a browser contrast sweep.
  * Accent tints written as Tailwind opacity utilities (text-guard-sage/80)
    resolve to color-mix, so the plain attribute override never matched them and
    the blog header links measured 4.48:1 and the protection-state copy 3.4:1 in
    light mode. The per-step overrides in global.css and the Starlight header
    rules must stay, and giscus must map by "specific" so a first page view does
    not ask the API for a discussion that cannot exist yet.

A duplicate copy in Base.astro is rejected too: the head script already runs
on every page, and a second copy is dead code that drifts independently.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []
    config = root / "website/astro.config.mjs"
    css = root / "website/src/styles/global.css"
    base = root / "website/src/layouts/Base.astro"

    if not config.exists():
        failures.append("website/astro.config.mjs is missing")
    else:
        text = config.read_text(encoding="utf-8")
        for marker in (
            'tag: "script"',
            'button[data-open-modal]',
            "astro:page-load",
            "kbd",
            "aria-hidden",
        ):
            if marker not in text:
                failures.append(f"Starlight head lost search-label fix ({marker})")
        if "b.setAttribute('aria-label'" in text or "b.setAttribute(\"aria-label\"" in text:
            failures.append(
                "search-label script must preserve Starlight's aria-label, not overwrite it from textContent"
            )

    if not css.exists():
        failures.append("website/src/styles/global.css is missing")
    else:
        text = css.read_text(encoding="utf-8")
        for marker in (
            'html.light header.sticky [class~="hover:text-white"]:hover',
            'html.light header.sticky #theme-toggle:hover',
            'html.light .term [class~="text-guard-sage"]',
            'html.light .product-preview [class~="text-guard-sage"]',
            'html.light .term [class~="text-guard-amber"]',
            'html.light .product-preview [class~="text-guard-amber"]',
            'text-white/50"] { color: rgba(20, 32, 26, 0.72); }',
            'text-white/45"] { color: rgba(20, 32, 26, 0.72); }',
            'text-white/40"] { color: rgba(20, 32, 26, 0.70); }',
            'html.light footer a:hover,',
            'color: #116932;',
            # Found by bun run a11y on 2026-12-09: Tailwind 4 writes these
            # tints as color-mix, so attribute selectors that ignore the
            # opacity modifier left the blog header links at 4.48:1 and the
            # protection-state copy at 3.4:1 in light mode.
            'html.light [class~="text-guard-sage/80"]',
            'html.dark [class~="text-guard-sage/80"]',
        ):
            if marker not in text:
                failures.append(f"light-header hover rule lost ({marker})")

    starlight = root / "website/src/styles/starlight.css"
    if not starlight.exists():
        failures.append("website/src/styles/starlight.css is missing")
    else:
        text = starlight.read_text(encoding="utf-8")
        for marker in (
            ':root[data-theme="light"] .sl-blog-header-link,',
            ':root[data-theme="light"] [data-close-modal] {',
        ):
            if marker not in text:
                failures.append(f"Starlight light header contrast rule lost ({marker})")

        # A phone header must wrap the docs title instead of clipping it.
        # Starlight gives .title-wrapper `overflow: clip`, so a nowrap title
        # silently loses its last letters ("Linux Defender Documentatio") and
        # the search button still takes its space. Measured at 390x844.
        small = re.search(r"@media \(max-width: 30rem\) \{(.*?)\n\}", text, re.S)
        if not small:
            failures.append("the phone-width docs header rule is gone")
        else:
            body = small.group(1)
            for marker in (
                ".title-wrapper",
                "overflow: visible",
                ".site-title",
                "white-space: normal",
            ):
                if marker not in body:
                    failures.append(f"phone-width docs header lost {marker}")

    comments = root / "website/src/components/Comments.astro"
    if comments.exists():
        text = comments.read_text(encoding="utf-8")
        if 'mapping="pathname"' in text:
            failures.append(
                "giscus must not map by pathname: the first page view asks the API for a "
                "discussion that cannot exist yet and logs a 404"
            )
        if 'mapping="specific"' not in text:
            failures.append("giscus lost its specific mapping (term + comment marker)")

    if base.exists():
        base_text = base.read_text(encoding="utf-8")
        if "global.css" not in base_text:
            failures.append("landing page no longer loads global.css")
        if "syncSearchLabel" in base_text:
            failures.append("Base.astro duplicates the Starlight search-label script")

    return failures


def check_accessibility_wiring(root: Path = ROOT) -> list[str]:
    """Fail closed when the axe suites, Lighthouse budgets, or adapter docs drift."""
    failures: list[str] = []
    required = [
        "scripts/axe-support.mjs",
        "website/lighthouserc.cjs",
        "website/scripts/axe.mjs",
        "website/scripts/lighthouse.mjs",
        "website/scripts/axe-exemptions.json",
        "website/public/scrollable-regions.js",
        "desktop/vite.a11y.config.ts",
        "desktop/a11y/axe.mjs",
        "desktop/a11y/flows.mjs",
        "desktop/a11y/README.md",
        "desktop/a11y/axe-exemptions.json",
        "desktop/a11y/index.html",
        "desktop/a11y/main.ts",
        "desktop/a11y/mock-ipc.ts",
        "desktop/a11y/package.json",
        ".github/workflows/a11y-desktop.yml",
    ]
    for rel in required:
        if not (root / rel).exists():
            failures.append(f"missing accessibility file: {rel}")

    support = read(root, "scripts/axe-support.mjs")
    for token in ("AXE_TAGS", "wcag22aa", "serveStatic", "applyExemptions", "validateExemptions"):
        if token not in support:
            failures.append(f"scripts/axe-support.mjs lost {token}")

    for rel in ("website/scripts/axe.mjs", "desktop/a11y/axe.mjs"):
        text = read(root, rel)
        if "../../scripts/axe-support.mjs" not in text or "AXE_TAGS" not in text:
            failures.append(f"{rel} does not run the shared WCAG 2.2 rule set")
        if "process.exit(1)" not in text:
            failures.append(f"{rel} no longer fails the build on violations")
        if "\"light\"" not in text or "\"dark\"" not in text:
            failures.append(f"{rel} no longer checks both themes")
        exemptions_path = root / rel.replace("axe.mjs", "axe-exemptions.json")
        try:
            exemptions = json.loads(exemptions_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            failures.append(f"{exemptions_path.relative_to(root)} is unreadable: {error}")
            continue
        if not isinstance(exemptions, list):
            failures.append(f"{exemptions_path.relative_to(root)} exemptions are not a list")
            continue
        for entry in exemptions:
            if not entry.get("rule") or len(str(entry.get("reason", "")).strip()) < 10:
                failures.append(f"{exemptions_path.relative_to(root)} has an exemption without a rule and reason: {entry}")

    config = read(root, "website/lighthouserc.cjs")
    for needle in (
        "categories:performance", "categories:accessibility",
        "categories:best-practices", "categories:seo",
        "minScore: 0.9", "minScore: 0.95",
        "resource-summary:total:size", "LHCI_ORIGIN",
    ):
        if needle not in config:
            failures.append(f"website/lighthouserc.cjs lost {needle}")
    if config.count("minScore: 0.95") < 3:
        failures.append("website/lighthouserc.cjs no longer asserts all three 0.95 categories")
    # The blog carries giscus and Mermaid; every other page stays under 100 KiB.
    # matchingUrlPattern belongs to an assert block, and two script keys in one
    # object literal would silently keep only the last one (the
    # CodeQL js/overwritten-property alert), so the matrix is the contract.
    for needle in ("assertMatrix", "matchingUrlPattern"):
        if needle not in config:
            failures.append(f"website/lighthouserc.cjs lost {needle}")
    if config.count('"resource-summary:script:size": [') != 2:
        failures.append(
            "website/lighthouserc.cjs must budget scripts once per matrix entry "
            "(two script keys in one object drop the first budget)"
        )
    for budget in ('"resource-summary:script:size": ["error", { maxNumericValue: 100 * 1024 }]',
                   '"resource-summary:script:size": ["error", { maxNumericValue: 200 * 1024 }]'):
        if budget not in config:
            failures.append(f"website/lighthouserc.cjs lost the script budget {budget}")
    for pattern in (r'".*\/blog\/.+$"', r'"^(?!.*\/blog\/).*$"'):
        if pattern not in config:
            failures.append(f"website/lighthouserc.cjs lost the matrix pattern {pattern}")

    website_workflow = read(root, ".github/workflows/website.yml")
    for needle in ("bun run a11y", "bun run lighthouse", "CHROME_PATH"):
        if needle not in website_workflow:
            failures.append(f".github/workflows/website.yml lost: {needle}")
    desktop_workflow = read(root, ".github/workflows/a11y-desktop.yml")
    for needle in ("desktop/a11y", "bun run a11y", "bun run flows", "playwright install", "branches: [main]"):
        if needle not in desktop_workflow:
            failures.append(f".github/workflows/a11y-desktop.yml lost: {needle}")
    if "a11y-desktop.yml/badge.svg" not in read(root, "README.md"):
        failures.append("README.md has no Desktop Accessibility badge")
    if "a11y-desktop.yml" not in read(root, "docs/documentation/WATCHERS.md"):
        failures.append("docs/documentation/WATCHERS.md does not list a11y-desktop.yml")

    statement = read(root, "ACCESSIBILITY.md")
    if not statement:
        failures.append("missing root ACCESSIBILITY.md accessibility statement")
    else:
        for needle in (
            "Linux Defender",
            "WCAG 2.2",
            "desktop/a11y",
            "website/",
            ".github/workflows/a11y-desktop.yml",
            ".github/workflows/website.yml",
            "desktop/a11y/axe-exemptions.json",
            "website/scripts/axe-exemptions.json",
            "desktop/a11y/README.md",
            "website/README.md",
            "SECURITY.md",
            "docs/translations/README.md",
            "website/src/content/docs/docs/contributing/translating.md",
            "issues/new?template=bug_report.yml",
            "WebKitGTK",
            "Chromium",
        ):
            if needle not in statement:
                failures.append(f"ACCESSIBILITY.md lost its audited claim or link: {needle}")
        for forbidden in ("ClamUI", "clamui" + ".com", "linx." + "systems"):
            if forbidden in statement:
                failures.append(f"ACCESSIBILITY.md contains upstream-only text: {forbidden}")
    for rel in (
        "README.md",
        "docs/README.md",
        "CONTRIBUTING.md",
        "website/README.md",
        "website/src/content/docs/docs/contributing/development.md",
    ):
        if "ACCESSIBILITY.md" not in read(root, rel):
            failures.append(f"{rel} does not link the root ACCESSIBILITY.md statement")

    astro = read(root, "website/astro.config.mjs")
    # The site is served from the /Linux-Defender base. Matching the file name
    # alone let a root-relative "/scrollable-regions.js" ship, which 404s on
    # every deployed page (found on 2026-12-06 in the giscus check). The whole
    # URL must carry the base.
    if 'src: "/Linux-Defender/scrollable-regions.js"' not in astro:
        failures.append(
            "website/astro.config.mjs must load /Linux-Defender/scrollable-regions.js "
            "(with the site base, not root-relative)"
        )
    regions = read(root, "website/public/scrollable-regions.js")
    for token in ("tabindex", "role", "region"):
        if token not in regions:
            failures.append(f"website/public/scrollable-regions.js lost {token}")

    try:
        package = json.loads(read(root, "desktop/a11y/package.json") or "{}")
    except ValueError as error:
        failures.append(f"desktop/a11y/package.json is not valid JSON: {error}")
        package = {}
    if package.get("name") != "linux-defender-a11y":
        failures.append("desktop/a11y/package.json is not the isolated Linux Defender harness")
    mock = read(root, "desktop/a11y/mock-ipc.ts")
    for needle in ("startup_state", "\"request\"", "\"logs.statistics\"", "\"scanner.scan\"", "__mockOverrides", "__ipcCalls"):
        if needle not in mock:
            failures.append(f"desktop/a11y/mock-ipc.ts lost mocked operation {needle}")
    if "../src/main" not in read(root, "desktop/a11y/main.ts"):
        failures.append("desktop/a11y/main.ts no longer boots the real frontend")
    if "linux-defender" not in mock:
        failures.append("desktop/a11y/mock-ipc.ts uses a foreign product path")

    scripts = read(root, "docs/documentation/SCRIPTS.md")
    for rel in ("scripts/axe-support.mjs", "website/scripts/axe.mjs",
                "website/scripts/lighthouse.mjs", "desktop/a11y/axe.mjs",
                "desktop/a11y/flows.mjs", "desktop/a11y/README.md"):
        if rel not in scripts:
            failures.append(f"docs/documentation/SCRIPTS.md does not describe {rel}")

    return failures


def read(root: Path, rel: str) -> str:
    path = root / rel
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def main() -> int:
    failures = check()
    failures.extend(check_accessibility_wiring())
    if failures:
        print("Website accessibility contract failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    print("Website a11y OK: search label, light-header hover, and accessibility wiring guarded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
