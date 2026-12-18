# Upstream freshness

**Where this sits:** [docs](../README.md) › upstream · [project README](../../README.md)

The weekly [Upstream Freshness workflow](../../.github/workflows/upstream-freshness.yml)
watches every reviewed upstream surface, not only one repository. A change is a
review request, never an automatic merge.

## What is watched

| Surface | Pin | Why it is separate |
| --- | --- | --- |
| Imported skill | `skills-lock.json` `upstreamHash` | The skill payload can change without moving the repository pin we record for parity. |
| Repository head | `parity-lock.json` `sources.<name>.commit` | The reviewed commit is the provenance for ported behavior. |
| Release | `sources.<name>.release` (`tag` + `digest`) | A release adds notes and binaries after the commit was reviewed; the digest covers the asset re-uploads that a tag alone would miss. |
| Site / docs | `parity-lock.json` `surfaces[]` (`sha256`) | Installation, release notes, tray and quarantine guidance can change without a commit in the watched repository. |
| Runtime release | `parity-lock.json` `releases[]` | The host ClamAV engine is not vendored, but the supported engine version and published assets still matter. |

The app and site are covered on purpose: ClamUI's release notes and asset set
are pinned separately from its `master` head, and `https://clamui.com/` plus the
docs pages we ported from are pinned as readable-text fingerprints. The ClamAV
project site is pinned because it states the current stable engine version.
`clamui.com`'s sitemap is pinned as a URL list, so a new or removed docs page is
noticed even when the pages already pinned did not change.

## How a fingerprint is computed

- **Page:** visible text only (`script`, `style`, `noscript`, `svg` and
  `template` are dropped), whitespace collapsed, then SHA-256. Markup-only churn
  does not create an issue; a changed sentence, command or version does.
- **Sitemap:** every `<loc>` URL sorted and newline-joined, then SHA-256.
- **Release:** tag, name, release notes, publication date, and each asset's
  name, size and digest, canonicalized and hashed. Download counters and
  `updated_at` are excluded because GitHub changes them without changing the
  artifact.
- **Repository head:** the full default-branch commit SHA.
- **Skill:** SHA-256 of the upstream `SKILL.md` bytes.

Only `https://` surfaces are accepted, and private/loopback addresses are
rejected before a request is made. A GitHub token is sent only to GitHub hosts,
never to a vendor documentation site.

## What happens on drift

One issue is opened (or refreshed) with separate sections for skills,
repository heads, releases, sites and fetch errors. Each entry shows the
reviewed value, the current value and a link. The run fails while anything is
unresolved, so a moved surface cannot leave a green status behind.

When a later run is clean, the workflow closes that issue automatically. A
fixed pin therefore cannot leave a stale "review needed" issue open.

## Refreshing a pin after review

1. Run the checker and keep the report:

       python3 scripts/check-upstream-freshness.py | tee /tmp/freshness.json

   The checker exits non-zero while drift or fetch errors remain; the workflow
   captures and parses the JSON report before failing in its final step.

2. Read the linked commit, release notes or page. Port what applies; do not
   refresh a pin to make a check green.
3. Copy the reported `actual` / `current` value into the matching pin and set
   its `reviewedAt` to the review date.
4. Re-run the checker until it reports zero drift and zero errors.
5. Update the parity matrix / history for a repository or release review, and
   run `bash scripts/check-all.sh`.

Render the issue body locally with:

    python3 scripts/check-upstream-freshness.py \
      --render-issue /tmp/freshness.json --run-url local

## Scope

The pinned set is deliberately finite: repository heads, releases, the docs
pages that inform parity, the two project sites and the ClamAV engine release.
It is not a crawler for every related GUI project; those remain behavior
references in [REPOSITORIES.md](REPOSITORIES.md), watched by URL reachability
rather than content. Deep pages under `clamui.com/docs/` are covered by the
sitemap plus the pages pinned above; if a new page becomes parity-relevant, add
it to `surfaces` rather than relying on the sitemap alone.

Network failures are reported as errors, not drift. A temporary outage does not
silently refresh a pin, and a 404 on a pinned surface is an error that needs a
human decision.
