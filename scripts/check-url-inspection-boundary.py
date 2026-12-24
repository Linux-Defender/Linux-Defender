#!/usr/bin/env python3
"""Guard automatic best-available Website URL inspection.

One URL and one confirmation must run every configured service, degrade to the
available service with a clear Partial verdict and inline key guidance when a
key is missing, keep manual single-provider selection only in the advanced
disclosure, and never weaken the conservative combined verdict or consent
boundary. Docs and MDX mirrors must describe the automatic behavior, not the
retired manual "Both services" default.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_DOC_PHRASES = (
    "**Both services** is the default",
    "**Both services** mode by default",
    "or choose one service explicitly",
    "or select one provider explicitly",
)


def read(root: Path, rel: str, failures: list[str]) -> str:
    path = root / rel
    if not path.exists():
        failures.append(f"{rel} is missing")
        return ""
    return path.read_text(encoding="utf-8")


def require_markers(text: str, markers: tuple[str, ...], label: str, failures: list[str]) -> None:
    for marker in markers:
        if marker not in text:
            failures.append(f"{label} is missing {marker!r}")


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []

    helper = read(root, "desktop/src/urlInspection.ts", failures)
    require_markers(
        helper,
        (
            'export type InspectionMode = "auto" | UrlProvider;',
            "export function modeProviders(",
            "export function activeProviders(",
            "export function missingProviders(",
            "export function combinedVerdict(",
            'return mode === "auto" ? ["urlscan", "virustotal"] : [mode];',
            "targets.filter((service) => availability[service] === true)",
            "return modeProviders(mode).filter((service) => availability[service] !== true);",
            'if (providers.length === 0) return "unavailable";',
            'return urlscan ? "partial" : "unavailable";',
            'if (virustotal.status === "detected") return "detected";',
            'if (virustotal.status === "pending") return "pending";',
            'if (virustotal.status !== "clean") return "partial";',
            'if (providers.includes("urlscan") && !urlscan) return "partial";',
        ),
        "URL inspection helper",
        failures,
    )

    page = read(root, "desktop/src/pages/Urlscan.tsx", failures)
    require_markers(
        page,
        (
            'const [mode, setMode] = useState<InspectionMode>("auto");',
            "const modeTargets = modeProviders(mode);",
            "const submittedTargets = activeProviders(mode, availability);",
            "const missingTargets = missingProviders(mode, availability);",
            "const targets = activeProviders(mode, availability);",
            "Promise.allSettled(targets.map",
            "openKeyEntry",
            '"Add urlscan API key"',
            '"Add VirusTotal API key"',
            '"Combined assessment — Partial"',
            '"Advanced: choose one service"',
            "url-advanced",
            "url-service-readiness",
            "urlscan.io will be skipped because its API key is not configured; the result will be partial.",
            "VirusTotal will be skipped because its API key is not configured; the result will be partial.",
        ),
        "URL inspection page",
        failures,
    )
    advanced = page.find('className="preference-section form-section url-advanced"')
    provider_group = page.find('aria-label={_("URL scan service")}')
    if advanced < 0 or provider_group < 0 or advanced >= provider_group:
        failures.append("provider choice must stay inside the collapsed advanced disclosure")
    if page.count('aria-label={_("URL scan service")}') != 1:
        failures.append("provider choice must appear once, inside the advanced disclosure")

    flows = read(root, "desktop/a11y/flows.mjs", failures)
    require_markers(
        flows,
        (
            "automatic mode submits both services once",
            "automatic mode runs the configured service, marks the result partial",
            "automatic mode with no configured keys",
            "advanced single-service choice stays available but opt-in",
            "advanced explicit missing-key guidance still follows saved settings",
            "Combined assessment — Partial",
        ),
        "URL inspection Playwright flows",
        failures,
    )
    unit = read(root, "desktop/tests/urlInspection.test.ts", failures)
    require_markers(
        unit,
        (
            "missingProviders",
            "automatic mode targets both services and filters by configured keys",
            "an automatic check with one missing key is partial even when VirusTotal is clean",
        ),
        "URL inspection unit tests",
        failures,
    )

    docs = {
        "website/src/content/docs/docs/guides/scanning.md": (
            "best available services automatically",
            "marked **Partial**",
            "inline **Add … API key** action",
            "Advanced: choose one service",
        ),
        "website/src/content/docs/docs/guides/settings.md": (
            "automatically with both VirusTotal and urlscan",
            "marked **Partial**",
            "Add … API key",
            "Advanced: choose one service",
        ),
        "website/mdx-reference/guides_settings.mdx": (
            "automatically with both VirusTotal and urlscan",
            "marked **Partial**",
            "Add … API key",
            "Advanced: choose one service",
        ),
        "website/src/content/docs/docs/guides/faq.md": (
            "automatically checks the URL with both VirusTotal and urlscan",
            "marked **Partial**",
            "Advanced: choose one service",
        ),
        "website/mdx-reference/guides_faq.mdx": (
            "automatically checks the URL with both VirusTotal and urlscan",
            "marked **Partial**",
            "Advanced: choose one service",
        ),
    }
    for rel, markers in docs.items():
        text = read(root, rel, failures)
        require_markers(text, markers, f"URL inspection docs {rel}", failures)
        for phrase in FORBIDDEN_DOC_PHRASES:
            if phrase in text:
                failures.append(f"{rel} still carries stale manual-provider wording {phrase!r}")

    inventory = read(root, "docs/UI-INVENTORY.md", failures)
    require_markers(
        inventory,
        ("Automatic best-available Website URL inspection", "inline add-key guidance", "optional Advanced"),
        "UI inventory",
        failures,
    )
    if "Combined both-services Website URL inspection" in inventory:
        failures.append("UI inventory still describes the retired manual both-services default")

    parity = read(root, "docs/clamui-fork/PARITY-MATRIX.md", failures)
    require_markers(
        parity,
        (
            "best available, one confirmation",
            "optional **Advanced: choose one service**",
            "partial missing-key guidance",
        ),
        "parity matrix",
        failures,
    )
    return failures


def main() -> int:
    failures = check()
    if failures:
        print("URL inspection boundary failures:", flush=True)
        for failure in failures:
            print(f"  {failure}")
        return 1
    print("URL inspection boundary OK: automatic best-available flow guarded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
