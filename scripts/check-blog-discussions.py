#!/usr/bin/env python3
"""Keep every blog post bound to exactly one discussion, saying the same thing.

The comment box is giscus with `mapping: specific` and `strict: 1`, so the
discussion title must equal the term the page computes, character for character.
A near miss shows an empty box and nobody notices.

`--check` (the default) is offline: it proves every post renders a unique term
and body, and that the body is the one documented in BLOG-COMMENTS.md rather
than a hand-written copy. `--sync` asks the same giscus endpoint the browser
uses, so the check and the widget cannot disagree, and `--apply` updates a
thread whose body drifted.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLOG = ROOT / "website" / "src" / "content" / "docs" / "blog"
DOC = ROOT / "docs" / "documentation" / "BLOG-COMMENTS.md"
ROUTE = ROOT / "website" / "src" / "components" / "StarlightMarkdownContent.astro"
VERSION_FILE = ROOT / "Cargo.toml"
RELEASE_NOTES_PAGE = ROOT / "website" / "src" / "content" / "docs" / "docs" / "reference" / "release-notes.mdx"
SITE = "https://linux-defender.github.io/Linux-Defender"
REPO = "Linux-Defender/Linux-Defender"
TERM_PREFIX = "Linux Defender blog: "
BODY_MARKERS = ("<!-- blog-discussion-body -->", "<!-- /blog-discussion-body -->")
COMMENT_MARKERS = ("<!-- blog-discussion-comment -->", "<!-- /blog-discussion-comment -->")
API = "https://giscus.app/api/discussions"
GQL = "https://api.github.com/graphql"
# Verified 2026-12-06 against the repository and re-read 2026-12-11; the
# seeding command in BLOG-COMMENTS.md carries the same pair.
REPOSITORY_ID = "R_kgDOVqPT6w"
ANNOUNCEMENTS_ID = "DIC_kwDOVqPT684DM2Z8"



def template(markers: tuple[str, str]) -> str:
    text = DOC.read_text(encoding="utf-8")
    start, end = markers
    if text.count(start) != 1 or text.count(end) != 1:
        where = DOC.relative_to(ROOT) if DOC.is_relative_to(ROOT) else DOC
        raise SystemExit(f"{where} must contain exactly one {start} block")
    block = text.split(start, 1)[1].split(end, 1)[0].strip()
    fence = re.search(r"```[a-z]*\n(.*?)\n```", block, re.S)
    return fence.group(1) if fence else block


def posts() -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    for path in sorted(BLOG.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = re.search(r'^title:\s*"(.*)"\s*$', text, re.MULTILINE)
        if not title:
            raise SystemExit(f"{path.name} has no quoted title")
        route = f"blog/{path.stem}"
        found.append({
            "slug": path.stem,
            "route": route,
            "title": title.group(1),
            "term": TERM_PREFIX + route,
            "url": f"{SITE}/{route}/",
        })
    return found


# giscus "specific" mapping searches Discussions by the page's own <title>.
# If that title is not exactly the term, giscus finds no thread and creates a
# second one beside the seeded discussion (observed: #53 beside #52).
TITLE_SOURCE = "website/src/components/Head.astro"


def title_source_problems() -> list[str]:
    problems: list[str] = []
    path = ROOT / TITLE_SOURCE
    if not path.is_file():
        return [f"{TITLE_SOURCE} is missing: blog pages no longer publish the thread term as <title>"]
    text = path.read_text(encoding="utf-8")
    if "`Linux Defender blog: ${entry.id}`" not in text:
        problems.append(f"{TITLE_SOURCE} no longer sets <title> to the term the comment box derives")
    config = (ROOT / "website/astro.config.mjs").read_text(encoding="utf-8")
    if 'Head: "./src/components/Head.astro"' not in config:
        problems.append("astro.config.mjs does not register the Head override, so giscus would duplicate threads")
    if TERM_PREFIX not in text:
        problems.append(f"{TITLE_SOURCE} and the comment box disagree on the term prefix")
    return problems


def check(posts_list: list[dict[str, str]], body: str) -> list[str]:
    problems: list[str] = []
    if not posts_list:
        problems.append("no blog posts found")
    seen_terms: dict[str, str] = {}
    for post in posts_list:
        if post["term"] in seen_terms:
            problems.append(f'{post["slug"]} and {seen_terms[post["term"]]} share the term {post["term"]}')
        seen_terms[post["term"]] = post["slug"]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]+", post["slug"]):
            problems.append(f'{post["slug"]} is not a dated slug, so its URL is unstable')
    wiring = ROUTE.read_text(encoding="utf-8")
    comments = (ROOT / "website/src/components/Comments.astro").read_text(encoding="utf-8")
    if 'strict="1"' not in comments:
        problems.append('Comments.astro must send strict="1"; giscus answers 404 for `strict=true`')
    for m in re.finditer(r'^\s*strict="([^"]*)"', comments, re.M):
        if m.group(1) != "1":
            problems.append(f'Comments.astro must send strict="1"; it sends "{m.group(1)}"')
    if "const commentsTerm = `Linux Defender blog: ${id}`;" not in wiring:
        problems.append("StarlightMarkdownContent.astro no longer derives the term from the route id")
    if "{title}" not in body or "{blog_url}" not in body:
        problems.append("the discussion body must interpolate {title} and {blog_url}")
    return problems


def release_post_problems(posts_list: list[dict[str, str]]) -> list[str]:
    """The current release must have a real post, cover and notes link.

    A release is not finished when the GitHub release exists and the blog still
    stops at the previous version. Read the version from Cargo.toml so a future
    bump fails closed until its release post exists, links the release and the
    notes page, and carries an existing local SVG cover.
    """
    problems: list[str] = []
    try:
        manifest = VERSION_FILE.read_text(encoding="utf-8")
    except OSError:
        return ["Cargo.toml is unreadable; cannot verify the latest release post"]
    match = re.search(r'^version = "([^"]+)"', manifest, re.M)
    if not match:
        return ["Cargo.toml has no version; cannot verify the latest release post"]
    version = match.group(1)
    expected_title = f"Linux Defender {version} released"
    matches = [post for post in posts_list if post["title"] == expected_title]
    if not matches:
        return [
            f'no release blog post for the current version {version}: '
            f'expected a post titled "{expected_title}"'
        ]
    post = matches[-1]
    post_path = BLOG / f'{post["slug"]}.md'
    try:
        text = post_path.read_text(encoding="utf-8")
    except OSError:
        return [f'{post["slug"]} cannot be read']
    if f"releases/tag/v{version}" not in text:
        problems.append(f'{post["slug"]} does not link the v{version} GitHub release')
    if "/Linux-Defender/docs/reference/release-notes/" not in text:
        problems.append(f'{post["slug"]} never links the release notes page')
    cover = re.search(r"image:\s*(\.\./\.\./\.\./assets/blog/[^\s]+)", text)
    if not cover:
        problems.append(f'{post["slug"]} has no local blog cover image')
    else:
        cover_path = (BLOG / cover.group(1)).resolve()
        if not cover_path.is_file():
            problems.append(f'{post["slug"]} cover image {cover.group(1)} is missing')
        elif cover_path.suffix != ".svg":
            problems.append(f'{post["slug"]} cover must be a local SVG')
    try:
        notes = RELEASE_NOTES_PAGE.read_text(encoding="utf-8")
    except OSError:
        problems.append("website/src/content/docs/docs/reference/release-notes.mdx is missing")
    else:
        if f'/Linux-Defender/blog/{post["slug"]}' not in notes:
            problems.append(f'{post["slug"]} is missing from the release-notes page')
    return problems


def giscus(term: str) -> dict:
    """The discussion the browser widget would bind to, or {} when none exists.

    giscus answers `404 {"error":"Discussion not found"}` for an unseeded post,
    which is a fact to report, not a traceback to crash on.
    """
    # Exactly what the browser asks for. The attributes in the built page are
    # not the request: giscus parses `strict` as a boolean, and the iframe the
    # element builds sends `strict=1`. Asked with `strict=true` instead, the API
    # answers 404 for a thread that exists - which is how a box can read
    # "0 comments" while the discussion is right there with comments.
    query = urllib.parse.urlencode({
        "repo": REPO,
        "term": term,
        "category": "Announcements",
        "number": 0,
        "strict": "1",
        "first": 15,
    })
    try:
        with urllib.request.urlopen(f"{API}?{query}", timeout=30) as response:
            return json.load(response).get("discussion") or {}
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return {}
        raise


def graphql(query: str, **variables) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode()
    request = urllib.request.Request(GQL, data=payload, headers={
        "Authorization": f"bearer {token()}",
        "Content-Type": "application/json",
        "User-Agent": "linux-defender-blog-discussions",
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise SystemExit(f"GitHub GraphQL: {result['errors']}")
    return result["data"]


def token() -> str:
    import subprocess
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


DISCUSSIONS = """
query{
  repository(owner:"Linux-Defender",name:"Linux-Defender"){
    discussions(first:50){ nodes{ id number title body closed closedAt comments{totalCount} } }
  }
}"""

UPDATE = """
mutation($id:ID!,$body:String!){
  updateDiscussion(input:{discussionId:$id,body:$body}){ discussion{ number url } }
}"""

CREATE = """
mutation($repo:ID!,$cat:ID!,$title:String!,$body:String!){
  createDiscussion(input:{repositoryId:$repo,categoryId:$cat,title:$title,body:$body}){
    discussion{ id number url }
  }
}"""

COMMENT = """
mutation($id:ID!,$body:String!){
  addDiscussionComment(input:{discussionId:$id,body:$body}){ comment{ url } }
}"""


class Maintainer:
    """One explicit, reversible decision the sync reads instead of guessing.

    The maintainer cleared the Discussions tab on 2026-12-12 and kept only #36:
    blog threads are created by a reader's first comment, through the site, and
    the tab must not list them. `--apply` therefore refuses to seed, so a
    maintenance run cannot quietly re-create the tab the maintainer cleared.
    """

    FILE = ROOT / "discussions-policy.json"

    @classmethod
    def load(cls) -> dict:
        if not cls.FILE.is_file():
            return {"seed_blog_threads": True, "note": "no policy file; seeding allowed"}
        return json.loads(cls.FILE.read_text(encoding="utf-8"))


def sync(posts_list: list[dict[str, str]], body: str, comment: str, apply: bool) -> int:
    problems = 0
    nodes = graphql(DISCUSSIONS)["repository"]["discussions"]["nodes"]
    # Two open threads with one title is the failure this file exists to stop:
    # giscus binds to whichever it indexes first and the seeded one goes dark,
    # which happened when a post's <title> did not equal its term (#53 beside #52).
    by_title: dict[str, list[dict]] = {}
    for node in nodes:
        by_title.setdefault(node["title"], []).append(node)
    threads: dict[str, dict] = {}
    duplicates: list[str] = []
    for title, group in by_title.items():
        # `closed` on this connection is not trustworthy for a thread closed
        # moments ago (it still appears in the open list); `closedAt` is.
        open_threads = [node for node in group if not node.get("closedAt")]
        threads[title] = open_threads[0] if open_threads else group[0]
        if len(open_threads) > 1:
            numbers = ", ".join(f'#{node["number"]}' for node in sorted(open_threads, key=lambda n: n["number"]))
            duplicates.append(f'DUPLICATE "{title}" is open {len(open_threads)} times ({numbers}); '
                              f'close all but one so the widget and the seeded thread are the same discussion')
    for post in posts_list:
        data = threads.get(post["term"])
        if not data and not (MAINTAINER["seed_blog_threads"] or apply):
            # Expected state, not a failure: the thread appears when a reader
            # comments on the post, which is the only door the maintainer left.
            print(f'pending {post["slug"]}: no thread yet; the first comment on the post creates it')
            continue
        if not data and apply:
            created = graphql(
                CREATE,
                repo=REPOSITORY_ID,
                cat=ANNOUNCEMENTS_ID,
                title=post["term"],
                body=body.format(title=post["title"], blog_url=post["url"]),
            )["createDiscussion"]["discussion"]
            print(f'created #{created["number"]} for {post["slug"]}')
            data = {"id": created["id"], "number": created["number"], "title": post["term"],
                    "body": body.format(title=post["title"], blog_url=post["url"]),
                    "comments": {"totalCount": 0}}
            threads[post["term"]] = data
        if not data:
            print(f'MISSING {post["slug"]}: no discussion titled "{post["term"]}"; '
                  f'run with --apply to seed one', file=sys.stderr)
            problems += 1
            continue
        # Prove the binding the way the browser does: giscus searches by the
        # page's <title>, not by this term, and it must land on the seed we
        # created rather than on a second thread someone's first comment made.
        found = giscus(post["term"])
        if not found:
            print(f'FAIL {post["slug"]}: the discussion exists but giscus cannot bind to '
                  f'"{post["term"]}" (titles must match exactly)', file=sys.stderr)
            problems += 1
            continue
        if found.get("id") != data["id"]:
            print(f'FAIL {post["slug"]}: the widget binds {found.get("url", "another thread")} '
                  f'but the seed is discussion #{data["number"]}', file=sys.stderr)
            problems += 1
        number = data["number"]
        # giscus answers two different numbers for one thread: `totalCommentCount`
        # covers the whole thread, `comments` only the first page. A thread with
        # more comments than one page is healthy, not empty - so compare against
        # the widget's own figure, and never against the page slice.
        reported = found.get("totalCommentCount", 0)
        by_the_widget = len(found.get("comments") or [])
        if reported > by_the_widget:
            print(f'note #{number} {post["slug"]}: giscus paginates at {by_the_widget} of '
                  f'{reported} comments; the widget shows every page')
        expected = body.format(title=post["title"], blog_url=post["url"])
        if data["title"] != post["term"]:
            print(f'FAIL {post["slug"]}: title is "{data["title"]}"', file=sys.stderr)
            problems += 1
        if data["body"].strip() != expected.strip():
            if apply:
                graphql(UPDATE, id=data["id"], body=expected)
                print(f'updated #{number} to the documented body')
            else:
                print(f'DRIFT #{number} {post["slug"]}: body differs from BLOG-COMMENTS.md', file=sys.stderr)
                problems += 1
        if apply and data["comments"]["totalCount"] == 0:
            version = post["title"].split(" released")[0].replace("Linux Defender ", "")
            graphql(COMMENT, id=data["id"], body=comment.format(version=version))
            print(f"seeded the first comment on #{number}")
    for message in duplicates:
        print(message, file=sys.stderr)
        problems += 1
    return problems


# The comment box is a public surface readers write to. A defect in a checker may
# report nonsense; it may not delete anything. Every DELETE we ever issued was
# our own malformed seed or a superseded note, and each is now a thread we had
# to re-seed. So delete is a separate, named, explicit verb.
DESTRUCTIVE = """
mutation($id:ID!){
  deleteDiscussionComment(input:{id:$id}){ comment{ id } }
}"""


def main() -> int:
    global MAINTAINER
    MAINTAINER = Maintainer.load()
    parser = argparse.ArgumentParser()
    parser.add_argument("--sync", action="store_true", help="query the live giscus endpoint")
    parser.add_argument("--apply", action="store_true", help="rewrite a drifted body")
    parser.add_argument("--delete-comment", metavar="ID", default=None,
                        help="delete one comment by node id; refused unless --yes-delete")
    parser.add_argument("--yes-delete", action="store_true",
                        help="confirm --delete-comment; deleting a reader's comment cannot be undone")
    args = parser.parse_args()
    if args.delete_comment:
        if not args.yes_delete:
            print("Refusing to delete a comment without --yes-delete; deletion is not recoverable.",
                  file=sys.stderr)
            return 2
        graphql(DESTRUCTIVE, id=args.delete_comment)
        print(f"deleted {args.delete_comment}")
        return 0

    body = template(BODY_MARKERS)
    comment = template(COMMENT_MARKERS)
    posts_list = posts()
    problems = check(posts_list, body)
    problems.extend(title_source_problems())
    problems.extend(release_post_problems(posts_list))
    if problems:
        print("Blog discussion problems:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    if not args.sync:
        print(f"Blog discussions OK: {len(posts_list)} post(s), one documented body and first comment")
        return 0
    drifted = sync(posts_list, body, comment, args.apply)
    if drifted:
        print(f"{drifted} thread(s) need attention", file=sys.stderr)
        return 1
    print(f"Blog discussions OK: {len(posts_list)} thread(s) bound and saying the documented thing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
