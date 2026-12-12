#!/usr/bin/env python3
"""Prove the desktop app and the website share one palette.

The complaint that started this was "site is green and green, app is green
and green with some pink accents" and later "site and app ui and color is
diff". They were different: the app uses bright sage (#7ce38b) with dark
text as its accent on the dark shell, while the site kept forest green
(#157f3d) with white text on the same dark shell. Eyeballing that across two
build systems does not hold, so this check parses both stylesheets and fails
on any divergence.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "desktop/src/styles.css"
SITE = ROOT / "website/src/styles/global.css"


def app_palettes(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Return (light, dark) custom properties for the app.

    The app resolves `system` to an explicit `data-theme`, so the dark palette
    is a selector, not a media query. Read only that block: later High
    Contrast and Sepia blocks redefine the same names.
    """
    dark_selector = ':root[data-theme="dark"]'
    if dark_selector not in text:
        raise SystemExit("app stylesheet has no dark palette block")
    light = first_block(text, ":root")
    dark = first_block(text, dark_selector)

    def collect(chunk: str) -> dict[str, str]:
        return {
            name: value.lower()
            for name, value in re.findall(r"(--[a-z-]+):\s*(#[0-9a-fA-F]{6})", chunk)
        }

    return collect(light), collect(dark)


def first_block(text: str, selector: str) -> str:
    """Return the body of the first `selector { ... }` block."""
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    if not match:
        raise SystemExit("missing selector in stylesheet: " + selector)
    return match.group(1)


def site_tokens(text: str) -> dict[str, str]:
    """Merge @theme (colour names) with the default :root block (CTA trio).

    Later html.light overrides must not win here, so only the first :root is
    read rather than the whole file.
    """
    tokens: dict[str, str] = {}
    for name, value in re.findall(r"(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", first_block(text, "@theme")):
        tokens[name] = value.lower()
    # Every `:root` block, in source order; `html.light` is a separate selector
    # and is checked on its own further down.
    for block in re.finditer(r":root\s*\{([^}]*)\}", text):
        for name, value in re.findall(r"(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", block.group(1)):
            tokens[name] = value.lower()
    return tokens


def main() -> int:
    light, dark = app_palettes(APP.read_text(encoding="utf-8"))
    site = site_tokens(SITE.read_text(encoding="utf-8"))

    expected = {
        "site dark CTA background  <-> app dark accent":       (site.get("--cta-bg"), dark.get("--accent")),
        "site dark CTA hover       <-> app dark accent-hover": (site.get("--cta-bg-hover"), dark.get("--accent-hover")),
        "site dark CTA text        <-> app dark accent-fg":    (site.get("--cta-fg"), dark.get("--accent-fg")),
        "site forest               <-> app light accent":      (site.get("--color-guard-forest"), light.get("--accent")),
        "site forest-deep          <-> app light accent-hover":(site.get("--color-guard-forest-deep"), light.get("--accent-hover")),
        "site sage                 <-> app dark accent":       (site.get("--color-guard-sage"), dark.get("--accent")),
        "site amber                <-> app warning":           (site.get("--color-guard-amber"), dark.get("--warning")),
    }

    problems = []
    for label, (site_value, app_value) in expected.items():
        if site_value is None or app_value is None:
            problems.append(label + ": missing token (" + str(site_value) + " vs " + str(app_value) + ")")
        elif site_value != app_value:
            problems.append(label + ": " + site_value + " != " + app_value)

    # The protection-state tokens describe states the app renders, so each one
    # must equal the app value it mirrors in the same colour scheme.
    status_tokens = {
        "--status-ok": "--success",
        "--status-caution": "--warning",
        "--status-danger": "--danger",
        "--status-unknown": "--muted",
        "--status-ok-bg": "--ok-bg",
        "--status-caution-bg": "--warn-bg",
        "--status-danger-bg": "--error-bg",
    }
    for token, app_name in status_tokens.items():
        site_value = site.get(token)
        app_value = dark.get(app_name)
        if site_value is None or app_value is None:
            problems.append("site dark " + token + " <-> app dark " + app_name + ": missing token (" + str(site_value) + " vs " + str(app_value) + ")")
        elif site_value != app_value:
            problems.append("site dark " + token + " <-> app dark " + app_name + ": " + site_value + " != " + app_value)

    # The light-mode CTA block must exist and agree with the app light accent.
    site_text = SITE.read_text(encoding="utf-8")
    if "html.light" not in site_text:
        problems.append("website has no html.light CTA block")
    else:
        block = dict(re.findall(r"(--[a-z-]+):\s*(#[0-9a-fA-F]{6})", first_block(site_text, "html.light")))
        light_pairs = [
            ("--cta-bg", "--accent"),
            ("--cta-bg-hover", "--accent-hover"),
            ("--cta-fg", "--accent-fg"),
            # The dark-mode sage and amber used to survive into light mode, so the
            # site painted #7ce38b text and #f4b740 marks on white while the app
            # used forest and deep amber. These must equal the app light values.
            ("--color-guard-sage", "--accent"),
            ("--color-guard-sage-pale", "--fg"),
            ("--color-guard-amber", "--warning"),
        ] + [(token, app_name) for token, app_name in status_tokens.items()]
        for token, app_name in light_pairs:
            got = block.get(token, "").lower()
            want = light.get(app_name, "")
            if got != want:
                problems.append("site light " + token + " " + (got or "missing") + " != app light " + app_name + " " + want)

    if problems:
        print("App and site palettes disagree:", file=sys.stderr)
        for problem in problems:
            print("  - " + problem, file=sys.stderr)
        return 1

    print("Palette parity OK: app and site share accent, foreground, warning, danger and every protection-state token")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
