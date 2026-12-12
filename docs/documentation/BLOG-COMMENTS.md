# Blog comments (giscus and GitHub Discussions)

The blog's comment box is giscus, and every thread is a real GitHub Discussion in
`Linux-Defender/Linux-Defender` under the **Announcements** category. Nothing is
stored on the site, and no third-party comment database is involved.

## How a post is bound to a thread

`website/src/components/Comments.astro` passes a term to giscus, and
`StarlightMarkdownContent.astro` decides which pages get the widget at all:

- Only `blog/<slug>` pages render comments. The blog index, tag pages, author
  pages, and numbered pagination are excluded on purpose, so a comment box never
  appears on a listing page.
- The term is `Linux Defender blog: <id>`, for example
  `Linux Defender blog: blog/2026-12-06-linux-defender-0-7-6`.
- `mapping` is `specific` and `strict` is `1` in the attribute; the element
  parses it as a boolean and the iframe it builds sends `strict=1`, which is the
  form that resolves. Do not "fix" it to `true`: the API then answers 404 for a
  thread that plainly exists. A near-miss title silently shows "no
  discussion", which is why the title convention is not negotiable.
- **The post's `<title>` must therefore be that same term**, because `specific`
  searches Discussions by the page title, not by the term the page computes.
  `website/src/components/Head.astro` publishes it for blog pages and leaves
  every other page's title alone. Without that override Starlight composes
  `How ClamAV actually works on your desktop | Linux Defender Documentation`,
  giscus finds nothing, and the first reader to comment creates a second thread
  beside the seeded one. That is not hypothetical: it produced #53 beside #52 on
  2026-12-11, and `--sync` now fails on two open threads sharing a title.
- The current body is written for both a release post and an article, so a
  thread for an article does not talk about "the release".

## Seeding a thread for a new post

A post works without a seeded thread: the first person who signs in and comments
creates it. Seeding one instead means the thread is visible, titled correctly, and
carries an opening note, so a reader never meets an empty widget.

`scripts/check-blog-discussions.py --sync --apply` does this for every post that
lacks a thread, then seeds the first comment. The manual command below is what it
performs, and the ids it uses are its `REPOSITORY_ID` and `ANNOUNCEMENTS_ID`;
a `404 {"error":"Discussion not found"}` on the newest thread right after
creation is the index lagging by seconds, so re-run rather than trust one pass.

```bash
TERM='Linux Defender blog: blog/YYYY-MM-DD-slug'
gh api graphql -f query='
mutation($repo:ID!,$cat:ID!,$title:String!,$body:String!){
  createDiscussion(input:{repositoryId:$repo,categoryId:$cat,title:$title,body:$body}){
    discussion{number title url}}}' \
  -f repo=R_kgDOVqPT6w -f cat=DIC_kwDOVqPT684DM2Z8 \
  -f title="$TERM" -f body='...'
```

Prove the binding before assuming it works — this is the same lookup the browser
widget performs, and it answers `404 {"error":"Discussion not found"}` when the
title does not match:

```bash
python3 - "$TERM" <<'PY'
import json, sys, urllib.parse, urllib.request
term = sys.argv[1]
q = urllib.parse.urlencode({"repo": "Linux-Defender/Linux-Defender", "term": term, "category": "Announcements"})
with urllib.request.urlopen("https://giscus.app/api/discussions?" + q, timeout=30) as r:
    print(r.status, bool(json.load(r).get("discussion")))
PY
```

After seeding or editing a thread, prove it against the live endpoint and
rewrite any drift from the documented body:

```bash
python3 scripts/check-blog-discussions.py --sync        # report drift, change nothing
python3 scripts/check-blog-discussions.py --sync --apply # rewrite a drifted body
```

`--apply` also seeds the first comment when a thread has none, so a new thread is
never both empty and silent. The offline form runs in `check-all.sh` and never
touches the network.

## Renaming a post

The term contains the slug, so renaming the file orphans the old thread: the page
now looks for a title that does not exist and shows an empty box. Either keep the
slug (the title in front matter is what readers see and can change freely), or
rename the discussion title to match the new term and leave a redirect for the old
URL.

## One body for every thread

Every release thread says the same thing. The wording lives here, between the
markers, and `scripts/check-blog-discussions.py` renders it for each post and
`--sync` applies it to the live discussion. Do not hand-write a thread body: the
first two threads (#49, #50) drifted within hours, one saying "still belong" and
the other "belong", which is exactly the kind of difference a reader notices.

<!-- blog-discussion-body -->
```text
This thread is the comment box for "{title}" ({blog_url}).

Ask about the post or the release it covers, report what broke, or say what you want in the next one. If something went wrong, include your Linux Defender version, installation method, and distribution — the troubleshooting guide lists what helps. Bug reports and feature requests belong in [Issues](https://github.com/Linux-Defender/Linux-Defender/issues); security reports stay private per [SECURITY.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/SECURITY.md).
```
<!-- /blog-discussion-body -->

The first comment uses the same idea and is seeded only when a thread has no
comments at all, so no thread is both empty and silent:

<!-- blog-discussion-comment -->
```text
Comments are live. This is the first one, so the box is not empty any more: reply here for anything about {version}, and use Issues for a reproducible bug.
```
<!-- /blog-discussion-comment -->

## Threads are created by readers, not by maintainers

On 2026-12-12 the maintainer deleted every blog discussion and kept only the
welcome thread #36, so the Discussions tab lists #36 and nothing per post.
That is recorded in `discussions-policy.json`, which `--sync` reads: with
`seed_blog_threads: false` it never seeds, and instead prints each post as
`pending` with the reason. A maintenance run can therefore not re-create the
tab by accident; set the flag to `true` to seed again.

A post's thread appears the first time someone comments under that post, which
is the only door left. Because giscus binds by the page title and the post's
title is the term, that thread is created with the right title by giscus itself
and is found from then on - there is no seed to drift from it.

## One thread, two doors

A post has exactly one discussion, reachable both ways, and the two doors write
to the same thread:

- The **comment box** under the post asks giscus for a discussion by the page's
  `<title>`, which is the term, in the **Announcements** category.
- The **Discussions tab** lists that same discussion. Anything posted there is
  what the box renders, and anything posted in the box appears there.

A comment is never mirrored into a second place, because there is no second
place: the site sends every comment to GitHub and renders GitHub's answer. That
answer is `totalCommentCount` (the whole thread) plus one page of `comments`, so
the widget paginates. Reading only the page slice makes a busy thread look
empty, and that defect was in this repository's own checker before it was fixed.

Deletion is deliberate: `--delete-comment <id> --yes-delete`, and every comment
the tool ever deleted had to be restored by hand. `--sync` never deletes.

## Theme and privacy

giscus follows the Starlight theme (light, dark, or auto) through a
shadow-root-aware listener, so the widget does not stay light in a dark page. No
page loads giscus except a blog post, and no comment data is embedded at build
time.

## What is verified, and what is not

`website/src/components/Comments.astro` carries the ids it was verified against
(2026-12-06): repository `R_kgDOVqPT6w`, category `Announcements`
`DIC_kwDOVqPT684DM2Z8`. The live checks that back this record are the giscus API
lookup above (HTTP 200 with a discussion object for each published post) and the
rendered page, where the `giscus-widget` shadow root holds an iframe whose URL
carries the matching `term`, `repoId`, and `categoryId`.

Every published thread (#49, #50, #51, #52) carries an opening comment from the
maintainer, and the giscus API lookup returns `totalCommentCount: 1` with that
comment's author, `bodyHTML`, and URL. Threads #51 and #52 were seeded on
2026-12-11 by `--apply`, which is the path that proved it writes what the widget
reads.

### The one thing that does not currently work, and why it is not ours

The widget can still render "0 comments" for a thread whose comment the API
returns, and for a page that has no thread at all. That is a GitHub-side defect,
not a site defect, and the evidence is unambiguous:

- No discussion in this repository is searchable through GraphQL
  `search(type: DISCUSSION)`, not even the pre-existing "Welcome" thread.
  Issues in the same repository search fine (13 results), so the token and query
  are good.
- Discussions in *other* repositories fail the same way. `giscus/giscus`'s own
  "Welcome to giscus!" thread, with 1205 comments, also returns
  `discussionCount: 0`.

giscus resolves a page's thread by searching, so when the index is broken the
widget finds nothing and falls back to its empty state. The giscus maintainers
have this open as
[giscus#1733](https://github.com/giscus/giscus/discussions/1733), which also
records the workaround tried here (add and remove a label, to force a re-index);
it did not restore the index. Nothing in `Comments.astro`, the CSP, or the page
build is involved: the widget mounts fully, including its write box and sign-in
button, and the lookup endpoint that giscus itself calls answers correctly.

To re-check, run this and compare against the API lookup above:

```bash
gh api graphql -f query='
query{search(query:"repo:Linux-Defender/Linux-Defender type:discussion",
             type:DISCUSSION,first:5){discussionCount}}'
```

When GitHub repairs the index, this returns non-zero with no change on our side.

## What a signed-in browser is actually needed for

giscus owns the write path: the browser holds only a magic-link session, and the
client bundle embeds no API key, so a comment is written by giscus' server with
its own credentials. Posting therefore needs a human sign-in through the widget —
it cannot be scripted, and should not be: a comment box that a script can post to
is a comment box anyone can spam.

Reacting is different. It is the same GraphQL mutation the widget fires, and it
works with a maintainer token (`addReaction` / `removeReaction` on the discussion
id), which is how the reaction path was checked without a browser.
