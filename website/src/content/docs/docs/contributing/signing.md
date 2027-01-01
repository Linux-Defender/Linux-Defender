---
title: Release verification
description: Current Linux Defender release status and the verification rules for signed packages.
---

## Linux Defender artifacts

The latest published GitHub release is `v0.8.5`, following `v0.8.4`. The immutable `v0.8.5` release has 20 assets: signed Debian app and helper packages, signed RPM helper packages, signed x86_64 and aarch64 AppImages with detached signatures and zsync metadata, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS`. The repository defines eight build formats; the next release cut adds the signed x86_64 Arch Linux helper package (`linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` plus `.pkg.tar.zst.asc`), detached signatures for both Flatpak bundles, and a detached signature for `SHA256SUMS` itself, making **25 assets**. The tag points at the reviewed release commit. Do not treat an arbitrary tag, a development build, or a source checkout as a signed release.

The Linux Defender release key is published in `signing-key.asc`. Its fingerprint is `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Verify that a package is linked from the [Linux Defender releases page](https://github.com/Linux-Defender/Linux-Defender/releases) and signed by this key before installation. The key's custody, rotation, revocation and expiry policy is recorded in [`docs/release/KEY-LIFECYCLE.md`](https://github.com/Linux-Defender/Linux-Defender/blob/main/docs/release/KEY-LIFECYCLE.md).

## Checking a source checkout

For a development build, confirm the branch and whether your checkout has local edits before building:

```bash
git status --short --branch
git rev-parse HEAD
```

Build from a commit in the Linux-Defender/Linux-Defender repository, keep the commit hash with your test notes, and review any local modifications. A locally built app is not a signed release artifact, even when its source came from GitHub.

## Preparing a release

Use the readiness checker before creating a tag. It verifies a clean, synced
checkout, one branch, valid reachable annotated tags, version agreement, current release
notes, the signing key/fingerprint, and optionally that CI on HEAD is green:

```bash
python3 scripts/release-readiness.py --check-ci
```

It only reads the tree and GitHub CI state; it never creates or pushes a tag.
Follow the canonical [release procedure](https://github.com/Linux-Defender/Linux-Defender/blob/main/RELEASING.md)
for the complete ordered checklist; do not use `--create-tag` for an official
release, because the signed tag must be created by the CI signer workflow.
Upstream release versions are reviewed manually (latest reviewed: ClamUI
`v0.6.2`, with `main` pinned at `72dd8ab4` as recorded in `parity-lock.json`);
the weekly `Upstream Freshness` workflow watches pinned repository heads,
release tags plus notes and asset digests, the ClamUI/ClamAV sites and docs,
and imported skills, and never auto-merges upstream content.

### Signing a tag without a local passphrase

The release key and its passphrase live in the `GPG_PRIVATE_KEY` and
`GPG_PASSPHRASE` repository secrets. A maintainer can sign an already reviewed
commit without importing the secret key locally:

1. Open **Actions → Sign Release Tag → Run workflow** on `main`.
2. Enter the exact version (for example `0.8.5`) and the full 40-character
   commit SHA that is currently the head of `main`.
3. Run it. The workflow fails unless the version, the `RELEASE_NOTES.md`
   headline and latest-published sentence, `origin/main`, and the checked-out
   commit all agree, and unless the tag does not already exist locally or
   remotely.
4. It imports the key from the secrets, creates a signed annotated tag, verifies
   the signature locally, pushes only that tag, and verifies the remote tag
   object and signature from a fresh clone.
5. Because the signer pushes with the workflow's `GITHUB_TOKEN`, that tag push
   does not itself start another workflow run. Dispatch **Release** against the
   signed tag:
   ```bash
   gh workflow run release.yml --ref vX.Y.Z -f tag=vX.Y.Z
   ```
   Watch that run, review the draft, and publish it only after verifying all
   25 assets, signatures, checksums, and build provenance.

The tag-signer workflow is intentionally locked to exact inputs and never signs
an arbitrary tree. Never create or push the tag locally.

## When the release workflow runs

The reusable build workflows sign artifacts when invoked with `sign: true`; `Release` (`.github/workflows/release.yml`) assembles the release assets. It starts when a tag matching `v*` is **pushed to GitHub** by credentials that can trigger workflows, or when a maintainer dispatches it manually (the canonical signer path requires that explicit dispatch). It builds signed Debian app/helper packages, the signed RPM helper, the signed x86_64 Arch Linux helper package, signed native x86_64 and aarch64 AppImages, signed x86_64/aarch64 Flatpak bundles, and unsigned classic Snap packages for amd64 and arm64. Before creating the draft it asserts all 25 expected versioned assets are present and non-zero, writes `SHA256SUMS`, signs it as `SHA256SUMS.asc`, and generates GitHub build provenance attestations for the staged assets. It attaches all artifacts plus a CycloneDX SBOM, `SHA256SUMS` and `SHA256SUMS.asc` to a **draft** GitHub release whose notes come from `RELEASE_NOTES.md`. Each AppImage architecture has its own detached signature and zsync metadata, each RPM/Arch helper and Flatpak bundle has a detached `.asc`, verified against the exact final file, and Snap packages and the SBOM are checksummed but not GPG-signed. The draft is not published automatically: a human reviews the assets, signatures, checksums, and provenance first.

Starting a release remains a human decision. The latest published tag is `v0.8.5`, following `v0.8.4`; the next version becomes a release only when the maintainer creates and pushes its reviewed tag. Historical annotated version tags are allowed when they point into the current branch history; malformed or unreachable tags fail the release guards. Do not create or push another `v*` tag until the next version, changelog, release notes, CI state, and signing procedure have been reviewed. Read this page before dispatching `Release`, and never publish a draft that failed signature verification.

## One-command release verification

For a published release, run the repository verifier from a checkout:

```bash
scripts/verify-release.sh vX.Y.Z
```

It imports `signing-key.asc` into a temporary GnuPG home, checks the pinned fingerprint, verifies `SHA256SUMS.asc` and `SHA256SUMS`, verifies every detached package signature, and checks GitHub build provenance for all 25 assets. It never signs, publishes, installs or changes host configuration. Pass `--assets-dir DIR` to verify an already downloaded directory (for example a draft).

## Quick check: build provenance

When release assets exist, verify their GitHub build provenance before installing:

```bash
gh attestation verify ./linux-defender_<version>_amd64.deb \
  --repo Linux-Defender/Linux-Defender
```

The same command works for `.rpm`, `.pkg.tar.zst`, AppImage, Flatpak, Snap, SBOM, `SHA256SUMS` and `SHA256SUMS.asc` assets, because the release job attests every staged asset. GitHub artifact attestations are keyless and Sigstore-backed: they are issued to the workflow identity through GitHub OIDC and do not require a long-lived signing key. `gh attestation verify` is the supported verification command for this GitHub-native Sigstore layer. Attestation confirms the artifact was built by the repository workflow; it does not replace signature or checksum verification.

## Verify published release assets by format

Before installing, fetch `SHA256SUMS`, `SHA256SUMS.asc` and the checked-in public key, confirm the exact asset name, and verify the artifact's detached signature. First authenticate the manifest itself:

```bash
gpg --import signing-key.asc
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --ignore-missing -c SHA256SUMS
```

A checksum from the same release corroborates the download but does not replace the signature:

- **DEB app + helper**: verify each `.deb`'s embedded signature with `dpkg-sig --verify <deb>` against the release key and install only a matching version/architecture pair; `debsigs --verify` works too where available.
- **RPM helper**: import the signing key into a throwaway keyring, verify with `rpm --checksig` and the detached `.rpm.asc` with `gpg --verify`, and use `localpkg_gpgcheck=1` or `rpm-ostree` on Atomic hosts.
- **Arch Linux helper**: verify the detached `.pkg.tar.zst.asc` with `gpg --verify <helper>.pkg.tar.zst.asc <helper>.pkg.tar.zst`, inspect `.PKGINFO` with `bsdtar -xOf <helper>.pkg.tar.zst .PKGINFO` (exact package name, version, and `x86_64` arch), then install with `sudo pacman -U` and confirm with `pacman -Qkk linux-defender-privileged-helper`.
- **AppImage**: verify the detached `.sig` with `gpgv --keyring <release-keyring.gpg> <AppImage>.sig <AppImage>` and confirm the asset name in `SHA256SUMS`; use the image for your architecture and do not run an unverified AppImage.
- **Flatpak**: from the next release cut onward, verify the detached `.flatpak.asc` for x86_64 and aarch64 with `gpg --verify` (or `gpgv --keyring <release-keyring.gpg>`) before `flatpak install --from`. The published `v0.8.5` bundles predate Flatpak signatures and are covered by `SHA256SUMS` alone; there is no Flathub listing yet. No host engine is bundled.
- **Snap**: a release `.snap` is a local bundle with no store assertion and no GPG signature; verify its SHA-256 in the signed `SHA256SUMS`, then install with `snap install --dangerous --classic`.
- **AUR**: source recipes only; verify the pinned commit and SHA-256 in `PKGBUILD`/`.SRCINFO`.
- **Nix**: builds from the flake (`nix build .#linux-defender` or the NixOS/Home Manager module); the trust boundary is the source tree, not a signed release asset.

Never bypass a failed check with `--nogpgcheck` or an equivalent flag.

## Future packages

Before adding a new package format or update channel, document its provenance and verification process: trusted signing-key fingerprints, detached signatures or signed repository metadata, checksums, architecture-specific asset names, and a clear verification command. A checksum downloaded from the same untrusted location as a package does not authenticate it. Never bypass a failed or missing signature check.
