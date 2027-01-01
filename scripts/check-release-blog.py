#!/usr/bin/env python3
"""Fail when release blog posts drift from the release-post template.

A release is not finished when GitHub has a draft and the site still stops at
the previous version. Every `Linux Defender X.Y.Z released` post must match
the template in `docs/release/BLOG-POST-TEMPLATE.md`, link its own release,
the notes page and the download page, carry a local SVG cover and be pinned as
featured. The current Cargo version must have a post, and the release-notes
page must list it before older release posts. The same guard runs in
`check-all.sh`, `release-readiness.py`, and the Release workflow's preflight.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOG = Path("website/src/content/docs/blog")
VERSION_FILE = Path("Cargo.toml")
RELEASE_NOTES_PAGE = Path("website/src/content/docs/docs/reference/release-notes.mdx")
TEMPLATE = Path("docs/release/BLOG-POST-TEMPLATE.md")
TITLE_RE = re.compile(r"^Linux Defender (\d+\.\d+\.\d+) released$")
RAW_TITLE_RE = re.compile(
    r'^title:\s*["\']?Linux Defender (\d+\.\d+\.\d+) released["\']?\s*$', re.M
)
REQUIRED_TAGS = ("release", "security", "desktop")
REQUIRED_HEADINGS = ("What changed", "Upgrading", "Verify before you install")
FINGERPRINT = "F0325E26C3FD0BD872B623D7507AED3D98148CD6"
SECURITY_LINK = (
    "https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md"
)
HELPER_GUIDANCE = (
    "For current releases, Flatpak and AppImage release assets do not include a "
    "separately packaged privileged helper. Protected host ClamAV settings need the "
    "version- and architecture-matched helper with explicit graphical Polkit "
    "authorization; Flatpak stays sandboxed and can install that signed helper "
    "package only through an explicit authorized host action on supported Debian, "
    "Fedora, and Arch Linux hosts once matching release assets exist, while AppImage "
    "and the classic Snap bundle the matching helper executable for explicit host "
    "installation. Every other feature works without the helper, and nothing installs "
    "or starts when the app opens or exits."
)
HELPER_GUIDANCE_LEGACY = (
    "For current releases, Flatpak and AppImage release assets do not include a "
    "separately packaged privileged helper. Protected host ClamAV settings need the "
    "version- and architecture-matched helper with explicit graphical Polkit "
    "authorization; Flatpak stays sandboxed and can install that signed helper "
    "package only through an explicit authorized host action on supported "
    "Debian/Fedora hosts, while AppImage and the classic Snap bundle the matching "
    "helper executable for explicit host installation. Every other feature works "
    "without the helper, and nothing installs or starts when the app opens or exits."
)
UPGRADING_INTRO = (
    "Signed DEB and RPM helper packages, the AppImage, the Flatpak bundles, and any "
    "attached classic Snap packages are available from the release. Existing "
    "settings, scan history, quarantine, and schedules upgrade in place. Linux "
    "Defender still does not bundle ClamAV or its virus database; install and "
    "update the host engine separately."
)
STORE_STATUS = (
    "Flatpak has no Flathub listing yet, Snap has no Snap Store publication, and "
    "the AUR source recipes remain unsubmitted."
)
SIGNATURE_GUIDANCE = (
    "Check every download with `sha256sum --ignore-missing -c SHA256SUMS`, "
    "verify `SHA256SUMS.asc` against fingerprint "
    "`F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and verify the detached "
    "signatures for the AppImage assets, the RPM helper packages, the Arch Linux "
    "helper package and the Flatpak bundles; DEB packages carry their package "
    "signatures, while classic Snap packages and the SBOM are checksummed but "
    "not GPG-signed."
)
SIGNATURE_GUIDANCE_LEGACY = (
    "The Flatpak bundles and any attached classic Snap packages are checksummed "
    "but not GPG-signed by the release key; the detached signatures cover the "
    "AppImage assets and the RPM helper packages, and DEB packages carry their "
    "package signatures."
)
BOUNDARY_SENTENCE = (
    "Release automation does not run live privileged/Polkit actions, install "
    "packages, change host services, click desktop pointer/tray UI, submit "
    "externally, upload to stores, or run real malware samples; those remain "
    "documented manual verification steps."
)
ISSUE_GUIDANCE = (
    "If you find a problem, open an issue with the version, distribution, and the "
    "relevant log lines. Security reports belong in the private advisory flow "
    "described in [SECURITY.md]("
    "https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md)."
)
TEMPLATE_MARKERS = (
    'title: "Linux Defender X.Y.Z released"',
    "featured: true",
    "cover:",
    "image: ../../../assets/blog/linux-defender-X-Y-Z.svg",
    "## What changed",
    "## Upgrading",
    "## Verify before you install",
    "https://github.com/Linux-Defender/Linux-Defender/releases/tag/vX.Y.Z",
    "/Linux-Defender/docs/reference/release-notes/",
    "/Linux-Defender/docs/download/",
    "SHA256SUMS",
    FINGERPRINT,
    SECURITY_LINK,
    UPGRADING_INTRO,
    STORE_STATUS,
    HELPER_GUIDANCE,
    SIGNATURE_GUIDANCE,
    BOUNDARY_SENTENCE,
    ISSUE_GUIDANCE,
)


def collapse(text: str) -> str:
    """Collapse Markdown/newline whitespace for phrase checks."""
    return " ".join(text.split())


def scalar(raw: str) -> object:
    """Parse the small YAML scalar subset used by blog frontmatter."""
    value = raw.strip()
    if not value:
        return ""
    if value[0] in "\"'":
        try:
            parsed = ast.literal_eval(value)
        except (SyntaxError, ValueError) as exc:
            raise ValueError(f"unterminated or invalid quoted scalar: {value!r}") from exc
        if not isinstance(parsed, str):
            raise ValueError(f"quoted scalar is not a string: {value!r}")
        return parsed
    if value in ("true", "false"):
        return value == "true"
    if value in ("null", "~"):
        return None
    if value[:1] in "[{|>&*!":
        raise ValueError(f"unsupported YAML value in blog frontmatter: {value!r}")
    return value


def parse_frontmatter(block: str) -> dict:
    """Parse the simple mapping/list frontmatter blog posts use.

    Keeping this local avoids making the release preflight depend on PyYAML;
    the guard must run on a fresh runner with only the standard library.
    """
    data: dict = {}
    current_key: str | None = None
    for number, line in enumerate(block.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if line[:1] in (" ", "\t"):
            if current_key is None:
                raise ValueError(f"nested value without a key on frontmatter line {number}")
            if stripped.startswith("- "):
                if data[current_key] is None:
                    data[current_key] = []
                if not isinstance(data[current_key], list):
                    raise ValueError(f"mixed list and mapping under {current_key} on line {number}")
                data[current_key].append(scalar(stripped[2:]))
            elif ":" in stripped:
                if data[current_key] is None:
                    data[current_key] = {}
                if not isinstance(data[current_key], dict):
                    raise ValueError(f"mixed list and mapping under {current_key} on line {number}")
                key, raw = stripped.split(":", 1)
                data[current_key][key.strip()] = scalar(raw)
            else:
                raise ValueError(f"unsupported nested line {number}: {line!r}")
            continue
        if ":" not in line:
            raise ValueError(f"frontmatter line {number} is not key: value")
        key, raw = line.split(":", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise ValueError(f"unsupported frontmatter key on line {number}: {key!r}")
        current_key = key
        data[key] = None if not raw.strip() else scalar(raw)
    return data


def split_post(text: str) -> tuple[dict, str, str | None]:
    """Return (frontmatter, body, error) for a Markdown post."""
    if not text.startswith("---"):
        return {}, text, "missing YAML frontmatter"
    parts = text.split("---", 2)
    if len(parts) != 3:
        return {}, text, "unterminated YAML frontmatter"
    try:
        data = parse_frontmatter(parts[1])
    except ValueError as exc:
        return {}, parts[2], f"invalid YAML frontmatter: {exc}"
    if not isinstance(data, dict):
        return {}, parts[2], "frontmatter is not a mapping"
    return data, parts[2], None


def find_release_posts(root: Path) -> list[dict]:
    """Every blog post whose title is a release title, with parse errors kept."""
    posts: list[dict] = []
    blog = root / BLOG
    if not blog.is_dir():
        return posts
    for path in sorted(blog.glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        meta, body, error = split_post(text)
        title = meta.get("title") if isinstance(meta, dict) else ""
        match = TITLE_RE.match(title) if isinstance(title, str) else None
        if not match:
            raw = RAW_TITLE_RE.search(text)
            if raw:
                posts.append(
                    {
                        "path": path,
                        "version": raw.group(1),
                        "meta": meta if isinstance(meta, dict) else {},
                        "body": body,
                        "error": error or "title is not a quoted release title",
                    }
                )
            continue
        posts.append(
            {
                "path": path,
                "version": match.group(1),
                "meta": meta,
                "body": body,
                "error": error,
            }
        )
    return posts


def template_problems(root: Path) -> list[str]:
    path = root / TEMPLATE
    if not path.is_file():
        return [f"missing release blog template: {TEMPLATE}"]
    text = collapse(path.read_text(encoding="utf-8", errors="replace"))
    return [
        f"release blog template ({TEMPLATE}) is missing required marker: {marker}"
        for marker in TEMPLATE_MARKERS
        if marker not in text
    ]


def post_problems(root: Path, post: dict) -> list[str]:
    path: Path = post["path"]
    version: str = post["version"]
    meta: dict = post["meta"]
    body: str = post["body"]
    slug = path.stem
    problems: list[str] = []

    if post.get("error"):
        problems.append(f"{slug} has invalid frontmatter: {post['error']}")

    expected_title = f"Linux Defender {version} released"
    if meta.get("title") != expected_title:
        problems.append(f'{slug} must be titled "{expected_title}"')

    version_slug = version.replace(".", "-")
    if not re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-linux-defender-{re.escape(version_slug)}", slug):
        problems.append(
            f"{slug} must use the dated release slug "
            f"YYYY-MM-DD-linux-defender-{version_slug}"
        )

    date = meta.get("date")
    if date is None:
        problems.append(f"{slug} has no date")
    elif not re.match(r"^\d{4}-\d{2}-\d{2}", str(date)):
        problems.append(f"{slug} date is not an ISO date")
    elif re.match(r"^\d{4}-\d{2}-\d{2}", slug) and str(date)[:10] != slug[:10]:
        problems.append(f"{slug} date {str(date)[:10]} does not match its filename date {slug[:10]}")

    for key in ("description", "excerpt"):
        value = meta.get(key)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{slug} has no {key}")

    authors = meta.get("authors")
    if not (
        isinstance(authors, list)
        and any(
            author == "linuxdefender"
            or (isinstance(author, dict) and author.get("name") == "linuxdefender")
            for author in authors
        )
    ):
        problems.append(f"{slug} must list linuxdefender as an author")

    tags = meta.get("tags")
    if not isinstance(tags, list):
        problems.append(f"{slug} has no tags list")
    else:
        for tag in REQUIRED_TAGS:
            if tag not in tags:
                problems.append(f'{slug} is missing required tag "{tag}"')

    if meta.get("featured") is not True:
        problems.append(f"{slug} must set featured: true so release posts stay pinned in the blog")

    cover = meta.get("cover")
    if not isinstance(cover, dict):
        problems.append(f"{slug} has no cover block")
    else:
        if not isinstance(cover.get("alt"), str) or not cover["alt"].strip():
            problems.append(f"{slug} cover has no alt text")
        image = cover.get("image")
        expected_cover = f"../../../assets/blog/linux-defender-{version_slug}.svg"
        if image != expected_cover:
            problems.append(f"{slug} cover image must be {expected_cover}")
        elif not (path.parent / image).resolve().is_file():
            problems.append(f"{slug} cover image {image} is missing")
        elif (path.parent / image).resolve().suffix != ".svg":
            problems.append(f"{slug} cover must be a local SVG")

    release_url = f"https://github.com/Linux-Defender/Linux-Defender/releases/tag/v{version}"
    availability = f"Linux Defender {version} is available from the [GitHub release]({release_url})"
    notes_link = "/Linux-Defender/docs/reference/release-notes/"
    download_link = "/Linux-Defender/docs/download/"

    heading_matches = list(re.finditer(r"^##\s+(.+?)\s*$", body, re.M))
    headings = [match.group(1) for match in heading_matches]
    for heading in REQUIRED_HEADINGS:
        count = headings.count(heading)
        if count == 0:
            problems.append(f'{slug} is missing the "## {heading}" section')
        elif count > 1:
            problems.append(f'{slug} repeats the "## {heading}" section')
    positions = [headings.index(heading) if heading in headings else -1 for heading in REQUIRED_HEADINGS]
    if all(position != -1 for position in positions) and positions != sorted(positions):
        problems.append(f"{slug} must order the sections: " + " -> ".join(REQUIRED_HEADINGS))

    first_heading = heading_matches[0].start() if heading_matches else len(body)
    intro = body[:first_heading]
    if availability not in intro:
        problems.append(f"{slug} intro must say: {availability}")
    if release_url not in intro:
        problems.append(f"{slug} intro must link the v{version} GitHub release")
    if notes_link not in intro:
        problems.append(f"{slug} intro must link the release notes page")
    if download_link not in intro:
        problems.append(f"{slug} intro must link the download page")

    if "What changed" in headings:
        start = heading_matches[headings.index("What changed")].end()
        next_heading = next(
            (match.start() for match in heading_matches if match.start() > start), len(body)
        )
        if not re.search(r"^###\s+\S", body[start:next_heading], re.M):
            problems.append(f"{slug} must describe at least one change under ## What changed")

    if "Upgrading" in headings:
        upgrade_start = heading_matches[headings.index("Upgrading")].end()
        next_heading = next(
            (match.start() for match in heading_matches if match.start() > upgrade_start),
            len(body),
        )
        upgrade = collapse(body[upgrade_start:next_heading])
        if UPGRADING_INTRO not in upgrade:
            problems.append(
                f"{slug} Upgrading must include the shared package and upgrade guidance"
            )
        if STORE_STATUS not in upgrade:
            problems.append(
                f"{slug} Upgrading must include the shared store-availability status"
            )
        if HELPER_GUIDANCE not in upgrade and HELPER_GUIDANCE_LEGACY not in upgrade:
            problems.append(
                f"{slug} Upgrading must include the format and privileged-helper guidance"
            )

    if "Verify before you install" in headings:
        verify_start = heading_matches[headings.index("Verify before you install")].end()
        verify = collapse(body[verify_start:])
        if "SHA256SUMS" not in verify:
            problems.append(f"{slug} Verify before you install must mention SHA256SUMS")
        if FINGERPRINT not in verify:
            problems.append(f"{slug} Verify before you install must state the release fingerprint")
        if SECURITY_LINK not in verify:
            problems.append(f"{slug} Verify before you install must link SECURITY.md")
        guidance = (
            SIGNATURE_GUIDANCE
            if SIGNATURE_GUIDANCE in verify
            else SIGNATURE_GUIDANCE_LEGACY if SIGNATURE_GUIDANCE_LEGACY in verify else None
        )
        if guidance is None:
            problems.append(
                f"{slug} Verify before you install must include the shared signing guidance"
            )
        if BOUNDARY_SENTENCE not in verify:
            problems.append(
                f"{slug} Verify before you install must state the live verification boundary"
            )
        if ISSUE_GUIDANCE not in verify:
            problems.append(
                f"{slug} Verify before you install must include the shared issue/security guidance"
            )
        ordered = (guidance or SIGNATURE_GUIDANCE, BOUNDARY_SENTENCE, ISSUE_GUIDANCE)
        positions = [verify.find(part) for part in ordered]
        if all(position >= 0 for position in positions) and positions != sorted(positions):
            problems.append(
                f"{slug} Verify before you install must order: signing guidance -> live verification boundary -> issue/security guidance"
            )

    return problems


def check(root: Path = ROOT) -> list[str]:
    problems: list[str] = template_problems(root)
    posts = find_release_posts(root)
    if not posts:
        problems.append("no release blog posts found")
        return problems

    seen_versions: dict[str, str] = {}
    for post in posts:
        version = post["version"]
        if version in seen_versions:
            problems.append(
                f'version {version} has more than one release post: '
                f'{seen_versions[version]} and {post["path"].stem}'
            )
        else:
            seen_versions[version] = post["path"].stem
        problems.extend(post_problems(root, post))

    try:
        version_text = (root / VERSION_FILE).read_text(encoding="utf-8")
    except OSError:
        problems.append(f"{VERSION_FILE} is unreadable; cannot verify the current release post")
        version = ""
    else:
        match = re.search(r'^version\s*=\s*"([^"]+)"', version_text, re.M)
        if not match:
            problems.append(f"{VERSION_FILE} has no version; cannot verify the current release post")
            version = ""
        else:
            version = match.group(1)
            current = [post for post in posts if post["version"] == version]
            if not current:
                problems.append(
                    f"no release blog post for the current version {version}: "
                    f'expected a post titled "Linux Defender {version} released"'
                )

    notes_path = root / RELEASE_NOTES_PAGE
    try:
        notes = notes_path.read_text(encoding="utf-8")
    except OSError:
        problems.append(f"{RELEASE_NOTES_PAGE} is missing")
    else:
        for post in posts:
            link = f'/Linux-Defender/blog/{post["path"].stem}'
            if link not in notes:
                problems.append(f'{post["path"].stem} is missing from the release-notes page')
        if version:
            current = [post for post in posts if post["version"] == version]
            if current:
                current_link = f'/Linux-Defender/blog/{current[-1]["path"].stem}'
                current_at = notes.find(current_link)
                older_positions = [
                    notes.find(f'/Linux-Defender/blog/{post["path"].stem}')
                    for post in posts
                    if post["version"] != version
                ]
                older_positions = [position for position in older_positions if position != -1]
                if current_at != -1 and older_positions and current_at > min(older_positions):
                    problems.append(
                        f"{current[-1]['path'].stem} must be listed before older release posts "
                        "on the release-notes page"
                    )
    return problems


def main() -> int:
    problems = check()
    if problems:
        print("Release blog post problems:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print(f"{len(problems)} release blog post failure(s)", file=sys.stderr)
        return 1
    posts = find_release_posts(ROOT)
    print(
        f"Release blog OK: {len(posts)} release post(s) match the template, "
        "current release is first on the notes page and pinned as featured"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
