#!/usr/bin/env python3
"""Every control in the app must lead somewhere real.

The website preview drifted because nothing compared it to the app. The same
class of bug is possible inside the app itself, and is worse: a page a visitor
can never open, two destinations fighting over one shortcut, a button calling an
operation the runtime rejects, or a shortcut the site documents but the app never
binds. None of those are TypeScript errors, and none show up until someone
clicks.

This check asserts four invariants:

1. Every page id is reachable from a navigation list, and every navigation entry
   has a page behind it.
2. No two destinations share a shortcut.
3. Every operation the UI calls is on the runtime allowlist, and every dynamic
   operation prefix names a domain the runtime knows.
4. The shortcuts the documentation promises are exactly the ones the app binds.

Each is read from its single source of truth, so there is no second copy to rot.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "desktop" / "src" / "App.tsx"
PAGE_IDS = ROOT / "desktop" / "src" / "pageId.ts"
RUNTIME = ROOT / "desktop" / "src-tauri" / "src" / "runtime.rs"
DOC_DIRS = (ROOT / "website" / "src" / "content" / "docs", ROOT / "docs")

DESTINATION_RE = re.compile(r'\{\s*id:\s*"([a-z]+)",\s*shortcut:\s*"Ctrl\+([0-9])"')
FOOTER_RE = re.compile(r'\(\s*\[([^\]]*)\]\s*as const\)')
KEY_RE = re.compile(r'key === "([a-z,])"')
OP_RE = re.compile(r'^[a-z][a-z0-9_]*\.[a-z0-9_]+$')
DYNAMIC_RE = re.compile(r'`([a-z][a-z0-9_]*)\.\$\{')
REPORTED_RE = re.compile(r'`\$\{([a-z][a-z0-9_]*)\}\.[a-z_]+`')
REPORTED_ACTION_RE = re.compile(r'`\$\{[a-z][a-z0-9_]*\}\.([a-z_]+)`')
SHORTCUT_RE = re.compile(r'Ctrl\+(?:,|[0-9A-Za-z])(?![0-9A-Za-z])')
# Shortcuts for other programs may legitimately appear in an example; none do
# today, so adding one is a deliberate act rather than a silent widening.
IGNORED_DOC_SHORTCUTS: set[str] = set()


def fail(messages: list[str]) -> int:
    print("CHECK FAIL: app controls", file=sys.stderr)
    for message in messages:
        print(f"  - {message}", file=sys.stderr)
    return 1


def page_ids() -> list[str]:
    return re.findall(r'"([a-z]+)"', PAGE_IDS.read_text(encoding="utf-8"))


def destinations(app: str) -> list[tuple[str, str]]:
    return DESTINATION_RE.findall(app)


def more_views(app: str) -> list[str]:
    match = FOOTER_RE.search(app)
    return re.findall(r'"([a-z]+)"', match.group(1)) if match else []


def bound_shortcuts(app: str) -> set[str]:
    bound = {f"Ctrl+{number}" for _, number in destinations(app)}
    for key in KEY_RE.findall(app):
        bound.add("Ctrl+," if key == "," else f"Ctrl+{key.upper()}")
    return bound


def called_ops(source: str) -> set[str]:
    """Operations passed to request()/invoke(), tolerating type parameters."""
    found: set[str] = set()
    for match in re.finditer(r"\b(?:request|invoke)\b", source):
        window = source[match.end(): match.end() + 200]
        call = re.search(r'\(\s*"([a-z][a-z0-9_]*\.[a-z0-9_.]+)"', window)
        if call and OP_RE.match(call.group(1)):
            found.add(call.group(1))
    return found


def ui_sources() -> list[Path]:
    source_root = ROOT / "desktop" / "src"
    return sorted(list(source_root.rglob("*.ts")) + list(source_root.rglob("*.tsx")))


def documented_shortcuts() -> set[str]:
    found: set[str] = set()
    for directory in DOC_DIRS:
        if not directory.exists():
            continue
        for path in directory.rglob("*.md"):
            if "node_modules" in path.parts:
                continue
            found |= set(SHORTCUT_RE.findall(path.read_text(encoding="utf-8", errors="replace")))
    return found - IGNORED_DOC_SHORTCUTS


CORE_SETTINGS = ROOT / "crates/linux-defender-core/src/settings.rs"
A11Y_MOCK = ROOT / "desktop/a11y/mock-ipc.ts"


def default_settings_keys() -> set[str]:
    """Every default setting the core writes into a fresh settings file."""
    text = CORE_SETTINGS.read_text(encoding="utf-8")
    start = text.index("fn default_settings()")
    body = text[start : text.index("Value::Object(settings)", start)]
    return set(re.findall(r'\(\s*"([a-z_]+)",\s*(?:Value::|json!\()', body))


def accessibility_mock_settings() -> dict[str, str]:
    """The settings the accessibility harness answers `settings.get` with."""
    text = A11Y_MOCK.read_text(encoding="utf-8")
    start = text.index("const defaultSettings")
    block = text[start : text.index("};", start)]
    return dict(re.findall(r'^  ([a-z_]+): (.+?),$', block, re.M))


def main() -> int:
    app = APP.read_text(encoding="utf-8")
    runtime = RUNTIME.read_text(encoding="utf-8")

    ids = page_ids()
    primary = destinations(app)
    more = more_views(app)
    reachable = [page for page, _ in primary] + more

    problems: list[str] = []

    for page in partial(ids, reachable):
        problems.append(f'page "{page}" has no navigation entry, so it can never be opened')
    for page in partial(reachable, ids):
        problems.append(f'"{page}" is in the navigation but is not a page id')

    shortcuts = [number for _, number in primary]
    duplicates = sorted({number for number in shortcuts if shortcuts.count(number) > 1})
    for number in duplicates:
        problems.append(f"more than one destination uses Ctrl+{number}")

    allowed = set(re.findall(r'"([a-z][a-z0-9_]*\.[a-z0-9_.]+)"', runtime))
    domains = {op.split(".")[0] for op in allowed}
    for path in ui_sources():
        source = path.read_text(encoding="utf-8", errors="replace")
        for op in sorted(called_ops(source)):
            if op not in allowed:
                problems.append(f"{path.relative_to(ROOT)} calls {op}, which the runtime does not allow")
        for domain in sorted(set(DYNAMIC_RE.findall(source))):
            if domain not in domains:
                problems.append(f"{path.relative_to(ROOT)} builds operations for unknown domain '{domain}'")
        # A template whose domain is a variable (virustotal|urlscan) cannot be
        # resolved statically, so require the action to exist for some domain.
        for action in sorted(set(REPORTED_ACTION_RE.findall(source))):
            if not any(op.endswith(f".{action}") for op in allowed):
                problems.append(f"{path.relative_to(ROOT)} builds '{action}' for a variable domain, but no operation ends that way")

    # The accessibility harness renders the real pages, so a setting it does not
    # answer crashes a page it codes as fine. Keep it equal to the core.
    core_keys = default_settings_keys()
    mocked = accessibility_mock_settings()
    for key in sorted(core_keys - set(mocked)):
        problems.append(f"desktop/a11y/mock-ipc.ts does not answer settings.get with '{key}'")
    for key in sorted(set(mocked) - core_keys):
        problems.append(f"desktop/a11y/mock-ipc.ts answers '{key}', which is not a core setting")
    # The mock must answer with the shape the app maps over, not `{}`: Settings /
    # Behavior iterates the exclusion list, and an empty object crashed every
    # page behind a startup error.
    empty_mask = re.search(r'"settings\.get": \(\) => \((.*?)\),', A11Y_MOCK.read_text(encoding="utf-8"))
    if empty_mask and empty_mask.group(1).strip() == "{}":
        problems.append("desktop/a11y/mock-ipc.ts answers settings.get with {}, which crashes the pages")

    bound = bound_shortcuts(app)
    promised = documented_shortcuts()
    for shortcut in sorted(promised - bound):
        problems.append(f"documentation promises {shortcut}, but the app never binds it")
    for shortcut in sorted(bound - promised):
        problems.append(f"the app binds {shortcut}, but no documentation mentions it")

    if problems:
        return fail(problems)

    print(
        f"App controls OK: {len(ids)} page(s) reachable, "
        f"{len(primary)} shortcut(s) unique, {len(allowed)} operation(s) allowlisted, "
        f"{len(bound)} shortcut(s) documented"
    )
    return 0


def partial(left: list[str], right: list[str]) -> list[str]:
    return [item for item in left if item not in set(right)]


if __name__ == "__main__":
    raise SystemExit(main())
