---
title: Release verification
description: Current Linux Defender release status and the verification rules for signed packages.
---

## Linux Defender artifacts

The `v0.7.6` release is the latest published GitHub release. It provides signed Debian app and helper packages, signed RPM helper packages, a signed x86_64 AppImage with a detached signature and zsync metadata, x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`. The AppImage build matrix also produces a native aarch64 image for the next release. The tag points at the reviewed release commit. Do not treat an arbitrary tag, a development build, or a source checkout as a signed release.

The Linux Defender release key is published in `signing-key.asc`. Its fingerprint is `F0325E26C3FD0BD872B623D7507AED3D98148CD6`. Verify that a package is linked from the [Linux Defender releases page](https://github.com/Linux-Defender/Linux-Defender/releases) and signed by this key before installation.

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

When the notes describe the version as a release candidate (not a snapshot),
ask it to create a **local, annotated** tag:

```bash
python3 scripts/release-readiness.py --create-tag X.Y.Z
```

It never pushes. Pushing that tag is the moment you decide to start
`Release`; review the notes and the resulting draft release first. Upstream
release versions are reviewed manually (latest reviewed: ClamUI `v0.6.2`, with `main` pinned at `2825b071` as recorded in `parity-lock.json`); the
weekly `Upstream Freshness` workflow watches pinned repository heads, release
tags plus notes and asset digests, the ClamUI/ClamAV sites and docs, and
imported skills, and never auto-merges upstream content.

### Signing a tag without a local passphrase

The release key and its passphrase live in the `GPG_PRIVATE_KEY` and
`GPG_PASSPHRASE` repository secrets. A maintainer can sign an already reviewed
commit without importing the secret key locally:

1. Open **Actions → Sign Release Tag → Run workflow** on `main`.
2. Enter the exact version (for example `0.7.6`) and the full 40-character
   commit SHA that is currently the head of `main`.
3. Run it. The workflow fails unless the version, the `RELEASE_NOTES.md`
   headline, `origin/main`, and the checked-out commit all agree, and unless
   the tag does not already exist.
4. It imports the key from the secrets, creates a signed annotated tag, verifies
   the signature locally, and pushes only that tag.

The workflow is intentionally locked to exact inputs and never signs an
arbitrary tree. After the tag exists, dispatch **Release** against the tag (a
tag pushed with the workflow's `GITHUB_TOKEN` does not itself trigger another
workflow run), review the draft, and publish it only after verifying the
signatures and checksums.

## When the release workflow runs

The reusable build workflows sign artifacts when invoked with `sign: true`; `Release` (`.github/workflows/release.yml`) assembles the release assets. It starts when a tag matching `v*` is **pushed to GitHub**, or when a maintainer dispatches it manually. It builds signed Debian app/helper packages, the signed RPM helper, signed native x86_64 and aarch64 AppImages, x86_64/aarch64 Flatpak bundles, and unsigned classic Snap packages for amd64 and arm64. It attaches all artifacts plus a CycloneDX SBOM and `SHA256SUMS` to a **draft** GitHub release whose notes come from `RELEASE_NOTES.md`. Each AppImage architecture has its own detached signature and zsync metadata, verified against the exact final file; Flatpak bundles and Snap packages are checksummed, not GPG-signed. The draft is not published automatically: a human reviews the assets and signatures first.

Starting a release remains a human decision. The `v0.7.6` tag is published; the next version becomes a release only when the maintainer creates and pushes its reviewed tag. Historical annotated version tags are allowed when they point into the current branch history; malformed or unreachable tags fail the release guards. Do not create or push another `v*` tag until the next version, changelog, release notes, CI state, and signing procedure have been reviewed. Read this page before dispatching `Release`, and never publish a draft that failed signature verification.

## Quick check: build provenance

When release assets exist, verify their GitHub build provenance before installing:

```bash
gh attestation verify ./linux-defender_<version>_amd64.deb \
  --repo Linux-Defender/Linux-Defender
```

The same command works for `.rpm` assets. Attestation confirms the artifact was built by the repository workflow; it does not replace signature or checksum verification.

## Verify published release assets by format

Before installing, fetch `SHA256SUMS` and the checked-in public key, confirm the exact asset name, and verify the artifact's detached signature. A checksum from the same release corroborates the download but does not replace the signature:

- **DEB app + helper**: verify both detached signatures with the checked-in public key and install only a matching version/architecture pair; `dpkg-sig --verify` on each `.deb`.
- **RPM helper**: import the signing key into a throwaway keyring, verify with `rpm --checksig`, and use `localpkg_gpgcheck=1` or `rpm-ostree` on Atomic hosts.
- **AppImage**: verify the detached `.sig` with `gpgv --keyring <release-keyring.gpg> <AppImage>.sig <AppImage>` and confirm the asset name in `SHA256SUMS`; use the image for your architecture and do not run an unverified AppImage.
- **Flatpak**: verify the commit/bundle signature with `flatpak install --from`; no host engine is bundled.
- **Snap**: a release `.snap` is a local bundle with no store assertion; verify its SHA-256 in `SHA256SUMS`, then install with `snap install --dangerous --classic`.
- **AUR**: source recipes only; verify the pinned commit and SHA-256 in `PKGBUILD`/`.SRCINFO`.
- **Nix**: builds from the flake (`nix build .#linux-defender` or the NixOS/Home Manager module); the trust boundary is the source tree, not a signed release asset.

Never bypass a failed check with `--nogpgcheck` or an equivalent flag.

## Future packages

Before adding a new package format or update channel, document its provenance and verification process: trusted signing-key fingerprints, detached signatures or signed repository metadata, checksums, architecture-specific asset names, and a clear verification command. A checksum downloaded from the same untrusted location as a package does not authenticate it. Never bypass a failed or missing signature check.
