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
- `mapping` is `specific` and `strict` is `1`, so giscus binds only to a thread
  whose title equals that term exactly. A near-miss title silently shows "no
  discussion", which is why the title convention is not negotiable.

## Seeding a thread for a new post

A post works without a seeded thread: the first person who signs in and comments
creates it. Seeding one instead means the thread is visible, titled correctly, and
carries an opening note, so a reader never meets an empty widget.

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

## Renaming a post

The term contains the slug, so renaming the file orphans the old thread: the page
now looks for a title that does not exist and shows an empty box. Either keep the
slug (the title in front matter is what readers see and can change freely), or
rename the discussion title to match the new term and leave a redirect for the old
URL.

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

Both published threads (#49, #50) carry an opening comment from the maintainer,
and the giscus API lookup returns `totalCommentCount: 1` with that comment's
author, `bodyHTML`, and URL.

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
