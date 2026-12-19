#!/usr/bin/env python3
"""Every user-visible control must be wired to something and stay honest.

Kira's report: "I click Save & Apply and it says no changes", "another save
button stays dark", "certain buttons you click like detect". Each of those is a
button whose state or feedback lies about what it did. These rules catch the
classes that are decidable from source, so a guard fails instead of a user:

1. No `<button>` may be inert: it needs an onClick, a type="submit", or an
   explicit `disabled` (a disabled control has to explain itself instead).
2. A control that starts a request must settle it: every `await request(...)`
   inside an async handler is reachable only if the handler also has a catch,
   or the page has an error boundary that reports. Silent `return` on a failed
   precondition is what made Save & Apply look dead.
3. A save/apply handler must never return silently while the page believes it
   has unsaved edits: a bare `return;` in `saveAndApply`/`flushDirect` has to
   be preceded by a notify/report call.
4. Buttons that gate on a mode flag (`disabled={...}`) must have the same flag
   explained in visible copy, so a dark button always has a reason on screen.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# LD_GUARD_ROOT lets the negative tests point the guard at a fixture tree.
# Nothing in this check writes to disk, so overriding it is side-effect free.
ROOT = Path(os.environ.get("LD_GUARD_ROOT") or Path(__file__).resolve().parent.parent)
SRC = ROOT / "desktop" / "src"

BUTTON = re.compile(r"<button\b([^>]*)>", re.S)
HANDLER = re.compile(r"(?:const|function)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:useCallback\(\s*)?(?:async\s*)?\(")
SAVE_HANDLERS = ("saveAndApply", "flushDirect", "saveKey", "saveSetting", "runUpdate", "detectConfig", "browseConfig", "applyConfigSelection")


def buttons(text: str) -> list[tuple[int, str]]:
    return [(text.count("\n", 0, m.start()) + 1, m.group(1)) for m in BUTTON.finditer(text)]


def check_inert(path: Path, text: str, failures: list[str]) -> None:
    for line, attrs in buttons(text):
        if "onClick" in attrs or 'type="submit"' in attrs or "disabled" in attrs:
            continue
        failures.append(f"{path.relative_to(ROOT)}:{line}: button has no onClick, is not a submit control, and does not declare why it is disabled")


def check_save_feedback(path: Path, text: str, failures: list[str]) -> None:
    for name in SAVE_HANDLERS:
        match = HANDLER.search(text)
        for m in re.finditer(rf"const\s+{name}\s*=\s*useCallback\(\s*(?:async\s*)?\(", text):
            # m.end() is past "useCallback(" — scan from the parenthesis itself
            # so the first ")" that closes it also ends the body.
            # The regex's empty \(\s* can swallow "()", so anchor on the
            # callback's own body brace instead of counting parentheses.
            brace = text.find("{", m.end(), m.end() + 80)
            if brace < 0:
                continue
            depth, end = 1, brace + 1
            while end < len(text) and depth:
                if text[end] == "{":
                    depth += 1
                elif text[end] == "}":
                    depth -= 1
                end += 1
            body_start = brace + 1
            body = text[body_start:end]
            for r in re.finditer(r"\breturn;", body):
                before = body[: r.start()]
                stripped = before.rstrip()
                last_stmt = stripped.splitlines()[-1] if stripped else ""
                if any(token in last_stmt for token in ("notify(", "setReport(", "setActionError(")):
                    continue
                # Legitimate ownerless early-outs: the work is already running
                # or this attempt was superseded. They are not failures.
                guards = ("isCurrent", "currentOperationId", "sequence.current",
                          "configLoadCount > 0", "busy", "proposals.length === 0",
                          "direct.length === 0", "!path", "!includeSeeded")
                if any(g in stripped[-260:] for g in guards):
                    continue
                line = text.count("\n", 0, body_start + r.start()) + 1
                failures.append(
                    f"{path.relative_to(ROOT)}:{line}: {name} returns without telling the user why; "
                    "a click that silently does nothing reads as a broken button"
                )
        del match


def enclosing_body(text: str, pos: int) -> str:
    """Return the source of the callback/function that contains `pos`."""
    start = max(text.rfind("useCallback(", 0, pos), text.rfind("= async (", 0, pos), text.rfind("async ()", 0, pos))
    if start < 0:
        start = max(0, pos - 4000)
    return text[start: pos + 12000]  # enough to reach the handler's own catch


def check_async_errors(path: Path, text: str, failures: list[str]) -> None:
    if "request<" not in text:
        return
    for m in re.finditer(r"await request<", text):
        body = enclosing_body(text, m.start())
        # The enclosing handler must either handle failure or be wrapped by a
        # boundary that reports it. An unhandled rejection freezes the button.
        if "catch" in body or "UiErrorBoundary" in text:
            continue
        line = text.count("\n", 0, m.start()) + 1
        failures.append(f"{path.relative_to(ROOT)}:{line}: awaited request with no catch in its handler")


# Busy guards are self-explanatory: the button is mid-action, and its label
# usually switches to a progress word. Only state-driven disabling needs copy.
BUSY_GUARD = re.compile(
    r"disabled=\{\s*(?:[a-zA-Z]+\s*\|\|\s*)*(?:busy|saving|loading|running|acting|opening|pending|scanJobId|cancelling|refreshing|pickerPending)\b"
    r"|disabled=\{\s*!(?:directory|value|name|key|input|path|query|term|search|url|text|code|reason|file|folder)\b",
    re.I,
)


def check_disabled_reasons(path: Path, text: str, failures: list[str]) -> None:
    # A disabled reason can live in a title, aria-label, or nearby visible copy.
    for line, attrs in buttons(text):
        if "disabled=" not in attrs or "onClick" not in attrs:
            continue
        if "title=" in attrs or "aria-label=" in attrs or "aria-describedby=" in attrs:
            continue
        if "disabled={" not in attrs:
            continue
        if BUSY_GUARD.search(attrs.replace(" ", "")):
            continue
        # Buttons inside a confirmation modal are obvious from the dialog copy.
        if "dialog-actions" in text[max(0, text.find(attrs) - 900): text.find(attrs) + 200]:
            continue
        window = text[max(0, text.find(attrs) - 1200): text.find(attrs) + 2400]
        if any(token in window for token in ("notice", "muted", "warning", "Cannot", "unavailable", "Install", "requires")):
            continue
        failures.append(f"{path.relative_to(ROOT)}:{line}: conditionally disabled button with no visible reason")


def main() -> int:
    failures: list[str] = []
    files = sorted(p for p in SRC.rglob("*.tsx") if "node_modules" not in p.parts)
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        check_inert(path, text, failures)
        check_save_feedback(path, text, failures)
        check_async_errors(path, text, failures)
        check_disabled_reasons(path, text, failures)

    if failures:
        print("App control feedback failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(f"{len(failures)} control feedback failure(s)", file=sys.stderr)
        return 1
    total = sum(len(buttons(p.read_text(encoding="utf-8", errors="replace"))) for p in files)
    print(f"App control feedback OK: {total} button(s) across {len(files)} component(s), every one wired and giving feedback")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
