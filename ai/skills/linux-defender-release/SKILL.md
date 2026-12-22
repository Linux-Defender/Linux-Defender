---
name: linux-defender-release
description: 'Publish a Linux Defender release end to end, safely and repeatably: preflight, tag, sign, draft, publish, verify assets, then re-pin the AUR recipes. Use when asked to "release", "publish", "cut a version", "ship the patch", or when a release draft, tag, or AUR pin looks stale.'
---

# Linux Defender release

The canonical, human-facing procedure is [`RELEASING.md`](../../../RELEASING.md)
at the repository root. Read it in full and follow every step in order; this
skill is only a pointer so the two instructions cannot drift apart. When the
user says "yk the drill" or asks to release, treat every gate as blocking.

Non-negotiables even before reading it:

- A release is irreversible. Never force-delete, re-point, re-create, or
  locally push a release tag; fix mistakes with a new patch version.
- Never ask for or print the signing passphrase. `sign-release-tag.yml` signs
  from repository secrets; the version must match `Cargo.toml` and the
  `RELEASE_NOTES.md` headline/latest-published sentence. A new tag is created
  only when it is absent locally and remotely; if the exact tag already exists
  on `origin` for the requested commit on `main`, the signer re-verifies its
  annotated signature and skips signing instead of failing.
- The signer pushes with `GITHUB_TOKEN`, so dispatch `release.yml` explicitly
  against the signed tag when no run exists. Do not publish a draft until all
  20 expected assets, checksums, signatures, and attestations are verified.
- Re-pin AUR only after the release exists (`scripts/pin-aur-release.py`), and
  treat Flathub/Snap Store/AUR uploads and the live human checks listed in
  `RELEASING.md` as explicit human boundaries; never claim them as done.
- Update the ledger/history/changelog after publishing, and report any workflow
  that has no run for the release commit with its link and reason.
