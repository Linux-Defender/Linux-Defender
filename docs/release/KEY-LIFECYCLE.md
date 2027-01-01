# Release signing key lifecycle

**Where this sits:** [docs](../README.md) › [release](README.md) · [release procedure](../../RELEASING.md) · [signing guide](../../website/src/content/docs/docs/contributing/signing.md)

This record owns the Linux Defender release key's identity, custody, rotation,
revocation and expiry policy. It is an operational record, not a secret store:
never commit private key material, passphrases or revocation certificates.

## Current key

| Field | Value |
| --- | --- |
| Identity | `Linux Defender Release Signing` |
| Primary fingerprint | `F0325E26C3FD0BD872B623D7507AED3D98148CD6` |
| Public key | [`signing-key.asc`](../../signing-key.asc) |
| Key type / size | RSA 4096 primary, RSA 4096 encryption subkey |
| Created | 2026-12-01 |
| Expiry | None; reviewed at every release cut |
| CI secret names | `GPG_PRIVATE_KEY`, `GPG_PASSPHRASE` |

The private key exists only in the GitHub Actions repository secrets and the
maintainer's offline backup. It must never be printed, copied into a checkout,
attached to an issue or stored in CI artifacts. The public key and fingerprint
are intentionally committed to the repository.

## Where the fingerprint is pinned

Changing the key requires updating every trust anchor in the same reviewed
commit. The canonical public key is `signing-key.asc`; the same fingerprint is
also pinned in:

- `.github/workflows/build-{deb,rpm,arch,appimage,flatpak}.yml`,
  `.github/workflows/release.yml` and `.github/workflows/sign-release-tag.yml`
- `crates/linux-defender-core/src/privileged.rs` (runtime helper signature
  validation)
- `scripts/check-packaging-consistency.py`,
  `scripts/check-release-blog.py`, `scripts/release-readiness.py` and
  `scripts/verify-release.sh`
- `README.md`, `SECURITY.md`, `RELEASING.md`, `RELEASE_NOTES.md`, the
  release-blog template, `docs/release/` records and the published
  `website/src/content/docs/docs/contributing/signing.md` guide (with its MDX
  mirror)

The release workflows also re-check that the imported secret key's fingerprint
matches the checked-in fingerprint before any signature is produced. A key that
does not match fails closed; it is never silently trusted.

## Rotation

Rotate when the key is compromised or suspected compromised, before an expiry
date, or on a reviewed schedule. Never reuse an old key for a new release.

1. Generate a new key offline (RSA 4096 or a reviewed modern equivalent) with a
   clearly stated expiry date and a separate passphrase. Export only the public
   key to `signing-key.asc` and record the new fingerprint here.
2. Generate a revocation certificate for every new key at creation time and
   keep it offline, separate from the key and passphrase. Do not commit it.
3. Update the fingerprint in every location listed above, update the pinned
   tests and verification docs, and run the full release checks.
4. Rotate the GitHub Actions secrets `GPG_PRIVATE_KEY` and `GPG_PASSPHRASE` to
   the new key, then verify a dry-run or release signature against the new
   fingerprint before publishing.
5. Keep the old public key available for verifying historical releases. Old
   signatures remain valid and must not be re-signed or rewritten; only new
   releases use the new key.
6. Record the rotation date, old/new fingerprints, reason, and verification
   result in `docs/ledger/HISTORY.md` and a dated row in
   `docs/ledger/REQUESTS.md`.

## Revocation

If the private key or passphrase is exposed, publish the pre-generated
revocation certificate through the public key channel, update this record and
the signing guide with the revoked fingerprint, rotate immediately, and notify
users through a security advisory and release notes. Do not delete or re-point
historical release tags or delete their signatures: preserve the evidence and
state which releases were signed before the compromise. A compromised key must
not sign another release.

## Expiry policy

The current key has no expiry date; this is reviewed explicitly before every
release so an unplanned expiry cannot stop signing. New keys should carry a
reviewed expiry (target: one to two years) and be rotated before it. An expiry
does not invalidate existing signatures; verification must use a timestamped
policy when an older signature is checked after the key has expired.

## Verification by users

Users verify releases with the checked-in public key and the commands in the
[signing guide](../../website/src/content/docs/docs/contributing/signing.md).
The one-command check on a checkout is:

```bash
scripts/verify-release.sh vX.Y.Z
```

It imports `signing-key.asc` into a temporary GnuPG home, checks the pinned
fingerprint, verifies `SHA256SUMS.asc`, verifies every checksum and detached
package signature, and checks GitHub build provenance attestations. The script
does not sign, publish or install anything.
