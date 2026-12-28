# Security Policy

## Report a vulnerability

**Do not report vulnerabilities in public issues.** Use [GitHub's private vulnerability reporting](https://github.com/Linux-Defender/Linux-Defender/security/advisories/new). If the form is unavailable, contact the repository maintainers privately before sharing technical details; do not publish an exploit or sensitive proof of concept.

Include the affected commit or version, impact, reproduction steps or proof of concept, and a suggested mitigation when known. The project publishes releases through GitHub Releases (currently `v0.8.3`; `v0.8.4` is prepared and not yet tagged or published) and has no security-response SLA. The published `v0.8.3` release attaches 20 signed/checksummed formats; when `v0.8.4` is published, its release will attach the same signed amd64/arm64 Debian app/helper packages, signed x86_64/aarch64 RPM helper packages, signed x86_64/aarch64 AppImages with detached signatures and zsync metadata, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` (20 assets). Verify signatures and checksums before installing any release. Flatpak bundles and Snap packages are built and verified by CI but are not GPG-signed; AUR offers source recipes only and is not submitted to the AUR; Nix builds from the flake in this repository, so its trust boundary is the source tree rather than a signed artifact.

`SECURITY.txt` provides the machine-readable RFC 9116 contact and policy links. `deny.toml`, `osv-scanner.toml` and `.cargo/audit.toml` record the reviewed advisory exceptions for cargo-deny, OSV-Scanner/the OpenSSF Scorecard and cargo-audit (kept aligned by `scripts/check-advisory-policy.py`); `dependencies.txt` is the generated dependency inventory verified by `scripts/check-dependencies-inventory.py`.

See the detailed [security guide](website/src/content/docs/docs/contributing/security.md) for scope and safe-use guidance.

## Allowed dependency advisories

`cargo audit` reports five **unmaintained** (not vulnerable) advisories with no
patched version available: `chrono` (RUSTSEC-2026-0543), `proc-macro-error`
(RUSTSEC-2024-0370, via the EOL GTK 0.18 macro stack), `zvariant`, `zbus_names`
and `zvariant_derive` (RUSTSEC-2026-0372; with RUSTSEC-2026-0370 and RUSTSEC-2026-0371 for `zvariant` and `zbus_names`, via the zbus 5 chain still
used by `ksni`, `secret-service` 5 and two Tauri plugins). The direct `zbus`
dependency is on 6.9.0. These are allowed warnings, not vulnerabilities; GitHub
Dependabot has zero open alerts. Revisit when a maintained release exists or
when the GTK/zbus 5 stacks can be migrated with locked, tested changes.

`RUSTSEC-2026-0724` (a peer can make zbus stop reading the connection by
sending a header with an unknown field code or, on zbus 5, unknown flag bits)
had no fixed 5.x release while four consumers still require zbus 5. The
vendored `vendor/zbus-5.19.0` applies the upstream fix from PR #2251: unknown
header field codes and flag bits are ignored instead of rejecting the message.
Both `Cargo.lock` and `fuzz/Cargo.lock` resolve that path crate, the fixed
zbus 6 chain is on 6.9.0, and `deny.toml`, `osv-scanner.toml` and
`.cargo/audit.toml` record the reviewed policy exception for the patched 5.x
version (cargo-audit 0.22 still scans path crates by version).
`scripts/check-build-wiring.py` pins the vendor tree hash, both patch entries,
the security markers, lockfile resolution and the regression tests in
`crates/linux-defender-core/tests/zbus_security.rs`;
`scripts/check-advisory-policy.py` keeps all three policy files aligned.
