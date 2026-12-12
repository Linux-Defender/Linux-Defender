#!/usr/bin/env python3
"""Fail when something that used to exist has quietly disappeared.

Porting upstream work, splitting a module, or "tidying" a file can drop a
setting, an IPC operation, a page, a locale, a CLI command, a feature or a
public module. Nothing else notices: a deleted setting simply stops appearing
in Preferences, and a deleted operation only fails when someone clicks it.

The committed `scripts/nothing-lost.json` records each inventory. A recorded
entry that is gone is a failure with the entry named, so the loss has to be
either restored or recorded on purpose:

    python3 scripts/check-nothing-lost.py --write   # after an intended removal

Additions are reported but allowed, because growing is the normal direction.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The tests point this at a fixture snapshot.
SNAPSHOT = Path(os.environ.get("NOTHING_LOST_SNAPSHOT", ROOT / "scripts" / "nothing-lost.json"))

CORE = "crates/linux-defender-core/src"
RUNTIME = "desktop/src-tauri/src/runtime.rs"


def read(rel: str) -> str:
    path = ROOT / rel
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def settings_keys() -> list[str]:
    """Every default setting: the entry table plus values computed from it."""
    text = read(f"{CORE}/settings.rs")
    start = text.index("fn default_settings()")
    body = text[start : text.index("Value::Object(settings)", start)]
    keys = set(re.findall(r"\(\s*\"([a-z_]+)\",", body))
    keys |= set(re.findall(r"settings\.insert\(\s*\"([a-z_]+)\"", body))
    return sorted(keys)

def frontend_operations() -> list[str]:
    """The runtime's allowlist of operations the webview may request."""
    text = read(RUNTIME)
    body = re.search(r"const FRONTEND_OPERATIONS: &\[&str\] = &\[(.*?)\n\];", text, re.S)
    if not body:
        return []
    return sorted(set(re.findall(r'"([a-z][a-z0-9_]*\.[a-z0-9_]+)"', body.group(1))))


def pages() -> list[str]:
    """Every page id the shell can mount."""
    text = read("desktop/src/pageId.ts")
    body = re.search(r"export type PageId =(.*?);", text, re.S)
    if not body:
        return []
    return sorted(set(re.findall(r'"([a-z_]+)"', body.group(1))))


def shipped_locales() -> list[str]:
    """Locales that ship, i.e. LINGUAS minus the drafts."""
    def codes(rel: str) -> set[str]:
        found: set[str] = set()
        for line in read(rel).splitlines():
            code = line.split("#", 1)[0].strip()
            if code:
                found.add(code)
        return found

    return sorted(codes("po/LINGUAS") - codes("po/DRAFT_LINGUAS"))


def cli_commands() -> list[str]:
    """Top-level CLI subcommands, the ones a user types."""
    text = read(f"{CORE}/cli.rs")
    # Only the dispatch arms (`Some("scan") => ...`); the help text and the
    # per-command option tables name the same strings.
    return sorted(set(re.findall(r'^\s*Some\("([a-z][a-z0-9_-]*)"\)\s*=>', text, re.M)))

def cargo_features(rel: str) -> list[str]:
    """Named features a build may switch on."""
    text = read(rel)
    body = re.search(r"^\[features\](.*?)^\[", text, re.S | re.M)
    if not body:
        return []
    return sorted(set(re.findall(r"^([a-z][a-z0-9-]*)\s*=", body.group(1), re.M)))


def tauri_commands() -> list[str]:
    """Every command registered with the Tauri runtime."""
    text = read(RUNTIME)
    body = re.search(r"generate_handler!\[(.*?)\]", text, re.S)
    if not body:
        return []
    return sorted(set(re.findall(r"\b([a-z][a-z0-9_]*)\b", body.group(1))))


def core_modules() -> list[str]:
    """Public core modules other crates and the CLI can use."""
    return sorted(set(re.findall(r"^pub mod ([a-z_]+);", read(f"{CORE}/lib.rs"), re.M)))


INVENTORIES = {
    "settings": (settings_keys, "default settings the core exposes"),
    "operations": (frontend_operations, "IPC operations the UI may request"),
    "pages": (pages, "pages the app shell can mount"),
    "locales": (shipped_locales, "locales that ship"),
    "cli_commands": (cli_commands, "top-level CLI subcommands"),
    "core_features": (lambda: cargo_features("crates/linux-defender-core/Cargo.toml"), "core cargo features"),
    "tauri_features": (lambda: cargo_features("desktop/src-tauri/Cargo.toml"), "desktop cargo features"),
    "tauri_commands": (tauri_commands, "registered Tauri commands"),
    "core_modules": (core_modules, "public core modules"),
}


def current() -> dict[str, list[str]]:
    return {name: sorted(collect()) for name, (collect, _) in INVENTORIES.items()}


def main(argv: list[str]) -> int:
    now = current()
    if "--write" in argv:
        payload = {
            "_comment": "Inventory of everything that must not disappear silently. "
            "Regenerate with --write only when the removal is intended.",
            **now,
        }
        SNAPSHOT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        total = sum(len(entries) for entries in now.values())
        print(f"Recorded {total} entries in {SNAPSHOT}")
        return 0

    try:
        recorded = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read {SNAPSHOT}: {exc}", file=sys.stderr)
        print("run python3 scripts/check-nothing-lost.py --write to record the inventory", file=sys.stderr)
        return 1

    failures: list[str] = []
    additions: list[str] = []
    for name, (_, description) in INVENTORIES.items():
        before = set(recorded.get(name, []))
        after = set(now[name])
        missing = sorted(before - after)
        if missing:
            failures.append(f"{name} ({description}): {len(missing)} gone")
            for entry in missing[:20]:
                failures.append(f"  - {entry}")
            if len(missing) > 20:
                failures.append(f"  ... and {len(missing) - 20} more")
        fresh = sorted(after - before)
        if fresh:
            additions.append(f"{name}: {len(fresh)} new ({', '.join(fresh[:6])}{'...' if len(fresh) > 6 else ''})")

    if additions:
        print("New since the snapshot (allowed, run --write to record):", file=sys.stderr)
        for line in additions:
            print(f"  + {line}", file=sys.stderr)

    if failures:
        print("Nothing-lost failures:", file=sys.stderr)
        for line in failures:
            print(line if line.startswith("  ") else f"  {line}", file=sys.stderr)
        print(
            "Restore the entry, or run python3 scripts/check-nothing-lost.py --write "
            "in the same commit that removes it on purpose.",
            file=sys.stderr,
        )
        return 1

    total = sum(len(entries) for entries in now.values())
    print(f"Nothing lost: {total} recorded settings, operations, pages, locales, commands, features, and modules still exist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
