---
title: Release verification
description: Current Linux Defender release status and the verification rules for future packages.
---

## Linux Defender artifacts

The repository has a pushed `v0.6.0` tag, but no published Linux Defender release. Its tagged workflow did not complete AppImage signing, so there are no verified release packages or release checksums to install. Do not treat the tag or development builds as a signed release.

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
release versions are reviewed manually (latest reviewed: ClamUI `v0.6.1`); the
weekly `Upstream Freshness` workflow watches pinned heads and skills, and never
auto-merges upstream content.

## When the release workflow runs

The reusable build workflows sign artifacts when invoked with `sign: true`; `Release` (`.github/workflows/release.yml`) assembles the release assets. It starts when a tag matching `v*` is **pushed to GitHub**, or when a maintainer dispatches it manually. It builds signed Debian app/helper packages, the signed RPM helper, a signed AppImage, and x86_64/aarch64 Flatpak bundles. It attaches all artifacts plus `SHA256SUMS` to a **draft** GitHub release whose notes come from `RELEASE_NOTES.md`. The detached AppImage signature is verified against the exact final file; Flatpak bundles are checksummed, not GPG-signed. The draft is not published automatically: a human reviews the assets and signatures first.

Starting a release remains a human decision. The `v0.6.0` tag is already on GitHub, but no release was published from it because signing did not finish successfully. Historical annotated version tags are allowed when they point into the current branch history; malformed or unreachable tags fail the release guards. Do not create or push another `v*` tag until the next version, changelog, release notes, CI state, and signing procedure have been reviewed. Read this page before dispatching `Release`, and never publish a draft that failed signature verification.

## Quick check: build provenance

When release assets exist, verify their GitHub build provenance before installing:

```bash
gh attestation verify ./linux-defender_<version>_amd64.deb \
  --repo Linux-Defender/Linux-Defender
```

The same command works for `.rpm` assets. Attestation confirms the artifact was built by the repository workflow; it does not replace signature or checksum verification.

## Verify published release assets by format

- **DEB app + helper**: verify both detached signatures with the checked-in public key and install only a matching version/architecture pair; `dpkg-sig --verify` on each `.deb`.
- **RPM helper**: import the signing key into a throwaway keyring, verify with `rpm --checksig`, and use `localpkg_gpgcheck=1` or `rpm-ostree` on Atomic hosts.
- **AppImage**: verify the detached `.sha256_sig`/`.sig_key` pair with `objcopy`/`bwrap` tooling before executing; do not run an unverified AppImage.
- **Flatpak**: verify the commit/bundle signature with `flatpak install --from`; no host engine is bundled.
- **Snap**: check the assertion and publisher before `snap install --dangerous --classic`.
- **AUR**: source recipes only; verify the pinned commit and SHA-256 in `PKGBUILD`/`.SRCINFO`.

Never bypass a failed check with `--nogpgcheck` or an equivalent flag.

## Future packages

Before Linux Defender publishes binaries, each release format needs a documented provenance and verification process. The release must provide trusted signing-key fingerprints, detached signatures or signed repository metadata, checksums, architecture-specific asset names, and a clear verification command. A checksum downloaded from the same untrusted location as a package does not authenticate it. Never bypass a failed or missing signature check.
