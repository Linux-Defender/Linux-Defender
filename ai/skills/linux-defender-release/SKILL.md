---
name: linux-defender-release
description: 'Publish a Linux Defender release end to end, safely and repeatably: preflight, tag, sign, draft, publish, verify assets, then re-pin the AUR recipes. Use when asked to "release", "publish", "cut a version", "ship the patch", or when a release draft, tag, or AUR pin looks stale.'
---

# Linux Defender release

A release is irreversible: a tag cannot be moved once pushed, and a published
GitHub release cannot be re-versioned. So every step below is ordered, each
step must pass before the next starts, and nothing is assumed from memory —
each fact is re-read from the repository or the API.

## Non-negotiable rules

The standing instruction is "continue, miss nothing, make no mistakes, yk the drill":
re-read this skill at every resume, verify each step instead of recalling it,
and never declare a release done on an unverified assumption.

- Never force-delete, re-point, or re-create a tag. A wrong version becomes a
  new patch version, never a moved tag.
- Never publish a draft whose assets are missing, unsigned, or fewer than
  expected; a broken published release is worse than a late one.
- Never ask the user for the signing passphrase. The CI key is imported from
  `GPG_PRIVATE_KEY`/`GPG_PASSPHRASE` secrets; locally it is never needed.
- Fix forward only: if something is wrong after publishing, ship a patch.

## 0. State the version and the plan

```bash
cd "$(git rev-parse --show-toplevel)" && git fetch --tags --quiet
cd /home/kiras/Linux-Defender && git fetch --tags --quiet   # this machine
grep -m1 '^version = ' Cargo.toml            # workspace version
git tag --list 'v*' --sort=-v:refname | head -3
curl -s https://api.github.com/repos/Linux-Defender/Linux-Defender/releases/latest \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])'
```

The workspace version must be new, greater than every existing tag, and
already reflected in `RELEASE_NOTES.md`, `CHANGELOG.md`, the metainfo file,
the website's `DOCUMENTED_VERSION`, and the Flatpak manifest.

## 1. Preflight (fail closed)

```bash
bash scripts/check-all.sh          # every static gate, including version agreement
python3 scripts/release-readiness.py
```

`release-readiness.py` refuses a dirty tree, a HEAD that is not `origin/main`,
an existing tag, a version mismatch, a missing signing key/fingerprint, or
notes that are not release-ready. Do not bypass any of its refusals.

Confirm CI is green for that exact commit before tagging:

```bash
gh run list --branch main --limit 5 --json headSha,conclusion,workflowName
```

## 2. Check readiness, then let the signer create the tag

```bash
python3 scripts/release-readiness.py            # must print READY: no tag created.
```

The signer creates and pushes the signed tag itself. It refuses to run when
`refs/tags/vX.Y.Z` already exists, so never create or push the tag yourself.
Doing that once started a Release build against an unsigned tag and forced a
delete-and-redo; the release notes still named the wrong commit for a while.

```bash
gh workflow run sign-release-tag.yml \
  -f version=X.Y.Z -f commit=$(git rev-parse HEAD)
gh run watch --workflow sign-release-tag.yml --exit-status   # must succeed
git fetch --tags --force && git tag -v vX.Y.Z                # must print Good signature
```

## 3. Build and publish the draft on the signed tag

`release.yml` runs on a tag push; when the signer already pushed the tag, start
it explicitly against the signed ref (the workflow is idempotent and refuses a
ref that does not match the tag):

```bash
gh workflow run release.yml --ref vX.Y.Z -f tag=vX.Y.Z
gh run watch --workflow release.yml --exit-status            # must succeed
```

If the signer fails, stop. Re-run the signer; do not hand-push an unsigned tag.
If a tag was pushed unsigned by mistake and no release was published, delete it
(`gh api -X DELETE repos/OWNER/REPO/git/refs/tags/vX.Y.Z`) and start again from
the signer, after cancelling the runs the unsigned tag started.

## 4. Review the draft before it exists publicly

```bash
gh release view vX.Y.Z --json isDraft,assets \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["isDraft"], len(d["assets"])); [print(a["name"], a["size"]) for a in d["assets"]]'
```

Expected set for this project (17 assets for releases cut from the current
workflow onward; `v0.7.6` had 15 before Snap was attached): DEB app and
privileged-helper packages for x86_64 and aarch64 (4), RPM helper packages
with `.asc` signatures (4), the AppImage with `.sig` and `.zsync` (3),
x86_64 and aarch64 Flatpak bundles (2), amd64 and arm64 Snap packages (2),
the CycloneDX SBOM, and `SHA256SUMS` — verify every name is present and no
asset is zero-length. Then confirm the signature verifies:

```bash
gh release download vX.Y.Z --pattern SHA256SUMS --pattern '*.AppImage' --dir /tmp/rel
cd /tmp/rel && sha256sum -c SHA256SUMS 2>&1 | tail -3
```

## 5. Publish as the latest release

```bash
gh release edit vX.Y.Z --draft=false --latest
gh release view vX.Y.Z --json tagName,isDraft,isLatest,assets \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["tagName"], "draft:", d["isDraft"], "latest:", d["isLatest"], "assets:", len(d["assets"]))'
```

## 6. Re-pin the AUR recipes (only after assets exist)

The recipes pin a commit and a source checksum. The checksum can only be
computed from the published tree archive, so this step is impossible before
step 5.

```bash
python3 scripts/pin-aur-release.py vX.Y.Z   # both PKGBUILDs, sha256, .SRCINFO
bash scripts/check-packaging-consistency.py
```

## 7. Verify the live surfaces, then record it

- `curl -s https://api.github.com/repos/Linux-Defender/Linux-Defender/releases/latest`
  must now return the new tag.
- The website badge reads `DOCUMENTED_VERSION`, not the API, so confirm the
  deployed site shows the new version and its install commands.
- Add a ledger row to `docs/ledger/REQUESTS.md` naming the tag,
  commit, asset count, and every verification command that passed.
- Submit the updated URLs to IndexNow with `website/scripts/indexnow.mjs` if it
  exists, and confirm the ping was accepted.

## When to stop and ask

Stop only for a genuine external blocker: a failing signer with no readable
cause, a missing CI secret, or the API rejecting the publish. Report exactly
which step failed and what was verified before it.