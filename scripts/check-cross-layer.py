#!/usr/bin/env python3
"""Verify cross-layer feature parity and derive IPC/CLI contracts from code.

Derives Tauri commands from generate_handler!, CLI subcommands from cli.rs, and
the active locale list from po/LINGUAS, then asserts each contract is honored in
every layer that consumes it. Also enforces the declarative feature matrix in
scripts/cross-layer-contracts.json so a feature cannot land in only one scanner.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REDACTED = "<redacted-auth-key>"

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = Path(__file__).with_name("cross-layer-contracts.json")
CORE_SETTINGS = "crates/linux-defender-core/src/settings.rs"

# Files that enumerate the shipped locales for humans or tooling. The MCP server
# derives its schema from po/LINGUAS instead, so it is not listed.
LOCALE_ENUMERATIONS = [
    "AGENTS.md",
    "docs/translations/README.md",
    "docs/clamui-fork/README.md",
    "ai/skills/linux-defender-parity/SKILL.md",
    "website/src/content/docs/docs/contributing/architecture.md",
    "website/src/content/docs/docs/contributing/translating.md",
    "website/src/content/docs/docs/contributing/development.md",
    "website/src/content/docs/docs/reference/configuration.md",
    "website/src/content/docs/docs/guides/settings.md",
]


def code_present(code: str, text: str) -> bool:
    """Whether `code` appears as a locale list entry in one line of prose.

    A code counts when it is spelled on its own (`de`, `sv`) or inside a
    backticked run (`de es fr hu it nb pt_BR sv vi zh_CN`). Words that merely
    contain a code, such as "Linux Defender", must not satisfy the guard.
    """
    pattern = r"(?<![A-Za-z0-9_])" + re.escape(code) + r"(?![A-Za-z0-9_])"
    return re.search(pattern, text) is not None


def read(rel: str) -> str:
    p = ROOT / rel
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def corpus(paths: list[str], exts: list[str]) -> str:
    chunks: list[str] = []
    for rel in paths:
        base = ROOT / rel
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file() and (not exts or p.suffix in exts):
                chunks.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks).lower()


def startup_state_fields() -> tuple[set[str], set[str]]:
    """Field names of the Rust and TypeScript StartupState contracts."""
    rust = read("desktop/src-tauri/src/model.rs")
    ts = read("desktop/src/api.ts")
    rust_block = re.search(r"pub struct StartupState\s*\{(.*?)\n\}", rust, re.S)
    ts_block = re.search(r"(?:export\s+)?type StartupState\s*=\s*\{(.*?)\n\};", ts, re.S)

    def names(body: str) -> set[str]:
        result: set[str] = set()
        for line in body.splitlines():
            match = re.match(r"\s*(?:pub\s+)?([A-Za-z_][A-Za-z0-9_]*)\??\s*:", line)
            if match:
                result.add(match.group(1))
        return result

    return (
        names(rust_block.group(1)) if rust_block else set(),
        names(ts_block.group(1)) if ts_block else set(),
    )


def main() -> int:
    failures: list[str] = []

    # 1. Tauri commands must have a frontend caller.
    runtime = read("desktop/src-tauri/src/runtime.rs")
    m = re.search(r"generate_handler!\s*\[(.*?)\]", runtime, re.S)
    if not m:
        failures.append("cannot derive Tauri commands from generate_handler!")
    else:
        cmds = [c.strip() for c in m.group(1).split(",") if c.strip()]
        frontend = corpus(["desktop/src/"], [".ts", ".tsx"])
        for cmd in cmds:
            if not re.search(rf"\b{re.escape(cmd)}\b", frontend):
                failures.append(f"Tauri command '{cmd}' has no frontend caller")

    # 2. CLI subcommands must be documented on the website.
    cli = read("crates/linux-defender-core/src/cli.rs")
    # Derive dispatch arms from cli.rs instead of a hardcoded list so a new or
    # renamed subcommand cannot escape documentation parity.
    cli_cmds = set(re.findall(r'Some\("([a-z][a-z-]*)"\) =>', cli))
    if len(cli_cmds) < 7:
        failures.append(f"cannot derive CLI subcommands from cli.rs: {sorted(cli_cmds)}")
    site = corpus(["website/src/content/"], [".md", ".mdx"])
    for cmd in sorted(cli_cmds):
        if cmd not in site:
            failures.append(f"CLI subcommand '{cmd}' is not documented on the website")

    # 1b. StartupState fields must exist on both sides of the IPC boundary.
    rust_fields, ts_fields = startup_state_fields()
    if not rust_fields or not ts_fields:
        failures.append("cannot derive StartupState fields from Rust/TypeScript")
    else:
        for field in sorted(rust_fields - ts_fields):
            failures.append(f"StartupState field '{field}' is missing from desktop/src/api.ts")
        for field in sorted(ts_fields - rust_fields):
            failures.append(f"StartupState field '{field}' is missing from Rust model.rs")

    # 1c. Every setting key exported from desktop/src/settingsKeys.ts has to be
    # a real core setting: a shared constant that drifts leaves a switch that
    # saves into nothing.
    core_settings = set(re.findall(r'\(\s*"([a-z][a-z0-9_]*)",\s*Value::', read(f"{CORE_SETTINGS}")))
    shared = re.findall(r'^export const [A-Z][A-Z0-9_]* = "([a-z][a-z0-9_]*)";', read("desktop/src/settingsKeys.ts"), re.M)
    if not core_settings:
        failures.append("cannot derive the core settings defaults from settings.rs")
    for key in shared:
        if core_settings and key not in core_settings:
            failures.append(f"settingsKeys.ts exports '{key}', which is not a core setting")

    # 2b. The in-app documentation link must be allowlisted and use an existing
    # translated label, so it cannot open arbitrary URLs or add an untranslated ID.
    app_source = read("desktop/src/App.tsx")
    if "DOCS_URL" not in app_source:
        failures.append("in-app documentation link (DOCS_URL) was removed from App.tsx")
    else:
        if "url !== DOCS_URL" not in app_source:
            failures.append("in-app documentation URL is not in the About allowlist")
        if '_("Documentation")' not in app_source:
            failures.append("in-app documentation button does not reuse an existing gettext ID")

    # 3. Active locales must match shipped catalogs. English is the gettext
    # source language: po/en.po is compiled but intentionally not in LINGUAS.
    source_language = "en"
    def catalog_codes(rel: str) -> set[str]:
        return {l.strip() for l in read(rel).splitlines()
                if l.strip() and not l.strip().startswith("#")}

    linguas = catalog_codes("po/LINGUAS")
    drafts = catalog_codes("po/DRAFT_LINGUAS")
    # Drafts are tracked and translatable but never ship: build.rs filters them
    # out of the picker and packages. They must still be declared in LINGUAS so
    # the draft list can never point at an untracked language.
    if not drafts <= linguas:
        failures.append(f"po/DRAFT_LINGUAS {sorted(drafts - linguas)} is not listed in po/LINGUAS")
    shipped = sorted(linguas - drafts)
    present = sorted(p.stem for p in (ROOT / "po").glob("*.po")
                     if p.stem != source_language and p.stem not in drafts)
    if shipped != present:
        failures.append(f"po/LINGUAS ships {shipped} != catalogs {present}")
    for draft in sorted(drafts):
        if not (ROOT / "po" / f"{draft}.po").exists():
            failures.append(f"draft catalog po/{draft}.po is missing")
        # A draft without a display name or date format would ship broken the
        # moment it is promoted, so both must be wired before it is tracked.
        if f'"{draft}"' not in read("crates/linux-defender-core/build.rs"):
            failures.append(f"draft locale '{draft}' has no display name in build.rs")
        if f'"{draft}"' not in read("crates/linux-defender-core/src/i18n.rs"):
            failures.append(f"draft locale '{draft}' has no date format in i18n.rs")
    if source_language in linguas:
        failures.append(f"po/LINGUAS must not list the source language {source_language}")
    if not (ROOT / "po" / f"{source_language}.po").exists():
        failures.append(f"source-language catalog po/{source_language}.po is missing")

    # 4. Every shipped catalog must be reviewable and selectable, so the locale
    # lists that docs and tooling spell out can never silently fall behind
    # po/LINGUAS (Swedish once shipped while seven lists still said "ten").
    # Prose hard-wraps, so match against one flattened line per file.
    for rel in LOCALE_ENUMERATIONS:
        text = " ".join(read(rel).split())
        if not text:
            failures.append(f"locale enumeration file {rel} is missing")
            continue
        present = sorted(code for code in shipped if code_present(code, text))
        if present != shipped:
            failures.append(f"{rel} lists locales {present} but po/LINGUAS ships {shipped}")
    for code in shipped:
        if f'"{code}"' not in read("crates/linux-defender-core/src/i18n.rs"):
            failures.append(f"crates/linux-defender-core/src/i18n.rs is missing the '{code}' date format")

    # 5. Declarative cross-layer feature matrix.
    cfg = json.loads(CONTRACTS.read_text(encoding="utf-8"))
    layers = cfg["layers"]
    features = cfg["features"]
    expected_ids = {
        "urlhaus", "privileged-helper", "quarantine-rescan", "audit-acknowledgement",
        "portmaster", "tray-close-behavior", "yara", "in-app-restart", "in-app-docs-link",
        "keyboard-shortcuts", "desktop-integrations",
        "adaptive-checks", "eicar-self-test",
    }
    ids = {feature.get("id") for feature in features}
    if not layers or len(features) < 10 or not expected_ids.issubset(ids):
        failures.append(
            f"cross-layer contracts drifted: {len(layers)} layers, {len(features)} features, "
            f"missing {sorted(expected_ids - ids)}"
        )
    caches: dict[str, str] = {}
    for feature in features:
        declared = feature.get("layers") or {}
        if len(declared) < 2 or any(not patterns for patterns in declared.values()):
            failures.append(f"feature '{feature.get('id')}' has empty or single-layer contracts")
        for layer, patterns in declared.items():
            if layer not in layers:
                failures.append(f"unknown layer '{layer}' in feature '{feature['id']}'")
                continue
            if layer not in caches:
                spec = layers[layer]
                caches[layer] = corpus(spec["paths"], spec["extensions"])
            text = caches[layer]
            for pattern in patterns:
                if pattern.lower() not in text:
                    shown = REDACTED if re.fullmatch(r"[0-9a-f]{40}", pattern) else pattern
                    failures.append(
                        f"feature '{feature['id']}' missing pattern '{shown}' in layer '{layer}'"
                    )

    if failures:
        print("Cross-layer contract failures:", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        print(f"{len(failures)} cross-layer failure(s)", file=sys.stderr)
        return 1
    print("Cross-layer contracts OK: IPC, CLI, locales, and feature matrix aligned")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
