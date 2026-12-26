# Security Policy

## Report a vulnerability

**Do not report vulnerabilities in public issues.** Use [GitHub's private vulnerability reporting](https://github.com/Linux-Defender/Linux-Defender/security/advisories/new). If the form is unavailable, contact the repository maintainers privately before sharing technical details; do not publish an exploit or sensitive proof of concept.

Include the affected commit or version, impact, reproduction steps or proof of concept, and a suggested mitigation when known. The project publishes releases through GitHub Releases (currently `v0.8.3`) and has no security-response SLA. The `v0.8.3` release attaches signed amd64/arm64 Debian app/helper packages, signed x86_64/aarch64 RPM helper packages, signed x86_64/aarch64 AppImages with detached signatures and zsync metadata, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS` (20 assets). Verify signatures and checksums before installing any release. Flatpak bundles and Snap packages are built and verified by CI but are not GPG-signed; AUR offers source recipes only and is not submitted to the AUR; Nix builds from the flake in this repository, so its trust boundary is the source tree rather than a signed artifact.

`SECURITY.txt` provides the machine-readable RFC 9116 contact and policy links. `osv-scanner.toml` records the reviewed advisory exceptions for OSV-Scanner and the OpenSSF Scorecard; `dependencies.txt` is the generated dependency inventory verified by `scripts/check-dependencies-inventory.py`.

See the detailed [security guide](website/src/content/docs/docs/contributing/security.md) for scope and safe-use guidance.

## Allowed dependency advisories

`cargo audit` reports five **unmaintained** (not vulnerable) advisories with no
patched version available: `chrono` (RUSTSEC-2026-0543), `proc-macro-error`
(RUSTSEC-2024-0370, via the EOL GTK 0.18 macro stack), `zvariant`, `zbus_names`
and `zvariant_derive` (RUSTSEC-2026-0372; with RUSTSEC-2026-0370 and RUSTSEC-2026-0371 for `zvariant` and `zbus_names`, via the zbus 5 chain still
used by `ksni` and notification plugins). The direct `zbus` dependency is
already on 6.5.0. These are allowed warnings, not vulnerabilities; GitHub
Dependabot has zero open alerts. Revisit when a patched release exists or when
the GTK/zbus 5 stacks can be migrated with locked, tested changes.
