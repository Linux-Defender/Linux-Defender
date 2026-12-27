# Linux Defender — the ClamUI fork relationship

**Where this sits:** [docs](../README.md) › clamui-fork · [project README](../../README.md)

Linux Defender is a rebranded fork of [ClamUI](https://github.com/linx-systems/clamui),
a ClamAV-based desktop frontend. This folder answers exactly one question:
**where do we stand against ClamUI?** — why the fork exists, which ClamUI
features we ported or deliberately superseded, and how far the rebrand goes.

- Upstream repository: <https://github.com/linx-systems/clamui>
- This product: <https://github.com/Linux-Defender/Linux-Defender>
- Fork-wide porting status: [STATUS.md](STATUS.md)
- Parity with ClamUI, ClamTk, Lenspect and the other related projects, decision by decision: [PARITY-MATRIX.md](PARITY-MATRIX.md)
- Is any upstream branding left? [REBRAND.md](REBRAND.md)

## Where the other records live

| Question | Record |
| --- | --- |
| What does ClamUI *do*, release by release? | [../upstream/CHANGELOG.md](../upstream/CHANGELOG.md) and [../upstream/REPOSITORIES.md](../upstream/REPOSITORIES.md) |
| What did the abandoned ClamTk line do? | [../revival/clamtk/](../revival/clamtk/README.md) — dead ancestry, kept by the revival |
| What does Lenspect *do*? | [../upstream/LENSPECT.md](../upstream/LENSPECT.md) |
| How do we compare on *every* related project? | [PARITY-MATRIX.md](PARITY-MATRIX.md) — the parity matrix |
| Is any upstream branding left in the product? | [REBRAND.md](REBRAND.md) |
| What did the revival decide, and is it ready to ship? | [../revival/](../revival/README.md) |
| Did you actually do it? | [../ledger/REQUESTS.md](../ledger/REQUESTS.md) |
| How do I install or use Linux Defender? | [published docs](../../website/src/content/docs/) |

Nothing in this folder is research about someone else's code: it is the fork's
own status, dated and checkable against the code in this repository.

- How to build, test and ship: [`../documentation/`](../documentation/README.md)
- Catalogue workflow: [`../translations/`](../translations/README.md)
- What was asked and which check proves it: [`../ledger/REQUESTS.md`](../ledger/REQUESTS.md)
- How an assistant works in this repository: [`../ai-tooling/`](../ai-tooling/README.md)

## Why a fork?

Linux Defender continues the ClamUI feature set — and improves on it — while
rebranding everything user-facing to **Linux Defender**. The upstream project
remains available for reference; it is not a second application shipped here.
All upstream repositories and features referenced here are listed in the canonical
[upstream repository inventory](../upstream/REPOSITORIES.md), which
covers ClamUI, ClamTk, Lenspect, their plugin repos, and the ClamAV bytecode compiler.

## What was ported from ClamUI

| Area | Status |
|---|---|
| Rust core: audit module (`acknowledgements`, `opensnitch`, `firewall`, tests) | ✅ Ported |
| Rust core: `scanner/host_count.rs` | ✅ Ported |
| Rust core: `network.rs` (`listener_snapshot`, `listener_snapshot_from_output`) | ✅ Ported |
| Rust core: `privileged.rs` (helper install from local builds via pkexec) | ✅ Ported |
| Desktop: `accent_color.rs`, `clipboard.rs` (GTK) | ✅ Ported |
| Desktop: new modules (`accentColor`, `configAuthorize`, `configDraft`, `savePlan`, `ScanProgressPanel`, …) | ✅ Ported and wired |
| Desktop: upstream `Dashboard.tsx` / `ScanOverview.tsx` / `scanHistory.ts` | Superseded by Linux Defender's richer `Overview` and removed; see [STATUS.md](STATUS.md) |
| Packaging/distro: `snapcraft`, icons, `.gitar` policy, `install-nemo-actions.sh`, integrations | ✅ Ported |
| Translations: POT and all active catalogs (`de en es et fr hu it nb pt_BR sv tr vi zh_CN`) kept in sync, every catalog fully translated and shipped; human review of long identical literals is open | ✅ Synced, review open |

## Rebrand state

- Product name: **Linux Defender** (Tauri, CLI `linux-defender`).
- App ID: `io.github.linux_defender.linux-defender`.
- No `clamui`, `ClamUI`, `linx_systems`, or upstream URL is used as a **user-facing
  product name**. Compatibility identifiers (`clamui-apply-preferences`, the
  pre-rename config/data paths, `clamui.log*`, cron markers, Nautilus fallbacks)
  are deliberately retained with tests; see
  [STATUS.md](STATUS.md). Host-tool execution references ClamAV commands
  (`clamscan`, `clamdscan`, `freshclam`) — correct, since Linux Defender runs
  host-installed ClamAV.

Release records live in [`../release/`](../release/README.md).
