# Upstream repositories and related projects

Reviewed 2026-11-30 with HTTP status checks. This is the canonical inventory of
**external** repositories and sites referenced by the revival research. It
covers ClamUI, Lazaret, ClamTk, Lenspect, the ClamTk desktop-integration
plugins, and other signature-format references, so it lives here in [`upstream/`](README.md)
alongside the parity reviews rather than in the ClamUI-fork-only folder.

Only entries that resolve are listed. Earlier drafts named
`linx-systems/clamui-website`, `linx-systems/lenspect`,
`ClamAV-Petit/ClamTk`, and `linx-systems/clamui-related`; none of those GitHub
repositories exist (HTTP 404). They were corrected from the authoritative
upstream README, the published reviews, and GitHub's repository API. Deleted
attack-lure repositories reviewed in the parity matrix (such as
`TraderOutfit/Maxsecure-Antivirus-2026`, now HTTP 404) are intentionally kept
there as plain identifiers without dead URLs and are not added to this
link-checked inventory.

| Project | URL | Status | Role in the revival |
| --- | --- | --- | --- |
| ClamUI (upstream) | <https://github.com/linx-systems/clamui> | Active | The Rust/Tauri/React product this repository forked. `master` is the source branch; MIT. |
| ClamUI website and docs | <https://clamui.com/docs/> | Active | Upstream documentation site (not a GitHub repository). Linux Defender publishes its own docs on its own site. |
| Our ClamUI contribution fork | <https://github.com/Linux-Defender/clamui> | Active | Used only to send unbranded fixes upstream (for example PR #318); not a second application. |
| Lazaret (source of record) | <https://codeberg.org/wvhulle/lazaret> | Active (MIT; latest release `v0.4.0`, one open issue `#7`, no open PRs) | GTK4/Rust Relm4 hard fork of ClamUI. Canonical source, issue tracker and releases live on Codeberg; reviewed as an MIT parity reference and for safe ports such as the SQLite sidecar-lock hardening. Its Nix, Diesel, zbus/admin D-Bus and panel-status changes are dispositioned in the parity matrix and are not copied blindly. |
| Lazaret (GitHub mirror) | <https://github.com/wvhulle/lazaret> | Active mirror (MIT; pinned at `b3827bed`; issues disabled, no releases, no Actions) | Read-only GitHub mirror watched by `Upstream Freshness` for commit drift. Codeberg remains the authoritative source, release and tracker location. |
| Lenspect | <https://github.com/vmkspv/lenspect> | Active (GPL-3.0) | Sister antivirus frontend. Behavior was reviewed independently; no GPL code was copied into this MIT repository. See [LENSPECT.md](../upstream/LENSPECT.md). |
| ClamTk (upstream) | <https://github.com/dave-theunsub/clamtk> | URL active / project unmaintained (last push 2024-03-30, `retired` topic) | Perl/Tk frontend; its behavior parity is the source of the revival checklist. See [CLAMTK-RESEARCH.md](../revival/clamtk/RESEARCH.md) and [CLAMTK-ISSUES.md](../revival/clamtk/ISSUES.md). |
| ClamTk community fork | <https://github.com/clamtk/clamtk> | URL active / last push 2026-01-06 (quiescent) | Community continuation referenced in ClamTk issue discussions; behavior reference only. |
| ClamTk Flathub packaging | <https://github.com/flathub/com.gitlab.davem.ClamTk> | Archived | Historical Flatpak packaging for the EOL app; useful for packaging comparisons, not a dependency. |
| ClamTk historical GitLab | <https://gitlab.com/dave_m/clamtk> | Active | Original project host referenced in upstream issue quotes. |
| ClamAV Bytecode Compiler | <https://github.com/Cisco-Talos/clamav-bytecode-compiler> | Active (GPL-2.0, release `clambc-1.4.0`) | Upstream tool for building ClamAV bytecode signatures. Reviewed as a signature-format reference only; not vendored, bundled, or integrated into this MIT-licensed product. Linux Defender uses the host ClamAV database and its own independently implemented local YARA support. |
| ClamTk KDE service menu | <https://github.com/dave-theunsub/clamtk-kde> | URL active / unmaintained (2024-03-30) | Dolphin/Konqueror right-click precedent (`all/allfiles;inode/directory;` MIME coverage). Behavior reference only; see [`../clamui-fork/PARITY-MATRIX.md`](../clamui-fork/PARITY-MATRIX.md). |
| ClamTk GNOME extension | <https://github.com/dave-theunsub/clamtk-gnome> | URL active / unmaintained (2024-03-30) | Nautilus file and folder-background menu precedent; list-form process launch avoids shell quoting issues. Behavior reference only. |
| ClamTk Nemo action | <https://github.com/dave-theunsub/nemo-sendto-clamtk> | URL active / unmaintained (2024-03-30) | Nemo `Selection=Any` + `Quote=double` multi-select precedent. Behavior reference only. |
| ClamTk Thunar Send To | <https://github.com/dave-theunsub/thunar-sendto-clamtk> | URL active / unmaintained (2024-03-30) | Thunar Send-To `.desktop` precedent (`TryExec`, `%F`, localized labels). Behavior reference only. |
| ClamTk build files | <https://github.com/dave-theunsub/build_files> | URL active / unmaintained (2024-01-27) | Distro build inputs for ClamTk and all four plugins. Packaging precedent only; no build dependency. |
| Thunar Send To Shredder | <https://github.com/dave-theunsub/thunar-sendto-shredder> | URL active / unmaintained (2019-04-11) | Peripheral Thunar Send-To `.desktop` pattern reference. Its destructive shredding behavior is deliberately not ported. |
| sPROFFEs/ClamAV-GUI | <https://github.com/sPROFFEs/ClamAV-GUI> | Active 2026-11-28 (non-commercial license) | C#/Avalonia behavior reference only. Its structured scan reports and proxy documentation informed independent additions; no code copied. |
| wusel1007/clamav-gui | <https://github.com/wusel1007/clamav-gui> | Active 2026-11-17 (GPL-3.0) | C++/Qt6 behavior reference only. Profiles, scheduling, service menus and multi-select are already implemented independently in this MIT project. |
| asmerovski/KlamAV | <https://github.com/asmerovski/KlamAV> | Active 2026-11-18 (GPL-3.0) | Modern Qt 6/C++ KDE frontend reviewed at `1d3d540a`. Its startup-login preference was the one feature not already carried, and is now an independent `launch_at_login` setting; daily/weekly systemd scheduling, quarantine permission retention, bounded/async scan options, symlink/archive handling, the Dolphin action and the tray busy tooltip were already covered. Behavior reference only; no GPL code copied. |
| KlamAV (historical) | <https://sourceforge.net/projects/klamav/> and <https://community.linuxmint.com/software/view/klamav> | Stale (SourceForge last updated 2013, Alpha, GPLv2) | Listings for the original C++/KDE KlamAV (on-access and mail scanning, virus browser, scheduler). The GitHub project above is a separate modern rewrite that shares the name. Behavior reference only. |
| ClamShield (project) | <https://sourceforge.net/projects/clamshield/> | Beta, Windows-only (GPL discrepancy) | Behavior reference only. Idle-only scheduling and YARA bounds reviewed; Windows-specific, Electron and cloud behaviors deliberately not ported. |
| ClamShield (source) | <https://github.com/orloxgr/ClamShield> | Active 2026-11-05 (GPL-2.0 per LICENSE) | Actual code host; GPL-2.0 vs SourceForge GPLv3 discrepancy recorded. No code copied. |
| AUR `clamav-gui` | <https://aur.archlinux.org/packages/clamav-gui> | Active (packaging for wusel1007, x86_64 only) | Packaging comparison only. Linux Defender's own AUR recipes cover x86_64 + aarch64. |

## Repository ownership and licensing

- **MIT**: ClamUI, Lazaret and this repository. Preserve original notices when adopting upstream work.
- **GPL-3.0**: Lenspect and the modern asmerovski/KlamAV rewrite. Their behavior may be implemented independently, but their code must not be copied into Linux Defender without an explicit licensing decision.
- **GPL-2.0**: ClamAV Bytecode Compiler. Reference only; no code or build dependency was adopted.
- **Perl/Artistic/GPL mix**: ClamTk and its plugins. Treat as behavior reference only; the Perl reference tree was retired after parity was captured. The four desktop plugins are GPL-1-or-later **or** Artistic, with BSD-style translation files (`clamtk-gnome` is GPL/Artistic without the BSD translation clause). No plugin code was copied; matching behaviors were implemented independently under MIT.

## Keeping this inventory current

`scripts/check-upstream-urls.py` verifies every URL in the table above and is
wired into `scripts/check-all.sh`. Network failures are reported but do not
fail offline checks; an HTTP 404 does. When an upstream repository moves,
update this file and the linked review documents in the same change.

The weekly [freshness check](FRESHNESS.md) goes further than reachability: it
pins the reviewed head, release and asset digest for the repositories above,
plus the ClamUI and ClamAV sites and the docs pages that inform parity. A moved
surface opens one review issue; nothing is auto-merged.
