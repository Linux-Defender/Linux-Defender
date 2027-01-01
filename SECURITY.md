# Security Policy

## Report a vulnerability

**Do not report vulnerabilities in public issues.** Use [GitHub's private vulnerability reporting](https://github.com/Linux-Defender/Linux-Defender/security/advisories/new). If the form is unavailable, contact the repository maintainers privately before sharing technical details; do not publish an exploit or sensitive proof of concept.

Include the affected commit or version, impact, reproduction steps or proof of concept, and a suggested mitigation when known. The project publishes releases through GitHub Releases (currently `v0.8.5`, following `v0.8.4`) and has no security-response SLA. The published `v0.8.5` release attaches 20 signed/checksummed artifacts: signed amd64/arm64 Debian app/helper packages, signed x86_64/aarch64 RPM helper packages, signed x86_64/aarch64 AppImages with detached signatures and zsync metadata, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` (20 assets). Eight build formats are defined in the repository; the eighth, an x86_64 Arch Linux helper package (`arch/`, signed `.pkg.tar.zst` plus detached `.asc`), is built by CI and joins the next release cut (25 assets), together with detached Flatpak signatures and `SHA256SUMS.asc`, but is not part of the published `v0.8.5` set. Verify signatures and checksums before installing any release. In published `v0.8.5`, Flatpak bundles and Snap packages are checksummed but not GPG-signed; the next cut signs the Flatpak bundles and manifest while Snap packages and the SBOM remain checksummed only; AUR offers source recipes only and is not submitted to the AUR; Nix builds from the flake in this repository, so its trust boundary is the source tree rather than a signed artifact.

`SECURITY.txt` provides the machine-readable RFC 9116 contact and policy links. `deny.toml`, `osv-scanner.toml` and `.cargo/audit.toml` record the reviewed informational-advisory exceptions for cargo-deny, OSV-Scanner/the OpenSSF Scorecard and cargo-audit (kept aligned by `scripts/check-advisory-policy.py`; no vulnerability exceptions remain); `dependencies.txt` is the generated dependency inventory verified by `scripts/check-dependencies-inventory.py`.

See the detailed [security guide](website/src/content/docs/docs/contributing/security.md) for scope and safe-use guidance.

## Allowed dependency advisories

`cargo audit` reports five **unmaintained** (not vulnerable) advisories with no
patched version available: `chrono` (RUSTSEC-2026-0543), `proc-macro-error`
(RUSTSEC-2024-0370, via the EOL GTK 0.18 macro stack), `zvariant`, `zbus_names`
and `zvariant_derive` (RUSTSEC-2026-0372; with RUSTSEC-2026-0370 and RUSTSEC-2026-0371 for `zvariant` and `zbus_names`, via the zbus 5 chain still
used by `ksni`, `secret-service` 5 and two Tauri plugins). The direct `zbus`
dependency is on the patched 6.12+ line, the zbus 5 chain is on 5.19.3 and
`zvariant` is on 5.15.2. These are allowed warnings, not vulnerabilities; GitHub
Dependabot has zero open alerts. Revisit when a maintained release exists or
when the GTK/zbus 5 stacks can be migrated with locked, tested changes.

The zbus/zvariant security advisories (`RUSTSEC-2026-0724`,
`RUSTSEC-2026-0740`, `RUSTSEC-2026-0741` and `RUSTSEC-2026-0752`) are fixed by those patched
crates.io releases rather than ignored. zbus 5.19.3/6.12+ ignore unknown header
field codes and flag bits, bound malformed peer messages, avoid object-tree
deadlocks and return errors instead of cutting connections or exhausting memory; zvariant 5.15.2 fixes
malformed `Value` memory exhaustion and panics. Both `Cargo.lock` and
`fuzz/Cargo.lock` resolve the fixed registry versions, the old vendored
`vendor/zbus-5.19.0` path patch is gone, and no vulnerability exception remains
in `deny.toml`, `osv-scanner.toml` or `.cargo/audit.toml`.
`scripts/check-build-wiring.py` and `scripts/tests/test_zbus_policy.py` guard the
minimum lockfile versions, crates.io sources, removed vendor tree, regression
tests in `crates/linux-defender-core/tests/zbus_security.rs` and absence of
stale exceptions; `scripts/check-advisory-policy.py` keeps all three policy
files aligned.
