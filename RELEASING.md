# Releasing Linux Defender

**Where this sits:** [project README](README.md) › release procedure · [release records](docs/release/README.md) · [documentation index](docs/README.md)

This is the canonical, operator-facing release procedure. It owns the order of
operations and the checks a maintainer runs; the dated proof that the current
tree is ready lives in [docs/release/READINESS.md](docs/release/READINESS.md),
the latest release prose lives in [docs/release/NOTES-0.8.5.md](docs/release/NOTES-0.8.5.md) and the next version uses a new `docs/release/NOTES-<version>.md`,
and store publishing lives in [docs/release/STORES.md](docs/release/STORES.md).
Release blog posts follow the [release blog post template](docs/release/BLOG-POST-TEMPLATE.md).
The assistant skill at
[ai/skills/linux-defender-release/SKILL.md](ai/skills/linux-defender-release/SKILL.md)
is a pointer to this file, not a second procedure.

A release is **irreversible**: a pushed tag cannot be moved and a published
GitHub release cannot be re-versioned. Do every step in order, stop on the
first failure, and fix forward with a new patch version rather than retagging.
A release is also a **human decision**: automation never tags or publishes on
its own.

## What ships

The current release workflow builds one release draft on a signed `vX.Y.Z` tag.
Releases cut from this workflow after the Arch helper, signed Flatpak and signed
checksum-manifest additions attach **25 assets** (the published `v0.8.5` set has
20 and predates the Arch helper and signed Flatpak bundles; the earlier `v0.7.6`
release predates both the aarch64 AppImage and Snap, and has 15):

| Group | Count | Assets |
| --- | --- | --- |
| Debian app and helper | 4 | `linux-defender_X.Y.Z_{amd64,arm64}.deb`, `linux-defender-privileged-helper_X.Y.Z_{amd64,arm64}.deb` |
| RPM privileged helper | 4 | `linux-defender-privileged-helper-X.Y.Z-1.{x86_64,aarch64}.rpm` and their `.rpm.asc` signatures |
| Arch Linux helper | 2 | x86_64 `linux-defender-privileged-helper-X.Y.Z-1-x86_64.pkg.tar.zst` and its `.pkg.tar.zst.asc` signature |
| AppImage | 6 | `Linux-Defender-X.Y.Z-{x86_64,aarch64}.AppImage`, each with `.AppImage.sig` and `.AppImage.zsync` |
| Flatpak | 4 | `linux-defender-{x86_64,aarch64}.flatpak` and their `.flatpak.asc` signatures |
| Snap | 2 | classic-confinement `amd64` and `arm64` `.snap` bundles (checksummed, not GPG-signed) |
| Supply chain | 3 | `linux-defender.cdx.json` (CycloneDX SBOM), `SHA256SUMS` and `SHA256SUMS.asc` |

The release job asserts this exact set (including both AppImage architectures
and the versioned `linux-defender_X.Y.Z_amd64.snap` / `_arm64.snap` filenames)
before it creates the draft, so a missing or renamed artifact fails the draft
instead of producing a half-release. The checked-in
signing key is `signing-key.asc`; the published fingerprint is
`F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Verify every download with
`SHA256SUMS.asc`/`SHA256SUMS`, the detached signatures, and the per-format
commands in the [website signing guide](website/src/content/docs/docs/contributing/signing.md).
The fast path is `scripts/verify-release.sh vX.Y.Z`; the key lifecycle is in
[docs/release/KEY-LIFECYCLE.md](docs/release/KEY-LIFECYCLE.md).

## 0. Prepare the release commit

Start from a clean `main` that is not behind `origin/main`. Use the latest
release notes ([docs/release/NOTES-0.8.5.md](docs/release/NOTES-0.8.5.md)) and
the `[Unreleased]` section of [CHANGELOG.md](CHANGELOG.md) as source material,
then create `docs/release/NOTES-<version>.md` for the new release; re-read
merged changes rather than assuming the previous notes are current.

1. **Bump every version surface together.** `scripts/check-repo-consistency.py`
   is the authority, and `scripts/check-website-version.py` cross-checks the
   site. Update:
   - `Cargo.toml` and `desktop/src-tauri/Cargo.toml` (`Cargo.lock` resolves to
     the same workspace version)
   - `desktop/src-tauri/tauri.conf.json`
   - `desktop/package.json`
   - `ai/mcp/linux-defender-assist/package.json`
   - `ai/plugins/linux-defender-enforcement/.claude-plugin/plugin.json`
   - `data/io.github.linux_defender.linux-defender.metainfo.xml` (add the new
     `<release version="X.Y.Z" date="YYYY-MM-DD">` entry and keep old entries)
   - `flathub/RELEASE_NOTES.md` (`# Linux Defender X.Y.Z release description`)
   - `arch/aur/PKGBUILD` and `arch/aur/linux-defender-privileged-helper/PKGBUILD`
     (`pkgver`, and `_commit` only if the AUR pin is being prepared; the
     checksum is re-pinned after the release exists in section 4), then regenerate
     both `.SRCINFO` files with `makepkg --printsrcinfo` rather than editing
     them by hand
   - `website/src/content/latest-release.ts` (`DOCUMENTED_VERSION`)
   - if dependencies or build inputs changed, regenerate `dependencies.txt`,
     lockfiles, and Flatpak sources with the owning checks, never by hand
2. **Write the release body.** Replace [RELEASE_NOTES.md](RELEASE_NOTES.md)
   with the current release prose. Its first line must be exactly
   `# Linux Defender X.Y.Z` and it must contain the sentence
   `` `vX.Y.Z` is the latest published release `` exactly once. The tag signer
   and release workflow both fail closed if either is missing. Never mention
   the same version as an earlier release.
3. **Publish the release blog post.** Write
   `website/src/content/docs/blog/YYYY-MM-DD-linux-defender-X-Y-Z.md` and its
   local SVG cover `website/src/assets/blog/linux-defender-X-Y-Z.svg` from the
   [release blog post template](docs/release/BLOG-POST-TEMPLATE.md). Match the
   0.7.5, 0.7.6, 0.8.0, 0.8.1, 0.8.2, 0.8.3, 0.8.4 and 0.8.5 posts: the exact `Linux Defender X.Y.Z released`
   title, `featured: true` pinning, release/notes/download intro links,
   `## What changed` with at least one `###` subsection, `## Upgrading` with the
   format and privileged-helper guidance, and `## Verify before you install`
   with `SHA256SUMS`, the release fingerprint, the security link and the live
   verification boundary. List the new post first on
   `website/src/content/docs/docs/reference/release-notes.mdx`.
   `scripts/check-release-blog.py` enforces the template and current version;
   it runs in `check-all.sh`, `release-readiness.py`, and the Release
   workflow's preflight before any package build or draft release.
4. **Close the changelog.** Move the `[Unreleased]` entries under
   `## [X.Y.Z] - YYYY-MM-DD`, leave an empty `## [Unreleased]` section for the
   next cycle, and keep the provenance/coverage checks green. Update the
   website release notes, docs, and package READMEs only where their live
   status claims change; do not rewrite historical records.
5. **Regenerate and sync.** Run `bash scripts/update-all.sh` to regenerate the
   POT/catalogs, translation review and doc map (its final verification runs
   `check-all.sh`, which needs a clean committed tree; if you run it before
   committing, run it again after committing). Refresh screenshots only when
   visual sources changed (the screenshot digest and the capture commit must
   stay in sync); `update-all.sh --full` refreshes locked packaging sources when
   dependencies changed.
6. **Check upstream pins before cutting.** Run
   `python3 scripts/check-upstream-freshness.py`. A pin is **never refreshed
   just to make the checker green**: read every commit between the recorded pin
   and the reported head, port what applies, and record the reviewed range in
   the parity matrix, status, and history as described in
   [docs/upstream/FRESHNESS.md](docs/upstream/FRESHNESS.md). Zero drift is a
   release precondition; an unreviewed bump would silently drop upstream work.
7. **Commit, push and run the gates on the exact commit.** The
   `check-all.sh` freshness gate requires a clean committed tree, and
   `release-readiness.py` requires the commit to equal `origin/main`; do not
   expect either to pass while release edits are uncommitted. Commit the
   release commit as **one commit** to `main` (if the pre-commit hook's
   dirty-tree freshness check blocks the staged transition, use
   `git commit --no-verify` only for that mechanical step; never bypass the
   pre-push audit), then on that clean commit:
   ```bash
   SKIP_GIT_SYNC=1 bash scripts/audit-consistency.sh
   git push origin main
   ```
   The pre-push hook repeats the full audit with `SKIP_GIT_SYNC=1`. Wait for
   every workflow the push starts to turn green on that exact SHA, then run:
   ```bash
   python3 scripts/release-readiness.py --check-ci
   bash scripts/deep-audit.sh --no-report
   ```
   `release-readiness.py` must print `READY: no tag created.` without
   `--create-tag`, and deep audit checks cloud Actions and code scanning.
   Workflows that do not run on a push (schedule/manual/path/tag/PR only) still
   need their scheduled/dispatched proof where applicable; report the
   missing-run workflows with their links instead of assuming they ran.

## 1. Create the signed tag in CI

Never create, push, force-update, or delete a release tag locally. The tag
signer workflow imports the release key from repository secrets, proves the
key decrypts and signs, validates the requested version against the workspace
manifest and `RELEASE_NOTES.md`, checks that neither the local nor remote tag
exists before creating a new tag, creates the signed tag at the exact full SHA,
pushes it twice (origin/token), and clones the remote tag back to verify its
signature.

If `refs/tags/vX.Y.Z` already exists on `origin`, the signer uses an idempotent
verification path instead of signing again: it requires the tag to peel to the
requested commit on `main`, checks the remote annotated tag object and peeled
commit in a clean clone, imports the checked-in public key, verifies
`git tag -v`, and skips every secret import, signing and push step. This makes
re-running a historical red signer after publication safe while never moving,
deleting or re-signing the tag. A tag that exists locally but not remotely, or
points anywhere else, still fails closed.

```bash
gh workflow run sign-release-tag.yml \
  -f version=X.Y.Z -f commit=$(git rev-parse HEAD)
run_id="$(gh run list --workflow sign-release-tag.yml --limit 1 \
  --json databaseId --jq '.[0].databaseId')"
gh run watch "$run_id" --exit-status
git fetch --tags --force
git tag -v vX.Y.Z    # must report a good signature from the release key
```

The signer's version shape is currently `^0\.[0-9]+\.[0-9]+$`; a future `1.0.0`
release requires a reviewed update to that workflow before dispatch. If the
signer fails, stop and fix the cause (or re-run it); never hand-push an unsigned
tag. If an unsigned tag was pushed by mistake and nothing was published, cancel
the runs it started and remove the ref through the GitHub API only as a last
resort, then restart from the signer.

## 2. Build the draft on the signed tag

The signer pushes the tag with the workflow `GITHUB_TOKEN`, and GitHub does
not start new push workflows from a `GITHUB_TOKEN` push. Therefore the release
workflow must be dispatched explicitly against the signed tag after checking
that no release run exists for it yet:

```bash
gh run list --workflow release.yml --limit 10 --json databaseId,headBranch,headSha,status,conclusion
gh workflow run release.yml --ref vX.Y.Z -f tag=vX.Y.Z
gh run list --workflow release.yml --limit 3 --json databaseId,headBranch,status
gh run watch <run-id> --exit-status
```

- A tag pushed by a maintainer with their own credentials (not this canonical
  signer path) can start a tag-push run; if one already exists for `vX.Y.Z`, do
  not dispatch a duplicate. Wait for it or rerun a failed job.
- The workflow's concurrency group prevents in-progress overlap, but duplicate
  completed drafts are still avoidable by checking first.

The workflow runs preflight tag/ref verification, signed DEB/RPM/Arch/AppImage
builds, signed Flatpak builds, Snap, SBOM, and a release job that stages exactly
25 assets, writes `SHA256SUMS`, signs it to `SHA256SUMS.asc`, reads
`RELEASE_NOTES.md`, and uploads a **draft** GitHub release (`draft: true`,
`fail_on_unmatched_files: true`). A failure stops before a draft exists; never
publish a failed draft yourself. Fix forward by rerunning the failed job, or by
deleting the unpublished draft and tag only if necessary after cancelling the
runs.

### Release dry-run

Before cutting a tag, a maintainer can build and verify the complete signed
release set on `main` without creating a tag or draft:

```bash
gh workflow run release.yml --ref main -f dry_run=true
```

This runs the same preflight (on `refs/heads/main` only), signed builds,
asset-set validation, checksums, `SHA256SUMS.asc` signing and provenance
attestations, and skips the **Create draft release** step. It does not prove a
tag's signature; the real release still goes through sections 1 and 2.

## 3. Review the draft before publishing

A draft is private; verify it rather than trusting the workflow summary:

```bash
gh release view vX.Y.Z --json isDraft,assets \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print("draft:", d["isDraft"], "assets:", len(d["assets"])); [print(a["name"], a["size"]) for a in d["assets"]]'
```

Confirm **exactly 25 assets**, every one non-zero, and each expected name from
the table above is present:

- 4 `.deb`, 4 `.rpm`/`.rpm.asc`, 2 Arch helper (`.pkg.tar.zst` and
  `.pkg.tar.zst.asc`), 6 AppImage (`.AppImage`, `.sig`, `.zsync` for x86_64 and
  aarch64), 4 Flatpak (`.flatpak` and `.flatpak.asc` for x86_64 and aarch64),
  2 `.snap`, `linux-defender.cdx.json`, `SHA256SUMS`, and `SHA256SUMS.asc`.
- The one-command verifier checks the complete set, key fingerprint, signed
  manifest, all checksums, detached signatures, and provenance:
  ```bash
  scripts/verify-release.sh vX.Y.Z
  ```
- Download the manifest and representative assets into a temporary directory,
  then verify checksums and signatures:
  ```bash
  rm -rf /tmp/ld-release && mkdir -p /tmp/ld-release
  repo="$(pwd)"
  gh release download vX.Y.Z --dir /tmp/ld-release --pattern SHA256SUMS \
    --pattern '*.deb' --pattern '*.rpm' --pattern '*.rpm.asc' \
    --pattern '*.pkg.tar.zst' --pattern '*.pkg.tar.zst.asc' \
    --pattern '*.AppImage' --pattern '*.AppImage.sig' --pattern '*.AppImage.zsync' \
    --pattern '*.flatpak' --pattern '*.snap' --pattern 'linux-defender.cdx.json'
  cd /tmp/ld-release
  sha256sum -c SHA256SUMS
  gpg --import "$repo/signing-key.asc"
  gpg --verify Linux-Defender-X.Y.Z-x86_64.AppImage.sig Linux-Defender-X.Y.Z-x86_64.AppImage
  gpg --verify Linux-Defender-X.Y.Z-aarch64.AppImage.sig Linux-Defender-X.Y.Z-aarch64.AppImage
  gpg --verify linux-defender-privileged-helper-X.Y.Z-1.x86_64.rpm.asc linux-defender-privileged-helper-X.Y.Z-1.x86_64.rpm
  gpg --verify linux-defender-privileged-helper-X.Y.Z-1.aarch64.rpm.asc linux-defender-privileged-helper-X.Y.Z-1.aarch64.rpm
  gpg --verify linux-defender-privileged-helper-X.Y.Z-1-x86_64.pkg.tar.zst.asc linux-defender-privileged-helper-X.Y.Z-1-x86_64.pkg.tar.zst
  bsdtar -xOf linux-defender-privileged-helper-X.Y.Z-1-x86_64.pkg.tar.zst .PKGINFO
  for deb in *.deb; do dpkg-sig --verify "$deb"; done
  gh attestation verify linux-defender_X.Y.Z_amd64.deb --repo Linux-Defender/Linux-Defender
  gh attestation verify Linux-Defender-X.Y.Z-x86_64.AppImage --repo Linux-Defender/Linux-Defender
  ```
  (For a quick check without `dpkg-sig`, `dpkg-deb --info` shows the embedded
  signature metadata; `gpg --verify` is mandatory for both AppImages, both RPM
  helper signatures, the Arch helper `.pkg.tar.zst.asc`, both Flatpak `.asc`
  files, and `SHA256SUMS.asc`.)
- Confirm the release notes headline is `# Linux Defender X.Y.Z`, the latest
  published release sentence names `vX.Y.Z`, the SBOM parses as JSON, and the
  text does not claim a store listing that does not exist.

Only after every check passes, publish:

```bash
gh release edit vX.Y.Z --draft=false --latest
gh release view vX.Y.Z --json tagName,isDraft,isPrerelease,assets,publishedAt \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["tagName"], "draft:", d["isDraft"], "prerelease:", d["isPrerelease"], "assets:", len(d["assets"]))'
gh api repos/Linux-Defender/Linux-Defender/releases/latest \
  --jq '[.tag_name, "draft:", .draft, "prerelease:", .prerelease, "assets:", (.assets | length)] | @tsv'
```

If something is wrong after publishing, do **not** move or delete the tag:
ship a new patch version. If a draft has not been published, fix the workflow
or notes and rerun rather than publishing a bad draft.

## 4. Re-pin AUR and verify live surfaces

Only after the release exists can the GitHub tree archive checksum be computed:

```bash
python3 scripts/pin-aur-release.py vX.Y.Z
python3 scripts/check-packaging-consistency.py
```

This updates both AUR `PKGBUILD`s, `pkgver`, `_commit`, source URL, checksum,
and regenerated `.SRCINFO`s. Commit that re-pin as its own clean commit (one
commit per push) after the full static checks pass, and wait for its CI.

Then verify the live surfaces:

- `curl -s https://api.github.com/repos/Linux-Defender/Linux-Defender/releases/latest`
  returns `vX.Y.Z` and the asset set; the release is marked Latest and not a
  draft.
- The deployed website shows `DOCUMENTED_VERSION` (`X.Y.Z`) and its install
  commands; the `Deploy website` workflow on the release commit is green and the
  live page matches (bump the site constant in the release commit, not after).
- The release blog post is live at
  `/blog/YYYY-MM-DD-linux-defender-X-Y-Z/` with its local cover, is linked
  first on `/docs/reference/release-notes/`, appears in the blog's Featured
  posts group and RSS feed, and carries the same version as the release.
- After publishing, dispatch `gh workflow run deploy-website.yml --ref main` and
  wait for green. The site header resolves the latest GitHub release at build
  time, so the release-prep deploy (built while `vX.Y.Z` was still a draft)
  still names the previous tag until this rebuild; confirm the live header link
  points at `vX.Y.Z`. A `release`-triggered Pages deploy failed earlier with an
  Azure `BlobNotFound` from deploy-pages, so this explicit dispatch is the
  reliable post-publish step.
- The tag signature verifies against `signing-key.asc` and the release notes
  are the text from `RELEASE_NOTES.md`.
- Run the website's IndexNow helper if present and configured
  (`website/scripts/indexnow.mjs`); it is an external submission and needs the
  site's key, so run it deliberately as the maintainer and record the result.
- Add a dated row to [docs/ledger/REQUESTS.md](docs/ledger/REQUESTS.md) naming
  the tag, commit, asset count, verification commands, and the updated
  [docs/release/READINESS.md](docs/release/READINESS.md) plus
  [docs/ledger/HISTORY.md](docs/ledger/HISTORY.md) entry and matching
  [CHANGELOG.md](CHANGELOG.md) round. Update the fork status/parity matrix only
  if the release changes a reviewed upstream relationship.

Store uploads are separate human actions, not part of the GitHub release:
follow [docs/release/STORES.md](docs/release/STORES.md) for Flathub, Snap Store,
and AUR submission. No store listing exists until a maintainer with that
account publishes it; the repository must continue to describe that boundary
honestly until it changes.

## Live verification boundaries

These checks are **not part of the routine automated suite**. They are manual,
account-owned or safety-sensitive; routine automation must never invoke
`pkexec`, install packages, change services, submit data to VirusTotal/urlscan,
or run malware, and a report must not claim them as automated checks. On
2026-12-26 the owner explicitly requested a one-off live verification session
on the KDE Plasma Wayland host; the surfaces it exercised and the remaining
human/account-only checks are recorded in
[docs/release/READINESS.md](docs/release/READINESS.md#human-only-boundaries)
and the ledger. Every row below still names the safe automated proof and the
manual check the maintainer performs before relying on that surface.

| Boundary | Why routine automation leaves it manual | Automated proof already in the repo | Manual check for the maintainer |
| --- | --- | --- | --- |
| Live privileged/Polkit helper and graphical authorization | An agent session cannot click a desktop Polkit prompt or perform privileged host mutation safely; `pkexec` must never be invoked by automation or tests. | Rust helper/policy staging tests, `check-host-tool-guidance.py`, cross-layer allowlists, desktop mocked authorization flows, `scripts/verify-tray-session.sh` (dry checks), and packaging payload checks. | On a real desktop session, trigger one helper-backed action (for example update definitions or install a missing allowlisted component), confirm the graphical Polkit prompt names Linux Defender, cancel once to prove nothing changes, then approve once and confirm the helper/version matches the app. |
| Actual package installation | Installing DEB/RPM/Arch helper/AUR/Flatpak/Snap/Nix packages mutates the host and needs package-manager privileges; CI builds and smoke-tests artifacts but does not install every format on the reviewer's desktop. | Format builds and payload checks (`check-format-payloads.py`, packaging consistency, Nix VM test workflow, AppImage/RPM/DEB smoke steps in CI), signed artifact checks, and `scripts/recommend-format.sh` dry-run guidance. | Install the release artifact for your target format on a disposable VM or host account, launch it, confirm `--version`, host ClamAV detection, scan, quarantine/restore, tray/desktop entry, and uninstall/upgrade retain user data. |
| Live service changes (systemd user units, timers, FreshClam/clamd) | Enabling, disabling, or starting services is a host state change and can affect unrelated workloads; tests use temporary HOME/unit fixtures. | Scheduler/Host tests, `audit/services.rs` allowlist tests, desktop flows with mocked service IPC, FreshClam discovery/ownership checks, and docs parity. | In a disposable user session or VM, create a schedule, verify the generated user unit/cron entry and timer next-run, start/stop an installed allowlisted service through the UI, then remove the schedule and confirm no stray unit or timer remains. |
| Live desktop pointer/tray/portal interaction | Headless checks cannot click a real SNI tray, move a window between monitors, or exercise a compositor portal dialog; Sway/XFCE/Thunar/KDE/GNOME rendering and pointer routing vary by desktop. | Pure-Rust tray/DBus tests, harness/Playwright flows, desktop axe runs, real WebKitGTK screenshot capture, `scripts/validate-sway.sh` helper, `check-integration-parity.py`, and an initial recorded nested Sway session pass. | Run the app in each desktop you support: left-click and right-click tray actions, hide/minimize/restore during a scan, open/close a portal file dialog, trigger a file-manager action with multiple selected files, and check small-window layout. |
| Live external submissions (VirusTotal, urlscan, store uploads, IndexNow) | Submitting real files/URLs or publishing to third-party stores needs explicit consent, personal API keys/accounts, and can retain data publicly; tests must never send data. | Consent/cancellation/limits tests in core + desktop, keyring tests with mocks, `check-release-copy.py` store-claim guard, CSP/site checks, and `docs/release/STORES.md` procedure. | With a personal key and disposable non-private sample/URL, confirm the confirmation dialog, submit once, observe progress/cancel, then delete the remote analysis if the provider supports it; for stores, complete the account-owner review steps in `STORES.md`. |
| Real malware samples | Executing or handling live malware risks the host and is unnecessary to prove detection; EICAR is the harmless standard fixture. | EICAR scan tests, scanner parser/adversarial fixtures, fuzz targets, quarantine integrity/restore tests, and CLI smoke runs. | Optionally test a harmless EICAR fixture in a disposable VM/profile, then confirm detection, quarantine, rescan, restore, delete, and logs; never download live samples for routine release checks. |
| Native-speaker translation review | Wording quality in each shipped language is a human review; automation proves catalogs compile, cover every source message, and surface candidates, not native sign-off. | `check-translations.sh`, compiled-catalog identity, the `po/` plural/placeholder guards, `po/TRANSLATION-REVIEW.md`, the MCP review tools, and cross-layer locale checks. | Native speakers review the shipped catalogs using the workflow in [docs/translations/README.md](docs/translations/README.md) and record sign-off there; automation keeps catalogs synchronized and rejects drift. |
| Upstream-unavailable feature (`ClamUI #375`) | Upstream has no implementation or PR for this request, so there is no code to port; it is not a local unfinished change. | Parity matrix/status disposition, upstream freshness check (`check-upstream-freshness.py`), and ledger rows. | Re-check upstream when it changes; no release-blocking action exists here. |
| External store/release-upload accounts | Flathub, Snap Store, AUR, and some release/upload credentials belong to the maintainer; the repository cannot create accounts or publish for them. | Store recipes/manifests, packaging consistency checks, release-copy guard, and `docs/release/STORES.md` step-by-step submission guide. | Submit through the accounts in `STORES.md`, review store feedback, and update the release status copy only after a listing is actually live. |

### Live verification recorded 2026-12-26

An owner-requested one-off session on this KDE Plasma Wayland/Xwayland host
exercised the following (not part of the automated suite; evidence in
[READINESS](docs/release/READINESS.md#human-only-boundaries)):

- **Privileged/Polkit:** real AppImage Audit -> Run rkhunter caused a root
  `pkexec` session and rkhunter completion; no password prompt was captured.
- **Package install:** isolated user Flatpak install, `--version` (`0.8.3`) and
  uninstall of the release bundle succeeded.
- **Service change:** real AppImage Scheduled enable/disable created and
  removed systemd user units; the live test exposed the transient
  `/tmp/.mount_*/AppRun` path bug now fixed on `main` with tests.
- **Desktop pointer/tray:** X11 pointer clicks on the real AppImage window and
  the live SNI/DBusMenu `verify-tray-session.sh` probe passed.
- **External submission:** one confirmed GUI Website URL submission of
  `https://example.com/` to both keyring-configured services (VirusTotal clean
  `0/93`; urlscan.io accepted private UUID `01a2b506-9d9b-777c-b6d3-7457a90dac13`).
- **aarch64 execution:** AppImage, DEB and Snap binaries printed
  `linux-defender 0.8.3` under `qemu-aarch64-static`; helper DEB returned the
  expected `PKEXEC_UID` refusal; RPM payload inspected.
- **EICAR:** real daemon scan detection, quarantine, list, restore, delete and
  clean follow-up scan passed.

Remaining human/account-only work: real malware samples in a disposable VM,
external Flathub/Snap/AUR accounts and submissions (no credentials or SSH key
configured), native ARM hardware/binfmt, interactive Polkit prompt
cancel/approve, portal file dialogs/panel-icon pointer clicks and
native-speaker translation review. Routine automated checks still never invoke
`pkexec`, install packages, change services, send data to VirusTotal/urlscan,
or run malware; that is a safety boundary, not a coverage gap hidden in the
suite. The same boundary list is recorded with the current proof in
[docs/release/READINESS.md](docs/release/READINESS.md#human-only-boundaries)
and tracked as an explicit Open item in
[docs/ledger/REQUESTS.md](docs/ledger/REQUESTS.md#open).

## 6. Stop conditions and reporting

Stop and report exact facts instead of guessing when:

- the working tree is dirty, `HEAD` is not `origin/main`, the local branch set
  is not exactly `main`, or an expected CI run on the release commit is red;
- `release-readiness.py` refuses or the signer/release workflow fails, the tag
  already exists locally or remotely, or the signature does not verify;
- the draft does not contain all 25 expected non-zero assets, `SHA256SUMS` or
  `SHA256SUMS.asc` fails, any signature fails, or the release notes do not match
  the version;
- a store account, credential, or external service is unavailable;
- a human-only boundary above has not been exercised and you are about to claim
  it is verified.

When reporting completion, include the release commit and release/tag links,
the exact workflow runs that succeeded, **any workflow that has no run for that
commit with its link and reason**, and the list of human-only checks the
maintainer still needs to perform. Never report a draft or an unsigned tag as a
published release.
