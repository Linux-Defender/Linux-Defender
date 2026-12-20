#!/usr/bin/env python3
"""Prove the shipped screenshots still show the current UI.

`check-screenshot-branding.py` can only prove that a *reviewed* pixel has not
changed since it was hashed. It cannot notice that the UI moved and nobody
re-captured, which is how eight AppStream screenshots went stale while every
gate stayed green.

This re-captures the set from the visual harness and compares it to what is
committed. It needs the harness to be up (see the consistency workflow, which
starts `bunx vite` on 1420 first), so it is a CI/deep-audit check rather than
part of `check-all.sh`.

Comparison is by pixel, not by byte, because two captures of the same UI can
differ by a few dozen antialiased pixels when a glyph lands on a different
subpixel boundary. A changed label, button row, or card moves thousands. The
tolerance below is well under the smallest real change and well over the noise.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import signal
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = ROOT / "screenshots"
CAPTURE = ROOT / "scripts" / "capture-screenshots.mjs"
FRESH = Path("/tmp/screenshot-check")
HARNESS_URL = os.environ.get("HARNESS_URL", "http://127.0.0.1:1420/visual-harness.html")
SERVER_LOG = Path("/tmp/vite-screens.log")

# 0.2% of a 900x700 image is 1260 pixels. Measured noise between two captures of
# an unchanged UI was <= 84 pixels; the stale scan page differed by far more.
MAX_DIFF_FRACTION = 0.002

# Files whose change can move a pixel the screenshots show. Scoped to the visual
# surface on purpose: a Rust fix or a translation does not need a re-capture.
VISUAL_SOURCES = (
    "desktop/src/pages",
    "desktop/src/components",
    "desktop/src/styles.css",
    "desktop/src/App.tsx",
    "desktop/src/appIndex.ts",
    "desktop/src/SectionIndex.tsx",
    "desktop/src/Icon.tsx",
    "desktop/src/SummaryCard.tsx",
    "desktop/src/HelpLink.tsx",
)
VERIFIED = "screenshots/verified.json"


def visual_sources_digest(root: Path) -> str:
    """Hash the exact visual-source content and paths, immune to git rewrites.

    A content digest lets the verification record live in the same commit as
    the UI change it proves, so one commit is enough for a visual change and
    every commit can be pushed on its own as a workflow-triggering tip.
    """
    files: list[Path] = []
    for source in VISUAL_SOURCES:
        path = root / source
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(p for p in path.rglob("*") if p.is_file())
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(len(data)).encode("ascii"))
        digest.update(b"\0")
        digest.update(data)
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def read_png(data: bytes) -> tuple[int, int, list[bytearray]]:
    """Decode an 8-bit RGB/RGBA PNG into rows. Stdlib only, so the gate runs anywhere."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    width = height = depth = color = None
    idat = b""
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        if kind == b"IHDR":
            width, height, depth, color = struct.unpack(">IIBB", chunk[:10])
        elif kind == b"IDAT":
            idat += chunk
        pos += 12 + length
    if depth != 8 or color not in (2, 6):
        raise ValueError(f"unsupported PNG (depth {depth}, color type {color})")
    channels = 3 if color == 2 else 4
    raw = zlib.decompress(idat)
    stride = width * channels + 1
    rows: list[bytearray] = []
    prior = bytearray(width * channels)
    for y in range(height):
        offset = y * stride
        filter_type = raw[offset]
        line = bytearray(raw[offset + 1 : offset + stride])
        if filter_type == 1:
            for x in range(channels, len(line)):
                line[x] = (line[x] + line[x - channels]) & 0xFF
        elif filter_type == 2:
            for x in range(len(line)):
                line[x] = (line[x] + prior[x]) & 0xFF
        elif filter_type == 3:
            for x in range(len(line)):
                left = line[x - channels] if x >= channels else 0
                line[x] = (line[x] + ((left + prior[x]) >> 1)) & 0xFF
        elif filter_type == 4:
            for x in range(len(line)):
                left = line[x - channels] if x >= channels else 0
                up = prior[x]
                up_left = prior[x - channels] if x >= channels else 0
                pa, pb, pc = abs(up - up_left), abs(left - up_left), abs(left + up - 2 * up_left)
                predictor = left if (pa <= pb and pa <= pc) else (up if pb <= pc else up_left)
                line[x] = (line[x] + predictor) & 0xFF
        rows.append(line)
        prior = line
    return width, height, rows


def diff_fraction(old: bytes, new: bytes) -> tuple[float, str]:
    old_w, old_h, old_rows = read_png(old)
    new_w, new_h, new_rows = read_png(new)
    if (old_w, old_h) != (new_w, new_h):
        return 1.0, f"size {old_w}x{old_h} is now {new_w}x{new_h}"
    differing = 0
    first: tuple[int, int] | None = None
    last: tuple[int, int] | None = None
    for y in range(old_h):
        a, b = old_rows[y], new_rows[y]
        for x in range(old_w):
            if a[x * 3 : x * 3 + 3] != b[x * 3 : x * 3 + 3]:
                differing += 1
                if first is None:
                    first = (x, y)
                last = (x, y)
    total = old_w * old_h
    if not differing:
        return 0.0, "identical"
    where = f"x{first[0]}-{last[0]} y{first[1]}-{last[1]}" if first and last else "?"
    return differing / total, f"{differing} px differ ({where})"


def harness_up(url: str = HARNESS_URL, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


@contextlib.contextmanager
def served(root: Path):
    """Bring the visual harness up if it is not already, and stop it again.

    The server is started in its own session so the whole process group can be
    stopped on the way out; a server the owner already runs on 1420 is reused and
    left alone.
    """
    if harness_up():
        yield
        return
    log = SERVER_LOG.open("wb")
    server = subprocess.Popen(  # noqa: S603 - fixed argv, repository-known command
        ["bash", "-lc", "cd desktop && exec bunx vite --port 1420 --strictPort"],
        cwd=str(root),
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if harness_up():
                break
            if server.poll() is not None:
                raise SystemExit(f"the dev server exited; see {SERVER_LOG}")
            time.sleep(1)
        else:
            raise SystemExit(f"the visual harness did not answer within 90s; see {SERVER_LOG}")
        yield
    finally:
        if server.poll() is None:
            with contextlib.suppress(OSError):
                os.killpg(os.getpgid(server.pid), signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            server.wait(timeout=10)
        log.close()


def capture(root: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["bun", str(CAPTURE), "--check"],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "SCREENSHOT_OUT": str(out)},
    )
    if result.returncode != 0:
        print(result.stdout, file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        raise SystemExit(
            "the visual harness could not be captured; is `bunx vite --port 1420` running?"
        )


def git_env() -> dict[str, str]:
    """A git environment without the caller's repository.

    Git exports GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE to hooks, so a checker
    run from pre-push would otherwise read (and, with a careless fixture, write)
    the repository it is checking instead of the tree it was pointed at.
    """
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def newest_commit(root: Path, *paths: str) -> str | None:
    """The most recent commit that touched any of `paths`, as a full SHA."""
    result = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%H", "--", *paths],
        capture_output=True,
        text=True,
        check=False,
        env=git_env(),
    )
    return result.stdout.strip() or None


def newest_commit_line(root: Path, *paths: str) -> str | None:
    """The same commit as "abc1234 2026-12-15", for the message a reader sees."""
    result = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%h %cs", "--", *paths],
        capture_output=True,
        text=True,
        check=False,
        env=git_env(),
    )
    return result.stdout.strip() or None


def newest_commit_epoch(root: Path, *paths: str) -> int | None:
    """The same commit as a unix timestamp, so dates compare as numbers."""
    result = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--format=%ct", "--", *paths],
        capture_output=True,
        text=True,
        check=False,
        env=git_env(),
    )
    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def record_verification(root: Path, when: float | None = None) -> None:
    """Write down exactly which visual UI content the captures were checked against.

    The screenshots' own commit cannot be the evidence: a change that leaves every
    pixel identical is still a change, and re-recording identical PNGs produces no
    commit at all. The content digest records the actual visual source tree, so
    the record can be committed together with the UI change it proves; the commit
    and timestamp fields stay as human-readable provenance for older tools.
    """
    ui = newest_commit(root, *VISUAL_SOURCES)
    line = newest_commit_line(root, *VISUAL_SOURCES)
    payload = {
        "ui_digest": visual_sources_digest(root),
        "ui_commit": ui,
        "ui_commit_line": line,
        "verified_epoch": int(when if when is not None else time.time()),
    }
    (root / VERIFIED).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def read_verification(root: Path) -> dict | None:
    path = root / VERIFIED
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def is_ancestor(root: Path, older: str, newer: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(root), "merge-base", "--is-ancestor", older, newer],
        capture_output=True,
        check=False,
        env=git_env(),
    )
    return result.returncode == 0


def provenance(root: Path) -> list[str]:
    """The environment-independent half of this gate.

    A pixel comparison only means something on the machine that captured the
    set: CI's Chromium lays text out differently from a desktop and every image
    differed by 3-37%, which is a fact about fonts, not about the app. History is
    portable, and it catches the failure that actually happened: the UI moved and
    nobody re-captured. Stated as "the screenshots must be refreshed at least as
    recently as the visual surface they show".

    The evidence is `screenshots/verified.json`, written by `--capture`. It records
    a SHA-256 digest of the exact visual-source content, so a visual change and its
    reverification can live in the same commit and the commit can be pushed alone.
    Legacy records without `ui_digest` fall back to the original commit-ancestry
    and timestamp signals, where either one can fail it:

    - **ancestry** - the recorded UI commit must contain the newest visual-surface
      commit, proven with `merge-base --is-ancestor`.
    - **timestamps** - the capture must not predate the change in seconds; this
      catches a history rewrite where the recorded commit is newer but not a
      descendant.
    """
    record = read_verification(root)
    if record is None:
        return [
            f"there is no {VERIFIED}: nothing records which UI content the screenshots were "
            "checked against. Run scripts/check-screenshot-freshness.py --capture --serve"
        ]
    if "ui_digest" in record:
        recorded_digest = record.get("ui_digest")
        if not isinstance(recorded_digest, str) or not recorded_digest:
            return [f"{VERIFIED} has an invalid ui_digest"]
        actual_digest = visual_sources_digest(root)
        if recorded_digest == actual_digest:
            return []
        ui_line = (
            newest_commit_line(root, *VISUAL_SOURCES)
            or record.get("ui_commit_line")
            or "the current working tree"
        )
        return [
            f"the visual UI content ({ui_line}) no longer matches the verified capture "
            f"(content digest changed): re-capture, review, and refresh the manifest "
            "and the AppStream pin"
        ]

    ui = newest_commit(root, *VISUAL_SOURCES)
    if not ui:
        return []
    recorded = record.get("ui_commit")
    if not isinstance(recorded, str) or not recorded:
        return [f"{VERIFIED} does not name a ui_commit"]

    stale: list[str] = []
    if recorded != ui and not is_ancestor(root, ui, recorded):
        stale.append("ancestry")
    verified_epoch = int(record.get("verified_epoch") or 0)
    ui_epoch = newest_commit_epoch(root, *VISUAL_SOURCES)
    if ui_epoch is not None and ui_epoch > verified_epoch:
        stale.append("timestamp")

    if not stale:
        return []
    ui_line = newest_commit_line(root, *VISUAL_SOURCES) or ui[:8]
    recorded_line = record.get("ui_commit_line") or recorded[:8]
    return [
        f"the visual UI changed in {ui_line}, but the screenshots were last verified in "
        f"{recorded_line} ({' and '.join(stale)} say stale): "
        "re-capture, review, and refresh the manifest and the AppStream pin"
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--capture", action="store_true", help="re-capture before comparing")
    parser.add_argument("--fresh", type=Path, default=FRESH, help="where --capture writes")
    parser.add_argument("--serve", action="store_true", help="start the dev server if it is not up")
    parser.add_argument(
        "--provenance",
        action="store_true",
        help="check history instead of pixels (portable; used in CI where fonts differ)",
    )
    parser.add_argument("--tolerance", type=float, default=MAX_DIFF_FRACTION)
    args = parser.parse_args(argv)
    root: Path = args.root
    if args.provenance:
        failures = provenance(root)
        if failures:
            print("Screenshot freshness failures:", file=sys.stderr)
            for failure in failures:
                print(f"  {failure}", file=sys.stderr)
            return 1
        print("Screenshot freshness OK: the screenshots are at least as new as the UI they show")
        return 0

    fresh_dir: Path = args.fresh
    if args.capture:
        if args.serve:
            with served(root):
                capture(root, fresh_dir)
        else:
            capture(root, fresh_dir)
        record_verification(root)

    shipped = root / "screenshots"
    refreshed = fresh_dir if args.capture or fresh_dir.exists() else None
    if refreshed is None:
        print("No capture to compare; pass --capture or run scripts/capture-screenshots.mjs --check.")
        return 1

    failures: list[str] = []
    checked = 0
    # The harness names what it writes `<view>-2026-12e.png`. Social preview art
    # also lives in this folder but is not a UI capture; the branding gate owns
    # those, and reporting them as "not captured" would be noise.
    for image in sorted(shipped.glob("*-2026-12e.png")):
        fresh = refreshed / image.name
        if not fresh.is_file():
            failures.append(f"screenshots/{image.name} was not captured at all")
            continue
        checked += 1
        try:
            fraction, note = diff_fraction(image.read_bytes(), fresh.read_bytes())
        except ValueError as error:
            failures.append(f"screenshots/{image.name} cannot be compared: {error}")
            continue
        if fraction > args.tolerance:
            failures.append(
                f"screenshots/{image.name} no longer matches the live UI: {note} "
                f"({fraction:.2%} of pixels, tolerance {args.tolerance:.2%})"
            )

    if failures:
        print("Screenshot freshness failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        print(
            "Re-capture with `bun scripts/capture-screenshots.mjs`, review the images, then refresh\n"
            "scripts/screenshot-manifest.json and the AppStream pin before committing.",
            file=sys.stderr,
        )
        return 1
    print(f"Screenshot freshness OK: {checked} shipped image(s) match the live UI")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
