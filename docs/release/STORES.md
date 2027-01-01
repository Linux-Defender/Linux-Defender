# Store submission: AUR, Flathub, Snap

The recipes and manifests in `arch/aur/`, `flathub/` and `snap/` are real, pinned and
built by CI. Publishing them is a maintainer action on an external account, not
a code change; this record is the exact sequence, so it is a decision waiting on
a person rather than a forgotten chore.

| Channel | What exists in the repo | What is missing | Proof it is ready |
| --- | --- | --- | --- |
| AUR | `arch/aur/PKGBUILD` + `.SRCINFO`, helper package, pinned source commit and SHA-256 | An AUR account and the `ssh://aur@aur.archlinux.org/linux-defender.git` push | `Build AUR` green; `python3 scripts/check-aur-submission-readiness.py` and `python3 scripts/check-packaging-consistency.py` pass; after the release exists, `pin-aur-release.py vX.Y.Z` pins both recipes to the released tag commit and verifies the source tarball SHA-256 |
| Flathub | `flathub/io.github.linux_defender.linux-defender.yml` (plus `.local.yml`), `bun-sources.json`, `cargo-sources.json`, metainfo, screenshots, and a staged PR bundle under `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` | A human-maintainer Flathub submission PR and the app-id grant | `Build Flatpak` green and each bundle carries a detached `.flatpak.asc` signature from the next release cut; `appstreamcli validate --no-net` passes; sources regenerated from the locks; the staged release manifest is pinned to a released commit and the app ID maps to `https://github.com/linux-defender/linux-defender` under Flathub's GitHub rule |
| Snap | `snap/snapcraft.yaml` | A Snap Store account, name registration and upload | `Build Snap` green on amd64 and arm64; the release workflow attaches both snap assets (`v0.8.5` includes both classic Snaps) |

## AUR

Run the read-only submission-readiness check first; it never contacts the AUR
or requires an account:

```bash
python3 scripts/check-aur-submission-readiness.py
python3 scripts/check-packaging-consistency.py
```

Only after both pass, a maintainer with an AUR account performs the external
submission from their own machine:

```bash
# once, after the release tag exists and the recipe is re-pinned to it
git clone ssh://aur@aur.archlinux.org/linux-defender.git /tmp/aur-app
cp arch/aur/PKGBUILD arch/aur/.SRCINFO /tmp/aur-app/
cd /tmp/aur-app && makepkg --printsrcinfo > .SRCINFO && git add -A && git commit -m "0.8.5" && git push
```

The privileged-helper package follows the same steps with
`arch/aur/linux-defender-privileged-helper/`. Both `pkgver` values must equal the
workspace version and both sources must point at the published tag; the AUR
build fails on a mismatch by design.

## Flathub

Flathub submissions are human-maintainer PRs on GitHub: follow Flathub's
submission and AI-disclosure rules from your own account, and never automate or
open the PR from assistant tooling. The current app ID is
`io.github.linux_defender.linux-defender`, which maps to
`https://github.com/linux-defender/linux-defender`; the earlier
`io.github.linuxdefender.linuxdefender` ID did not map to this repository.

1. Confirm `appstreamcli validate --no-net data/io.github.linux_defender.linux-defender.metainfo.xml`
   and `bash scripts/check-packaging-license.py` pass, then check that
   `flathub/io.github.linux_defender.linux-defender.yml`,
   `flathub/cargo-sources.json` and `flathub/bun-sources.json` are current for
   the release tag.
2. Build and lint locally with `flatpak-builder` / `flatpak-builder-lint`, then
   install and launch the bundle once (or rely on `Build Flatpak` CI results).
3. Sign in to GitHub as the maintainer, fork `flathub/flathub` with **Copy the
   master branch only** unchecked, and check out the `new-pr` branch (for
   example `gh repo fork --clone flathub/flathub && cd flathub && git checkout
   --track origin/new-pr`).
4. Create a branch, copy `io.github.linux_defender.linux-defender.yml`,
   `cargo-sources.json` and `bun-sources.json` to the repository root, commit
   and push. The prepared mirror at
   `/home/kiras/Downloads/linux-defender-store-submissions/flathub/` contains
   those three files plus `CHECKLIST.md`, `PR-BODY.md`, and `FILES.sha256`; its
   release manifest is pinned to `v0.8.5` (`0647850d6c4b37b94d25a186659c0107fa589967`).
   Before submitting any later release, regenerate the manifest for that
   release's full commit with `scripts/generate-flatpak-sources.sh` and copy the
   regenerated sources with it.
5. Open the PR against `flathub/flathub`'s `new-pr` base branch (not `master`)
   titled `Add io.github.linux_defender.linux-defender`, include the screenshots
   and release link requested by the template, and disclose AI-assisted code,
   docs or packaging as Flathub requires. Resolve review comments in the same
   PR; reviewers run the test build before merge.

Nothing is uploaded to Flathub before that human PR merges, so the GitHub
release bundles remain the supported Flatpak channel until then. From the next
release cut onward the two GitHub Flatpak bundles carry detached `.flatpak.asc`
signatures (the published `v0.8.5` bundles predate that addition). The staged
local copies under `/home/kiras/Downloads/linux-defender-store-submissions/flathub/`
are a convenience mirror, not an upload; no account action, external
submission, or store upload is performed by repository tooling.

## Snap

```bash
snap login
snapcraft register linux-defender   # first time only
snapcraft pack
snapcraft upload --release=stable linux-defender_0.8.5_amd64.snap
```

The snap uses classic confinement because it executes host ClamAV and host
tools, which strict confinement cannot reach; there is no snap interface grant
to request. The store review decides whether the registered name is accepted.

## What this folder does not promise

No store listing is implied by a green build. The website and the release notes
describe these channels as unpublished or source-only until the steps above are
done, and `scripts/check-release-copy.py` fails if shipped copy claims a store
listing is live (or calls the released product unfinished).
