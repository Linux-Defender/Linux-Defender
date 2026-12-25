#!/usr/bin/env python3
"""Guard automatic best-available Website URL inspection and shared provider-key guidance.

One URL and one confirmation must run every configured service, degrade to the
available service with a clear Partial verdict and inline key guidance when a
key is missing, warn when a keyring is locked or unavailable or a service fails
while the other service still runs, hold back stale combined assessments during
a busy run, show one detailed result card per service with its status, details
and direct open-result button inside the combined assessment, keep manual
single-provider selection only in the advanced disclosure, keep raw Error:
prefixes out of service errors, and never weaken the conservative combined
verdict or consent boundary. VirusTotal and urlscan.io key panels must share one
source of guidance/validation text so their descriptions cannot drift apart
again.
Every URL and VirusTotal result must carry its SHA-256 identity, duration,
copy/open actions and slow-check warning; URL submissions must log URL-typed
entries (`urlscan.io`/`URLSCAN LOG` and VirusTotal URL) without storing raw URLs,
and the CLI must accept the urlscan history filter. File/folder VirusTotal
results and automatic hash rows must expose their hashes, durations, copy actions
and report links. Docs and MDX mirrors must describe the automatic behavior, not
the retired manual "Both services" default, and must state both key formats
consistently.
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

KEY_FORBIDDEN_PHRASES = (
    '_("Exactly 64 hexadecimal characters.")',
    '_("Paste the API key from your urlscan.io account settings.")',
    '_("Get a free API key")',
    '_("VirusTotal API keys must be exactly 64 hexadecimal characters")',
    '_("The urlscan API key cannot contain spaces.")',
    '_("API key must contain exactly 64 hexadecimal characters")',
    '_("API keys are stored in the operating system keyring when available and are never sent to the interface. Manage them here or in Preferences.")',
    '_("System keyring is locked")',
    '_("System keyring is unavailable")',
    "isVirusTotalKey",
)
KEY_FORMAT = (
    "VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys "
    "must be at least 16 characters with no spaces"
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
            "export function urlInspectionTimeWarning(",
            "URL checks can take a while — especially VirusTotal analysis and urlscan processing.",
            "never a clean result",
            "sha256: string",
            "duration: number",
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
            "combined-assessment-summary",
            "combined-result-grid",
            '"combined-result-card"',
            '"Submission accepted"',
            '"Visibility: {visibility}"',
            '"{detections} of {total} URL engines reported suspicious or malicious"',
            '"Open urlscan result"',
            '"Open VirusTotal analysis"',
            "function virusTotalResultTitle(",
            "function visibilityLabel(",
            "errorMessage(outcome.reason)",
            "urlscan.io will be skipped because its API key is not configured; the result will be partial.",
            "VirusTotal will be skipped because its API key is not configured; the result will be partial.",
            "function isBlockedKeyStatus(",
            "function skippedProviderNotice(",
            "providerKeyStatusDetail(serviceStatus)",
            "hasSubmissionOutcome",
            "attempted && !busy && hasSubmissionOutcome",
            "missingTargets.map((service) => {",
            "skippedProviderNotice(service, status)",
            'placeholder="https://example.org/" disabled={busy}',
            '<select value={visibility} disabled={busy} onChange=',
            'disabled={busy} aria-pressed={mode === "auto"}',
            'disabled={busy} aria-pressed={mode === "urlscan"}',
            'disabled={busy} aria-pressed={mode === "virustotal"}',
            'disabled={busy} onClick={() => void refreshKeys()}',
            'disabled={busy} onClick={() => openKeyEntry(service)}',
            "urlInspectionTimeWarning()",
            "function inspectionDuration(",
            "const copyHash =",
            "copyText(hash)",
            '"URL SHA-256"',
            '"Duration"',
            '"Copy Hash"',
            "result.sha256",
            "result.duration",
        ),
        "URL inspection page",
        failures,
    )
    if page.count('className="combined-result-card"') != 2:
        failures.append("both URL service results must render through combined-result-card elements")
    if "String(outcome.reason)" in page:
        failures.append("URL service errors must use errorMessage() instead of raw String() prefixes")
    if "attempted && (urlscanResult || virusTotalResult || Object.keys(serviceErrors).length > 0 || missingTargets.length > 0)" in page:
        failures.append("stale combined assessment can render before the configured URL service finishes")
    if page.count("disabled={busy}") < 8:
        failures.append("URL inspection inputs, mode controls and key refresh must stay disabled while submitting")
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
            'describe("urlscan.io key"',
            "inline account setup shows shared storage and format guidance for both providers",
            "automatic mode with only urlscan configured runs urlscan alone and warns about VirusTotal",
            "automatic mode keeps a clean VirusTotal result partial when urlscan fails",
            "automatic mode shows a VirusTotal failure beside the urlscan result",
            "automatic mode waits for the configured service and cancels only that job",
            "a locked or unavailable keyring is named while the other service still runs",
            "automatic mode names an unavailable keyring when no service is usable",
            "advanced locked-key guidance names the keyring instead of asking for a key",
            "advanced explicit urlscan check submits only urlscan and opens its result",
            "advanced missing VirusTotal guidance still follows saved settings",
            "adding a missing API key upgrades the next automatic check to both services",
            "URL checks can take a while — especially VirusTotal analysis and urlscan processing.",
            "URL SHA-256: 8198d1bac40a1033653a78e48800cefc9e6b974ff075c66e5548b5c1e145a2b0",
            "Copy Hash",
            "Duration: 0\\.8 s",
            'app.calls("copy_text")',
            'app.calls("open_external")',
            "manual VirusTotal file scan shows hash, duration, copy action, report link and slow warning",
            "manual VirusTotal folder scan shows per-file hash, duration, copy action, report link and slow warning",
            "Automatic VirusTotal hash checks can take a while",
            "VirusTotal file lookups and uploads can take a while",
            "Folder checks send files one at a time and can take a while",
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
            "every provider and failure combination stays conservative",
            "URL slow-check guidance mentions both services and never treats pending as clean",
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
            "one detailed card per service",
            "Open urlscan result",
            "Open VirusTotal analysis",
            "locked or unavailable keyring",
            "URL SHA-256",
            "Copy Hash",
            "Duration",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
        "website/src/content/docs/docs/guides/settings.md": (
            "automatically with both VirusTotal and urlscan",
            "marked **Partial**",
            "Add … API key",
            "Advanced: choose one service",
            "one detailed card per service",
            "Open urlscan result",
            "Open VirusTotal analysis",
            "locked or unavailable keyring",
            "URL SHA-256",
            "Copy Hash",
            "Duration",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
        "website/mdx-reference/guides_settings.mdx": (
            "automatically with both VirusTotal and urlscan",
            "marked **Partial**",
            "Add … API key",
            "Advanced: choose one service",
            "one detailed card per service",
            "Open urlscan result",
            "Open VirusTotal analysis",
            "locked or unavailable keyring",
            "URL SHA-256",
            "Copy Hash",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
        "website/src/content/docs/docs/guides/faq.md": (
            "automatically checks the URL with both VirusTotal and urlscan",
            "marked **Partial**",
            "Advanced: choose one service",
            "one detailed card per service",
            "open-report button",
            "locked or unavailable keyring",
            "URL SHA-256",
            "Copy Hash",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
        "website/mdx-reference/guides_faq.mdx": (
            "automatically checks the URL with both VirusTotal and urlscan",
            "marked **Partial**",
            "Advanced: choose one service",
            "one detailed card per service",
            "open-report button",
            "locked or unavailable keyring",
        ),
        "website/src/content/docs/docs/troubleshooting.md": (
            "locked or unavailable keyring",
            "failed service shows its error on its card",
            "combined assessment **Partial**",
            "URL SHA-256",
            "Copy Hash",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
        "website/mdx-reference/troubleshooting.mdx": (
            "locked or unavailable keyring",
            "failed service shows its error on its card",
            "combined assessment **Partial**",
            "URL SHA-256",
            "Copy Hash",
            "URL checks can take a while",
            "URLSCAN LOG",
        ),
    }
    for rel, markers in docs.items():
        text = read(root, rel, failures)
        require_markers(text, markers, f"URL inspection docs {rel}", failures)
        for phrase in FORBIDDEN_DOC_PHRASES:
            if phrase in text:
                failures.append(f"{rel} still carries stale manual-provider wording {phrase!r}")

    for rel in (
        "website/src/content/docs/docs/guides/history.md",
        "website/mdx-reference/guides_history.mdx",
    ):
        text = read(root, rel, failures)
        require_markers(
            text,
            (
                "urlscan.io",
                "URLSCAN LOG",
                "URL SHA-256",
                "`--type` accepts `scan`, `update`, `virustotal`, and `urlscan`",
            ),
            f"URL/history docs {rel}",
            failures,
        )

    logs_page = read(root, "desktop/src/pages/Logs.tsx", failures)
    require_markers(
        logs_page,
        (
            'if (type === "urlscan") return _("urlscan.io");',
            'if (type === "urlscan") return _("URLSCAN LOG");',
            'type LogTypeFilter = "all" | "scan" | "update" | "virustotal" | "urlscan";',
            '"urlscan-complete"',
            '["urlscan", _("urlscan.io")]',
            "entry.sha256",
        ),
        "Logs page urlscan entries",
        failures,
    )
    results_page = read(root, "desktop/src/pages/Results.tsx", failures)
    require_markers(
        results_page,
        (
            "auto-vt-row",
            "result.sha256",
            "result.duration",
            '"SHA-256"',
            '"Copy Hash"',
            '"Duration"',
            '"View on VirusTotal"',
        ),
        "Results VirusTotal identity fields",
        failures,
    )
    scan_page = read(root, "desktop/src/pages/Scan.tsx", failures)
    require_markers(
        scan_page,
        (
            "autoHashTimeWarning()",
            "VirusTotal file lookups and uploads can take a while",
            "Folder checks send files one at a time and can take a while",
            "item.sha256",
            "item.duration",
            '"Copy Hash"',
            '"View on VirusTotal"',
        ),
        "Scan VirusTotal hash/warning fields",
        failures,
    )
    vt_auto = read(root, "desktop/src/virusTotalAuto.ts", failures)
    require_markers(
        vt_auto,
        (
            "export function autoHashTimeWarning(",
            "Automatic VirusTotal hash checks can take a while",
            "autoHashForScan",
        ),
        "automatic VirusTotal warning helper",
        failures,
    )

    core_vt = read(root, "crates/linux-defender-core/src/virustotal.rs", failures)
    require_markers(
        core_vt,
        (
            "pub sha256: String,",
            "save_url_log",
            '"VirusTotal URL:',
            "sha256_hex(url)",
            "permalink = (sha256.len() == 64",
        ),
        "core VirusTotal URL/file identity",
        failures,
    )
    core_urlscan = read(root, "crates/linux-defender-core/src/urlscan.rs", failures)
    require_markers(
        core_urlscan,
        (
            "pub sha256: String,",
            "pub duration: f64,",
            "save_submission_log",
            "save_submission_failure_log",
            "sha256_hex(&normalized)",
            '"type": "urlscan"',
        ),
        "core urlscan identity and logging",
        failures,
    )
    logs_core = read(root, "crates/linux-defender-core/src/logs.rs", failures)
    require_markers(
        logs_core,
        (
            'matches!(log_type, "virustotal" | "urlscan")',
            'translate("URLSCAN LOG")',
        ),
        "core log identity/headings",
        failures,
    )
    cli_core = read(root, "crates/linux-defender-core/src/cli.rs", failures)
    require_markers(
        cli_core,
        (
            "scan|update|virustotal|urlscan",
            'matches!(value, "scan" | "update" | "virustotal" | "urlscan")',
            'matches!(value.as_str(), "scan" | "update" | "virustotal" | "urlscan")',
        ),
        "CLI urlscan history filter",
        failures,
    )

    provider_keys = read(root, "desktop/src/providerKeys.ts", failures)
    require_markers(
        provider_keys,
        (
            'export type ApiKeyProvider = "virustotal" | "urlscan";',
            "export function isValidProviderKey(",
            "export function providerKeyHint(",
            "export function providerKeyError(",
            "export function providerKeyPlaceholder(",
            "export function providerKeyStorageDescription(",
            "export function providerKeyStatusDetail(",
            "Paste the API key from your VirusTotal account settings. It must be exactly 64 hexadecimal characters.",
            "Paste the API key from your urlscan.io account settings. It must be at least 16 characters and contain no spaces.",
            "The VirusTotal API key must be exactly 64 hexadecimal characters.",
            "The urlscan API key must be at least 16 characters and contain no spaces.",
        ),
        "provider key guidance helper",
        failures,
    )

    validation = read(root, "desktop/src/urlValidation.ts", failures)
    require_markers(
        validation,
        (
            "export function isVirusTotalApiKey(",
            "return /^[a-fA-F0-9]{64}$/.test(value.trim());",
        ),
        "provider key validation helper",
        failures,
    )

    settings = read(root, "desktop/src/pages/SettingsPreferences.tsx", failures)
    require_markers(
        settings,
        (
            "function ProviderApiKeySection(",
            "providerKeyHint(provider)",
            "providerKeyError(provider)",
            "providerKeyPlaceholder(provider)",
            "providerKeyStorageDescription()",
            "isValidProviderKey(provider, key)",
            '{_("Get an API key")}',
        ),
        "Preferences provider key panel",
        failures,
    )
    if settings.count("<ProviderApiKeySection") != 2:
        failures.append("VirusTotal and urlscan.io Preferences panels must both use the shared ProviderApiKeySection")

    require_markers(
        page,
        (
            "providerKeyHint(service)",
            "providerKeyError(service)",
            "providerKeyPlaceholder(service)",
            "providerKeyStatusDetail(status)",
            "providerKeyStatusDetail(blocked)",
            "providerKeyStorageDescription()",
            "isValidProviderKey(service, key)",
        ),
        "Website URL provider key accounts",
        failures,
    )
    scan = read(root, "desktop/src/pages/Scan.tsx", failures)
    require_markers(
        scan,
        (
            'providerKeyHint("virustotal")',
            'providerKeyError("virustotal")',
            'providerKeyPlaceholder("virustotal")',
            'isValidProviderKey("virustotal", key)',
        ),
        "Scan VirusTotal key dialog",
        failures,
    )
    for rel, source in (
        ("desktop/src/providerKeys.ts", provider_keys),
        ("desktop/src/pages/SettingsPreferences.tsx", settings),
        ("desktop/src/pages/Urlscan.tsx", page),
        ("desktop/src/pages/Scan.tsx", scan),
    ):
        for phrase in KEY_FORBIDDEN_PHRASES:
            if phrase in source:
                failures.append(f"{rel} still carries an unmerged provider-key phrase {phrase!r}")

    provider_key_tests = read(root, "desktop/tests/providerKeys.test.ts", failures)
    require_markers(
        provider_key_tests,
        (
            "provider key guidance parity",
            "both provider hints name the account source and the exact format",
            "validators enforce the same formats as the Rust core",
        ),
        "provider key unit tests",
        failures,
    )

    inventory = read(root, "docs/UI-INVENTORY.md", failures)
    require_markers(
        inventory,
        (
            "Automatic best-available Website URL inspection",
            "inline add-key guidance",
            "optional Advanced",
            "one detailed result card per service",
            "Open urlscan result",
            "Open VirusTotal analysis",
            "locked/unavailable keyring warnings and per-service failure cards",
            "URL SHA-256",
            "Copy Hash",
            "Duration",
            "slow-check warnings",
            "URLSCAN LOG",
            "urlscan-complete",
            "URL hash prefix",
            KEY_FORMAT,
        ),
        "UI inventory",
        failures,
    )
    if "Combined both-services Website URL inspection" in inventory:
        failures.append("UI inventory still describes the retired manual both-services default")

    for rel in (
        "website/src/content/docs/docs/guides/settings.md",
        "website/mdx-reference/guides_settings.mdx",
        "website/src/content/docs/docs/reference/configuration.md",
    ):
        text = read(root, rel, failures)
        if KEY_FORMAT not in text:
            failures.append(f"{rel} is missing the shared provider key format guidance")
    security = read(root, "website/src/content/docs/docs/contributing/security.md", failures)
    if "stores VirusTotal and urlscan.io API keys in the system keyring" not in security:
        failures.append("security docs must describe both providers' keyring storage")

    parity = read(root, "docs/clamui-fork/PARITY-MATRIX.md", failures)
    require_markers(
        parity,
        (
            "best available, one confirmation",
            "optional **Advanced: choose one service**",
            "partial missing-key guidance",
            "detailed result card per service",
            "locked/unavailable keyrings and per-service failure cards",
            "URL SHA-256",
            "Copy Hash",
            "slow-check warning",
            "URLSCAN LOG",
            "history --type urlscan",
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
