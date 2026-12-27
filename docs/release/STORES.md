# Store submission: AUR, Flathub, Snap

The recipes and manifests in `aur/`, `flathub/` and `snap/` are real, pinned and
built by CI. Publishing them is a maintainer action on an external account, not
a code change; this record is the exact sequence, so it is a decision waiting on
a person rather than a forgotten chore.

| Channel | What exists in the repo | What is missing | Proof it is ready |
| --- | --- | --- | --- |
| AUR | `aur/PKGBUILD` + `.SRCINFO`, helper package, pinned source commit and SHA-256 | An AUR account and the `ssh://aur@aur.archlinux.org/linux-defender.git` push | `Build AUR` green; after the release exists, `pin-aur-release.py vX.Y.Z` pins both recipes to the released tag commit and `check-packaging-consistency.py` verifies the source tarball SHA-256 |
| Flathub | `flathub/` manifest, `bun-sources.json`, `cargo-sources.json`, metainfo, screenshots | A Flathub submission PR and the app-id grant | `Build Flatpak` green; `appstreamcli validate --no-net` passes; sources regenerated from the locks |
| Snap | `snap/snapcraft.yaml` | A Snap Store account, name registration and upload | `Build Snap` green on amd64 and arm64; the release workflow attaches both snap assets (`v0.8.3` includes both classic Snaps) |

## AUR

```bash
# once, after the release tag exists and the recipe is re-pinned to it
git clone ssh://aur@aur.archlinux.org/linux-defender.git /tmp/aur-app
cp aur/PKGBUILD aur/.SRCINFO /tmp/aur-app/
cd /tmp/aur-app && makepkg --printsrcinfo > .SRCINFO && git add -A && git commit -m "0.8.3" && git push
```

The privileged-helper package follows the same steps with
`aur/linux-defender-privileged-helper/`. Both `pkgver` values must equal the
workspace version and both sources must point at the published tag; the AUR
build fails on a mismatch by design.

## Flathub

1. `appstreamcli validate --no-net data/io.github.linux_defender.linux-defender.metainfo.xml`
2. build the manifest with `flatpak-builder` in a clean repo, then install and
   launch the bundle once
3. fork `flathub/flathub`, add the manifest under the app id, and open the
   `new-pr` pull request with the screenshots and the verified release tag

Nothing is uploaded to Flathub before that PR merges, so the GitHub release
bundles remain the supported Flatpak channel until then.

## Snap

```bash
snap login
snapcraft register linux-defender   # first time only
snapcraft pack
snapcraft upload --release=stable linux-defender_0.8.3_amd64.snap
```

The snap uses classic confinement because it executes host ClamAV and host
tools, which strict confinement cannot reach; there is no snap interface grant
to request. The store review decides whether the registered name is accepted.

## What this folder does not promise

No store listing is implied by a green build. The website and the release notes
describe these channels as unpublished or source-only until the steps above are
done, and `scripts/check-release-copy.py` fails if shipped copy claims a store
listing is live (or calls the released product unfinished).
