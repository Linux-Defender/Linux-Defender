---
title: Security policy
description: Report vulnerabilities privately and use Linux Defender securely.
---

## Report a vulnerability

**Do not open a public issue with vulnerability details.** Use [GitHub's private vulnerability reporting](https://github.com/Linux-Defender/Linux-Defender/security/advisories/new). If the form is unavailable, contact the maintainers privately without posting exploit details. Include a description, impact, reproduction steps or proof of concept, affected version, and any suggested mitigation.

Linux Defender has no security response-time SLA yet.
The latest published release is `v0.8.5`, following `v0.8.4`. The `v0.8.5` GitHub release publishes signed binaries and checksums produced by the release workflow. All eight build formats (DEB, RPM, Arch helper, AppImage, Flatpak, Snap, AUR, Nix) keep the same host-ClamAV boundary. The `v0.8.5` release attaches x86_64/aarch64 Flatpak bundles and classic amd64/arm64 Snap packages. The release workflow signs DEB, RPM, Arch helper (next release cut), AppImage, and Flatpak artifacts (next release cut), plus `SHA256SUMS.asc` (next release cut); in published `v0.8.5` the Flatpak bundles and Snap packages are checksummed but not GPG-signed. AUR is source-only and Nix builds from the flake in this repository, so neither the AUR nor Nix installs a signed release asset.

## Relevant reports

Report issues such as command injection, path handling, privilege escalation, arbitrary file access, authentication/credential exposure, denial of service, or unsafe ClamAV command execution. Do not report ClamAV detection quality to Linux Defender; report it to the ClamAV project. Product feature requests belong in public issues.

Areas of particular interest include ClamAV command execution, path validation and filesystem operations, quarantine storage and restoration, privileged configuration helpers, scheduled tasks, API/keyring handling, Flatpak host-command boundaries, the allowlisted Tauri request/event boundary, and native SNI/DBusMenu integration. Include the smallest safe proof of concept and avoid accessing data or services beyond what demonstrates the issue.

## Security practices

Linux Defender sanitizes untrusted log text, validates paths before file operations, uses an owner-only quarantine directory with integrity verification, stores VirusTotal and urlscan.io API keys in the system keyring where available, and keeps privileged host configuration behind polkit. These controls reduce risk; they do not replace review of untrusted files, current ClamAV definitions, or supported system hardening.

Flatpak helper operations select host tools from fixed system paths. Metadata checks follow system-provided tool symlinks; executable targets must be regular files, root-owned, owner-executable, and not group- or other-writable. The canonical privileged-helper path has separate, unchanged checks.

Dependency auditing covers the locked Rust crates, desktop packages, website packages, and MCP assist packages, and the audit step reports every advisory it finds. `deny.toml`, `osv-scanner.toml` and `.cargo/audit.toml` record reviewed informational-advisory exceptions for cargo-deny, OSV-Scanner/the OpenSSF Scorecard and cargo-audit, kept aligned by `scripts/check-advisory-policy.py`; no vulnerability exceptions remain.

## Disclosure and safe use

The project investigates, develops, tests, releases, and coordinates disclosure of validated reports. Do not disclose details before a fix and coordinated announcement. Keep Linux Defender and ClamAV definitions current, inspect unexpected detections before restoring them, and verify release artifacts before installation.

`SECURITY.md` is the short GitHub reporting pointer; this page is the complete project security policy.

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

Two *vulnerable* advisories were fixed rather than allowed: RUSTSEC-2026-0649
(unvalidated `RawValue` built from a Map) and RUSTSEC-2026-0650 (stack overflow
on crafted input) affect `serde_json` below 1.0.157, so the lockfile moved to
1.0.157 and `flathub/cargo-sources.json` was regenerated with the pinned
generator, which the packaging gate verifies by checksum.
