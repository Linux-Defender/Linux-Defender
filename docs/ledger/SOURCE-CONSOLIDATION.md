# Source consolidation

Index: [ledger](README.md).

This directory is the sole development checkout: `/home/kiras/Linux-Defender`. The app at the repository root is the one product UI. The ClamTk Perl reference tree (`reference/clamtk/`) was retired on 2026-11-16 after its behavior parity was captured in this directory; ClamTk behavior and remaining gaps are documented in [CLAMTK-ISSUES.md](../revival/clamtk/ISSUES.md) and [`../../clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md).

## Downloaded repositories accounted for

| Source | Snapshot included here | Integration status |
| --- | --- | --- |
| `Linux-Defender/Linux-Defender` | Public repository; `main` is the single branch and is fully pushed, containing the merged PR #1–#3 brand/revival work | The 0.8.3 release line carries the full 20-asset release set: signed DEB app/helper packages, RPM helper packages, x86_64/aarch64 AppImages with `.sig` and `.zsync`, x86_64/aarch64 Flatpak bundles, classic amd64/arm64 Snap packages, a CycloneDX SBOM, and `SHA256SUMS`; `v0.8.2` and earlier signed tags remain available. The Astro website deploys from the single `deploy-website.yml` workflow on `main`. |
| `linx-systems/clamui` | Its Rust, Tauri, React, packaging, docs, and translations form the app at the repository root. Upstream base `32270d5`. | Selected as the single UI foundation. The product identity was later migrated to Linux Defender; see ``../../clamui-fork/REBRAND.md``. |
| Local `ClamUI-REBORN` | Its only source commit beyond ClamUI upstream, YARA rules commit `f648f9d`, is integrated here as `ec133dc`. | Its redundant checkout has no unique app source after that port. |
| `dave-theunsub/clamtk` | Base `694833d` is the parent of the retired revival branch. | Source is no longer in-repo; behavior parity is recorded in this directory. |
| `Linux-Defender/clamtk-REBORN` (formerly SAFETY-CHAT) | Branch snapshot `4c55d73` was the retired `reference/clamtk/` tree. The unique research log is preserved as [CLAMTK-RESEARCH.md](../revival/clamtk/RESEARCH.md); the repository itself is not published. | Reference snapshot retired after parity capture; behavior and remaining gaps stay documented here. |
| ClamTk KDE/GNOME/Nemo/Thunar integrations, ClamUI forks/issues/PRs, and MidnightBSD packaging references | Findings are recorded in ``../../clamui-fork/PARITY-MATRIX.md`` and [`CLAMTK-ISSUES.md`](../revival/clamtk/ISSUES.md). | Reviewed as references; not all are merged or implemented. |

ClamTk issue/PR details and the exact reviewed snapshots are in the linked ledgers. The ClamTk branch includes fixes and integrations for scanner argument handling, path discovery, FreshClam controls, YARA, VirusTotal API v3, and urlscan. Linux Defender has ported local YARA rule loading and now offers VirusTotal URL analysis plus urlscan in the Website URL mode beside file scanning. ClamUI's VirusTotal file scanning remains available with keyring-backed credentials. The system's ClamAV/FreshClam database remains the local engine's signature set; the reviewed product-default URLhaus feed is added to the freshclam draft, arbitrary third-party feeds are not added automatically, and urlscan/VirusTotal are remote services. URL scanning requires real desktop/keyring validation; many other ClamTk features still need parity work. Do not describe the product as feature-complete.

## Cleanup status

Kira removed the four redundant checkout folders after the source inventory was consolidated here. The verified current development folder is `/home/kiras/Linux-Defender`. The preserved ClamTk and ClamUI source/history needed for the revival is represented in this repo as described above; generated build caches from the deleted checkouts are not required.
