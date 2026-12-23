#!/usr/bin/env python3
"""Fail when Rust user-facing audit titles bypass or miss gettext extraction.

Audit section/check constructors translate their title argument at runtime, so a
raw string passed to them used to stay in English and never reach the POT.  This
guard requires every title/name literal passed to those helpers to be wrapped in
a translation call/macro, and verifies every production ``tr!`` literal exists in
the generated template.  Comments and ``#[cfg(test)]`` modules are ignored.
"""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POT = ROOT / "po/linux-defender.pot"


@dataclass(frozen=True)
class Token:
    kind: str  # ident, string, punct, other
    value: str
    line: int


def decode_string(value: str) -> str:
    out: list[str] = []
    i = 0
    escapes = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
    while i < len(value):
        ch = value[i]
        if ch != "\\" or i + 1 >= len(value):
            out.append(ch)
            i += 1
            continue
        nxt = value[i + 1]
        if nxt in escapes:
            out.append(escapes[nxt])
            i += 2
        elif nxt == "x" and i + 3 < len(value):
            try:
                out.append(chr(int(value[i + 2 : i + 4], 16)))
                i += 4
            except ValueError:
                out.append(nxt)
                i += 2
        elif nxt == "u" and i + 2 < len(value) and value[i + 2] == "{":
            end = value.find("}", i + 3)
            if end != -1:
                digits = value[i + 3 : end]
                if re.fullmatch(r"[0-9A-Fa-f]{1,6}", digits):
                    codepoint = int(digits, 16)
                    if codepoint <= 0x10FFFF:
                        out.append(chr(codepoint))
                        i = end + 1
                        continue
            out.append(nxt)
            i += 2
        else:
            out.append(nxt)
            i += 2
    return "".join(out)


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    line = 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end == -1 else end
            continue
        if text.startswith("/*", i):
            depth = 1
            i += 2
            while i < n and depth:
                if text.startswith("/*", i):
                    depth += 1
                    i += 2
                elif text.startswith("*/", i):
                    depth -= 1
                    i += 2
                else:
                    if text[i] == "\n":
                        line += 1
                    i += 1
            continue
        raw_prefix = None
        for prefix in ("br#", "r#", "br", "r"):
            if text.startswith(prefix, i):
                j = i + len(prefix)
                if prefix.endswith("#"):
                    hashes = 0
                    while j < n and text[j] == "#":
                        hashes += 1
                        j += 1
                    quote_index = j if j < n and text[j] == '"' else -1
                    if quote_index != -1:
                        closing = '"' + "#" * (hashes + 1)
                        end = text.find(closing, quote_index + 1)
                        if end != -1:
                            content = text[quote_index + 1 : end]
                            tokens.append(Token("string", content, line))
                            line += text.count("\n", i, end + len(closing))
                            i = end + len(closing)
                            raw_prefix = prefix
                            break
                elif j < n and text[j] == '"':
                    end = text.find('"', j + 1)
                    if end != -1:
                        content = text[j + 1 : end]
                        tokens.append(Token("string", content, line))
                        line += text.count("\n", i, end + 1)
                        i = end + 1
                        raw_prefix = prefix
                        break
        if raw_prefix is not None:
            continue
        if ch == '"':
            j = i + 1
            escaped = False
            while j < n:
                if text[j] == "\n" and not escaped:
                    line += 1
                if escaped:
                    escaped = False
                elif text[j] == "\\":
                    escaped = True
                elif text[j] == '"':
                    break
                j += 1
            content = text[i + 1 : j]
            tokens.append(Token("string", decode_string(content), line))
            i = j + 1
            if i <= n:
                # The loop already counted newlines only while scanning; count
                # them again deterministically from the token slice.
                line += content.count("\n") - (1 if "\n" in content else 0)
            continue
        if ch == "'":
            # Character literal such as '{' or '\n'; lifetimes stay punctuation.
            j = i + 1
            if j < n and text[j] == "\\":
                j += 2
                while j < n and text[j] != "'" and j - i < 10:
                    j += 1
                if j < n and text[j] == "'":
                    tokens.append(Token("other", text[i : j + 1], line))
                    i = j + 1
                    continue
            elif j + 1 < n and text[j + 1] == "'":
                tokens.append(Token("other", text[i : j + 2], line))
                i = j + 2
                continue
            tokens.append(Token("punct", "'", line))
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            tokens.append(Token("ident", text[i:j], line))
            i = j
            continue
        if text.startswith("::", i):
            tokens.append(Token("punct", "::", line))
            i += 2
            continue
        tokens.append(Token("punct", ch, line))
        i += 1
    return tokens


def is_cfg_test_sequence(tokens: list[Token], index: int) -> bool:
    wanted = ["#", "[", "cfg", "(", "test", ")", "]"]
    return [token.value for token in tokens[index : index + len(wanted)]] == wanted


def strip_test_modules(tokens: list[Token]) -> list[Token]:
    result: list[Token] = []
    i = 0
    while i < len(tokens):
        if is_cfg_test_sequence(tokens, i):
            j = i + 7
            if j < len(tokens) and tokens[j].value == "mod":
                k = j + 1
                while k < len(tokens) and tokens[k].value not in ("{", ";"):
                    k += 1
                if k < len(tokens) and tokens[k].value == "{":
                    depth = 1
                    k += 1
                    while k < len(tokens) and depth:
                        if tokens[k].value == "{":
                            depth += 1
                        elif tokens[k].value == "}":
                            depth -= 1
                        k += 1
                    i = k
                    continue
                if k < len(tokens) and tokens[k].value == ";":
                    i = k + 1
                    continue
        result.append(tokens[i])
        i += 1
    return result


def matching_close(tokens: list[Token], open_index: int) -> int | None:
    pairs = {"(": ")", "[": "]", "{": "}"}
    opening = tokens[open_index].value
    closing = pairs.get(opening)
    if closing is None:
        return None
    depth = 0
    for index in range(open_index, len(tokens)):
        value = tokens[index].value
        if value == opening:
            depth += 1
        elif value == closing:
            depth -= 1
            if depth == 0:
                return index
    return None


def split_args(tokens: list[Token]) -> list[list[Token]]:
    args: list[list[Token]] = []
    current: list[Token] = []
    depth = 0
    pairs = {"(": ")", "[": "]", "{": "}"}
    for token in tokens:
        if token.value in pairs:
            depth += 1
        elif token.value in pairs.values():
            depth -= 1
        if token.value == "," and depth == 0:
            args.append(current)
            current = []
        else:
            current.append(token)
    if current or args:
        args.append(current)
    return args


def wrapper_ranges(tokens: list[Token]) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token.kind == "ident" and token.value in {"tr", "trf", "trn", "trnf", "translate", "translate_plural", "translate_context"}:
            if i + 1 < len(tokens) and tokens[i + 1].value == "!":
                if i + 2 < len(tokens) and tokens[i + 2].value == "(":
                    close = matching_close(tokens, i + 2)
                    if close is not None:
                        ranges.append((i, close))
                        i += 1
                        continue
            elif i + 1 < len(tokens) and tokens[i + 1].value == "(":
                close = matching_close(tokens, i + 1)
                if close is not None:
                    ranges.append((i, close))
                    i += 1
                    continue
        i += 1
    return ranges


def inside_ranges(index: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= index <= end for start, end in ranges)


def condition_indices(tokens: list[Token]) -> set[int]:
    result: set[int] = set()
    for index, token in enumerate(tokens):
        if token.kind == "ident" and token.value == "if":
            j = index + 1
            while j < len(tokens) and tokens[j].value != "{":
                result.add(j)
                j += 1
    return result


def check_title_tokens(tokens: list[Token], call_name: str, source: str) -> list[str]:
    errors: list[str] = []
    wrappers = wrapper_ranges(tokens)
    ignorable = condition_indices(tokens)
    for index, token in enumerate(tokens):
        if token.kind != "string" or inside_ranges(index, wrappers) or index in ignorable:
            continue
        errors.append(
            f"{source}:{token.line}: raw literal passed to {call_name}: {token.value!r} (wrap it in tr!)"
        )
    return errors


def check_source_text(source: str, text: str, pot_ids: set[str]) -> list[str]:
    tokens = strip_test_modules(tokenize(text))
    errors: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token.kind != "ident":
            i += 1
            continue
        call_name = None
        argument_index = None
        open_index = None
        if token.value == "check" and (i == 0 or tokens[i - 1].value != "fn"):
            if i + 1 < len(tokens) and tokens[i + 1].value == "(":
                call_name, argument_index, open_index = "check", 2, i + 1
        elif token.value in {"AuditSection", "AuditCheck"}:
            if (
                i + 3 < len(tokens)
                and tokens[i + 1].value == "::"
                and tokens[i + 2].value == "new"
                and tokens[i + 3].value == "("
            ):
                call_name = f"{token.value}::new"
                argument_index = 2 if token.value == "AuditSection" else 1
                open_index = i + 3
        if call_name is not None and open_index is not None:
            close = matching_close(tokens, open_index)
            if close is not None:
                args = split_args(tokens[open_index + 1 : close])
                if argument_index < len(args):
                    errors.extend(check_title_tokens(args[argument_index], call_name, source))
                i = close + 1
                continue
        i += 1
    # Every production tr! literal must be in the generated template.
    i = 0
    while i < len(tokens):
        if (
            tokens[i].kind == "ident"
            and tokens[i].value == "tr"
            and i + 2 < len(tokens)
            and tokens[i + 1].value == "!"
            and tokens[i + 2].value == "("
        ):
            close = matching_close(tokens, i + 2)
            if close is not None:
                inside = tokens[i + 3 : close]
                if inside and inside[0].kind == "string" and len(inside) == 1:
                    if inside[0].value not in pot_ids:
                        errors.append(
                            f"{source}:{inside[0].line}: tr! message missing from POT: {inside[0].value!r}"
                        )
                i = close + 1
                continue
        i += 1
    return errors


def unquote(value: str) -> str:
    escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
    out: list[str] = []
    i = 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value) and value[i + 1] in escapes:
            out.append(escapes[value[i + 1]])
            i += 2
        else:
            out.append(value[i])
            i += 1
    return "".join(out)


def pot_messages() -> set[str]:
    text = POT.read_text(encoding="utf-8")
    ids: set[str] = set()
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.startswith("msgid "):
            index += 1
            continue
        parts: list[str] = []
        if line != 'msgid ""':
            match = re.match(r'^msgid "(.*)"$', line)
            if match:
                parts.append(match.group(1))
        index += 1
        while index < len(lines) and lines[index].startswith('"'):
            match = re.match(r'^"(.*)"$', lines[index])
            if match:
                parts.append(match.group(1))
            index += 1
        ids.add(unquote("".join(parts)))
    return ids


def tracked_rust_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "crates", "desktop/src-tauri"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    files = []
    for rel in result.stdout.splitlines():
        if not rel.endswith(".rs"):
            continue
        parts = Path(rel).parts
        if "tests" in parts or rel.endswith("/tests.rs"):
            continue
        files.append(ROOT / rel)
    return files


def main() -> int:
    pot_ids = pot_messages()
    errors: list[str] = []
    for path in tracked_rust_files():
        source = str(path.relative_to(ROOT))
        errors.extend(check_source_text(source, path.read_text(encoding="utf-8"), pot_ids))
    if errors:
        for error in errors:
            print(f"::error::{error}", file=sys.stderr)
        print(f"Found {len(errors)} gettext source extraction error(s).", file=sys.stderr)
        return 1
    print("Rust gettext source extraction is consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
