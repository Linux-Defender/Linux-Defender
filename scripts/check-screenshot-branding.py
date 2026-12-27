#!/usr/bin/env python3
"""Fail when a shipped screenshot changes without a branding review.

Every image in `screenshots/` is a rendering of the current Linux Defender UI,
not upstream ClamUI material. A SHA-256 manifest makes any pixel change fail
the static gate until someone reviews it and refreshes the manifest. When
Tesseract is available the checker also OCRs each PNG and rejects the old
`ClamUI` / `Dashboard` branding outright.
"""
from __future__ import annotations

import re

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "scripts/screenshot-manifest.json"
IMAGE_DIR = ROOT / "screenshots"
FORBIDDEN = ("clamui", "linx systems", "dashboard")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root: Path = ROOT) -> list[str]:
    failures: list[str] = []
    manifest_path = root / "scripts/screenshot-manifest.json"
    image_dir = root / "screenshots"
    if not manifest_path.exists():
        return ["scripts/screenshot-manifest.json is missing"]

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected: dict[str, str] = manifest.get("images", {})
    images = sorted(p for p in image_dir.glob("*.png"))

    generated = {"website/public/og-image.png"}
    for rel, reviewed_digest in expected.items():
        path = root / rel
        if not path.is_file():
            # Generated copies are created by the website build and are not
            # tracked; verify them when present, skip them in a clean checkout.
            if rel not in generated:
                failures.append(f"manifest lists missing reviewed image {rel}")
            continue
        if digest(path) != reviewed_digest:
            failures.append(f"{rel} changed; review the branding and refresh the manifest")
    for path in images:
        rel = f"screenshots/{path.name}"
        if rel not in expected:
            failures.append(f"{rel} is not in the reviewed screenshot manifest")

    # Captions in AppStream are per-image. Two UI screenshots being
    # byte-identical means one of them shows the wrong page, even if both are
    # correctly branded and pinned (a mislabeled Statistics capture shipped).
    ui_digests: dict[str, list[str]] = {}
    for path in images:
        if path.name in ("social-preview.png", "Linux-Defender-Social-Preview-1280x640.png"):
            continue  # intentional duplicate social card
        ui_digests.setdefault(digest(path), []).append(path.name)
    for names in ui_digests.values():
        if len(names) > 1:
            failures.append(
                f"UI screenshots are byte-identical: {', '.join(names)}; "
                "at least one caption is wrong"
            )

    if shutil.which("tesseract"):
        for path in images:
            try:
                text = subprocess.run(
                    ["tesseract", str(path), "stdout"], capture_output=True, text=True, check=True
                ).stdout.lower()
            except subprocess.CalledProcessError:
                failures.append(f"Tesseract could not read {path}")
                continue
            for word in FORBIDDEN:
                if word in text:
                    failures.append(f"{path.name} still shows stale branding ({word})")

    metainfo = root / "data/io.github.linux_defender.linux-defender.metainfo.xml"
    if metainfo.exists():
        images = re.findall(r"<image>([^<]+)</image>", metainfo.read_text(encoding="utf-8"))
        if not images:
            failures.append("AppStream metadata has no screenshots")
        manifest_path = root / "scripts/screenshot-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))["images"] if manifest_path.exists() else {}
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=False,
        ).stdout.strip() if (root / ".git").exists() else ""
        for url in images:
            match = re.search(r"/Linux-Defender/([0-9a-f]+)/screenshots/", url)
            if not match or len(match.group(1)) != 40:
                failures.append(f"AppStream screenshot is not pinned to a full commit SHA: {url}")
                continue
            if not (root / ".git").exists():
                continue  # unit-test fixture without repository history
            pin = match.group(1)
            rel = f"screenshots/{url.split('/screenshots/', 1)[1]}"
            blob = subprocess.run(
                ["git", "-C", str(root), "cat-file", "blob", f"{pin}:{rel}"],
                capture_output=True, check=False,
            )
            if blob.returncode != 0:
                shallow = subprocess.run(
                    ["git", "-C", str(root), "rev-parse", "--is-shallow-repository"],
                    capture_output=True, text=True, check=False,
                ).stdout.strip() == "true"
                if not shallow:
                    pin_exists = subprocess.run(
                        ["git", "-C", str(root), "cat-file", "-e", pin + "^{commit}"],
                        capture_output=True, check=False,
                    ).returncode == 0
                    if not pin_exists:
                        failures.append(f"AppStream pin is not a commit: {pin}")
                    else:
                        failures.append(f"AppStream screenshot blob missing at pinned commit: {rel}")
                    continue
                # Genuine shallow CI checkout without pinned history: verify
                # the local reviewed image while keeping the full-SHA check.
                local = root / rel
                if not local.is_file():
                    failures.append(f"AppStream screenshot not found at pinned commit: {rel}")
                elif rel in manifest and hashlib.sha256(local.read_bytes()).hexdigest() != manifest[rel]:
                    failures.append(f"AppStream screenshot does not match reviewed hash: {rel}")
            elif rel not in manifest:
                failures.append(f"AppStream screenshot is not in the reviewed manifest: {rel}")
            elif hashlib.sha256(blob.stdout).hexdigest() != manifest[rel]:
                # A reviewed screenshot refresh and the AppStream re-pin are two
                # pushes by design (one commit per push), so the refresh commit
                # legitimately reaches CI before its pin commit. Accept only when
                # the current local image matches the reviewed manifest and the
                # stale pin is the most recent screenshot commit before HEAD;
                # an unreviewed edit, a second refresh without pinning, or a
                # pin from another line of history still fails closed. Unrelated
                # commits between the previous pin and a later refresh do not
                # break the transition because they did not move any screenshot.
                local = root / rel
                changed = subprocess.run(
                    ["git", "-C", str(root), "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"],
                    capture_output=True, text=True, check=False,
                ).stdout.splitlines()
                previous_screenshot = subprocess.run(
                    ["git", "-C", str(root), "log", "-1", "--format=%H", "HEAD^",
                     "--", ":(glob)screenshots/*.png", "scripts/screenshot-manifest.json"],
                    capture_output=True, text=True, check=False,
                ).stdout.strip()
                pending_pin = (
                    pin != head
                    and pin == previous_screenshot
                    and local.is_file()
                    and hashlib.sha256(local.read_bytes()).hexdigest() == manifest[rel]
                    and any(
                        path == "scripts/screenshot-manifest.json" or path.startswith("screenshots/")
                        for path in changed
                    )
                )
                if not pending_pin:
                    failures.append(f"AppStream screenshot is stale at pinned commit: {rel}")

    return failures


def main() -> int:
    failures = check()
    if failures:
        print("Screenshot branding failures:", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1
    manifest = json.loads((ROOT / "scripts/screenshot-manifest.json").read_text(encoding="utf-8"))
    print(f"Screenshot branding OK: {len(manifest['images'])} reviewed assets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
