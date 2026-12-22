#!/usr/bin/env python3
"""Report when any reviewed upstream surface has drifted.

Three different things can change upstream, and each needs its own review:

* an imported skill's ``SKILL.md`` (hashed in ``skills-lock.json``);
* a reviewed repository head, release (tag, notes and assets) or documentation
  page (pinned in ``parity-lock.json``);
* an extra runtime release, such as the host ClamAV engine, that is not a
  parity source but still changes what the product must support;
* the open issue and pull-request tracker of a watched repository, so new
  upstream work is never missed between default-branch reviews.

Drift is reported, never auto-merged. The weekly Upstream Freshness workflow
turns the report into one issue and fails the run until the change is reviewed.
A clean run also closes the issue it opened earlier, so a fixed pin cannot leave
a stale "review needed" issue behind.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LOCK = ROOT / "skills-lock.json"
PARITY_LOCK = ROOT / "parity-lock.json"
USER_AGENT = "linux-defender-freshness"
RETRY_STATUS = {429, 500, 502, 503, 504}


class VisibleText(HTMLParser):
    """Collect readable text, dropping scripts, styles and embedded SVG."""

    SKIP = {"script", "style", "noscript", "svg", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP:
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP and self.hidden:
            self.hidden -= 1

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def fetch(url: str, *, auth: bool = False, attempts: int = 3) -> str:
    """Fetch text with a bounded retry for transient network/rate-limit answers.

    ``auth`` is only true for GitHub hosts. A GitHub token must never be sent to
    a vendor documentation site.
    """
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xml,application/json"}
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if auth and token:
        headers["Authorization"] = f"Bearer {token}"
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in RETRY_STATUS or attempt + 1 == attempts:
                raise
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            time.sleep(min(float(retry_after) if retry_after else 2 ** attempt, 10))
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
            if attempt + 1 == attempts:
                raise
            time.sleep(min(2 ** attempt, 10))
    assert last is not None
    raise last


def gh_api(path: str) -> Any:
    """Ask the authenticated GitHub CLI, used when the anonymous API throttles."""
    result = subprocess.run(
        ["gh", "api", path],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip()
        # A repository with no published release is not a failed fetch. The
        # anonymous API answers 403 when it is throttled, so the authenticated
        # fallback's 404 is the only way to tell "no release" from "no answer".
        if "HTTP 404" in stderr or "Not Found" in stderr:
            return None
        raise RuntimeError(stderr or f"gh api {path} failed")
    if not result.stdout.strip():
        return None
    return json.loads(result.stdout)


def github_json(path: str) -> Any:
    """A GitHub API GET that falls back to the authenticated client.

    ``None`` means the resource does not exist (for example a repository with
    no published release); any other failure is raised so it is reported.
    """
    try:
        return json.loads(fetch(f"https://api.github.com/{path}", auth=True))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        try:
            return gh_api(path)
        except Exception:
            raise exc
    except Exception:
        return gh_api(path)


def gh_default_branch(source: str) -> str | None:
    """Default branch through the authenticated gh client, for a throttled API."""
    try:
        data = gh_api(f"repos/{source}")
    except Exception:
        return None
    branch = data.get("default_branch") if isinstance(data, dict) else None
    return branch if isinstance(branch, str) and branch else None


def default_branch(source: str) -> str:
    url = f"https://api.github.com/repos/{source}"
    try:
        data = json.loads(fetch(url, auth=True))
    except Exception:
        # The anonymous API allows 60 requests an hour per address; a shared
        # runner (or a machine that just asked about the parity pins) exhausts
        # that easily. Asking the same question through the authenticated client
        # keeps a rate limit from being reported as a fetch failure, which
        # would otherwise look like a broken skill source.
        branch = gh_default_branch(source)
        if not branch:
            raise
        return branch
    branch = data.get("default_branch")
    if not isinstance(branch, str) or not branch:
        raise RuntimeError(f"no default_branch for {source}")
    return branch


def gh_head(source: str) -> str | None:
    """Current default-branch commit through the authenticated gh client."""
    try:
        data = gh_api(f"repos/{source}/commits?per_page=1")
    except Exception:
        return None
    if not isinstance(data, list) or not data:
        return None
    sha = data[0].get("sha") if isinstance(data[0], dict) else None
    return sha if isinstance(sha, str) and len(sha) == 40 else None


def latest_release(source: str) -> dict[str, Any] | None:
    """The repository's latest non-draft, non-prerelease GitHub release."""
    data = github_json(f"repos/{source}/releases/latest")
    if data is None:
        return None
    if not isinstance(data, dict):
        raise RuntimeError(f"release response for {source} is not an object")
    return data


def release_fingerprint(release: dict[str, Any] | None) -> dict[str, str | None]:
    """A stable description of a release: tag, notes and every asset.

    Download counters and timestamps that GitHub bumps on an edit are excluded;
    tag, release notes, asset names, sizes and digests are included so an
    upstream re-upload with the same tag is still a reviewable change.
    """
    if release is None:
        return {"tag": None, "digest": None}
    assets = sorted(
        [
            [
                str(asset.get("name") or ""),
                int(asset.get("size") or 0),
                str(asset.get("digest") or ""),
            ]
            for asset in release.get("assets") or []
            if isinstance(asset, dict)
        ]
    )
    payload = {
        "tag": release.get("tag_name"),
        "name": release.get("name") or "",
        "body": release.get("body") or "",
        "published_at": release.get("published_at") or "",
        "assets": assets,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return {"tag": str(payload["tag"]) if payload["tag"] else None, "digest": digest}


def surface_fingerprint(surface: dict[str, Any]) -> str:
    """Hash the readable text of a page, or the sorted URL list of a sitemap."""
    url = str(surface.get("url") or "")
    kind = surface.get("kind")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"surface URL must be https: {url!r}")
    try:
        address = ipaddress.ip_address(parsed.hostname)
    except ValueError:
        address = None
    if address is not None and (address.is_private or address.is_loopback or address.is_reserved):
        raise ValueError(f"surface URL points at a private address: {url!r}")

    body = fetch(url)
    if kind == "page":
        parser = VisibleText()
        parser.feed(body)
        text = " ".join(" ".join(parser.parts).split())
    elif kind == "sitemap":
        urls = sorted(re.findall(r"<loc>\s*(.*?)\s*</loc>", body))
        if not urls:
            raise ValueError(f"sitemap has no <loc> entries: {url!r}")
        text = "\n".join(urls)
    else:
        raise ValueError(f"unknown surface kind {kind!r}")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def check_skill(name: str, meta: dict[str, Any]) -> tuple[dict[str, str] | None, str | None]:
    expected = meta.get("upstreamHash")
    if not expected:
        return None, f"{name}: skills-lock.json lost upstreamHash"
    try:
        branch = default_branch(meta["source"])
        url = (
            f"https://raw.githubusercontent.com/{meta['source']}/{branch}/"
            f"{meta['skillPath']}"
        )
        actual = hashlib.sha256(fetch(url, auth=True).encode("utf-8")).hexdigest()
        if actual != expected:
            return {
                "kind": "skill",
                "skill": name,
                "source": meta["source"],
                "skillPath": meta["skillPath"],
                "branch": branch,
                "expected": expected,
                "actual": actual,
                "url": url,
            }, None
        return None, None
    except Exception as exc:  # network failures are reported, not fatal
        return None, f"{name}: {type(exc).__name__}: {exc}"


def check_release(
    name: str, source: str, pin: Any
) -> tuple[dict[str, str] | None, str | None]:
    if not isinstance(pin, dict) or "tag" not in pin or "digest" not in pin:
        return None, f"{name}: parity-lock.json lost its release pin"
    try:
        current = release_fingerprint(latest_release(source))
        if current["tag"] != pin["tag"] or current["digest"] != pin["digest"]:
            url = (
                f"https://github.com/{source}/releases/tag/{current['tag']}"
                if current["tag"]
                else f"https://github.com/{source}/releases"
            )
            return {
                "kind": "release",
                "source": name,
                "repository": source,
                "reviewedTag": str(pin["tag"]) if pin["tag"] else "",
                "currentTag": str(current["tag"]) if current["tag"] else "",
                "reviewedDigest": str(pin["digest"]) if pin["digest"] else "",
                "currentDigest": str(current["digest"]) if current["digest"] else "",
                "url": url,
            }, None
        return None, None
    except Exception as exc:
        return None, f"{name} release: {type(exc).__name__}: {exc}"


def check_surface(surface: dict[str, Any]) -> tuple[dict[str, str] | None, str | None]:
    surface_id = str(surface.get("id") or "unnamed")
    expected = surface.get("sha256")
    if not isinstance(expected, str) or not expected:
        return None, f"{surface_id}: parity-lock.json lost its surface sha256"
    try:
        current = surface_fingerprint(surface)
        if current != expected:
            return {
                "kind": "site",
                "id": surface_id,
                "url": str(surface.get("url") or ""),
                "expected": expected,
                "actual": current,
            }, None
        return None, None
    except Exception as exc:
        return None, f"{surface_id}: {type(exc).__name__}: {exc}"


def check_extra_release(release: dict[str, Any]) -> tuple[dict[str, str] | None, str | None]:
    release_id = str(release.get("id") or "unnamed")
    source = release.get("source")
    pin = release.get("release")
    if not isinstance(source, str) or not isinstance(pin, dict):
        return None, f"{release_id}: parity-lock.json lost its release source or pin"
    return check_release(release_id, source, pin)


def github_paginated(path: str) -> list[dict[str, Any]]:
    """Fetch every page of a GitHub list endpoint, bounded to avoid abuse."""
    items: list[dict[str, Any]] = []
    separator = "&" if "?" in path else "?"
    for page in range(1, 11):
        data = github_json(f"{path}{separator}page={page}")
        if not isinstance(data, list):
            raise RuntimeError(f"GitHub list response for {path} is not an array")
        items.extend(item for item in data if isinstance(item, dict))
        if len(data) < 100:
            break
    return items


def tracker_items(source: str, tracker_kind: str) -> list[dict[str, Any]]:
    """Return normalized open issues or pull requests, newest activity first."""
    if tracker_kind == "issues":
        raw = github_paginated(
            f"repos/{source}/issues?state=open&per_page=100&sort=updated&direction=desc"
        )
        return [
            {
                "number": int(item.get("number") or 0),
                "title": str(item.get("title") or ""),
                "body": str(item.get("body") or ""),
                "state": str(item.get("state") or ""),
                "labels": sorted(
                    str(label.get("name") or "")
                    for label in item.get("labels") or []
                    if isinstance(label, dict)
                ),
                "author": str((item.get("user") or {}).get("login") or ""),
                "updatedAt": str(item.get("updated_at") or ""),
            }
            for item in raw
            if "pull_request" not in item
        ]
    if tracker_kind == "pulls":
        raw = github_paginated(
            f"repos/{source}/pulls?state=open&per_page=100&sort=updated&direction=desc"
        )
        return [
            {
                "number": int(item.get("number") or 0),
                "title": str(item.get("title") or ""),
                "body": str(item.get("body") or ""),
                "state": str(item.get("state") or ""),
                "draft": bool(item.get("draft")),
                "head": str((item.get("head") or {}).get("sha") or ""),
                "base": str((item.get("base") or {}).get("ref") or ""),
                "labels": sorted(
                    str(label.get("name") or "")
                    for label in item.get("labels") or []
                    if isinstance(label, dict)
                ),
                "author": str((item.get("user") or {}).get("login") or ""),
                "updatedAt": str(item.get("updated_at") or ""),
            }
            for item in raw
        ]
    raise ValueError(f"unknown tracker kind {tracker_kind!r}")


def tracker_fingerprint(items: list[dict[str, Any]]) -> str:
    """Hash the complete reviewed open-work snapshot deterministically."""
    canonical = sorted(items, key=lambda item: int(item.get("number") or 0))
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def check_tracker(tracker: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    tracker_id = str(tracker.get("id") or "unnamed")
    source = tracker.get("source")
    tracker_kind = tracker.get("kind")
    expected = tracker.get("sha256")
    if not isinstance(source, str) or tracker_kind not in ("issues", "pulls"):
        return None, f"{tracker_id}: parity-lock.json lost its tracker source or kind"
    if not isinstance(expected, str) or not expected:
        return None, f"{tracker_id}: parity-lock.json lost its tracker sha256"
    try:
        items = tracker_items(source, tracker_kind)
        current = tracker_fingerprint(items)
        if current != expected:
            path = "issues" if tracker_kind == "issues" else "pulls"
            return {
                "kind": "tracker",
                "id": tracker_id,
                "source": source,
                "trackerKind": tracker_kind,
                "reviewedCount": int(tracker.get("count") or 0),
                "currentCount": len(items),
                "reviewedDigest": expected,
                "currentDigest": current,
                "url": f"https://github.com/{source}/{path}",
            }, None
        return None, None
    except Exception as exc:
        return None, f"{tracker_id}: {type(exc).__name__}: {exc}"


def collect() -> dict[str, Any]:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))["skills"]
    drift: list[dict[str, str]] = []
    errors: list[str] = []

    for name, meta in sorted(lock.items()):
        entry, error = check_skill(name, meta)
        if entry:
            drift.append(entry)
        if error:
            errors.append(error)

    parity = json.loads(PARITY_LOCK.read_text(encoding="utf-8"))
    for name, meta in sorted(parity.get("sources", {}).items()):
        expected = meta.get("commit")
        if not expected:
            errors.append(f"{name}: parity-lock.json lost commit pin")
        else:
            try:
                try:
                    data = json.loads(
                        fetch(f"https://api.github.com/repos/{meta['source']}/commits?per_page=1", auth=True)
                    )
                    actual = data[0]["sha"]
                except Exception:
                    # The anonymous API is rate limited to 60 requests an hour on
                    # a shared runner; the authenticated client answers the same
                    # question and a genuinely wrong pin still fails here.
                    actual = gh_head(meta["source"])
                    if not actual:
                        raise
                if actual != expected:
                    drift.append({
                        "kind": "repository",
                        "source": name,
                        "repository": meta["source"],
                        "reviewed": expected,
                        "current": actual,
                        "url": f"https://github.com/{meta['source']}/commits/{actual}",
                    })
            except Exception as exc:
                errors.append(f"{name}: {type(exc).__name__}: {exc}")
        release_entry, release_error = check_release(name, meta["source"], meta.get("release"))
        if release_entry:
            drift.append(release_entry)
        if release_error:
            errors.append(release_error)

    for surface in parity.get("surfaces", []):
        if not isinstance(surface, dict):
            errors.append("surface entry is not an object")
            continue
        entry, error = check_surface(surface)
        if entry:
            drift.append(entry)
        if error:
            errors.append(error)

    for release in parity.get("releases", []):
        if not isinstance(release, dict):
            errors.append("extra release entry is not an object")
            continue
        entry, error = check_extra_release(release)
        if entry:
            drift.append(entry)
        if error:
            errors.append(error)

    for tracker in parity.get("trackers", []):
        if not isinstance(tracker, dict):
            errors.append("tracker entry is not an object")
            continue
        entry, error = check_tracker(tracker)
        if entry:
            drift.append(entry)
        if error:
            errors.append(error)

    counts = {kind: 0 for kind in ("skill", "repository", "release", "site", "tracker")}
    for entry in drift:
        counts[entry["kind"]] += 1
    return {"drift": drift, "errors": errors, "counts": counts}


def render_issue(report: dict[str, Any], run_url: str) -> tuple[str, str]:
    counts = report.get("counts") or {}
    skills = int(counts.get("skill", 0))
    repos = int(counts.get("repository", 0))
    releases = int(counts.get("release", 0))
    sites = int(counts.get("site", 0))
    trackers = int(counts.get("tracker", 0))
    errors = report.get("errors") or []
    if skills and not (repos or releases or sites or trackers):
        title = "Upstream skill freshness review needed"
    elif not skills and (repos or releases or sites or trackers):
        title = "Upstream parity review needed"
    else:
        title = "Upstream freshness review needed"

    lines = [
        "# Upstream freshness review",
        "",
        "The scheduled check found work that needs a review. Each section is a",
        "different task; review the change before refreshing its pin.",
        "",
        f"- Imported skills: **{skills}**",
        f"- Repository heads: **{repos}**",
        f"- Releases (app assets and notes): **{releases}**",
        f"- Sites and docs: **{sites}**",
        f"- Open issues and pull requests: **{trackers}**",
        f"- Fetch errors: **{len(errors)}**",
        f"- Run: {run_url}",
        "",
    ]

    sections = {
        "skill": "Imported skills",
        "repository": "Repository heads",
        "release": "Releases",
        "site": "Sites and docs",
        "tracker": "Open issues and pull requests",
    }
    for kind, heading in sections.items():
        entries = [entry for entry in report.get("drift", []) if entry.get("kind") == kind]
        if not entries:
            continue
        lines += [f"## {heading}", ""]
        for entry in entries:
            if kind == "skill":
                lines.append(f"- **{entry['skill']}** — `{entry['source']}/{entry['skillPath']}`")
                lines.append(f"  expected `{entry['expected']}`, current `{entry['actual']}`")
                lines.append(f"  {entry['url']}")
            elif kind == "repository":
                lines.append(f"- **{entry['source']}** — `{entry['repository']}`")
                lines.append(f"  reviewed `{entry['reviewed'][:12]}`, current `{entry['current'][:12]}`")
                lines.append(f"  {entry['url']}")
            elif kind == "release":
                lines.append(f"- **{entry['source']}** — `{entry['repository']}`")
                lines.append(f"  reviewed tag `{entry['reviewedTag'] or 'none'}`, current tag `{entry['currentTag'] or 'none'}`")
                lines.append(f"  notes/assets digest changed: `{str(entry['currentDigest'])[:16]}…`")
                lines.append(f"  {entry['url']}")
            elif kind == "site":
                lines.append(f"- **{entry['id']}** — {entry['url']}")
                lines.append(f"  fingerprint `{entry['actual'][:16]}…`")
            else:
                lines.append(f"- **{entry['id']}** — {entry['url']}")
                lines.append(
                    f"  reviewed {entry.get('reviewedCount', 0)} open, current {entry.get('currentCount', 0)} open"
                )
                lines.append(f"  snapshot `{str(entry.get('currentDigest', ''))[:16]}…`")
        lines.append("")

    if errors:
        lines += ["## Fetch errors", "", *[f"- {error}" for error in errors], ""]

    lines += [
        "## How to resolve",
        "",
        "- **Imported skill:** review the upstream diff and license, update the",
        "  payload in `ai/skills`, keep the Linux Defender enforcement section,",
        "  then refresh `upstreamHash`, `computedHash` and `reviewedUpstreamAt` in",
        "  `skills-lock.json`.",
        "- **Repository head:** review the new commits one at a time, port what",
        "  applies, then re-pin `commit` and `reviewedAt` together with the parity",
        "  notes.",
        "- **Release:** read the release notes and confirm the asset set; port",
        "  applicable behavior, then re-pin `release.tag`, `release.digest` and",
        "  `release.reviewedAt`.",
        "- **Site/docs:** read the changed page(s), port what applies, then refresh",
        "  the surface `sha256` and `reviewedAt`.",
        "- **Open issues and pull requests:** review every new, edited or closed",
        "  item and any new commits on open pull requests, port what applies, then",
        "  refresh the tracker `sha256`, `count` and `reviewedAt`.",
        "",
        "Never auto-merge unreviewed upstream content. A clean run closes this",
        "issue automatically.",
        "",
    ]
    return title, "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--render-issue",
        metavar="REPORT",
        help="render an existing report JSON as the review issue body and exit",
    )
    parser.add_argument(
        "--run-url",
        default="",
        help="workflow run URL to include in the rendered issue",
    )
    args = parser.parse_args(argv)

    if args.render_issue:
        report = json.loads(Path(args.render_issue).read_text(encoding="utf-8"))
        title, body = render_issue(report, args.run_url)
        print(json.dumps({"title": title, "body": body}))
        return 0

    report = collect()
    print(json.dumps(report, indent=2))
    drift = len(report["drift"])
    errors = len(report["errors"])
    if drift or errors:
        print(
            f"\n{drift} reviewed upstream surface(s) drifted, {errors} fetch error(s). "
            "Review before refreshing skills-lock.json, parity-lock.json, or the imported payloads.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
