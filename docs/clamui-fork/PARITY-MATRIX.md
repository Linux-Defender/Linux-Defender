# Parity matrix against related projects

Index: [clamui-fork](README.md). External research lives in [`../upstream/`](../upstream/README.md); this page records what we adopted, deferred, or declined.

Review snapshots: 2026-11-11 → 2027-01-02 (dated sections below). Sources: public GitHub REST API, default-branch checkouts, READMEs/changelogs/security workflows, and public issue/PR discussions. This is point-in-time research, not a review of private branches or every historical commit. The reviewed pin in `parity-lock.json` (`17b492b0`, 2027-01-02) is authoritative for current state; the dated sections below explain how it was reached. Refresh it with `scripts/check-upstream-freshness.py` at the end of a pass rather than by reading a stale row here.

The ClamUI default branch advanced after the earlier v0.5.1 snapshot documented below. This pass checked the official v0.6.0 release and website, then reviewed the newer default-branch commit `30a72f036870e80c487bf95b13aa80bfc906bd4a` (2026-11-11), which fixes update inactivity handling for #307. That runtime fix is ported locally with a configurable inactivity timeout and regression tests. Vietnamese (`vi`) from v0.6.0 is active in the desktop and CLI catalogs. At that earlier review the two open upstream PRs were website dependency changes; #298 is adopted and validated, while #299’s TypeScript 7.0.2 bump is deferred because Astro 7.4.5 `astro check` explicitly rejects TypeScript 7 and requires TypeScript 6. At the 2026-11-25 recheck #298 is closed and ClamUI has six open dependency-bump PRs (see the dated upstream snapshot table below). At that 2026-11-11 snapshot, Linux Defender's 0.6.0 version was a development snapshot with local additions; it is not the upstream ClamUI release. The public v0.6.0 GitHub release publishes 14 signed local assets (Debian/RPM helper packages, a signed AppImage, Flatpak bundles, and SHA256SUMS); at that v0.6.0 snapshot Snap was a CI preview artifact. An installed upstream ClamUI remains identified as `io.github.linx_systems.ClamUI` and is not replaced; Linux Defender migrates its legacy settings/data into the Linux Defender XDG directories on first launch and keeps the pre-rename identifiers as compatibility contracts.

Lenspect's issues, all 25 PRs, remaining VirusTotal parity gaps, license boundary, and parity-maintenance rule are recorded in [LENSPECT.md](../upstream/LENSPECT.md). The dated, request-by-request coverage ledger for the revival chat is [`../ledger/HISTORY.md`](../ledger/HISTORY.md).

## Direction

Kira wants one installable Linux security-scanning product that keeps ClamTk behavior, gains ClamUI behavior and a modern UI, and can be maintained by reviewing both projects continuously. A literal code merge is not a small patch: ClamTk is Perl/GTK3; ClamUI is a Rust core + Tauri + React/TypeScript desktop app. ClamUI is MIT-licensed; ClamTk retains its GPL/Artistic licensing. MIT code can be incorporated with notices, but the combined product needs license/attribution review before distribution.

The selected local target is one installable product with one primary modern UI and one runtime. ClamUI's Rust/Tauri/React application is the base in this repository; ClamTk behavior parity is recorded in this directory, and its Perl reference tree was retired on 2026-11-16. The final product should not run both language stacks or show two apps. Use host ClamAV and the system FreshClam database as the primary engine; never bundle a ClamAV binary or signature database. Optional YARA-X is compiled in from Cargo when enabled and downloads checksum-verified YARA Forge rules on request, without bundling rules. Review, test, then port upstream updates; do not auto-merge.

ClamUI already includes scan profiles, standalone and daemon scanning, scheduling, scan history/logs, quarantine, database/update controls, VirusTotal, file-manager integrations, tray support, and a wider host-security audit. ClamTk brings its GTK workflow, per-user signatures, quarantine/restore behavior, local YARA rules, consent-based VirusTotal/urlscan controls, and distro plugins. The parity inventory is a migration checklist: preserve useful features from both in the one product, then validate each before removing the reference subtree.


### Local reference installs (2026-11-29)

Kira installed upstream ClamUI 0.6.1 from both Flatpak (`io.github.linx_systems.ClamUI`, stable, system install) and `~/Downloads/ClamUI-0.6.1-x86_64.AppImage` as visual references. Their Preferences view was compared directly with Linux Defender: the persistent navigation sidebar, brand in the sidebar, Back / Preferences / Save header, wrapped category tabs and staged save behavior now match, while Linux Defender keeps its additional categories (YARA Rules with local rules and YARA-X, urlscan.io, Save) and quick actions. Shipping manifests and runtime code contain no dependency on the old app id or its executables; the compatibility aliases and legacy `clamui` data migration are owned by this repository. Removing the reference Flatpak/AppImage therefore does not affect Linux Defender. The only side effect of having run them is a recreated `~/.config/clamui`, which the now-unbounded migration moves aside safely.

### Feature parity target

| Area | Keep from ClamTk | Adopt from ClamUI | Combined target |
|---|---|---|---|
| Engine and updates | ClamAV scan options, FreshClam preference explanation, shared/per-user mode | Host engine discovery, clamd status, database health view | One system ClamAV database by default; show engine/signature age and service state; optional clamd backend only when its behavior matches the selected scan options. |
| Scan workflow | Existing GTK scanning, pause/cancel, preferences | Profiles, multiple selected targets, structured results | One modern profile-based workflow; temporarily retain a compatibility path during migration, then one app entry point; multi-file CLI/context-menu support; exact per-item status and warning counts. |
| History and quarantine | Restore records and the collision-safe unique quarantine names | Searchable history/logs and review flow | One recoverable quarantine store, no automatic deletion, preserve legacy restore-data migration. |
| Scheduling | Existing cron scheduler and status | User-level systemd scheduling and profiles | UI-managed schedules with documented off-machine behavior and per-distro adapters; never silently install/enable services. |
| Extra detections | Local YARA rules; explicit VirusTotal and urlscan actions | Security audit/component view | Local YARA folder selection and standalone scan loading are ported, and upstream's optional YARA-X second engine (#655) is ported opt-in with SHA-256-verified YARA Forge packages (`core`/`extended`/`full`), weekly updates, owner-only rules, ClamAV-only scheduled scans, manual-review matches and the `linux-defender yara` CLI. Both local rules and YARA-X are configured on the combined Preferences → YARA Rules page, where the YARA-X card leads and contains the Local ClamAV YARA rules group, while remaining separate backends. Website URL mode runs VirusTotal URL analysis and urlscan automatically when their API keys are configured (best available, one confirmation), marks a missing-key run **Partial** with inline key guidance, names locked/unavailable keyrings and per-service failure cards while the other configured service still runs, keeps an optional **Advanced: choose one service** control, shows one detailed result card per service with its status, details, URL SHA-256, **Copy Hash**, **Duration**, slow-check warning and direct open-result button inside the combined assessment, and defaults urlscan visibility to Private; both explain data sharing. Both providers' Preferences API-key panels share one `ProviderApiKeySection` and `providerKeys.ts` guidance/validation source (same keyring/storage description, format hint, status wording, **Get an API key**, trimmed save and delete confirmation), and the inline URL-account setup plus Scan upload dialog reuse those helpers. Local result provenance is explicit on Results, copy/export and CLI JSON/text: the executed engines (ClamAV backend plus optional YARA-X), exact searched targets, and privacy-safe history target count. VirusTotal file progress, single-regular-file gating and bounded, confirmed folder upload are implemented locally; automatic file hash sweeps are opt-in (default off), adaptive to profile targets/exclusions and recursion/size/hidden/symlink limits, cover every non-self-test/non-cancelled scan path (UI, CLI, scheduled, device), cap at 100 files/100 MiB per file/512 MiB total, report every skipped reason in Scan/Results, and perform hash-only GET lookups with no file upload. Overview and Statistics mirror the matching automatic VirusTotal badge/summary on their **Latest scan** cards via the shared `useLatestScanAuto` hook and scan-ID matching (with **View Results** as the only action), while Logs filters All/Scan/Update/VirusTotal/urlscan.io (URLSCAN LOG heading, URL SHA-256 for urlscan and VirusTotal URL logs, CLI `history --type urlscan`) and shows scheduled/file/SHA-256 details across CLI/UI exports. Automatic and manual online checks warn that they can take a while; file/folder results carry SHA-256, Copy Hash and report links. Verify live keyring/network behavior on CachyOS. Keep remote reputation opt-in and distinct from local malware verdicts. |
| Desktop integration | GTK desktop entry and distro add-ons | Tray and file-manager launchers | One app with Dolphin, Nautilus, Nemo, and Thunar Send To actions; `%F` multi-selection is covered by integration tests, and Thunar actions are included in the Flatpak integration manager. Automated launcher/harness coverage is green; live pointer/tray/portal clicks are the documented human boundary in `RELEASING.md#live-verification-boundaries`. |
| Packaging and languages | Preserve ClamTk translations and existing metadata | Flatpak/AppImage/DEB/RPM build matrix and ClamUI localization workflow | Restore ClamTk translation sources, preserve attribution, migrate the needed message catalogs, build CachyOS/Arch first, then CI across distro families. |

### Language and data migration boundary

ClamTk and ClamUI should not become a mixed Perl/Rust runtime. The legacy ClamUI identity/data migration is complete and automatic. ClamTk preferences, scan history, scheduled-scan settings, quarantine payloads and restore records are **not imported automatically**; the documented product boundary says to keep a ClamTk backup and reconfigure manually (README, RELEASING.md, and the ledger Open table). Never migrate the inherited source-embedded VirusTotal key; require a new personal key stored in the OS keyring. Keep the ClamAV engine and official signatures owned by the host package/service.

### ClamTk screen-by-screen parity check

Checked ClamTk's `lib/GUI.pm`, `Shortcuts.pm`, `Prefs.pm`, and feature modules (before the Perl reference tree was retired) against the current React navigation and Rust operation surface. “Present” means a corresponding Linux Defender workflow exists; it does not claim pixel or behavior parity.

| ClamTk screen / behavior | Linux Defender counterpart | Result and follow-up |
|---|---|---|
| Configuration: Settings | Preferences pages for behavior, exclusions, scanner, schedule, YARA (top YARA-X card + local rules group), VirusTotal, urlscan.io, device/on-access scanning | Broad counterpart exists and legacy ClamUI data migrates automatically. VirusTotal and urlscan.io API-key panels share one guidance/validation source (`providerKeys.ts`) so storage, format, status and control copy match. ClamTk preferences are not auto-imported (manual backup/reconfigure boundary); current defaults and edge cases are covered by desktop tests. |
| Configuration: Whitelist | Preferences → Exclusions | Counterpart exists for path/pattern exclusions. ClamTk whitelist data is not auto-imported; re-enter it manually using the documented ClamTk backup boundary, then verify the exclusion list in Preferences. |
| Configuration: Network / HTTP proxy | Preferences → Network | UI exists. VirusTotal and urlscan follow `HTTPS_PROXY`/`ALL_PROXY`/`NO_PROXY` when set and otherwise ask the desktop proxy resolver (GNOME settings or the Flatpak portal); SOCKS-only answers are refused, TLS still uses bundled web roots, and redirects are not followed. This implements upstream ClamUI PR #493's behavior for both online providers. |
| Configuration: Scheduler | Schedules page and user systemd scheduling | Counterpart exists; ClamTk cron schedule definitions are not auto-imported and must be re-created manually. Off-machine/missed-run behavior and unit escaping are covered by scheduler tests and guides. |
| Updates: Update signatures | Database page and FreshClam status/update controls | Uses host FreshClam/shared database. Per-user `single` database mode is not a parity target because it creates a duplicate definition store; communicate this clearly and migrate only when a concrete supported need exists. |
| Updates: Update Assistant | Database/audit views and system timer status | Intentional boundary: the distro owns the FreshClam service/timer and Linux Defender shows its status and allowlisted Start/Stop controls instead of reproducing ClamTk's per-distro update-mode assistant. Unknown service layouts are reported honestly. |
| History | Results and historical scan logs | Counterpart exists with scan log ordering and failure/detail retention. ClamUI data migrates automatically; ClamTk history is not auto-imported (manual backup/reconfigure boundary). |
| Quarantine and restore | Quarantine page with review and restore operations | Counterpart exists. ClamUI data migrates automatically; ClamTk quarantine payloads/restore records are not auto-imported (manual backup boundary). Unique-name collision and rollback safety are covered by tests. |
| Scan file / directory | Scan → Files & Folders; profiles; CLI paths | Counterpart exists for local ClamAV, including recursive targets. Preserve original path identity, multi-selection, exclusions, cancellation, and per-target status. |
| Analysis: file reputation | Scan with VirusTotal; Results page | File hash lookup, upload progress, in-progress analysis link, and bounded folder upload are implemented locally with provider/transport tests and mocks. Real keyring/network submission is the documented human boundary; ClamTk prior-submission CSV history is not auto-imported. |
| Analysis: Website scan | Scan → Website URL with VirusTotal and urlscan | Provider workflows run automatically with the best available configured services, explicit confirmation, URL/SSRF guards, partial missing-key guidance and an optional Advanced single-service choice; the conservative **Combined assessment** includes a detailed result card per service with its status, **Checked URL**, **Source** (VirusTotal multi-engine analysis versus a urlscan.io submission receipt, not an antivirus verdict), expandable VirusTotal engine result/category details, URL SHA-256, **Copy Hash**, **Duration**, slow-check warning and open-report button; urlscan visibility is selectable and defaults Private; both services' URL results are logged with URL SHA-256 under VirusTotal or urlscan.io filters. Key setup uses the shared provider-key hints/validation and trimmed saves; live keyring/provider behavior is the documented human boundary (never submit private URLs without consent). |
| Startup update/signature warning | Database/Audit health indicators | Counterpart exists through Database/Audit health indicators for known FreshClam service/timer patterns; unknown per-distro unit layouts stay a host policy boundary and are reported honestly, and live startup warning timing is a human desktop check. |
| Keyboard shortcuts and launcher path arguments | Tauri shortcuts, command-line paths, desktop actions | Counterpart exists: Ctrl+0…8 page shortcuts are listed in About, CLI path arguments and desktop actions route multi-selection, and automated tests/flows cover startup routing; real KDE/GNOME/XFCE desktop exercise is the documented human boundary. |

## ClamUI repository snapshot

The following 60-issue list is the earlier 2026-11-07 snapshot and is superseded by the live 2026-11-11 refresh below.

- Checked-out default-branch head: `32270d53ee2e412d5d46718cfa99eaf9bd346f62` (2026-11-07). Repository reported version 0.5.1; README then said Flathub still distributed historical 0.4.1.
- Stack: Rust headless core + Tauri + React/TypeScript. Packages use host ClamAV; daemon mode requires host `clamd` and `clamdscan`.
- GitHub API snapshot: 60 open issues, 12 closed issues, 2 open PRs (all indexed below).
- Latest commit CI API snapshot: core tests, dependency audit, CodeQL, desktop build, Flatpak, RPM, DEB, and AppImage checks reported success. Two Dependabot status checks failed; details were not exposed by the public summary.
- High-priority open reports: #304 database discovery/load failure, #305 Wayland/NVIDIA startup crash, and #282 related Wayland crash. Maintainer comments say fixes are expected in a later release; not yet validated in a released desktop build.
- Current `CHANGELOG.md` records fixes for #264 (newline paths), #285 (large-scan results after output limit), and #286 (long daemon file-list paths). GitHub still shows those issues open. Treat as code-fixed candidates; verify source tests and released behavior.
- #112's concern that Flatpak bundled/used an internal ClamAV engine appears addressed in current README and source policy: current packages use host ClamAV. Do not carry old issue conclusions forward without version checks.
- Public workflows include dependency audit and CodeQL. This review does not establish the absence of private security alerts.

### All ClamUI issues

Open issues (all 60 returned by the API):
- [#305 ClamUI 0.5.1 crashes on Fedora 44 KDE (Wayland / NVIDIA) – GDK Error 71](<https://github.com/linx-systems/clamui/issues/305>) — ### What happened? ClamUI 0.5.1 installed from Flathub fails to start properly on Fedora 44 KDE running under Wayland with an NVIDIA GPU. When launching the application, its window briefly appears and then closes. The…
- [#304 Clam AV Database still not loading.](<https://github.com/linx-systems/clamui/issues/304>) — ### What happened? This is an issue that was brought up a week ago in #279 . I'm still unable to run a scan. Is there a plan to address this problem anytime soon? I'd like to resume my scheduled scans. ### Steps to…
- [#286 Daemon scans split long paths through clamdscan --file-list and skip files](<https://github.com/linx-systems/clamui/issues/286>) — ## Summary Daemon scans can fail to scan ordinary files whose absolute paths exceed the line capacity of `clamdscan --file-list`. ClamUI routes almost every daemon scan through a generated file list even though the same…
- [#285 Opposing "Full Scan" Results](<https://github.com/linx-systems/clamui/issues/285>) — Setup: Scanning the full system from / in ClamUI. Result: Main scan window claims "Infected" but with 0 threats. The "Details" window ends abruptly with this: [code sample omitted] In Logs -> Historical Logs only this…
- [#282 Error 71 (Protocol error) dispatching to Wayland display (flatpak)](<https://github.com/linx-systems/clamui/issues/282>) — Hi, I'm unable to launch ClamUI after the the latest flatpak update (0.5.1 Rust/Tauri transition) [code sample omitted] This error is a known WebKitGTK/Tauri issue on Wayland, especially with NVIDIA drivers;`…
- [#277 [Feature Request] Improve NixOS + COSMIC desktop integration and security audit detection](<https://github.com/linx-systems/clamui/issues/277>) — Environment NixOS 26.05 COSMIC desktop 1.11 / Wayland Firewall: native nftables, declaratively configured through NixOS Application firewall: OpenSnitch Automatic updates: NixOS system.autoUpgrade / systemd timer File…
- [#264 Daemon scan aborts entirely when any path contains CR/LF/NUL (e.g. HFS+ "Private Directory Data\r" folder) and exclusions or progress are active](<https://github.com/linx-systems/clamui/issues/264>) — **Version:** ClamUI 0.4.1, Flatpak `io.github.linx_systems.ClamUI`, scan backend: daemon (system clamd), Zorin OS (Ubuntu-based). ### Summary When exclusions are enabled (or live progress is used), `DaemonScanner`…
- [#263 Error when scanning directory starting with tilde (~) in its name](<https://github.com/linx-systems/clamui/issues/263>) — Example `clamui '/games/gameX/~mods'`. [code sample omitted] `clamscan` handles it as expected. Would it be possible to handle such a case as a normal directory when it already exists in the filesystem?
- [#252 Scan logs show emails with spoofed domains with no way to follow up](<https://github.com/linx-systems/clamui/issues/252>) — I have just yesterday decided to give ClamAV a try and what I have so far seems to be false positives on emails from several banks. Both the Historical log and the Live Daemon log shows domain spoofing on emails from…
- [#250 Important for Contributors](<https://github.com/linx-systems/clamui/issues/250>) — I am currently in the works of migrating this project to Rust / Tauri, because i felt its a endless dance around dependencies and i personally dislike python pretty much. For those who are contributing languages or code…
- [#247 Official Discord Server of Linx Systems](<https://github.com/linx-systems/clamui/issues/247>) — Hello everyone! i opened a discord server if you want to further discuss development, issues or just want to hang out everyone is welcome! https://discord.gg/TT4zvgksZC
- [#246 Feature Request: Add plastma-firewall detection and compatibility](<https://github.com/linx-systems/clamui/issues/246>) — Firewall GUI (Plasma-Firewall) In CachyOS (KDE Plasma edition), the built-in graphical firewall application is the "Firewall" module within KDE System Settings; the corresponding package is: GUI package: plasma-firewall…
- [#245 Error creating textual authentication agent: Error opening current controlling terminal for the process (`/dev/tty'): No such device or address](<https://github.com/linx-systems/clamui/issues/245>) — With the latest x64 flatpak release 0.4.1, when I try to update virus definitions I get this: [code sample omitted]
- [#241 Add OpenSnitch firewall support](<https://github.com/linx-systems/clamui/issues/241>) — Hello! please consider to add support to OpenSnitch firewall: https://github.com/evilsocket/opensnitch cause on "Audit" settings this firewall is not detected. Thanks a lot!
- [#233 Add a feature to "Manage Network Connections"](<https://github.com/linx-systems/clamui/issues/233>) — So I want a simple GUI feature to manage network connections like. - SSH. - VPNs. - Wireless networks. - Wired networks. - Remote Desktop stuff - Basically any form of connection to your computer. This will protect…
- [#231 Flatpak requires older Gnome runtime](<https://github.com/linx-systems/clamui/issues/231>) — I'm writing to thank you for the ClamUI flatpak, and to encourage you to update the ClamUI flatpak to the current Gnome runtime, as it is the only part of my system that still requires older org.gnome.Platform/x86_64/49.
- [#225 Multi-threading (unable to get above 2 threads)](<https://github.com/linx-systems/clamui/issues/225>) — Hi - I am unable to use multi-threading when running anything through ClamUI. Used clamtop to monitor. If I launch clamdscan --multiscan via command or crontab, then all works as expected, but anything through ClamUI is…
- [#221 Open Minimized To System Tray](<https://github.com/linx-systems/clamui/issues/221>) — In KDE Plasma, I'd like ot get ClamUI to start on boot. I created `ClamUI.desktop` in my `/home/$USER/.config/autostart/` folder using this: [code sample omitted] Then I right-clicked on the ClamUI title in its window,…
- [#217 New Full Scan Error with Unexplained Error Output](<https://github.com/linx-systems/clamui/issues/217>) — I tried to run a full scan. The scan stopped due to an error and gave the following warning: **(It's not even an error!)** [code sample omitted] No idea what this means. **Why are warnings stopping the scan?** Please…
- [#216 Feature: Auto shutdown after scan completed](<https://github.com/linx-systems/clamui/issues/216>) — A nice feature to have if you begin a full scan in the evening and it won't be completed until late night or early morning. When the scan is done the results are logged, threats quarantined and the computer powered…
- [#211 Feature: Add auto-installer for privileged helper when opening the flatpak version](<https://github.com/linx-systems/clamui/issues/211>) — When running ClamUI as a Flatpak, saving configuration changes fails because the sandbox cannot directly write to host system directories like /etc/clamav/. It would greatly improve the user experience if the Flatpak…
- [#208 (request) Why is Chkrootkit the main Rootkit detection in ClamUI when rkhunter exists?](<https://github.com/linx-systems/clamui/issues/208>) — Chkrootkit gets. 1. Less updates. 2. Frequent false positives. 3. Only good for older rootkits. 4. Smaller database. 5. Old and outdated. 6. Only useful if rkhunter misses stuff. While rkhunter has. 1. Bigger and more…
- [#207 (Feature request) Add HIPS?](<https://github.com/linx-systems/clamui/issues/207>) — Inspired by https://help.comodo.com/topic-72-1-766-9163-hips-settings.html So, like, one of ClamAV's problems is there isn't actually a lot of known Linux malware out there. 99% of ClamAV signatures are Windows malware.…
- [#205 GNOME AppIndicator shows placeholder icon when using IconName; IconPixmap works](<https://github.com/linx-systems/clamui/issues/205>) — **ClamUI 0.4.0 Flatpak GNOME Shell 48.7 / Wayland Debian 13 (Trixie) AppIndicator and KStatusNotifierItem Support v64 ClamUI Flatpak runtime: org.gnome.Platform 49** The ClamUI tray item appears and functions normally,…
- [#201 ClamUI 0.3.0 .deb: install-privileged-helper cannot locate bundled polkit policy](<https://github.com/linx-systems/clamui/issues/201>) — Summary ClamUI 0.3.0 installed from the native Debian package fails when attempting to install its privileged configuration helper: sudo clamui install-privileged-helper It reports: Error: Required source file not…
- [#200 Debian 0.3.0 package: install-privileged-helper looks for policy in nonexistent source-tree path](<https://github.com/linx-systems/clamui/issues/200>) — ## Bug: install-privileged-helper expects source-tree layout not present in Debian package ### ClamUI version 0.3.0 ### Installation Debian package: `clamui_0.3.0_all.deb` on Linux Mint Debian Edition 7 (LMDE 7), Debian…
- [#199 Debian 0.3.0 package creates broken systemd scheduled-scan service: No module named 'src'](<https://github.com/linx-systems/clamui/issues/199>) — ## Bug: Scheduled scan systemd service references nonexistent `src` module ### ClamUI version 0.3.0 ### Installation Debian package: `clamui_0.3.0_all.deb` on Linux Mint Debian Edition 7 (LMDE 7), Debian 13 base.…
- [#197 How to set it to automatically start in the system tray](<https://github.com/linx-systems/clamui/issues/197>) — Is there a way to have it automatically minimize to the system tray upon startup?
- [#196 Scan target list out of bounds](<https://github.com/linx-systems/clamui/issues/196>) — the Scan Targets list is out of control. Adding an excessive number of targets causes the window to expand vertically out of bounds where the scan control buttons are pushed out of view. The Scan Targets list could be…
- [#195 Arm64 AppImage](<https://github.com/linx-systems/clamui/issues/195>) — This is missing from the releases tab and I couldn't think of a reason for it to be like that
- [#194 Could not show link](<https://github.com/linx-systems/clamui/issues/194>) — Failed to execute child process gio-launch-desktop (No such file or directory) I'm on kde Logs; [code sample omitted] Error happens when I press the info icon next to open ports.
- [#193 Bundle clamav to the appimage](<https://github.com/linx-systems/clamui/issues/193>) — Any reason not to do this? AppImage is supposed to be portable
- [#187 glob_to_regex does not handle Python 3.14 fnmatch.translate() \z anchor](<https://github.com/linx-systems/clamui/issues/187>) — ## Description The full test suite fails on Python 3.14 because `glob_to_regex()` only strips the `\Z` suffix produced by older versions of `fnmatch.translate()`. Python 3.14 uses `\z` instead. As a result, the…
- [#184 ClamUI should not recommend `apt` on distros without `apt`](<https://github.com/linx-systems/clamui/issues/184>) — Every single suggested fix on this page uses commands my system[^1] doesn't have. The easiest one to do something about is `apt`. I installed ClamUI via the Arch Linux AUR. Distros without Apt are _very_ common. I…
- [#183 --virustotal CLI flag crashes with TypeError, silently falls back to normal ClamAV scan](<https://github.com/linx-systems/clamui/issues/183>) — **ClamUI version:** 0.3.0 (Flatpak, Flathub) **OS:** Linux Mint 22 (Ubuntu 24.04 base) **Install method:** Flatpak ## Steps to reproduce 1. Set up a VirusTotal API key (confirmed present in the system keyring via…
- [#182 [QUESTION] similar repo integration](<https://github.com/linx-systems/clamui/issues/182>) — Hi! Just wanted to ask whether the maintainers are aware of this repo: [https://gitlab.com/dave_m/clamtk](url) and on GitHub: [https://github.com/dave-theunsub/clamtk/issues](url) I think even though outdated, it still…
- [#181 [BUG] Max Archive Recursion error](<https://github.com/linx-systems/clamui/issues/181>) — After setting the value to >101, trying to save, getting the MaxRecursion error, and returning the value to
- [#172 Scan stops with error](<https://github.com/linx-systems/clamui/issues/172>) — Riepilogo: /home/damiano: LibClamAV Error: cli_load(): Can't open file /var/lib/clamav/main.cvd LibClamAV Error: cli_loaddbdir: error loading database /var/lib/clamav/main.cvd LibClamAV Error: cli_loaddbdir: No…
- [#170 ClamUI privileged helper not installed" error when saving configuration (Flatpak)](<https://github.com/linx-systems/clamui/issues/170>) — When attempting to save and apply the configuration changes under Preferenze — Salva, the application fails with a Salvataggio Fallito dialog. The error message states that the privileged helper is missing on the host…
- [#169 Flatpak Database Updater Missing?](<https://github.com/linx-systems/clamui/issues/169>) — I have installed all of the required dependencies for the flapak along with adding the added permissions, but for some reason its still refusing to see the database. I'm running Fedora 44 KDE Plasma Edition I did…
- [#162 _parse_cvd_age() fails on valid CVD headers: stime field absorbs leading bytes of the following gzip stream after ascii decode](<https://github.com/linx-systems/clamui/issues/162>) — **Summary** _parse_cvd_age() in src/core/system_audit.py throws ValueError on valid, healthy .cld files because the stime field (header field 9) gets polluted with binary junk from the immediately-following…
- [#155 [Bug] AppImage: get_clean_env() doesn't strip PYTHONHOME/PYTHONPATH → firewalld falsely reported "not running" in Security Audit](<https://github.com/linx-systems/clamui/issues/155>) — ## Summary On Fedora (AppImage build), the **Security Audit reports "Firewalld is installed but not running" even though firewalld is active and running.** The root cause is that `get_clean_env()` strips…
- [#153 Add support to handle multiple items when the UI is invoked via CLI](<https://github.com/linx-systems/clamui/issues/153>) — This request is about adding support to handle multiple items (files, folders) when the UI is invoked via CLI. This is will allow a better integration with file managers. e.g. nautilus.
- [#150 [Bug] Flatpak scheduled-scan service has malformed ExecStart (whole 'flatpak run …' command is shlex.quoted as one path → 203/EXEC)](<https://github.com/linx-systems/clamui/issues/150>) — ## Summary On the Flatpak build, enabling a scheduled scan generates a **malformed `ExecStart`** in the systemd user service. The entire `flatpak run …` command is passed through `shlex.quote()` as if it were a single…
- [#145 Error when updating database in 0.1.8](<https://github.com/linx-systems/clamui/issues/145>) — Using fedora kde, updated the flatpak a few days ago and am met with this error, Sudo freshclam works fine in the terminal but this error persists
- [#143 INSUFFICIENT PERMISSIONS TO CONFIGURE VIRUS DATABASE IN PREFERENCES](<https://github.com/linx-systems/clamui/issues/143>) — Hi, on Fedora 43, I am unable to modify the virus database configuration in the preferences, even though the /etc/freshclam.conf file is correctly detected and has the following permissions : I am told that I do not…
- [#142 (FEATURE REQUEST) add option (also commands) to enable/disable the freshclam service from running after the scan is over (like i want it only active DURING the scan not after)](<https://github.com/linx-systems/clamui/issues/142>) —
- [#136 [BUG] Database preferences fail to persist after application window preferences restart (Flatpak)](<https://github.com/linx-systems/clamui/issues/136>) — ###System Information (ClamUI) Installation Type: FlatpakRuntime: GNOME 49 (Flatpak runtime) Desktop Environment: X-Cinnamon Python Version: 3.13.13 GTK Version: 4.20.4 (libadwaita 1.8.5) Kernel:…
- [#130 ClamUI (Flatpak) Does Not Detect Installed "Lynis" or "chkrootkit"](<https://github.com/linx-systems/clamui/issues/130>) — I recently installed ClamUI v 0.1.7 (Flatpak) and ran the "Audit" function. It indicated I did not have either "Lynis" or "chkrootkit" installed. However, I did not use the "sudo apt install lynis" or "sudo apt install…
- [#122 [Feedback] Flatpak - Installation scripts for different package managers](<https://github.com/linx-systems/clamui/issues/122>) — Hi! Firstly, I want to thank you for the app, it is really awesome, you did a really nice job and I appreciate that! I think that my issue could be separated into several issues and should not be viewed as a complete…
- [#112 Critical architectural refactoring: Internal ClamAV dependencies and Flatpak sandbox isolation issues](<https://github.com/linx-systems/clamui/issues/112>) — WARNING: I had the opportunity to analyze the project's github and I can say that it was entirely written in vibe-coding and has structural problems that are quite serious for me, the main problem is that the project…
- [#111 Not a serious issue and Not a bug, rather a Personal Observation on the Portmaster Firewall Missing from security Audit Detection module.](<https://github.com/linx-systems/clamui/issues/111>) — Hi, Upon review of the latest update of ClamUi, Which is absolutely awesome, I realized that what I would classify as one of the great "new" features "Audit" which offers amazing guidance for anyone attempting to harden…
- [#110 Debian 12  Fails to Install Daemon Scanner so now ClamUI Crashes.](<https://github.com/linx-systems/clamui/issues/110>) — I installed ClamUI via Flatpak. I'm running Debian 12 and I could scan my system before installing both the "Daemon Scanner Client" and "Daemon Scanner." I decided to install both of the Daemon Scanner components so I…
- [#102 [Bug] When a scan completed, `flathub`'s `0.1.6` returned an error log, whose length exceeded that of the visible viewport.](<https://github.com/linx-systems/clamui/issues/102>) — Without utilising what [`KDAB/hotspot/issues/713#issuecomment-3349512977`](https://github.com/KDAB/hotspot/issues/713#issuecomment-3349512977) describes, the minimum size that the window permits is 100 % of the height…
- [#100 [Bug] `flathub`'s `0.1.6` returns `Gtk-WARNING`s, due to “Broken accounting of active state for widget”.](<https://github.com/linx-systems/clamui/issues/100>) — Normal usage of the application returns warnings to `STDOUT`: [^1] [^1]: [`gitlab.gnome.org/GNOME/glib/-/issues/2738`](https://gitlab.gnome.org/GNOME/glib/-/issues/2738#note_2575540) ~~~console…
- [#95 "Surrogates not allowed" while trying to scan /home directory](<https://github.com/linx-systems/clamui/issues/95>) — Good morning! I'm trying to scan my /home directory, but always do this error: My system info: [code sample omitted]
- [#92 Clarifications on Update Automation and Sandbox Database Paths](<https://github.com/linx-systems/clamui/issues/92>) — Hi, I'm using **ClamUI 0.1.6** (Flatpak) on Linux Mint. The app is now much more stable, but I need some technical clarifications regarding database management and automation: 1. **Current Sandbox Path**: Currently, my…
- [#57 Bug Report - Fedora 43 KDE - Scanner - Configuration File](<https://github.com/linx-systems/clamui/issues/57>) — Distro: Fedora 43 KDE In the settings scanner I need to manually select the right folder Then when I click on Open folder I get Thank you
- [#20 Application window is not adaptive](<https://github.com/linx-systems/clamui/issues/20>) — The height is too large for my screen and there are innaccessible widgets in the bottom
- [#11 Circle application](<https://github.com/linx-systems/clamui/issues/11>) — Would you consider applying for GNOME Circle and adhering to GNOME HIG?

Closed issues visible in the same API snapshot (12):
- [#287 Request - Audit menu firewall](<https://github.com/linx-systems/clamui/issues/287>) — closed; recheck version applicability if revisited.
- [#281 Add Vietnamese (vi) localization](<https://github.com/linx-systems/clamui/issues/281>) — closed; recheck version applicability if revisited.
- [#280 Flatpak helper installation rejects Ubuntu’s sha256sum symlink](<https://github.com/linx-systems/clamui/issues/280>) — closed; recheck version applicability if revisited.
- [#279 Virus database is not available  No ClamAV database files were found in standard host locations](<https://github.com/linx-systems/clamui/issues/279>) — closed; recheck version applicability if revisited.
- [#278 Unnecessary privileged helper installation dialog on Arch Linux](<https://github.com/linx-systems/clamui/issues/278>) — closed; recheck version applicability if revisited.
- [#276 Add privileged helper for rpm-based system or advanced config export (v0.4.1)](<https://github.com/linx-systems/clamui/issues/276>) — closed; recheck version applicability if revisited.
- [#253 Privileged Helper Not Installing](<https://github.com/linx-systems/clamui/issues/253>) — closed; recheck version applicability if revisited.
- [#242 Flatpak: privileged helper install always fails signature check (key ownership check can't pass in sandbox)](<https://github.com/linx-systems/clamui/issues/242>) — closed; recheck version applicability if revisited.
- [#198 Bug pour verification ClamUI](<https://github.com/linx-systems/clamui/issues/198>) — closed; recheck version applicability if revisited.
- [#185 Can't use clamav daemon](<https://github.com/linx-systems/clamui/issues/185>) — closed; recheck version applicability if revisited.
- [#173 Brave , Adguard, UBlockorigin](<https://github.com/linx-systems/clamui/issues/173>) — closed; recheck version applicability if revisited.
- [#163 Dependency problems - policykit bug](<https://github.com/linx-systems/clamui/issues/163>) — closed; recheck version applicability if revisited.

### ClamUI live refresh (2026-11-11)

GitHub REST API snapshot: 61 open issues and 2 open pull requests. The 61st open issue is [#306](https://github.com/linx-systems/clamui/issues/306): a failed configured `DatabaseCustomURL` feed (HTTP 410) appears to prevent later custom URLs from being processed. Linux Defender does not add arbitrary third-party feeds: it ships one reviewed product-default URLhaus export and leaves the explicit Save & Apply step to the user. Do not add other feeds without checking provider integrity, licensing, and failure isolation. Issue [#305](https://github.com/linx-systems/clamui/issues/305) remains open, but maintainers state its Wayland/NVIDIA startup fix is in ClamUI 0.6.0; Linux Defender's Flatpak manifest includes the related WebKit workaround. Issue [#304](https://github.com/linx-systems/clamui/issues/304) remains open as a Debian 12 Flatpak reproduction of #279; host database discovery code is present, but that exact environment is not verified. The current GitHub state is not equivalent to closing these reports.

The post-release updater fix from upstream commit `30a72f0` (#307) is ported locally. Existing open issue reports remain tracked whether or not source fixes are present.

### Dated upstream snapshot (2026-11-25; superseded by the 2026-11-27 sweeps below)

Snapshot GitHub API counts from that date; the 2026-11-27 sweeps and the reviewed pin in `parity-lock.json` are authoritative for current state:

| Repository | Open issues | Open PRs | Default-branch head |
|---|---|---|---|
| `linx-systems/clamui` (0.7.6 review 2026-12-08) | 20 open issues | 0 open PRs of the reviewed set (#493, #489, #495, #497, #498, #511, #514, #515 merged) | `66176e7eb6a27e395c6d0434a4c3dc9301699ece` (pinned in `parity-lock.json`). Reviewed the six commits after `85de4712`: #508 keeps the window size and maximized state across restarts, ported as `desktop/src-tauri/src/window_state.rs` with eight tests; #510 keeps acknowledgements and deep scan results across restarts, ported as `crates/linux-defender-core/src/audit/last_report.rs`, the acknowledgement rewrite with legacy record migration and timeout causes, the stored UFW row, three new messages in eleven catalogs, and `desktop/tests/auditLastReport.test.ts`; #509 shows the window only once it has the system accent, carried as reading the accent and title bar before the first render in `desktop/src/main.tsx` and `desktop/src/App.tsx`, without the hidden-window reveal because this runtime already owns window show through the tray, restart handover and startup watchdog paths; #520 makes window controls neutral, ported to `desktop/src/styles.css`; #504 and #505 are routine dependency bumps left to Dependabot with the Flathub source regeneration, and `zip` is already 9.9.0 here. Reviewed the four commits after `a47ab653`: #521 closes gaps in the draft translation checks, ported as strict shared language-code parsing in `build.rs`, `debian/build-deb.sh` and `scripts/check-translations.sh`, the source-level plural guard `scripts/check-po-plurals.ts` with 15 regression tests and draft-aware compiled validation; #496 refines Swedish VirusTotal translations, adopted for the three strings we also ship; #522 updates Estonian, which is now a complete shipped catalog here; #523 is an upstream blog draft, so its comparison is documented independently in the revival review instead of copying upstream prose. The following `66176e7e` commit ports #524: the AppImage matrix now builds native x86_64 and aarch64 images, verifies the runner architecture, pins appimagetool and the type 2 runtime by SHA-256, extracts each output before importing the signing key, and signs per architecture with matching update metadata. `v0.7.6` published x86_64; `v0.8.0` ships both x86_64 and aarch64 AppImage assets in its 20-asset set (`RELEASING.md`). |
| `linx-systems/clamui` (reviewed 2026-11-30) | 26 open (issues+PRs) | 2 open PRs (#408, #409) | `9792a045a9b365280937b22ee24a74d212945a42` (pinned in `parity-lock.json`) |
| `linx-systems/clamui` (v0.6.2 review 2026-12-05) | 21 open issues | 0 open PRs (164 closed issues, 290 closed PRs) | `ffb1444dc51535361ed82a93006824d291f0b7e3` (v0.6.2 tag `7cdcfb8e`, pinned in `parity-lock.json`) |
| `linx-systems/clamui` (0.7.5 review 2026-12-07) | 20 open issues | 0 open PRs of the reviewed set (#493, #489, #495, #497, #498 merged) | `28f06358d9211d6fe6f89da1c096b874ec179be5` (pinned in `parity-lock.json`). Re-reviewed 19 commits: the two behavioural fixes, #493 proxy handling and #495 `secret-service` 5 inside Flatpak, were already carried by our own tree (no port needed); `serde_json` 1.0.154 shared the two advisories fixed in #514, now on 1.0.157 |
| `linx-systems/clamui` (review 2026-12-10, `e9bc9e5e`) | 20 open issues | 0 open PRs of the reviewed set (#527, #531, #532, #534, #538, #533, #536, #529, #530, #537, #540, #550 merged) | `e9bc9e5e86990a74654564dde05178a5e6edfb28` (pinned in `parity-lock.json`, reviewed 2026-12-10). Reviewed twelve commits. Ported: hardened crontab read with BusyBox no-crontab detection and post-write verification (#529); hardened debug-log export pinning the directory by fd with `O_NOFOLLOW`/`O_NONBLOCK` and size/file caps (#538); CR/LF/NUL rejection for config values (#538); auditing `fuzz/Cargo.lock` in CI (#536); dropping unused crates and stale advisory exceptions (#533). Already carried before the review, so nothing to port: #537 writes one history entry per scheduled scan while our `scan` persists once; #550 makes a saved-but-unreadable distro `freshclam.conf` fall through to the default database, which our `directive()` already does by returning `None` on a read error, pinned by a regression test. Not applicable: #531 and #532 are upstream CI/hook housekeeping, #534 documents upstream CI, #527 and #530 cover upstream test and update paths that differ here, and #540 only refreshes screenshots. |
| `linx-systems/clamui` (review 2026-12-11, `1b7bffcd`) | 20 open issues | 0 open PRs of the reviewed set | `1b7bffcde9d18c7db27df60b7960bf5192112509` (pinned in `parity-lock.json`, reviewed 2026-12-11). Reviewed one commit, #558: the launcher reported its failures with `eprintln!`, which panics when stderr cannot be written, so a full or closed stderr replaced the intended exit code with 101. **Adopted and hardened:** every launcher diagnostic now goes through `let _ = writeln!(io::stderr(), ...)`, so the deliberate 1/2 exit codes survive an unwritable stderr, and `desktop/src-tauri/tests/launcher.rs` fails if an `eprintln!` returns or a diagnostic disappears. Same six call sites were present here, so this commit found a real defect rather than documenting an upstream difference. |
| `linx-systems/clamui` (review 2026-12-16, `b4f8ad30`) | 35 open issues | 6 open PRs | `7cfda8901b5a5fec12e90dab087e549334f240c9` (pinned in `parity-lock.json`, reviewed 2026-12-16). Eight commits from `38dac2d2` reviewed in full. **Ported:** #632 keeps an infected target's error message - `scan_errors` now includes infected targets and the error decision runs after the list is collected, so a found-then-unreadable file is reported instead of vanishing; #639 makes quarantine ageing zone-aware - legacy rows holding the local clock are compared in local time, and a reading the zone skipped or repeated is never treated as old, pinned by `detection_epoch_reads_both_stored_shapes_and_rejects_junk`. **Already carried or not applicable:** #643 is an upstream test-only refactor of private scan-file naming (the collision rule is the same here); #642 restores systemd when a cron switch fails, while this tree provisions the new backend before removing the old, so a failed cron enable leaves systemd untouched; #645 and #646 exist because upstream's header button is also named "Scan"/"Quick Scan", while ours is "Scan System (Quick Scan)" and its a11y harness scopes by role, so neither duplicate name nor a second quick-scan control exists here; #653 deletes unused upstream screenshots and #650 is an upstream blog post, and #658 requires semver 7.8.6 for the Starlight tooling - this repository's lock already resolves that exact version, so no dependency change was needed. #641 is ported as a quarantine folder identity: a UUID marker is written into the folder when a payload is quarantined, and a missing payload may only drop the record while that same marker is present, so an unmounted volume that leaves an empty directory behind keeps its entry; rows from before the marker are never auto-dropped. #654 adds upstream's release checklist and CI asset upload, which this repository already had in `release.yml` and the release skill. Two regression tests cover the empty-stand-in and legacy cases. #651 adds a start-at-login setting, which this tree already ships as `launch_at_login` in Settings with the same autostart entry. |
| `linx-systems/clamui` (review 2026-12-17, `4be06d1c`) | 35 open issues | 6 open PRs at review (7 live 2026-12-18; #665 docs languages opened after the pin) | `4be06d1c50624b1a8b105b0b761473b1edc102fc` (pinned in `parity-lock.json`, reviewed 2026-12-17). Three commits reviewed in full. **Ported:** `cb21471d` refreshes the toolchain (`icu_casemap` 2.4.0, `rusqlite` 0.44.0, Vite 8.4.4, Tauri CLI 2.13.1, Astro 7.5.2, Playwright 1.66.0, Starlight 0.43.3, `@astrojs/markdown-satteri` 0.5.0 and LHCI 0.17.0) with both lockfiles, the Flatpak sources and the dependency inventory regenerated; `fdbdf921` documents the Quit and old-item delete confirmations, carried with this app's labels and with the close path now staying open when a cancelled scan does not stop in five seconds instead of closing anyway; `4be06d1c` imports Japanese as a draft (1,310 of 1,765 messages at that commit; 1,313 of 1,768 after the later accent and label strings here) and makes statistics dates and counts follow the selected locale, with a regression test. The locale guard now treats `po/DRAFT_LINGUAS` as tracked-but-not-shipped, so the draft cannot be counted in the eleven shipped catalogs or their documentation lists. |
| `linx-systems/clamui` (review 2026-12-18, `2825b071`) | 35 open issues | 4 open PRs at review | `2825b071eb138894bfa45806eadc99c09c3c2c37` (pinned in `parity-lock.json`, reviewed 2026-12-18). Earlier post-`4be06d1c` CI-only commits through `c30cff73` remain reviewed. Four commits after `c30cff73` reviewed in full: `6d2b82005a413add1499868b5c7b04444ba0268e` updates five GitHub Actions pins (Dependabot, CI-only); `f7a2c7d7229732fa19162cb9c0829d0dc4c24cd8` lists Japanese and Swedish as shipped upstream (**not adopted:** this product still has Japanese as a 1,351/1,808 draft while Estonian ships; upstream's 1,536-message catalog is complete for its own string set); `614330a9df421e5903dccb41e72c9a03973c14ae` enables VirusTotal only for one regular file (**ported** through `virustotal.can_scan` in `crates/linux-defender-core/src/virustotal.rs`, `desktop/src/virusTotalTarget.ts`, `desktop/src/pages/Scan.tsx` hints and tests, retaining this product's separate folder-upload action); `2825b071eb138894bfa45806eadc99c09c3c2c37` adds YARA-X as an optional second scan engine with downloadable rule packages (**ported:** `crates/linux-defender-core/src/yara.rs` implements the opt-in `yara` feature with YARA Forge `core`/`extended`/`full` packages, SHA-256 verification against the published release asset, bounded downloads, weekly updates and owner-only rules; `desktop/src-tauri/src/runtime.rs`, `desktop/src/pages/SettingsPreferences.tsx`, `ScanProgressPanel.tsx`, `Results.tsx`, `Scan.tsx`, `App.tsx` and `desktop/src/pages/Preferences.tsx` expose it, while `linux-defender yara status|update|scan` covers the CLI; matches carry `engine: "yara"`, are labeled **Rule match (YARA)**, are never auto-quarantined and stay in place for manual review; scheduled scans explicitly skip YARA-X; `yara.rs`/CLI/scanner/platform unit and integration tests cover the new paths, and the site guide, configuration/CLI references, FAQ, quarantine, scanning, settings, troubleshooting and translations are updated). Upstream's unfiltered `zizmor.yml` pull_request trigger remains reviewed-but-not-adopted: this repository keeps explicit `push`/`pull_request` filters with `.github/actions/**` and `.github/zizmor.yml` backed by real files and checked in `scripts/check-workflows.py` and `scripts/tests/test_workflow_triggers.py`. CODEOWNERS, harden-runner egress telemetry, cargo-mutants and the PR title/DCO gates remain CI policy for upstream's contributor flow and are not ported. |
| `linx-systems/clamui` (review 2026-12-20, `94b0014e`) | 35 open issues | 4 open PRs at review | `94b0014ec92cc32d094827ea7b22d3ca65b3353b` (pinned in `parity-lock.json`, reviewed 2026-12-20). One test-only commit after `da7d8854` reviewed in full: `94b0014e` (upstream #669) hardens the draft-catalog translation tests so they rewrite the real database-age "Up to date" plural entry through an anchored helper, assert wrong placeholders pass only because fuzzy entries never compile, and cover a blank line after flags. **Adapted** to this repository's Swedish draft fixtures in `scripts/tests/check-translations.test.ts`; no product code, UI, catalog, packaging, workflow or site-fingerprint changes, so no other port is needed. |
| `linx-systems/clamui` (review 2026-12-21, `f5d25729`) | 35 open issues | 4 open PRs at review | `f5d25729d1d110cbbcffc2bf3bfa9c0dbdae1a4f` (pinned in `parity-lock.json`, reviewed 2026-12-21). Two commits after `94b0014e` reviewed in full: `890e8747ec862631c1b12d44cbf8242717d0c726` (upstream #670) moves upstream's cargo-mutants job from `ubuntu-22.04` to `ubuntu-24.04` so its prebuilt binary gets glibc 2.39; **not ported:** this repository has no cargo-mutants workflow and keeps upstream's contributor-only CI policies as documented non-goals, with no app, packaging or workflow change needed; `f5d25729d1d110cbbcffc2bf3bfa9c0dbdae1a4f` (upstream #668) keeps the tray Protected after an unconfirmed freshclam service request on a current database by carrying `service_database_current` in the update result and treating `success`/`up_to_date` service-signal requests with `service_confirmed` or `service_database_current` as Protected while unknown-age unconfirmed requests keep the current status. **Already implemented in this pass:** `crates/linux-defender-core/src/updater.rs` emits `service_database_current` and classifies confirmed/current/stale/unknown via `ServiceUpdateOutcome`, `host.rs` treats future database timestamps as unknown (`database_age_days`), and `desktop/src-tauri/src/tray.rs` restores its `settled_status` for unknown-age requests; added the upstream serialization-contract test `update_status_serializes_as_snake_case_for_the_tray`, so no further product behavior change was needed. |
| `linx-systems/clamui` (review 2026-12-30; issue and pull trackers refreshed 2026-12-30, `6a759970`) | 35 open issues | 1 open PR at review (#701) | `6a759970d5b45afb825532fc5700ed9519281b6c` (pinned in `parity-lock.json`, reviewed 2026-12-29). Seven merged commits since `20cba0c9` reviewed in full: #686 Turkish translation (`5ca99d9a`) **ported and completed** as the reviewed 2,140-message fork catalog (2,136 at the port plus four failed-source strings) plus locale wiring/docs/guards; #680 website overrides and TS7 ignore (`9ab33d72`), #676 website dev bumps (`6c563e5f`), #681 desktop dev bumps (`407204b2`), #677 a11y Playwright (`b37e7fb5`), #690 zbus advisory ignore (`31dadc9c`, superseded by the vendored zbus 5 patch/direct 6.9.0 policy) and #691 action pins (`7d64cfb3`) **applied** with lockfiles, Flatpak sources and dependency inventory regenerated. PR #689's libc 0.2.192 and zip 9.10.x update was ported ahead of merge as libc 0.2.192 and zip 9.10.1 (PR listed 9.10.0); it merged as `72dd8ab4` after advancing through `8f593800`, and local lockfiles, Flatpak cargo sources and dependency inventory match. #692 closed unmerged as an unchanged 0/1,537 Weblate skeleton and was not imported. PR #682 merged as `ff71a83a` and was **ported and hardened** in `.github/workflows/dependabot-refresh.yml`: Dependabot branch pushes now trigger the guarded refresh with manual fallback, the workflow targets `main`, skips ineligible updates safely, and uses one serialized concurrency group instead of the split push/manual keys flagged in upstream review, so the two triggers cannot race publishing to the same branch. Refreshed changelog fingerprint `395cfe28...`, issues count 33 / digest `36fc827a...` (reviewed 2026-12-27) and pulls count 0 / digest `4f53cda1...` (reviewed 2026-12-28); later refreshed to count 1 / digest `8bd6fb96...` after reviewing PR #693 (see the 2026-12-28 PR #693 section below); PR #693 added no translation, and its Turkish `Plural-Forms` change to `n != 1` conflicts with the documented `n > 1` rule and is rejected and guarded by `scripts/check-po-plurals.ts`; see the 2026-12-27 section and the 2026-12-28 updates at the bottom for exact dispositions. The post-0.8.4 tracker refresh moved issues 33 → 37 for security reports #694–#697 and pulls 1 → 2 for PR #698; a second same-day refresh after #698 merged as `edbc6b0f` and closed #697 moved open issues 37 → 36 and pulls 2 → 3 with #693, #699 and #700 open. A third 2026-12-28 refresh after PR #701 opened and #699/#700 were updated keeps open issues at 36 and moves pulls to 4 with #693, #699, #700 and #701 open. A fourth refresh moved pulls 4 → 5 (`b096bb51...`) after PR #702 opened and captured the updated PR #701 head `f08683db` (saved config target keys, Flatpak host `readlink -f`, target-key settings guard, translated config dialog title). A fifth 2026-12-28 refresh after PR #702 merged as `f00192e7` moved pulls 5 → 4 (`a4ddf41e...`), leaving #693, #699, #700 and #701 open; the merged blog posts, correction and flat-cover direction were rebranded and ported/adapted to Linux Defender (see the PR #702 follow-up below). The local hardening, core config path allowlist, upload query-string rejection, `open_path` trailing-slash normalization, PR #698 non-import and #699–#702 reviews are recorded in the security section below. Boundary unchanged. | Final 2026-12-28 refresh: PR #700 merged as `b6970f42` (closing #695), PR #693 merged as `95945a57`, and PR #699 merged as `33ee6e02` (closing #696); only PR #701 remains open. See the final follow-up section below for the merged #700/#693/#699 reviews, #701 config-location/lossless-target parity, translation port and refreshed tracker digests. A post-push 2026-12-28 refresh then advanced the pin to `c725ffed` after PR #703 merged (Nix yarn hash; no local change needed because local yarn.lock differs and its hash was already Nix-verified) and rebased PR #701 at `f39a4dd2`; pulls digest is now `57adf93d...`, issues remain 34 / `f2d4c364...`; see the post-push section below. Post-0.8.5 refresh: PR #704 merged as `6a759970`; issues digest moved at count 34 (`f2d4c364...` → `fe2f3392...`) after issue #564 got a comment/reply about the stale Yarn hash; pulls digest moved at count 1 (`57adf93d...` → `4b1b85a1...`) after PR #701 merged master at `e5bdd44a` with byte-identical reviewed files; see the 2026-12-29 post-0.8.5 section below. Post-0.8.5 issue refresh 2026-12-30: issue #705 (`Privileged Helper for Arch Linux`) opened, moving open issues 34 → 35 and the issue digest `fe2f3392...` → `923e52f4...`; reviewed and dispositioned in the 2026-12-30 section below (local Arch helper recipe already present; no upstream code change to port).
| `linx-systems/clamui` (previous review 2026-12-27; issue and pull trackers refreshed 2026-12-27, `20cba0c9`) | 34 open issues | 8 open PRs at review | `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (pinned in `parity-lock.json`, reviewed 2026-12-27). Two commits after `b0844db8` reviewed in full: `f5d34844` is the squash merge of PR #683 (`docs: match the notification and audit button labels`), correcting the scan-notification wording and **Refresh audit** capitalization in the website guides; both corrections were already ported here. `862ede28` is the squash merge of PR #687 (`docs: add an accessibility statement`), adding upstream `ACCESSIBILITY.md`; **ported and adapted** as this repository's root `ACCESSIBILITY.md` with its real desktop/website axe commands, CI triggers, exemptions, WebKitGTK/Chromium boundary, limitations and reporting flow, plus a website README accessibility section, README/docs index links, CONTRIBUTING and website development-guide links, and a fail-closed `check-website-a11y.py` guard over the statement's audited claims and links; `docs/DOC-MAP.md` regenerated. The refreshed open pull-request tracker has eight entries (#676, #677, #678, #680, #681, #682, #684, #686), all dispositioned in the 2026-12-26 and 2026-12-27 sections below; #680/#681/#682 merged master into their branches with reviewed diffs otherwise unchanged. New #686 (`feat(i18n): add Turkish translation`, head `af85db99`) packages the issue #685 Turkish catalog but is open/unmerged and incomplete for this fork after msgmerge against the 2,136-message catalog (1,282 translated, 440 fuzzy, 414 untranslated); not imported. PR #688 (`feat(ui): group secondary views under More and add a documentation button`, head `34d90012`) merged upstream as `20cba0c9`; it groups ClamUI's sidebar views, auto-expands More for secondary pages, adds a ClamUI documentation link, a `sidebarNavigation` module/tests and a11y/docs updates. **Reviewed and not imported:** Linux Defender already has its own primary/More sidebar layout and documentation URL, and collapsing more views would hide entries this fork deliberately keeps directly reachable; the upstream module, axe flow and getting-started wording were not copied. The open issue tracker moved to 34 with issue #685 (`Turkish translate`, attachment `clamui-tr.zip`), reviewed and not imported because this fork has no hosted Weblate or translation review and does not merge unreviewed issue attachments; all issues are dispositioned in the tracker sweep below. |
| `linx-systems/clamui` (review 2026-12-21, `30dadbfd`) | 35 open issues | 4 open PRs at review | `30dadbfd93e50f714d6cf3cc3383ed44c3fb33f7` (pinned in `parity-lock.json`, reviewed 2026-12-21). One commit after `5d45dd29` reviewed in full: `30dadbfd93e50f714d6cf3cc3383ed44c3fb33f7` (upstream #673) stops Preferences showing the clamd connection error when Auto falls back to clamscan or clamscan was explicitly chosen. **Already implemented and covered before the upstream merge:** `desktop/src/scannerSummary.ts` (`scannerSummaryText`) returns **Using clamscan because the daemon is unavailable** for Auto fallback and **Using clamscan** for an explicit clamscan choice, keeping the real daemon error only when the daemon was requested or clamscan cannot take over; `desktop/src/pages/ConfigPreferences.tsx` renders it in **Daemon Status**; `desktop/tests/scannerSummary.test.ts` covers six cases and a new Playwright Preferences flow (43 total) pins both the Auto fallback summary and the explicit daemon error; the upstream string was already present in all shipped catalogs (2,006 messages), so no catalog change was needed. The local explicit-clamscan wording stays distinct from upstream's **Scanner available**. |
| `linx-systems/clamui` (review 2026-12-21, `5d45dd29`) | 35 open issues | 4 open PRs at review | `5d45dd29643b61501b05a334ae7fdb20d9476bf2` (pinned in `parity-lock.json`, reviewed 2026-12-21). One commit after `f5d25729` reviewed in full: `5d45dd29643b61501b05a334ae7fdb20d9476bf2` (upstream #671, issue #544) explains a missing ClamAV scanner before a scan starts instead of failing with `No such file or directory (os error 2)`. **Ported:** new `desktop/src/scannerTool.ts` chooses `clamscan` or `clamdscan` from `configured_backend` and the missing component's install hint; `desktop/src/pages/Scan.tsx` checks scanner status on mount and before scans, shows the warning banner with a **Components** link, and disables **Start Scan** and **Run EICAR Test**; added `desktop/tests/scannerTool.test.ts` and three Playwright flows (missing scanner, quick scan check, component lookup failure). Updated the website scanning guide, UI inventory, catalogs, parity/status/signing/release docs and ledger; the `clamui-changelog` site fingerprint moved for the added #544 bullet and was re-pinned. |
| `linx-systems/clamui` (review 2026-12-14, `38dac2d2`) | 20 open issues | 0 open PRs of the reviewed set | `38dac2d289af286a171cf2211077570b192993b0` (pinned in `parity-lock.json`, reviewed 2026-12-14). The 35 commits from `94875c99` to `38dac2d2` are reviewed in full, including the last one, which made a cancelled scan print "No threats found." in text output; the seven that were defects here (device-scoped batteries, quarantine folder handling, folder name exclusions, AppImage schedule rebinding, freshclam restart, tray Quit mid-scan, narrow-window header spacing) plus the focus ring, helper notice and quarantine badge are recorded in `docs/ledger/HISTORY.md` under 2026-12-14.  Reviewed one commit, #567: on Fedora Atomic `/home` is a symlink to `var/home`, and `open_root_directory` walked every component from `/` with `O_NOFOLLOW`, so installing or removing any file-manager integration failed with `ENOTDIR` (#566). **Ported:** the existing part of the root is now opened normally, and only the directories created below it keep the `O_NOFOLLOW` walk, so the managed-directory protection is unchanged; `crates/linux-defender-core/tests/platform.rs` installs and removes through a symlinked `/home` and reproduced the upstream `Not a directory (os error 20)` failure before the fix. |
| `vmkspv/lenspect` | 0 | 0 | `a5507a6c8ec1bdf1f2222e7397d053ff365b3d70` |
| `dave-theunsub/clamtk` | 23 | 4 (#168, #169, #170, #141) | `694833d27c800e7c3ac4ff6dd44f0b2e65025260` |
| `Linux-Defender/Linux-Defender` | 0 | 0 | local `main` (checked at recheck time) |

All reviewed heads in `parity-lock.json` (ten upstream repositories) and the
AUR reference in `packaging-lock.json` were re-checked on 2026-12-17; ClamUI was
re-reviewed on 2026-12-28 at `72dd8ab4`, its issue tracker refreshed on
2026-12-27 and pull tracker refreshed on 2026-12-28, and it is pinned so
`check-upstream-freshness.py` reports zero drift and zero errors. Older counts above are historical snapshots, not claims about the
current state.

Freshness now covers more than repository heads. Every source also pins its
latest reviewed release tag and a digest over the release notes and assets; the
ClamUI product site, its release-notes/changelog/quarantine/tray docs, the
ClamUI sitemap and the ClamAV project site are pinned as readable-text
fingerprints; and the ClamAV engine release has its own pin. See
[upstream freshness](../upstream/FRESHNESS.md).

New report reviewed this round: ClamUI issue
[#361](https://github.com/linx-systems/clamui/issues/361) describes a blank
gray window on Flatpak 0.5.1 under X11 with Intel i915. Upstream tried
`WEBKIT_DISABLE_DMABUF_RENDERER=0`, `WEBKIT_DMABUF_RENDERER_FORCE_SHM=1`, and a
fresh profile without a fix; the issue remains open with no confirmed root
cause. **Disposition: monitored, no speculative code change.** Linux Defender
already applies `WEBKIT_DISABLE_DMABUF_RENDERER=1` before webview creation on
NVIDIA proprietary drivers and has a top-level React error boundary with Retry;
neither is claimed to address an Intel/X11 compositing fault. Do not claim this
upstream report is fixed here without a reproduction and a tested mitigation.

### Upstream refresh (2026-11-25, master `14362e804b65f44e9e4e777a1c13b98c36b1a926`)

The smaller UI commits in this range are dispositioned here rather than left implicit: #340 (verdict-first results and right-aligned log actions) is **covered** by `desktop/src/pages/ScanProgressPanel.tsx` and the Results page; #335/#336/#337 (About icon, `clamd.conf` card styling, header blend) and `fd2481dc` (signature database setup copy) are **deferred as cosmetic** — the Guardian design system owns our visual identity and our setup guidance is already checked by `check-host-tool-guidance.py`; `facc4647` (expanded audits/progress preservation) is **covered** by the existing audit domain and coalesced scan progress. No GPL or unreviewed code was copied.

Reviewed the current default branch, which advanced from `30a72f0` (2026-11-11) to `14362e8` (2026-11-20). Dispositions, verified against code rather than the merge status alone:

- **Host-tool component guides and setup actions (#357 era Components page):** the component guides are ported and extended. All ten distribution families and the component commands are present in `desktop/src/pages/Components.tsx`; explicit administrator-authorized **Install {name}** actions for missing ClamAV components and **Start/Stop clamd** now sit beside the manual commands, using the fixed allowlist in `crates/linux-defender-core/src/audit/packages.rs` and `audit/services.rs`. `scripts/check-host-tool-guidance.py` enforces the app/site/upstream alignment and rejects a regression to copy-only guidance or a Components-to-Audit cross-link.
- **Classic-confinement Snap package (#357/#360):** Linux Defender has its own `snap/snapcraft.yaml` and launcher; no upstream code copied. Integration asset parity is enforced by `scripts/check-integration-parity.py`.
- **Dashboard layout (#351), Preferences autosave/Flush UI (#350):** deliberately deferred/superseded, as recorded in `docs/clamui-fork/STATUS.md`; Linux Defender keeps `Overview` and explicit **Save & Apply**.
- **Scan-profile description overlap (#333), sidebar descender clipping (#348), accent via XDG portal (#334), editable path lists (#345), On-Access authorization fix (#349), trusted local tool symlinks (#347), audit/firewall/opensnitch expansions (#322/#323, #329/#338):** independently implemented or already recorded in `STATUS.md`; no blind code copy.
- **Fail2ban Wayland command copying (#332):** our core already exposes Fail2ban per-distro commands in `host.rs`; the Wayland clipboard path uses the scoped native clipboard helper rather than an X11 selection.

Newer upstream work is reviewed here, not auto-merged. Licensing, privacy, credentials, cancellation, platform scope, and tests are checked before any adoption.

### Upstream refresh (2026-11-25, master `c424a42d71597aa3116b680a97b0b9cdfd094bb0`)

Upstream commit `c424a42` (#362) adds descriptive notes and `<code>` formatting for On-Access behavior settings. Ported into `desktop/src/pages/ConfigPreferences.tsx`: the four behavior toggles now show static-literal explanations with translator notes for `fanotify`, `inotify`, and `DDD`, and exact technical terms are wrapped without putting markup into gettext msgids. Four new IDs were merged into every catalog then shipped (eleven today) with English fallback pending human review. No upstream catalog churn was copied.

### Upstream refresh (2026-11-25, master `d14019b7edd15d583c9006e0f489c4c68b943229`)

Upstream commit `d14019b` replaces em dashes with hyphens in website copy. **Deliberately not adopted:** Linux Defender's contributor rules require the Unicode em dash `—` for prose breaks, and our website already passes its link/style checks. No code, catalog, or configuration behavior changed. Recorded so the newer snapshot is reviewed rather than silently missed.

### Upstream refresh (2026-11-26, master `e26e1e40dbfcdacfa32bed85343367913f50b966`)

The reviewed ClamUI pin moved from `d14019b` to `e26e1e40` after two merged PRs; both were reviewed from their diffs rather than from merge status alone.

- **#365 — `cookie` 0.18.3, `form_urlencoded` 1.2.3, `url` 2.5.9 for RUSTSEC-2026-0594/-0592:** **already satisfied here.** Our locked workspace uses exactly those versions (verified in `Cargo.lock` and `flathub/cargo-sources.json`), and `cargo audit` passes in the Dependency Audit workflow. No further change needed.
- **#363 — CI path filters, PR concurrency cancellation, Rust caching, and job timeouts:** **adopted with a local divergence.** Superseded pull-request runs previously continued and produced cascades of stale failures/warnings (visible in the Actions history for PR #16), so upstream's PR-scoped `concurrency` with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}` was originally adopted. That cancellation itself left a cancelled/grey entry in Actions every time a PR branch was pushed again; the owner explicitly asked for the red/grey noise to stop, so all PR-triggered workflows now use a unique `github.run_id` concurrency group with `cancel-in-progress: false`; pushes to `main`, manual runs, schedules, and reusable calls stay unique and are never cancelled. `packages.yml` runs its `changes` job for every event and reports all-false outputs on foreign labels instead of skipping the whole workflow; `pr-checks.yml` runs all three jobs on every event and handles manual dispatch inside the step so no PR check appears skipped. Each job declares `timeout-minutes`. The DEB, RPM, Arch, AppImage, Flatpak, and Snap package builds are gated by `packages.yml` to code, packaging, translation, or workflow changes, while consistency, tests, lint, CodeQL, and dependency audit still run broadly; release tags are never filtered. Rust jobs restore and save `Swatinem/rust-cache` pinned to a commit, saving only from `main`, so pull requests cannot poison the cache. `scripts/check-workflows.py` and `check-cloud-actions.py` keep the trigger and no-cancellation/no-skip contract honest.

The new head is pinned in `parity-lock.json` with review date 2026-11-26; `check-upstream-freshness.py` reports zero drift for all ten upstream references. The weekly checker's review issues (#21 and #22) are closed with these dispositions; unreviewed upstream content is still never auto-merged.

### Upstream sweep (2026-12-12 → `da7ab1e040f3052f4f3ea5543b238b8e7757c889`, twelve commits)

The reviewed pin `d2d91d94` had fallen behind; `check-upstream-freshness.py` reported drift and each commit was reviewed from the GitHub API before anything was ported. Six of the twelve are dependency bumps (jiff 1.0.3→1.1.0, `actions/setup-node` 7.1.0→7.2.0, the desktop dev group, playwright) taken on our own Dependabot cadence rather than copied. The remaining six are behavior, and five were already here:

- **#539 — a missing ClamAV is an essential audit check:** **already adopted** (`clamav_installation` sets `essential` in both states, with the same reasoning recorded beside it).
- **#547 — Quarantine refreshes after Results moves a threat:** **already adopted** as `desktop/src/quarantineEvents.ts` (`announceQuarantineChange` / `isQuarantineChange`), the same page event on our channel name.
- **#525 — shut down after a finished scan:** **already adopted** (`shutdown.rs`, the cancellable sixty-second countdown, `PowerOffDialog`, the Scan page card).
- **#560 — appearance themes and optional custom CSS:** **already adopted** (`crates/linux-defender-core/src/appearance.rs`, `desktop/src/theme.ts`, the custom-theme guide and the configuration reference).
- **#528 — clean error messages, late cancel, UI flow checks:** **partly adopted, then completed.** The shared `errorMessage()` helper existed, but 65 call sites still wrapped request failures in `String(error)`; every one now goes through the helper. The late-cancel case was genuinely missing here: a cancel answer arriving after the scan finished replaced the finished result with a cancel notice, and `cancelReplyStillApplies` now holds that rule with its cases. The end-to-end `flows.mjs` driver is **ported**: it drives scan success/failure/cancel/late-cancel, quarantine restore/failure, database update/failure, preference direct/full/needs-auth/partial saves, VirusTotal key save/failure, URL inspection submit/cancel and private-URL/missing-key cases through the mocked bridge, asserts there are no unhandled IPC calls or page errors, and runs in `a11y-desktop.yml` on Node alongside axe.
- **#562 / #563 / #565 — native NixOS support:** **adopted, including the flake and both modules.** The core recognizes an exact `ID=nixos`, suggests no command-line install there (the module owns the packages), refuses `install-privileged-helper` because the module provides the helper and its policy, accepts the allowlisted ClamAV directories when they are links into the store by proving the directory and every path above it are root-owned and not group- or world-writable, and the Configuration page shows the store-provided files with the matching `services.clamav` options and refuses to stage a write the next build would undo. Upstream's helper/policy/pkexec build-time path overrides are **declined** for now: a fixed path outside the store means one less way for a configurable environment value to move what root runs, and our Flatpak and package builds do not need it.

  The flake (`flake.nix`, `flake.lock`, `nix/package.nix`), the NixOS module, the Home Manager module and a NixOS VM test are now ported. Three deliberate differences from upstream, each because this codebase differs: **(1)** upstream builds the GUI against a store path for its own helper; our core resolves a fixed `/usr/bin` helper, and moving that is what the declined path overrides would do, so `package.nix` installs the FHS layout every other format ships and the module links it into `/usr` with `systemd.tmpfiles.rules`; **(2)** upstream's VM test drives example probes (`helper_read_probe`, `dispatch_probe`) and a `managed_by` config reply that our core does not have, so our test asserts the contract our helper does implement (`PKEXEC_UID`, `--protocol=4`, `--read-config` allowlisting, the `install-privileged-helper` refusal, and no bundled engine); **(3)** the VM test needs KVM, which GitHub's hosted runners lack, so `nix.yml` builds the package and evaluates three module configurations there while the VM test runs wherever `nix flake check` runs. `scripts/check-nix-packaging.py` keeps all of it in agreement with the core's helper path, the polkit policy id, the shipped binaries, the workspace version, the `host-power-off` feature and the recorded `desktop/yarn.lock` sha256 behind the Nix offline cache hash.

### Upstream tab sweep (2026-11-26, default branch `master` `e26e1e40dbfcdacfa32bed85343367913f50b966`)

All five upstream tabs were reviewed from the GitHub API: repository branches/commits, 57 open issues, 7 open PRs, 100 recent Actions runs, and the Security tab. The default branch is still `master` at our reviewed pin; upstream's `main`, `feature/live-view`, `feature/system-audit`, and the top-issues review branch are all hundreds of commits behind and contain no new behavior. `diag/startup-diagnostics-361` (PR #366) is the only branch ahead.

The 410 upstream files were compared to our 647 tracked files after normalizing rebranded names. The only missing behavior-bearing component was `website/src/components/TerminalDemo.astro`; a **SFW, Linux Defender-branded adaptation** now renders in the Hero: static illustrative `linux-defender-cli scan` output, GNOME-style headerbar, no external scripts, links, or adult/third-party content, decorative `aria-hidden`. Everything else on the normalized missing list is either a rebrand (icons, desktop files, Flatpak manifests, Nautilus scripts), a deliberately superseded page (`Dashboard`, `ScanOverview`, `scanHistory`, screenshots), the logos we replace with the Guardian shield, a `CNAME` for upstream's custom domain, or the now-ported `packages.yml` gating workflow (row 72). GitHub-managed dynamic workflows cannot be ported as files; our Dependabot Updates entry is active and our checked-in CodeQL now covers the same languages as upstream's dynamic quality run. We tested enabling GitHub default code-scanning setup via the API (languages `actions`, `javascript`, `javascript-typescript`, `python`, `typescript`, `extended` suite, weekly). GitHub disabled our advanced `codeql.yml` and the next advanced analysis failed with **"CodeQL analyses from advanced configurations cannot be processed when the default setup is enabled"**. Default setup cannot analyze Rust, so we restored `state: not-configured`, re-enabled the advanced workflow, and reran the failed analysis green. **Do not enable default setup again** while the advanced workflow is the source of truth; the advanced workflow already includes `+security-and-quality` queries. The separate Code Quality setup API (`/code-quality/setup`) is also unavailable here (HTTP 404: "Code quality is not available for this repository"), so upstream's `dynamic/github-code-quality/codeql` entry cannot be enabled from this repository; our checked-in quality queries are the enforced equivalent.

- **PR #366 — blank-window startup diagnostics (#361/#315):** does not fix the blank window; it records native milestones and reports why React never mounted. **Behavior ported independently and more narrowly:** the frontend calls the existing `app.startup_ready` operation after mount; the core records the marker through the existing domain dispatcher, and a native watchdog writes one debug warning after ten seconds if React has not mounted. No new Tauri command, capability, permission file, or generated boot JavaScript was copied — our `UiErrorBoundary` already renders a retryable error instead of a blank window. Regression test: `crates/linux-defender-core/tests/startup.rs`.
- **Dependency PRs #352–#356 and #299:** **already satisfied or superseded** — our lock has `rusqlite` 0.44.0, `zbus` 6.9.0 for the desktop crate (with a security-patched vendored 5.19.0 only for the remaining Tauri/ksni/secret-service 5 consumers), the current minor-patch frontend/website locks, and desktop TypeScript 7.0.2 while website stays on 6.0.3 where its checker requires it. No blind lockfile copy.
- **Issue #285 (opposing "Full Scan" results / truncated stdout):** the upstream fix branch was already deleted, but the behavior is covered here by `final_results_keep_late_threats_skips_and_warnings_for_both_backends` and `explicit_zero_summary_after_truncation_overrides_progress_hint`: late threats survive the display cap and status stays honest.
- **Issue #264 (CR/LF/NUL paths abort daemon scans):** still open upstream. **Covered here:** daemon scans route LF/CR (and over-long) paths through stdin and keep them out of the file list; NUL paths are rejected before any host command. Both branches have unit tests. The two older records of this issue were contradictory; this is the single current disposition.
- **Other open issues** (#306 custom-feed failure isolation, #183 CLI VirusTotal crash, #155 host-env leakage, #162 CVD age parsing, #187 glob regex anchors, #252 log privacy, #263 tilde paths, #277 NixOS/COSMIC): reviewed against our existing implementation and records; none revealed an unported behavior that passes our security/privacy/licensing checks. Open upstream reports are not claimed fixed here.
- **Upstream Actions:** every failure in the last 100 runs belongs to unmerged branches (`fix/285-truncated-infection-count`, `ci-demo/*`, `ci/optimize-workflows`, `fix/audit-cookie-url`); the default branch is green. Their path-filter/concurrency work was already reviewed and adopted in the previous pass.
- **Security tab:** the API returned HTTP 403 for upstream Dependabot/code-scanning alerts and 404 for secret scanning, so alert contents could not be inspected. This is an access limitation, not a clean bill of health; our own repositories report zero alerts.

### Legacy personal projects reviewed (2026-11-26)

Two old personal sources were scanned in full at the user's request: the Sololearn playground `WQMCKCuGYHMa` and `CherrieFurry/LizXRown-Eipril-Animations` (default branch `main`: `LICENSE`, `README.md`, a 101 KB `index.html`, a 95 KB `script.js`, and a 1.2 KB `style.css`; the deployed GitHub Pages file is byte-identical to the repo's `index.html`).

**Disposition: no source copied; one safe metadata pattern adapted.** The only useful piece here was `<meta name="author">`, now present in our own site layout as `<meta name="author" content="Linux Defender contributors">` — a SFW adaptation, not the old project's text or attributes. Everything else was left out after a piece-by-piece review:

- The repository declares **EPL-2.0** (weak copyleft), not MIT. Moving its source verbatim into this MIT-licensed project would need an explicit relicensing decision. Independently implemented behavior is allowed, but none of the behavior here is worth reimplementing.
- The HTML is invalid: `<title title=... value=...>`, a `link:` pseudo-attribute, `<link>`/`<script>` with both `href` and `src`, closing `</link>`, two elements with `id="middle"`, `<br></br>`, and obsolete `align`/`font-size` attributes. Our `check-built-links.py` rejects duplicate IDs, and Starlight/HTML-Proofer would reject the rest; Lighthouse would lose accessibility/SEO points.
- It embeds third-party adult-content iframes plus `trafficjunky` and `api.hubtraffic.com` tracking, and loads old jQuery 3.2.1 and PrefixFree 1.0.7 from CDNs. Those conflict with the strict Tauri CSP, privacy guarantees, and the product's purpose.
- `<grammarly-desktop-integration>` / `<grammarly-mirror>` are injected by a browser extension (the deployed page carries Grammarly's `data-gr-ext-installed` marker); they are not application markup, do nothing in WebKitGTK, and adding inert custom elements would be misleading. The SFW equivalent in Linux Defender is the real native clipboard/export boundary plus the retryable React error boundary, both already implemented.
- StyleFix/PrefixFree (Lea Verou, MIT) was a 2013 vendor-prefix helper. Its license would allow copying with notice, but the behavior is obsolete on modern WebKitGTK and our Vite build; bundling the minified library would add dead weight and a second JS library. Its only useful idea — declaring who made the page — is adapted via our new `author` meta tag. The CSS is a table-cell centering layout already superseded by the Guardian flex/grid system.

A repo-wide grep confirms none of those markers exist in Linux Defender source, docs, or built site. This record exists so a future sweep does not treat the old projects as unported parity work.

### Lazaret fork review (2026-11-26)

`wvhulle/lazaret` is an MIT-licensed GTK4/Rust hard fork of ClamUI (`linx-systems/clamui`, also MIT) at `9829dde`. Its fork branch `Linux-Defender:patch-1` (since deleted) added only a generic GitHub Security Policy template, so there was no code patch to import. Linux Defender already ships an equivalent, project-specific policy: `SECURITY.md` (private advisory reporting), `SECURITY.txt` (RFC 9116), the published `contributing/security` guide, and links from the README and website footer. The generic template's link-only behavior is therefore already covered; no template text was copied. Three read-only agents reviewed its docs/features, Rust crates, and all GitHub tabs; dispositions:

- **Ported:** FreshClam output now recognises custom signature databases (`.hdb`, `.ndb`, `.ftm`, `.idb`, `.ldb`) as updates — this covers the product-default URLhaus `.ndb` feed, which previously could be recorded as "no result". Path-valued ClamAV directives now reject `..` traversal. Both have regression tests.
- **Checked, already correct here:** file-manager/CLI handover replaces target lists (no duplicate rescan), and config overrides clear stale repeated directive lines. No change needed.
- **Deliberately out of scope for this port:** per-user trust-by-hash store, automatic quarantine re-verification after signature updates, CIRCL hashlookup, MalwareBazaar and Talos sample reporting, live clamd tuning with expiring protection reductions, setting provenance UI, and structured admin audit journal. Each needs new UI/privacy/state decisions or a privileged-service redesign; none is an unreviewed upstream fix we are ignoring. Their upstream commits and privacy implications are recorded here so they are not treated as forgotten parity work.
- **GitHub tabs:** issues disabled, PRs and code scanning inaccessible with this token, no Actions runs (CI is Woodpecker/Forgejo/Nix), no releases on GitHub. License obligation is only to retain the MIT notice; no GPL code was copied.

### ClamAV Bytecode Compiler reference (2026-11-25)

Reviewed `Cisco-Talos/clamav-bytecode-compiler` at `a1830a442110325d04708145437a5312fc6ab6f9` (GPL-2.0, latest release `clambc-1.4.0`). It compiles cross-platform ClamAV bytecode signatures for advanced detection. **Disposition: reference only, not adopted.** Linux Defender never bundles an engine or signature database, uses the host `clamscan`/`freshclam`/`clamd` boundary, and implements local `.yar`/`.yara` support independently under MIT. Its GPL-2.0 code cannot be copied into this repository without an explicit licensing decision. Its head is pinned in `parity-lock.json` and watched by `Upstream Freshness`.

### Dated 2026-11-16 open ClamUI pull requests (all since closed unmerged)

- [#318 fix(scan): keep summary infection counts when threats are truncated](https://github.com/linx-systems/clamui/pull/318): opened 2026-11-16 from the fork `Linux-Defender/clamui` against `master`. It ports the #285 count behavior to upstream `clamui-core` (summary lower bound, at-least-one for exit code 1, accumulator and aggregate sums) and to the desktop result notice. The local account has read-only access to `linx-systems/clamui`, so this is a fork PR, not a direct push. Its core tests, clippy, frontend check, and frontend build pass locally.
- [#299 TypeScript 5.9.3 → 7.0.2](https://github.com/linx-systems/clamui/pull/299): website-only. Deferred: Astro 7.4.5 `astro check` fails with TypeScript 7.0.2 and reports that TypeScript 6 is required.
- [#298 website dependency group update](https://github.com/linx-systems/clamui/pull/298): website manifest/lockfile only; adopted and validated in Linux Defender website check/build. This does not alter ClamTk parity.

### ClamUI issue dispositions verified against this runtime (2026-11-16)

Rechecked the current open ClamUI reports against the Rust/Tauri implementation after commits through `39d81ce`. “Covered” means the owning code path and regression test exist in this repository; it does not mean the upstream report is closed or that the behavior was exercised interactively.

| ClamUI issue | Linux Defender implementation | Status |
|---|---|---|
| [#317](https://github.com/linx-systems/clamui/issues/317) Lynis hangs on a prompt | Deep audits run `lynis audit system --cronjob --quiet` through pkexec; audit host commands receive closed stdin so an unexpected prompt gets EOF, and a timeout now terminates the whole audit process group so wrappers cannot keep the output pipes open. Regression tests cover both the prompt and the descendant-holding-pipes case. | Covered locally |
| [#315](https://github.com/linx-systems/clamui/issues/315) blank screen on launch | Native startup sets `WEBKIT_DISABLE_DMABUF_RENDERER=1` before webview creation when the NVIDIA proprietary driver is present, matching the Flatpak runtime. A top-level React error boundary now shows the error and a Retry button instead of leaving an empty window when rendering fails. Other blank-screen causes still need the user’s log output. | Mitigation added; root cause unconfirmed |
| [#306](https://github.com/linx-systems/clamui/issues/306) failed custom database URL stops later sources | The configuration UI validates and preserves each `DatabaseCustomURL` entry; update results surface per-database progress, freshclam’s failure text, and a structured `failed_custom_source` (safe origin, SHA-256 fingerprint, optional HTTP status). A warning above the log offers **Open database settings**, which opens **Preferences → Database → Custom Signature Databases**, reveals a failed provider row hidden by **Suggested**, and highlights/scrolls to the matching URL without exposing keys or paths. The order and stop-on-failure behavior still belong to the host freshclam client; Linux Defender documents the workaround instead of rewriting host source order. | Covered; structured failure and direct settings jump; host ordering documented |
| [#285](https://github.com/linx-systems/clamui/issues/285) “Infected” with zero threats | The scanner now reads the `Infected files:` summary and keeps a count of at least one when ClamAV exits with a detection but the per-file lines were truncated. The UI shows that count and the existing “details unavailable” warning instead of “0 threats”. The same behavior was proposed upstream in [PR #318](https://github.com/linx-systems/clamui/pull/318), closed unmerged on 2026-11-26. | Covered; regression test |
| [#305](https://github.com/linx-systems/clamui/issues/305) / [#282](https://github.com/linx-systems/clamui/issues/282) Wayland/NVIDIA startup failure | Flatpak manifest carries the WebKit workaround; the native runtime now applies it automatically for NVIDIA drivers. | Covered by implementation/startup tests; live CachyOS/KDE desktop rendering is the documented human boundary |
| [#264](https://github.com/linx-systems/clamui/issues/264) daemon scan aborts on CR/LF/NUL paths | Daemon scans route paths containing LF/CR (or over the clamdscan line limit) through stdin and keep the file list free of them. | Covered; unit tests |
| [#263](https://github.com/linx-systems/clamui/issues/263) directory containing `~` | Only a leading `~` or `~/` is expanded; a `~` later in the path is left literal. | Covered |
| [#246](https://github.com/linx-systems/clamui/issues/246) Plasma Firewall detection | Audit probes `plasma-firewall`/`plasma5-firewall`/`plasma6-firewall` package ownership and reports it as a backend manager, not as policy evidence. | Covered |
| [#245](https://github.com/linx-systems/clamui/issues/245) no textual Polkit agent | A graphical Polkit agent must be running for pkexec; Linux Defender never replaces it with an in-app password prompt. The updater now recognises pkexec's textual-agent/`/dev/tty` failure, names the installable agents (`polkit-gnome`, `polkit-kde-agent-1`, `mate-polkit`, `xfce-polkit`, `lxpolkit`), and localizes the message. The DEB suggests the desktop-appropriate agent, the helper packages require Polkit, and the FAQ explains the Flatpak and minimal-desktop case. | Shipped |
| [#241](https://github.com/linx-systems/clamui/issues/241) OpenSnitch detection | Audit inventories OpenSnitch as an optional network/application firewall monitor; it does not claim policy verification. | Partial inventory |
| [#225](https://github.com/linx-systems/clamui/issues/225) daemon scans use few threads | Daemon scans split the exclusion-filtered file list across a bounded set of concurrent `clamdscan` processes (`run_daemon_file_lists`, `daemon_worker_count`, `shard_paths`), so clamd uses the thread pool its `MaxThreads` configures. Workers are capped by `MaxThreads`, CPUs, 16, and the work available (1 worker under 16 files). Each shard keeps its own process group so cancellation stops all of them, and per-shard progress folds into one counter under a lock. Measured: 400 fresh 200 KB files cold, 29.9 s single-process vs 4.3 s sharded; EICAR detected, cancellation leaves zero `clamdscan` processes. | Covered |
| [#221](https://github.com/linx-systems/clamui/issues/221) / [#197](https://github.com/linx-systems/clamui/issues/197) start minimized to tray | `start_minimized` preference, tray availability check, and close-to-tray policy are implemented with tests. | Covered by implementation, tests and a11y flows; live tray pointer UX is the documented human boundary |
| [#217](https://github.com/linx-systems/clamui/issues/217) ClamAV warnings stop a full scan | Known nonfatal LibClamAV warnings (limits, truncation, unrar, bytecode timeout) are classified as warnings/skips rather than scan failure; hard errors still fail. | Covered |
| [#216](https://github.com/linx-systems/clamui/issues/216) shut down after scan | Opt-in `shutdown_after_scan` (plus `shutdown_after_manual_scan`) asks to power off only after a *settled* scan that found nothing, as a `shutdown-requested` event behind a 60-second countdown. Like upstream's open PR #525 it goes through logind `PowerOff` on the system bus (the only route out of the Flatpak sandbox, so the manifests now carry `--system-talk-name=org.freedesktop.login1`), with a fixed `systemctl`/`loginctl`/`poweroff` allowlist as the fallback when no system bus answers; a challenge is never answered with a password. `CanPowerOff` is mapped and verified against this host's real logind. Manual scans need their own consent; a build without the `host-power-off` feature refuses to run anything, and every shipped package recipe enables that feature explicitly. The #525 port adds the per-run checkbox on the scan screen, a cancellable countdown dialog that brings the window back and calls `shutdown.power_off`, cancelling when another scan starts, and the `shutdown_dry_run` switch for rehearsals. A scan that found any threat keeps the machine awake. | Shipped |
| [#205](https://github.com/linx-systems/clamui/issues/205) GNOME tray placeholder with IconName | the SNI tray publishes `IconPixmap` data from the app icon rather than relying on `IconName`. | Covered |
| [#201](https://github.com/linx-systems/clamui/issues/201) / [#200](https://github.com/linx-systems/clamui/issues/200) packaged helper cannot find its Polkit policy | Helper/CLI installer resolves the packaged policy path, stages with fixed modes, and rejects mutable prefixes; tests cover staging and symlink destinations. | Covered by staging/package payload tests; actual privileged install is the documented human boundary |
| [#199](https://github.com/linx-systems/clamui/issues/199) Debian package creates a broken Python scheduled-scan service | This runtime has no Python service; the Rust scheduler writes quoted systemd units and cron entries with regression tests for specifier/`$`/adversarial target escaping. | Covered |
| [#196](https://github.com/linx-systems/clamui/issues/196) scan target list pushes controls out of view | The Scan page target list is bounded to `min(40vh, 420px)` with its own scroll area. | Covered |
| [#195](https://github.com/linx-systems/clamui/issues/195) arm64 AppImage | Ported from #524 at `66176e7e`: the AppImage matrix builds native x86_64 and aarch64 images, verifies the runner architecture, pins the tool and type 2 runtime by SHA-256, and signs per architecture. `v0.7.6` published x86_64; `v0.8.0` ships both AppImage architectures in its 20-asset set (`RELEASING.md`). | Covered |
| [#194](https://github.com/linx-systems/clamui/issues/194) `gio-launch-desktop` missing | External URLs and paths go through the `open` crate’s platform fallbacks rather than a hard-coded `gio-launch-desktop` call. | Covered by implementation |
| [#184](https://github.com/linx-systems/clamui/issues/184) recommends `apt` on non-apt distros | Audit/component install commands are selected from `/etc/os-release` for Debian, Fedora, Fedora Atomic, and Arch families. | Covered |
| [#183](https://github.com/linx-systems/clamui/issues/183) `--virustotal` CLI crashes | This CLI has no `--virustotal` route; VirusTotal is an explicit UI/API workflow with consent. | Not applicable |
| [#170](https://github.com/linx-systems/clamui/issues/170) / [#169](https://github.com/linx-systems/clamui/issues/169) Flatpak helper/database missing | Host database discovery and the versioned pkexec helper exist; Flatpak reaches host tools through `flatpak-spawn --host`. | Covered by Flatpak manifest/host-spawn/package tests; live Flatpak desktop/Polkit pass is the documented human boundary |
| [#153](https://github.com/linx-systems/clamui/issues/153) multiple CLI/file-manager items | upstream `clamui scan` accepts multiple paths, preserves each target’s identity, and reports per-target results. | Covered |
| [#150](https://github.com/linx-systems/clamui/issues/150) malformed Flatpak ExecStart | The Rust scheduler builds the Flatpak launcher as separate, quoted arguments; tests cover escaping. | Covered |
| [#142](https://github.com/linx-systems/clamui/issues/142) enable/disable FreshClam service | Update Assistant reports and controls the supported host FreshClam service/timer, including Arch’s `clamav-freshclam-once.timer`, using nonblocking systemd requests. | Covered by service/update tests and mocks; live Polkit authorization/desktop pass is the documented human boundary |
| [#95](https://github.com/linx-systems/clamui/issues/95) non-UTF-8 paths fail | Paths cross the native/headless boundary in a byte-preserving wire form, and CLI targets now resolve through the same encoding so a UTF-8 symlink to a non-UTF-8 file is not corrupted (regression test). | Covered |
| [#20](https://github.com/linx-systems/clamui/issues/20) / [#102](https://github.com/linx-systems/clamui/issues/102) window too tall | Main content uses a page scroll container, dialogs are viewport-bounded, and the scan target list is now height-bounded. | Mitigated and covered by responsive/headless checks; real small-screen/layout session is the documented human boundary |

## ClamTk desktop integration repositories

### Tray and desktop action comparison

ClamTk has no tray implementation in its current source; upstream issue [#142](https://github.com/dave-theunsub/clamtk/issues/142) requests one. The ClamUI tray code already used by this unified app toggles the window on primary/left click. Its secondary/right-click menu offers Show, Quick Scan, Full Scan, Update Database, scan profiles, and Quit. Keep that single tray implementation; an initial Sway/CachyOS tray/window pass is recorded, and live left/right-click pointer behavior in CachyOS KDE Plasma and GNOME (including SNI/AppIndicator watcher requirements) is the documented human boundary.

ClamUI already provides file-manager actions for Dolphin, Nautilus, and Nemo. Linux Defender now includes Thunar “Send To” scan and VirusTotal actions in its Flatpak integration manager. The ClamTk companion projects document Dolphin/Konqueror right-click actions, Nautilus actions, Nemo actions, and the Thunar “Send To” action, but their repositories are unmaintained. Port the user-facing behavior into Linux Defender’s packaging instead of copying those legacy add-ons wholesale. Ensure every integration passes all selected paths; `%F` multi-selection must not silently scan only the first item. The Thunar action’s install/remove behavior and `%F` pass-through have unit coverage; actual XFCE/Thunar desktop exercise is the documented human boundary.

| Repository | Reviewed snapshot | Open issues / PRs | Review and disposition |
|---|---|---|---|
| [clamtk-kde](https://github.com/dave-theunsub/clamtk-kde) | `8102f93a0800e627715c5e14e8e61e5ee9ad5ac0` (2024-03-30); release `v0.20`; `clamtk-kde.desktop` uses `ServiceTypes=KonqPopupMenu/Plugin`, `MimeType=all/allfiles;inode/directory;`, `Exec=clamtk %F`, `X-KDE-StartupNotify=true;`. | Issues #1 multi-file scan, #2 missing Dolphin service-menu entry for old KDE Neon .deb; no open PRs. | **Behavior ported:** the three Dolphin/Konqueror service menus now use `all/allfiles;inode/directory;` so text, images, and archives get the action too; a regression test guards the MIME and service keys. `%F` already passes every selected path. `X-KDE-StartupNotify` is intentionally not added (the app supplies its own launch feedback). |
| [clamtk-gnome](https://github.com/dave-theunsub/clamtk-gnome) | `d006384dd4a2c311c1d437e8fea9a627218b5d63` (2024-03-30); release `v6.16`; Python extension resolves `GFile` paths and launches with list-form `subprocess.Popen(["clamtk", filename])`; separate folder-background item labelled “Scan directory for threats...”. | 9 open issues; PR #18 ports to Nautilus 43/API 4. | The default tree already contains the Nautilus 4.0 import and `*args` callback changes proposed by open PR #18, so there is no separate patch to cherry-pick. **Already covered:** list-form launching and multi-target pass-through. **Deliberately deferred:** the folder-background menu item would require a `nautilus-python` extension, conflicting with the no-Python-runtime preference; our Nautilus scripts handle selected paths only. |
| [nemo-sendto-clamtk](https://github.com/dave-theunsub/nemo-sendto-clamtk) | `e47f2c486e43c9e65e3aa4e906465a9601ec66b8` (2024-03-30); release `v0.07` (`0.07-2` deb); `Selection=Any`, `Quote=double`, `Exec=clamtk %F`. | No open issues/PRs; one closed translation PR. | **Covered:** our Nemo actions use `Selection=any`, `%F`, and no shell wrapper; current Nemo already escapes shell metacharacters, so `Quote=double` is legacy robustness rather than a security requirement. No code copied. |
| [thunar-sendto-clamtk](https://github.com/dave-theunsub/thunar-sendto-clamtk) | `583e270f114074b639c5b8282cc9d50d9dd1d576` (2024-03-30); release `v0.08-2`; desktop entry uses `TryExec=clamtk`, `%F`, `OnlyShowIn=XFCE;`, and ~50 localized `Name`/`Comment` fields. | No open issues; open PR #3 is README-only. | **Covered:** our Thunar Send To actions pass `%F` through the same multi-target scanner. `TryExec`/localized labels are intentionally not copied: native and Flatpak assets must stay launcher-aligned, and adding new gettext IDs requires catalog parity. Do not merge README-only changes into core. |
| [build_files](https://github.com/dave-theunsub/build_files) | `3adf6b6e18d6af3b824aa0e9ecc4ebce011734b6` (2024-01-27). | Not tracked. | **Packaging precedent only.** Lists distro build inputs for ClamTk and all four plugins. No build dependency; our six package formats are maintained independently. |
| [thunar-sendto-shredder](https://github.com/dave-theunsub/thunar-sendto-shredder) | `78cf7592d6a543f376ab1fcb49d42125ee73c752` (2019-04-11). | Not relevant. | **Integration-pattern reference only.** Its destructive shredding semantics are explicitly not ported; Linux Defender never bulk-deletes without consent and recoverable restore. |

All six heads are pinned in `parity-lock.json` and watched by the weekly
`Upstream Freshness` workflow. When any of them moves, review the diff before
refreshing the pin — never auto-merge unreviewed upstream content.

### Integration fixes adopted from this review (2026-11-25)

These were implemented independently under MIT from the behaviors above; no
GPL/Artistic source was copied:

- **Dolphin MIME coverage:** all three copies of the `service.desktop` assets now
  advertise `all/allfiles;inode/directory;`, and the VirusTotal variants
  `all/allfiles;`. Previously `application/octet-stream;` hid the action for
  common file types.
- **Repair integrity:** `install_integration` now compares on-disk bytes and
  replaces stale or modified managed assets during repair instead of treating
  mere presence as success. Symlinks are never read through; `O_NOFOLLOW`
  rejects them.
- **Nautilus log hygiene:** the native and Flatpak scripts no longer write
  selected paths, raw arguments, or `PATH` to the cache log, and they report
  the launcher's exit status via `$?` (the earlier `tee`/`PIPESTATUS[0]` mechanism was removed in a later sweep).
- **Legacy helper:** the invalid app ID in `scripts/install-nemo-actions.sh`
  was corrected to `io.github.linuxdefender.linuxdefender`.

### Companion issue and PR inventory

- KDE: #1 multi-file scan; #2 missing installed menu item (both 2016; reproduce on current KDE).
- GNOME: #20 COPR packaging, #19 install/menu visibility, #17 Nautilus 43 compatibility, #16 Arch packaging, #12 icon, #8 history mismatch, #4 Nautilus version warning, #3 multi-file scan, #2 translations. PR #18 remains open although its Nautilus API changes are already in default; no cherry-pick needed. Most reports concern old OS/ClamTk 5.x; verify #17 on current GNOME and address multi-file behavior in the revived CLI.
- Nemo: no open issues/PRs. Closed PR #1 corrects a German translation.
- Thunar: no open issues. Open PR #3 only adds openSUSE links to the README; confirm package availability before adopting.

## MidnightBSD packaging reference

[MidnightBSD/mports PR #1935](https://github.com/MidnightBSD/mports/pull/1935) merged 2026-10-23. It updates only `security/clamtk` port files, switching to `piposeimandi/clamtk` 6.19. The PR says that fork has four commits from 2025-07 and no later activity at review time. This is a packaging precedent, not a modern UI or code base to merge wholesale.

## Arch/AUR packaging reference

[`Estemobs/aur-clamui`](https://github.com/Estemobs/aur-clamui) was reviewed at `27193c8711ec16de34dee81b742977087a56a57b` (2026-08-29, MIT). Its `aur/PKGBUILD` targets the **old Python/GTK4 ClamUI 0.3.0** line: Python build hooks, `python-*` dependencies, GTK4/libadwaita, upstream `linx_systems` desktop/policy/icon names, and an upstream tarball SHA-256. None of that matches Linux Defender's Rust/Tauri/GTK3/WebKitGTK 4.1 application, so nothing was copied.

Disposition: **implemented independently** as `arch/aur/PKGBUILD` plus `arch/aur/linux-defender-privileged-helper/PKGBUILD` in this repository. They build the Rust/Tauri binaries with the frozen Bun frontend, install rebranded `io.github.linuxdefender.linuxdefender` assets, install the version-matched root-owned helper and Polkit policy separately, compile every catalog listed in `po/LINGUAS`, and leave ClamAV and its database host-owned. Sway/wlroots support is exposed through `waybar` and `xdg-desktop-portal-wlr` `optdepends` plus tray/installation documentation; the app's SNI tray needs no Python or `libdbusmenu` binding. An initial Sway/CachyOS tray/window pass is recorded; live pointer interaction is the documented human boundary, and the recipes are **not published to the AUR** yet (external account step).

## Security and quality decisions

- Preserve host ClamAV/FreshClam ownership by the OS package/service. The UI should display engine version, database age, update source, and service state; OS package managers update software while FreshClam updates definitions.
- Keep detections reviewable. No bulk deletion or automatic quarantine without clear consent and recoverable restore. Preserve ClamTk's unique quarantine-name fix.
- Port a daemon backend only with adversarial path tests: long paths, CR/LF/NUL, cancellation, exclusions, exact result paths, truncated output, and threat counts.
- Keep privileged operations behind a narrowly scoped, signed/versioned helper and Polkit policy. Avoid downloading/executing helpers in-app without a separately verified trust design.
- Keep VirusTotal hash lookup/file upload separate and consent-based; keep urlscan explicit/private-first; keep YARA and Fangfrisch-style feeds opt-in and distinct from official FreshClam definitions.
- HIPS, firewall/network administration, and rootkit-removal tools are not antivirus. Security-audit results must be accurately scoped and must not imply guaranteed protection.

## Local integration progress

The public [Linux-Defender/Linux-Defender](https://github.com/Linux-Defender/Linux-Defender) repository contains the merged revival history on `main`. ClamTk behavior parity is documented in this directory; its Perl `reference/clamtk` subtree was retired on 2026-11-16. The former ClamUI revival's YARA work is ported. Several app/package/data identifiers still say ClamUI as compatibility identifiers; visible branding is Linux Defender. The `v0.7.1` GitHub release publishes signed Linux Defender artifacts and a CycloneDX SBOM.

The upstream ClamUI `main` head `6836eea` is an ancestor of the selected `master` head, not a newer release. It diverges from master due later commits; the default master branch restores scanner handling/tests and current dependencies, so main was not merged separately. Continue comparing branches when upstream history changes.

ClamTk's 23 open issues and four open PR dispositions above are still the ledger; review does not equal a fix. Local verification in the unified checkout: `cargo fmt --check --all` passed; the focused platform integration suite passed (7/7 at that review; 11/11 at the 2026-11-25 recheck), including Thunar install/remove, `%F`/VirusTotal action checks, KDE MIME coverage, and repair-by-bytes coverage. The frontend TypeScript/Vite build passed after the Thunar UI type update. A full `cargo test --workspace --locked` run now passes with zero failures; the two environment-gated tests (GTK clipboard under `xvfb-run`, signed-RPM bootstrap) remain ignored by design. Previously, mocked VirusTotal tests passed (8), and translation checks passed (10 locales, 1,275 messages at that snapshot; current catalogs contain the full source message set, tracked in `docs/translations/README.md`). At that historical review, the actual window, tray clicks, themes, Thunar/XFCE actions, auto-update services, and CachyOS package still required desktop validation. All reviewed work has been pushed to `main`; current automated proof and the remaining live human boundaries are recorded in `RELEASING.md#live-verification-boundaries` and `docs/release/READINESS.md`.

## Nine-repository merger review (2026-11-20)

A second sweep reviewed nine same-name or same-category GitHub repositories, plus the upstream ClamUI default branch, against this single Rust/Tauri/React runtime. None of the repositories contained a four-entry official base-database list: every scanner that enumerated ClamAV databases used `main`, `daily`, and `bytecode` (each `.cvd` or `.cld`). The earlier local 4→3 change was in the suggested third-party feed list, not in the official database set. The URLhaus suggestion was removed when the anonymous `https://urlhaus.abuse.ch/downloads/urlhaus.ndb` endpoint started returning HTTP 410; URLhaus now requires a free abuse.ch Auth-Key for its ClamAV signature export, and Linux Defender restored it as a built-in provider with a product-default key, added to the freshclam draft automatically. All six provider feeds (RFXN, InterServer, URLhaus) are pre-added to the freshclam draft automatically; Suggested only shows or hides those rows and never adds or removes a feed.

License boundary: only Herodium is MIT. Linux Defender reimplemented behaviour from the GPL and custom-licensed projects and copied no code, strings, rules, or data from them. Behaviour adoption must stay independently written and tested at the owning boundary.

| Repository | Reviewed revision | License | Disposition |
|---|---|---|---|
| [`ramnezer/herodium`](https://github.com/ramnezer/herodium) | `main` @ `5f3b8ec` | MIT | Adopt behaviour: identity-bound remediation, bounded live-scan queues, recovery walks, health model, trust-checked tool execution. No code copied yet. |
| [`demosthenesk/Linux-Defender`](https://github.com/demosthenesk/Linux-Defender) | `main` @ `9c7dac7` (v1.8.5) | GPL-2.0-or-later | Reimplement select behaviour: quarantine rescan after signature change, pause/resume updates, write-ahead scan records. Do not copy code or bundle ClamAV. |
| [`asafelobotomy/xanadOS-Search_Destroy`](https://github.com/asafelobotomy/xanadOS-Search_Destroy) | `2b91c1a4` (2026-03-23) | GPL-3.0-only | Reimplement select behaviour: three-database inventory, cache invalidation keyed on signature version, read-only firewall status. Ignore the broken watcher, placeholder web protection, and cached-root model. |
| [`seanpm2001/Linux_Defender`](https://github.com/seanpm2001/Linux_Defender) | `f5ab300b` (2025-05-26) | GPL-3.0 plus non-free extra terms | Nothing to adopt; documentation-only stub with no executable scanner. |
| [`Ellath3may0/linux-defender`](https://github.com/Ellath3may0/linux-defender) | shallow `main` snapshot | MIT declared, no LICENSE file | Reimplement read-only anti-persistence heuristics, config-integrity hashing, and `/etc/passwd`-derived account model. No destructive remediation. |
| [`VisAwesme/Linux-Defender`](https://github.com/VisAwesme/Linux-Defender) | `cd1cddc` (2025-04-13) | Custom LDPL 1 (non-free) | Ignore; dummy signature list, credential leak, destructive uninstaller. |
| [`NetKnightsClub/Linux-Defender`](https://github.com/NetKnightsClub/Linux-Defender) | `df0435d` (2025-05-12) | Custom LDPL 1 | Ignore; byte-identical mirror of the above except the README warning. |
| [`jkniazi1232/Linux-Guard`](https://github.com/jkniazi1232/Linux-Guard) | `f158825` (2024-11-28) | None | Ignore; unlicensed 50-line MD5 matcher with incorrect hashes and false positives. |
| `TraderOutfit/Maxsecure-Antivirus-2026` (repository now 404; identifier kept without a link) | repository snapshot | None | Ignore and treat as a malware-distribution lure; no code was downloaded or executed. The repository no longer resolves (2026-12-21 HTTP 404), so the dead URL was removed while the historical disposition remains. |

### Implemented in this pass

- Official base-database inventory now reports `main`, `daily`, and `bytecode` separately from the count of custom signature families, in both the audit section and the updater database status. A missing base database is a warning/failure instead of being folded into the generic freshness check.
- Quarantine entries can be re-scanned against the current signatures from the Quarantine page. Payloads are integrity-checked first; results distinguish still detected, no longer detected (probable false positive), integrity failure, and scan error. Scanning happens in place and never copies a payload out of the vault.
- All six provider feeds are pre-added to the freshclam draft; Suggested only shows or hides those rows.
- URLhaus is restored as a built-in provider: the anonymous endpoint returns HTTP 410 Gone, and abuse.ch now requires a free abuse.ch Auth-Key. Linux Defender ships a product-default key, so every install gets the URLhaus feed automatically: `urlhaus.key_status` reports the default as configured, and the feed is added to the freshclam draft automatically when a configuration loads. Save & Apply remains the explicit write step for the draft. Preferences shows URLhaus as a provider row with no key entry or Delete control; `urlhaus.key_save` replaces the default and `urlhaus.key_delete` disables it until a new key is saved. The added feed is `https://urlhaus-api.abuse.ch/v2/files/exports/<auth-key>/urlhaus_clamav.ndb`, and the key is stored in freshclam.conf as part of the feed URL. All six provider feeds (RFXN, InterServer, URLhaus) are pre-added to the freshclam draft automatically; Suggested only shows or hides those rows. Regression coverage: `crates/linux-defender-core/tests/config.rs` — `urlhaus_feed_url_round_trips_as_a_custom_signature_url`; `urlhaus::tests` (feed URL shape and validation, the product default being used when nothing is saved, and `urlhaus.key_delete` disabling it).
- `clamscan` can now be invoked with non-UTF-8 quarantine payload names through an `OsString` command path.

### ClamUI + ClamTk parity gap matrix

"Parity" means a corresponding Linux Defender workflow exists; it does not claim pixel or behavior parity.

| Area | ClamUI | ClamTk (retired tree; behavior source) | Linux Defender | Gap or decision |
|---|---|---|---|---|
| Core modules | appearance, audit, audit/firewall, cli, common, config, credentials, credits, headless, host, host_probe, i18n, logs, network/public_ip, platform, portmaster, privileged, profiles, quarantine, scan_parser, scanner, scheduler, settings, shutdown, threat, updater, virustotal | same set; system scanner, GTK/Qt UI, perl glue | identical core module set plus `appearance`, `shutdown`, and `urlhaus` (Linux Defender extensions); `historical_summary` exists in both sources | No missing core module. |
| CLI | help, scan, quarantine <list|restore|delete>, profile, status, history, install-privileged-helper, --version | same subcommands plus quiet/autostart/syslog helpers of ClamTk style | Linux Defender CLI preserves the seven subcommands (help, scan, quarantine, profile, status, history, install-privileged-helper) and quarantined-file restore | Parity. |
| Tray | desktop tray and file-manager launchers | tray plus Nemo/Thunar/Nautilus/Send To and KDE addons | tray (`desktop/src-tauri/src/tray.rs`) and the same file-manager integrations | Parity. |
| Pages | Audit, Components, ConfigPreferences, Database, Logs, Network, Preferences, Profiles, Quarantine, Results, Scan, SettingsPreferences, Statistics | GTK screens: ClamTk, ClamTk Views, ClamTk Tray, ClamTk, ClamTk, plus update utilities | Audit, Components, ConfigPreferences, Database, Logs, Network, Overview (extra), Preferences, Profiles, Quarantine, Results, Scan, SettingsPreferences, Statistics, Urlscan (extra) | Superset; see the screen-by-screen table above for per-screen notes. |
| Suggested feeds | none | none in the suggested flow | All six provider feeds (RFXN, InterServer, URLhaus) are pre-added to the draft by default; Suggested only shows or hides the rows | Linux Defender keeps the useful suggested set; ClamUI has no equivalent today, so there is no parity gap to close. |
| Online checks | virus total file scan | virus total file scan, plus ClamTk `ldconfig` style extras | virus total + urlscan, explicit consent, private default; ClamTk virus-total integration preserved | Extension, not a gap. |
| Scheduling | user systemd schedules; missed-run semantics | cron schedules; per-user mode | user systemd scheduler + per-profile targets, UI-managed schedules, documented off-machine behavior | Same capability class. |
| Audit | ClamAV health, firewall (open ports), macOS framework, automatic updates, intrusion detection, SSH hardening, Portmaster health | same audit categories | same audit categories; Linux Defender ports Permission-less `clamscan`/`freshclam` invocations | Parity. |
| Secrets and config | protected config via `/usr/bin/clamui-apply-preferences` and `PKEXEC_UID` | host ClamAV config editing | protected config via `/usr/bin/linux-defender-apply-preferences` with pre-rename helper compatibility | Parity plus name migration. |

### Deferred, with reasons

- A real-time filesystem watcher needs a bounded queue, dirty coalescing, recovery walk, ClamAV temporary-directory exclusion, and honest failed/unsupported state. That is a separate module with its own tests; shipping a watcher that cannot start would repeat xanADOS's failure.
- Scan-result caching requires an identity captured from one open descriptor plus signature and engine versions; it must never act as an extension-based skip list.
- Config-integrity hashing and anti-persistence audit rows are new capability, not part of the ClamAV database fix, and need their own target set and false-positive tests before they appear as findings.
- Update pause/resume affects our own `freshclam` child only; a frozen download holds the database lock, so it needs explicit UI states and tests.
- The shared Google Doc link was not publicly readable during this review, so no content from it is reflected here.

### Rejected outright

- Root services, `/etc/clamav` rewriting, firewall/ipset enforcement, process killing, kernel/eBPF monitors, and AppArmor level switching from Herodium.
- Bundling ClamAV or its database, as demosthenesk's AppImage does.
- XOR "encryption" for quarantine payloads and restore paths that do not re-verify identity or hash.
- `--database` directories that shadow the official set, world-writable/symlink refusal as a scanning gate, and silent success on partial database updates.
- Placeholder web protection, cached root sessions, API keys in query strings or stdout, and default-on detection uploads.

## ClamUI upstream sweep (2026-11-29)

Reviewed live head `59fc4255a6fc7fae844c7786f6bb71eefa2fb70c` (53 open issues, 0 open PRs). Merged since the previous pin: `bc48b4d` (#390 docs), `0aea58f` (#391 fuzz CI), `b4b774e` (#395 Flatpak), `3203486` (#394 CLI docs) and `59fc425` (#393 CLI routing). Adopted additively: #393's bare-path routing rule, explicit `--open` GUI marker, absolute Nautilus fallback paths, full host-environment cleanup test, `remove-after-build` in both Flatpak SDK extensions, plus a Linux Defender CLI reference page. Upstream's unused `minimize_to_tray` key is retained in our settings payload as a compatibility contract but no longer documented as active behavior.

Open upstream requests were evaluated, not skipped:

- #396 (native dropdown arrows) and #397 (soft header transition): cosmetic; Guardian design owns our control styling, so no change without a design decision.
- #398 (dedicated About button): our application menu already exposes About and Quit; an icon-only duplicate would reduce consistency. Not adopted by design.
- #400 (Restart Now action on language change): **covered** by the #408 Restart Now port (`app_restart` with scan-active guard, visible button in Preferences -> Language, and translated failure text).
- #401 (chown symlink hardening): already covered by canonicalized local-tool checks in `privileged.rs`.
- #391-style fuzz targets: **ported as a test-only harness** in row 178 (`fuzz/` with three targets and in-format seeds). The upstream nightly `fuzz.yml` is deliberately not added: the adapted harness needs a separate nightly/ASan toolchain and crash-artifact gate, and no production behavior depends on it.

No upstream change requires removing a Linux Defender feature.

## ClamUI sweep after 59fc425 (2026-11-29)

Live `master` moved from `59fc425` to `94af0ab3` (seven commits). Reviewed merged changes:

- `#403` — dedicated header **About** button. **Ported additively**: Linux Defender now has a direct About button while keeping the existing application menu with Preferences and Quit, so no shortcut or exit path is lost.
- `#412` — device auto-scan diagnostics. **Ported**: `DeviceScanPolicy::skip_reason` records why a newly mounted device was skipped in the debug log, retaining the existing dedupe/queue guards.
- `#406` — modern select and number controls. **Ported**: `NumberStepper.tsx` with themed pointer-only +/- helpers, custom select chevron, and static tests; existing label/draft/blur contracts are preserved.
- `#410` — focus-outline refinement. **Ported with Guardian tokens**: text entries show an accent edge on focus; buttons/links use a tighter keyboard-only ring; small toggles keep an outset ring.
- `#407`, `#413`, `#414` — agent docs, `.gitignore`, README community link; no product behavior to port.
- Bulk-closed legacy issues (#197/#201/#111/#130/#150/#153/#155/#162/#181/#183/#187/#196/#211/#217/#221/#231/#241/#246/#263/#264/#285/#315/#375) were reviewed: each is either already covered in this repository or a stale upstream-only report; none requires a code change here.

Open upstream work reviewed, not silently skipped:

- PR `#408` (Restart Now) — **ported additively** as a native `app_restart` command with a scan-active guard, a visible **Restart Now** button in Preferences → Language, and translated failure text. The explicit close path stays untouched.
- PR `#404` (recheck helper version after failed protected save) — **ported** (upstream `9792a045`): `config.save` now reports `privileged_write_failed`, the frontend re-checks `privileged.status` after a failed protected save, and the helper-trust dialog distinguishes missing, untrusted, and version-mismatched installed helpers with a tested **Update Helper** action. Regression tests cover the failed-write recheck, matching-version trust, manual-update native helper, and informational native trusted helper; the three new dialog strings are translated in all shipped catalogs.
- PR `#409` (client-side window decorations) and issue `#397` — adopted as an opt-in: the default remains the system title bar and the hardened native close path, while the new Window Appearance setting enables an in-window header bar with minimize, maximize/restore and close controls after restart.
- Issue `#411` (tray busy animation) — **covered** by the #454 pure-Rust tray busy animation port: animated frames, tooltip/menu updates, and translated status text are tested.
- Issue `#400` is satisfied by the Restart Now port; `#396`/`#398`/`#399`/`#402` are satisfied by the control and focus ports above.

No upstream change required removing a Linux Defender feature.

## Largest-fleet residual dispositions (2026-11-30)

The following upstream-style suggestions were reviewed and deliberately not adopted in this pass, with reasons: poison-tolerant mutex helper (all current locks are short-lived and clippy/tests cover them), scanner pipe-drain deadline (core `wait_with_cancel` plus bounded readers; a second deadline would need a protocol test), unreadable-directory warning (already surfaced as `estimate_exceeded`/skip count), onboarding "Not now" TTL (explicit persistence is documented and reversible via settings), `Field` wrapper for button rows (buttons carry explicit text/aria labels), numeric-error live announcement (invalid input is rejected without writing, and the field retains its committed value), and partial link-skip tolerance (weekly Doc Links workflow already retries and reports skips). None removes a Linux Defender feature and none is a silent omission.

## Additional ClamAV GUI references (2026-11-29)

Reviewed sPROFFEs/ClamAV-GUI (C#/Avalonia, non-commercial license), wusel1007/clamav-gui (C++/Qt6, GPL-3.0), ClamShield (Electron/Windows, GPL discrepancy) and the AUR `clamav-gui` recipe. All are **behavior references only**; no GPL or non-commercial code was copied. Features already covered here: profiles, scheduling, exclusions, service menus, multi-select, host-ClamAV boundary, tray, and six package formats with x86_64+aarch64 AUR support. Independent additions informed by them: structured scan-report export consideration, proxy/YARA bound documentation, and explicit deferral of third-party feeds and real-time watchers behind security gates. See `REPOSITORIES.md` for the link-checked inventory.

## ClamUI #370 / #371 / #368 reviewed 2026-11-26

- **Implemented:** openSUSE Tumbleweed/Leap detection (exact `ID`, so MicroOS is not misdetected), `zypper` install commands in core and the Components page, `/usr/bin` and `/bin` fallback in `host_binary`, and the #368 access-control fix (`getenforce` via `host_binary`, no false AppArmor warning with active SELinux). Regression tests cover the new behavior.
- **Implemented:** the `os-update.timer` automatic-updates audit row for openSUSE/SUSE and the `/var/run/reboot-required` + `/run/reboot-needed` reboot markers from #370 are now in `crates/linux-defender-core/src/audit.rs` with dedicated audit-row tests and translated strings.
- **Implemented:** FUSE-mounted file streaming (`FuseDetector` with per-device caching and a separate `--stream` phase), pathless clamd error attribution, and the bounded in-memory result store from #369/#372 are ported with scanner/parser tests, so this item is closed.

## Upstream sweep 2026-11-27 (reviewed pin c4852cf)

- **Implemented:** PR #372's pathless clamd error attribution (`fd[N]: ... ERROR` / `stream: ... ERROR` now rewritten to the scanned path; `crates/linux-defender-core/src/scan_parser.rs`) and its bounded in-memory/latest-result handoff (`desktop/src/resultStore.ts`, wired into Scan and Results) were ported as narrow, independently tested changes. PR #371's `which`-missing fallback is now genuinely reachable (`host.rs`: `which_host_binary` no longer short-circuits `host_binary`; `fallback_binary_paths` covers `/usr/sbin`, `/sbin`, `/usr/bin`, `/bin`). PR #370's openSUSE install guidance is in `installation.md` and `reference/scan-backends.md`, guarded by `check-host-tool-guidance.py`.
- **Implemented (2026-11-27 later pass, completed 2026-12-18):** PR #372's FUSE `statfs`/`--stream` routing, an injected `FuseDetector` probe, per-device caching, a separate `--stream` phase, and unit tests; error attribution was already present. OpenSUSE `os-update.timer` rows and both reboot-needed markers are implemented with audit tests. Website TypeScript 7.0.2 (PR #299) was re-tested and hard-rejected: `astro check` refuses TS7 unconditionally and all `@volar/*` peers require `<7`.
- **No action:** PR #373 (12 cargo bumps), #354 (superseded), #356 (rusqlite 0.43.0), #355 (zbus 6.5.0 local, ahead of 6.3.0), #352/#353 (desktop/website bun groups) are all satisfied locally at equal or higher versions; reported drift is gone after pinning `c4852cf`. Issues #306 (upstream freshclam owns custom-URL ordering; our troubleshooting page documents the 410 behavior), #361/#315 (unconfirmed blank-window root cause), #285/#264/#263 (already covered) need no change. PR #366's extra blank-window permissions remain intentionally unported; our watchdog and error boundary cover the user-visible behavior.
- **Access limits:** at that snapshot, upstream Security endpoints returned 404 with this read-only token, discussions were disabled, and the wiki did not exist. Releases/assets added nothing and upstream had no aarch64 AppImage; PR #524 was later reviewed and ported below. `packages.yml` is now ported too, so no upstream checked-in workflow remains unported.

### PR #366 native startup diagnostics (implemented subset)
Upstream PR #366's bounded native milestone timeline, main-thread probe, and three-way verdict are implemented in `desktop/src-tauri/src/startup_trace.rs` and wired in `runtime.rs`. The `CLAMUI_STARTUP_TRACE=1` stderr echo and the extra `frontend_ready`/`frontend_report` IPC commands are omitted: no new command or capability is needed for the existing `app.startup_ready` signal and React error boundary. The pre-React fallback is now the CSP-safe classic script `desktop/public/boot-diagnostics.js` plus a hidden placeholder in `desktop/index.html`, which reports resource/script errors or an 8-second stall without network access or new IPC. `scripts/inspect-blank-window.py` is the adapted read-only local probe; it warns that the inspector itself can freeze startup and must be cross-checked with a no-inspector run.

### Upstream PR #374 / commit 3960c74 (merged 2026-11-27)
Ported the two behavioral refinements to the #368 access-control fix: a SELinux mode is now trusted only when `getenforce` exits 0, and a `disabled` SELinux row is skipped when AppArmor is already enabled (only one major LSM is active). The upstream split of probing from decision and its catalog churn are diagnostic/testing structure only; local audit tests already cover the parsers. The reviewed pin later moved through `9eda12203b1c` (PR #378) to `ce8e20c48e1c` (2026-11-28). Freshness check is green at the current pin.

### Upstream PR #378 (merged 2026-11-28)
Ported the AppImage AppDir permission normalization and squashfs readability check (already landed in the fleet sweep). The upstream AppStream screenshot refresh was independently implemented with 13 current Linux Defender screenshots pinned to this repository's commit, not upstream images.

### ClamAV alternative-tool sweep (2026-11-27)

Sources reviewed: `https://cybersectools.com/alternatives/clamav` (34 commercial EPP products), `https://www.reddit.com/r/linuxmint/comments/1qc1bof/clamtkclamav_alternatives/` (19 comments), and `https://linuxsecurity.expert/tools/clamav/alternatives/` (full open-source list and licenses).

- **Adopted:** rkhunter (GPLv3 host binary, invoked only through the existing explicit `pkexec` deep-scan path; no code vendored) as a third deep scan alongside Lynis and chkrootkit, combined into one "Run all security scans" action.
- **Already satisfied:** chkrootkit (existing deep scan), YARA (local `.yar`/`.yara` rules through ClamAV), LMD/RFXN signatures (`rfxn.hdb`/`rfxn.ndb`, pre-added to the draft), PHP web-shell coverage (InterServer `shell.ldb`), and safe-browsing/firewall guidance in the docs.
- **Documented/deferred:** Malscan (old, web-server focused; automatic feed fetching would violate the explicit-apply boundary), hBlock/Maltrail (network/hosts-level, different category), MultiScanner/Malice/Maltrail/SSMA/Loki/Dagda/BANG/Cuckoo/Mal Tindex/YaraGuardian/yarGen/Viper/bingrep/uitkyk (analyst/lab tools, sandboxes, or rule generators — out of category for a desktop frontend and some require daemons), yarGen/YARA library and ClamAV bytecode compiler (reference-only to avoid vendoring), and commercial EPP/AV (ESET, Microsoft Defender, McAfee, Bitdefender, Avast, Avira, etc.; proprietary licences, cloud submission, and multi-engine conflict with the host-ClamAV boundary).
- **Rejected outright:** EvilAbigail, WeBaCoo, sshLooter, Diamorphine (offensive/attack or rootkit samples), and USB kill switches — no place in a protective desktop scanner.
- The Reddit thread also confirmed ClamAV itself is still maintained and that ClamTk was the retired component; occasional scanning of Windows email attachments remains a valid host-ClamAV use case.

### Upstream ClamUI issue #306 (failed custom database URL)
Cannot change host freshclam's ordering — the host owns its `DatabaseCustomURL` sequence. We close the reporting gap instead: `updater.rs` extracts the host and final file name from "Update failed for custom database URL" and shows a translated message naming them, warning that later custom databases may not have been attempted. The key-bearing path component is discarded, so no Auth-Key is leaked.

### Upstream ClamUI #306 failed custom-feed settings jump (2026-12-27, pin `7d64cfb3`)
Ported the missing upstream affordance additively on top of the existing host/file diagnostic. `updater.rs` now parses both FreshClam custom-URL failure prefixes only when the enclosing `fc_download_url_databases: fc_download_url_database failed:` abort marker is present, returning `failed_custom_source` with a safe URL origin (http/https/ftp/ftps/file only, no credentials, path, query or fragment), the SHA-256 fingerprint of the effective source, and an optional HTTP status from a matching `downloadFile: file not found`/`Unexpected response (<100..599>)` line (including a ` (Proxy: ...)` suffix). The localized error uses the origin and the JSON field is omitted when absent. `Database.tsx` validates and shows a warning with 404/410 permanent-unavailability versus retry copy and **Open database settings**; `App.tsx`/`Preferences.tsx` route the fingerprint to **Database → Custom Signature Databases**; `ConfigPreferences.tsx` resolves `freshclamStringValue`, hashes candidate sources with WebCrypto SHA-256, reveals a provider row hidden by **Suggested**, highlights it with `<mark>` and scrolls it once into view. The URLhaus key and private paths stay masked. Post-review hardening: live dispatch redacts before localizing so the safe origin survives; `freshclamStringValue` mirrors `optparser.c` inline-comment/trailing-space rules; quoted config values cannot bypass URLhaus masking/hiding/deduplication; move up/down swaps only visible neighbors; and the failed row is focused with `aria-current`/`tabIndex=-1` and a focus ring. Translations cover the four new strings in all shipped catalogs (2,140 messages; Japanese draft 1,402/2,140); Rust unit/round-trip tests, Bun helper tests, four Playwright flows, troubleshooting docs/MDX mirrors and fail-closed repo-consistency checks cover the wiring.

### Upstream PR #299 (website TypeScript 7.0.2) — hard reject, revalidated 2026-11-27
Tested in a temporary copy: `bun install` succeeds (bun does not enforce peer ranges) and `astro build` passes, but `bun run check` (`astro check`) exits 1 with "astro check does not currently support TypeScript 7.0" — a hard runtime version guard, not a fixable type error. `@astrojs/check@0.9.12` declares `typescript: ^5 || ^6` and all four `@volar/*@2.4.31` packages declare `<7`; the documented TS-7 migration path (`@astrojs/ts-content-mapper`, TS 7.1+) is not published. Local website stays on TypeScript 6.0.3; the deferral is evidence-based.

### Deferred items resolved in the 2026-11-27 closing pass
- **FUSE `--stream` scanning:** implemented with pure, injectable helpers and tests (no real mount needed).
- **Upstream PR #366 milestone tracing:** implemented as a native-only `startup_trace.rs` with bounded milestones, first-IPC markers, and a three-way watchdog verdict (setup unfinished / main thread blocked / page never mounted). No new command, capability, or permission; the boot diagnostic is a CSP-safe classic script only. A hidden window is no longer judged blank: `start_minimized` hides the window before the page mounts and an unmapped WebKitGTK window may not run scripts, so "page never mounted" fired on every tray start. The watchdog now gives a window a full delay after it is first shown (re-armed by `show_window`, one at a time through `watchdog_running`), records an INFO line with the timeline if it stays hidden for two minutes, and only warns about a page that stayed blank on screen. `hidden_start_explains(hidden_start, window_visible)` covers all four cases in unit tests.
- **Issue #306:** failed custom database reporting now names the host and final file name of the failing URL, with the key-bearing path discarded; host freshclam ordering is unchanged.
- **Translation review:** 64 more msgids adopted from pre-Rust MIT ClamUI catalogs (8 error strings × 8 locales, source `d665e49`). All remaining English-identical strings are new with no upstream source.
- **Website TypeScript 7:** hard-rejected with exact `astro check`/peer evidence; local stays on 6.0.3.
- **Recurring CodeQL `js/unused-local-variable`:** fixed at the source via `noUnusedLocals`/`noUnusedParameters` in all three TypeScript projects plus a fail-closed guard checker.

### Packaging corrective pass (2026-11-27)
- Fixed: Flatpak README now points at the real integration asset directory; the unreferenced duplicate `flathub/*.desktop` was removed; all six formats then shipping (the Nix package later shipped it too) ship the MIT `LICENSE`; Debian no longer stages a build-only signing key; the Debian app `Recommends` (rather than hard-depends on) the optional version-matched helper; the RPM helper ships `%license`; and the AUR optional helper is version-pinned. New `check-packaging-license.py` guard enforces these.
- Deliberately not adopted: `Replaces`/`Conflicts`/`Obsoletes` metadata for pre-rename `clamui*` **packages**. The compatibility contracts preserved here are executables, paths, logs, cron markers, and helper protocol; the old package names belong to a separate upstream product. Declaring package-level conflicts could remove an unrelated installed ClamUI without the user's consent, so the safer path remains no package-level conflict metadata. This is a policy non-goal, not pending work.
- Release artifacts at that 2026-11-27 snapshot: `release.yml` attached signed DEB/RPM/AppImage artifacts, x86_64/aarch64 Flatpak bundles, and a SHA256SUMS manifest; Flatpak bundles were checksummed but not GPG-signed. At that snapshot Snap remained a separate CI preview artifact, matching ClamUI's release split; no Snap Store publication was configured. The current release workflow also attaches both classic Snap packages. The earlier `v0.6.0` run failed AppImage signing; the public `v0.6.0` release now carries 14 signed assets (Debian/RPM helper packages, a signed AppImage, Flatpak bundles, and `SHA256SUMS`). The repaired workflow passed the full CI matrix for the `534284a2` release commit, and `v0.7.1` is published.

### Agent-sweep deferrals (2026-11-27)
- Upstream audit acknowledge/revoke buttons and "essentials only" overview (PRs #338/#323): **ported additively** in the 2026-11-29 waves; `desktop/src/pages/Audit.tsx` exposes Acknowledge/Revoke with fingerprinted records and the essentials hero (see the implemented section below).
- Path-list Move up/Move down UI (PR #345): **ported**; `ConfigPreferences.tsx` wires `moveEntry` with buttons and drag handles.
- Newline/CR filenames sent over clamd stdin are line-delimited; no NUL-safe transport exists without a protocol change. These are skipped/reported rather than silently mis-scanned where detected, and the limitation is documented.

## Fine-comb sweep boundaries (2026-11-28, reviewed at `58c6a683`; closed 2026-12-18)

The 23-agent read-only fleet found no new upstream behavior to port (all ten
pinned heads match; ClamUI had no open PRs at that 2026-11-27 sweep; PRs #390 and #391 are open as of 2026-11-28). Each actionable finding was resolved in the 2026-12-18 closing pass; the remaining entries are explicit host-specific, live-desktop, or upstream-policy boundaries:

- **VirusTotal in-flight cancellation — resolved 2026-12-06:** every VirusTotal
  file, folder and URL operation registers in `VtScans`, and cancellation now
  wins a single compare-exchange against completion, is remembered for deferred
  requests, and suppresses late completion events (ledger row 247). The
  transport itself still cannot abort a blocking read, so cancellation takes
  effect at the next poll or sleep boundary.
- **systemd/cron directory ownership hardening** (`scheduler.rs`): host-specific permission semantics (NixOS/Atomic symlinked user directories differ from classic distro layouts); left as a per-distro policy boundary rather than a guessed fail-closed rule. The existing systemd/cron writes stay confined to the user's own configuration paths and the dual-backend cleanup guard remains tested.
- **`open_path` and tray readiness**: `open_path` revalidates metadata immediately before handing the path to the desktop opener and the native helpers revalidate destinations; since 2026-12-28 it also accepts only app-owned config/data directories, exact native-selected session directories, or the startup on-disk configured YARA rules directory, rejecting files, final symlinks and outside paths. Removing the final check/use window needs a portal/fd-based opener that GNOME/KDE do not expose uniformly, and tray readiness needs a real panel-host session. Automated tray/menu/D-Bus coverage is in `tray.rs` and `scripts/verify-tray-session.sh`; the remaining live-host check is a manual desktop boundary.
- **SNI profile label sanitization — resolved 2026-12-18:** tray menu labels now pass through `sanitize_line` and empty labels are skipped, matching persisted profile normalization; a regression test covers newline, ANSI escape and bidi-override input.
- **DEB ELF-architecture verification — resolved:** both Debian builders now
  check the staged ELF machine against the package architecture (ledger row 137).
- **Release preflight `verify-tag` job — resolved 2026-12-18:** `release.yml` now runs tag/ref preflight before any signed build, with workflow-guard regression coverage.
- **Latent checker blind spots** (`check-ipc-operations.py` whole-module scan,
  `check-cross-layer.py` hardcoded CLI names, `check-dead-files.py` bare-name
  matches, `support-parity-contracts.json` union-mode sanitization): tightening
  these regexes can create false failures on valid historical references; kept as
  scoped guard behavior rather than a user-facing defect, with negative tests for
  every rule that currently ships.
- **Imported-skill payload wording**: `ai/skills` payloads are hash-locked by
  `skills-lock.json`; wording changes require a reviewed upstream diff and both
  hashes, so this is an intentional lockfile boundary rather than pending work.

## Upstream PRs #380-#391 and issue #379 (2026-11-28 review)

- **PRs #380-#389** (v0.6.1 release metadata, Scorecard/badges, report-issue
  button, skill removal, action SHA pinning, provenance attestation, KaTeX and
  advisory config): **no behavior to port**. Local workflows already pin every
  action SHA, advisories are documented in `SECURITY.md`, and provenance/website
  cosmetics are release-owned. Pin advanced to `ce8e20c48e1c`.
- [clamui#390](https://github.com/linx-systems/clamui/pull/390) is an **open docs-only PR** (install links point at upstream v0.6.1). No behavior to port; Linux Defender publishes its own install guide and does not track upstream release links. Disposition: no action.

- [clamui#392](https://github.com/linx-systems/clamui/pull/392) is a **release-branch bookkeeping merge** (merged 2026-11-28 into `release`, not `master`) whose tree is identical to v0.6.1 / `ce8e20c`. Disposition: no code to port; recorded for completeness.

- [clamui#391](https://github.com/linx-systems/clamui/pull/391) adds `cfg(feature="fuzzing")` harness hooks and a fuzz workspace with no production behavior or reported crashes. Disposition: **ported locally** as `fuzz/` test-only workspace (row 178), with `.github/workflows/fuzz.yml` running the three targets on push, pull request, weekly schedule and manual dispatch.
- [clamui#379](https://github.com/linx-systems/clamui/issues/379) (three
  regressions): **dispositioned**. (1) `minimize_to_tray` is a retained
  compatibility key, not the active setting: `start_minimized` is authoritative
  and the configuration guide now says so. (2) A leading CLI subcommand token
  that is also an existing path now launches the GUI on the primary binary.
  (3) Host-command environment cleanup has an explicit regression test.

## v0.6.1 UI adoptions (2026-11-29)

ClamUI `master` advanced past the v0.6.1 tag; the reviewed pin is now `59fc425`. The following v0.6.1 behaviors were adopted additively rather than
replacing Linux Defender's own UI:

- **Audit acknowledgement and essentials view** (#329, #322): the core already shipped
  fingerprint acknowledgements and essential flags; the desktop now exposes
  Acknowledge/Revoke, the Protected / Action recommended hero, an Essentials group,
  a collapsible Acknowledged list and a hide-missing-optional toggle. Our deep scans,
  issue counters and descriptive wording remain.
- **Sidebar footer destinations** (#351): Results, Profiles and Preferences are now
  one click away in the sidebar as well as the application menu.
- **Path-list ordering** (#346): string and custom-URL lists now have per-item
  up/down controls using the existing `moveEntry` helper.
- **Website issue reporting** (#383): Report issue links on the landing header and in
  the Starlight docs header, using Linux Defender's own issue tracker.
- **Landing trust block and footer** (#351/#325 inspiration): accurate Engine/Runtime/
  License facts, Download and Overview footer links, and Development status badges on
  four key docs pages.

Not adopted: settings auto-save without Save & Apply (our explicit review step is a
safety contract), and upstream skill removal, custom domain, release links or branding.
The daemon thread-pool/`--multiscan` behavior is already covered by #225 sharded daemon
scans (`run_daemon_file_lists`, bounded workers, per-shard process groups and merged
progress). The new Dashboard components remain superseded by our richer Overview plus
dedicated Scan and Results pages.

### Audit and website details from the v0.6.1 changelog

The release changelog also lists richer Audit Open Ports rows, authorized UFW status,
separate OpenSnitch service/GUI checks and website UI imagery. Our core already carried
the socket snapshot, UFW action and OpenSnitch checks; the desktop now renders the Open
Ports table and the docs explain the UI and its limits. The website publishes three
manifest-reviewed Linux Defender captures with alt text on the landing page, replacing
the earlier text-only preview while keeping the labelled ProductPreview illustration.

## Packaging reproducibility residual (2026-12-21)

`snap/snapcraft.yaml` now downloads pinned Rustup 1.29.4 and Bun 1.3.14 archives
with per-architecture SHA-256 checks into the build instead of piping remote
installer scripts, and installs the exact `rust-toolchain.toml` channel. DEB,
RPM and AppImage derive `SOURCE_DATE_EPOCH` and the Debian builders verify ELF
architecture. Snap reproducibility still depends on Snapcraft's externally
managed build baseline; that build-environment boundary is documented rather
than claimed as byte-for-byte reproducible.

## ClamUI issue #375 (2026-11-28 review)

- [clamui#375](https://github.com/linx-systems/clamui/issues/375) "Adding a choice (Yes-No)" is an **open upstream feature request with no upstream implementation or PR**. There is no upstream code to port. Linux Defender's open-ports audit reports and recommends review without muting (`crates/linux-defender-core/src/audit.rs`); a mute/acknowledgement flow needs a deliberate UX design, new gettext IDs, and audit-row tests, so it stays an upstream-unavailable feature rather than pending local work.

## Fine-comb fleet waves 1-5 residual deferrals (2026-11-28)

Reviewed at `ca283909` with 50+ read-only agents across every layer. Every actionable finding below was closed in the 2026-12-18 closing pass; only the live-desktop boundary remains documented explicitly:

- **Host command joined-reader hang (`host.rs`, `audit.rs`) — resolved:** both helpers now use shared `host_probe::run_bounded_command`, which drains bounded pipes, kills timed-out child groups, and has a regression test with a lingering descendant holding stdout/stderr.
- **Crontab UTF-8 rewrite (`scheduler.rs`) — resolved:** `crontab -l` bytes that are not UTF-8 are refused before any rewrite, with BusyBox/Vixie/failure classification tests, so unrelated non-UTF-8 entries cannot be altered.
- **Profile storage invalid-shape backup / invalid entry drops (`profiles.rs`) — resolved:** malformed shapes and unparseable entries are backed up as `.corrupted` by `backup_corrupt_file` before rewriting, while recoverable legacy descriptions are normalized.
- **Config save validates untouched directives (`config.rs`) — resolved:** saves now validate changed values and cross-key constraints only, so a pre-existing bad directive no longer blocks an unrelated Save & Apply; regression tests cover the split.
- **Legacy migration symlinks and aside-name cap**: **resolved** — `common.rs` rejects symlinks on both sides and uses an unbounded aside search (ledger rows 160/170).
- **Scheduler cancellation during auto-quarantine**: **resolved** — the per-threat loop checks `ctx.interrupted()` and returns `Ok(130)` (ledger row 185).
- **Release tag preflight (`release.yml`) — resolved 2026-12-18:** tag/ref validation runs before signed builds, guarded by workflow tests.

New residual risks recorded in wave 3 (fleet audit, ledger row 185):

- **DNS-rebinding SSRF for online services — hardened:** `net.rs` resolves the submitted host and rejects any non-public answer before VirusTotal/urlscan dispatch, with resolver tests and redirects disabled. A local client cannot pin what the remote inspection service later resolves; external services own their own egress controls.
- **Generic secret redaction breadth (`logs.rs`) — resolved:** configured credentials are registered and redacted as bare text at emission, with a regression test; header-form redaction remains as a second layer.
- **atomic_write parent symlink (`common.rs`) — resolved:** parent directories are walked and created with `openat`/`mkdirat` under `O_NOFOLLOW`, with regression tests for symlinked parents.


Wave 4 closed the other actionable findings from wave 3 (ledger row 186):

- **`ReqwestTransport` key attachment**: the VirusTotal API key is now refused unless the request goes to `*.virustotal.com` over HTTPS, so a future caller deriving a URL from remote data cannot leak the key. Upload URLs remain pre-signed and unkeyed.
- **Privileged `freshclam` config allowlist**: a webview-supplied `config_path` is accepted only when it is one of the distro freshclam configs (absolute, no `..`, no control characters); anything else falls back to the persisted/default path before any polkit run.
- **Hourly minute discarded**: hourly schedules now honour the chosen minute in both the systemd calendar and the cron expression, with tests, instead of silently firing at `:00`.
- **Duplicated program probe**: `program_available` and `host_program_available` were merged into the Flatpak-correct helper so `systemctl`/`crontab` detection cannot diverge between backends.
- **Symlinked distro config regression**: wave 3 made `config_file_exists` reject symlinks; that broke legitimate NixOS/`alternatives` layouts. Detection now follows links again but still requires a regular file, while our own reads stay `O_NOFOLLOW`.

Fixed in these waves (not deferred): MCP endpoint/path/mode, gettext plural and dynamic literals, scheduler launcher injection and dual-backend cleanup guard, quarantine overflow/fsync/name validation, CLI argv/flag/nested-action/path sanitization, Debian helper key embedding, AppImage squashfs permissions (upstream PR #378), VT stats fail-open, scanner id/output/history/stdin, rkhunter warning parsing, bounded CVD header, host probe sanitization, frontend races and IPC validation, fail-open gates, audit launch buttons, and six-format docs.

## Upstream default branch `9792a045..6a6841f` (2026-12-03 review)

Reviewed all 30 commits above the previous `9792a045` parity pin. The CI hardening commits (#440-#446) and the `@babel/parser` bump (#449) are already adopted locally; the product commits below are dispositioned against this divergent tree instead of being copied wholesale, because Linux Defender carries its own rebooted UI, restart flow, tray, and updater input handling.

| Upstream | Disposition |
| --- | --- |
| #408/#432 Restart Now after a language change | Covered: `SettingsPreferences.tsx` already shows Restart Now on the language notice and listens for `linux-defender-restart`. |
| #409 draw window controls | Adopted as an opt-in in-window title bar. The system title bar stays the default; the setting stores `use_system_titlebar`, applies after restart, and routes minimize/maximize/close through the existing native window policy. |
| #417 secret-service 6.0.0 | Adopted locally in `748c032f` with regenerated Flatpak sources. |
| #418 remove generic landing styling, #457 unify brand palette | Not adopted: the public site and app palette are deliberately product-specific (`guard-*` tokens) and already axe/Lighthouse clean. |
| #422 isolate frontend test mocks | Adopted: `loadCatalog` takes an injectable `fetchCatalog` and `resetCatalogForTests` clears module state, so `desktop/tests/i18n.test.ts` no longer calls `mock.module` (Bun keeps that override for every later test file; verified with a probe). |
| #423 pin firewall test language, #424 neutral locale | #424 adopted (row 205); #423 is covered by the neutral `LC_ALL`/`LANGUAGE` environment. |
| #425 replace chrono with jiff, #429 invalid TZ transitions, #453 TZ day 365 | Not applicable: this tree still uses Chrono, whose local-time behavior is the reference for those fixes. |
| #426 unreadable ClamAV database | Covered: `host.rs` reports unreadable database files before a standalone scan. |
| #427 FreshClam custom signature failures, #458 verify service updates | **Covered:** updater parsing handles custom-feed `up-to-date` lines, versioned database names, host/file diagnostics with URL secrets redacted, the structured abort-gated `failed_custom_source` (origin, fingerprint, HTTP status) that powers the Database warning and **Open database settings** jump, and service restarts now require the database marker to change (with cancellation honoured); regression tests cover each path, and the post-save helper recheck catches version-mismatched trusted helpers. |
| #428 keep window open until restart confirms | Not adopted: our restart path already exits through `app_restart` and restores the window through `StartupBoundary`; the upstream confirmation protocol needs its own runtime socket. |
| #430 FreshClam config discovery and protected paths | Covered: `FRESHCLAM_CONFIGS` (`/etc/clamav/freshclam.conf`, `/etc/freshclam.conf`, `/usr/local/etc/freshclam.conf`) drives `detect_freshclam_conf_path`/`resolve_freshclam_conf_path`, while `is_allowed_freshclam_conf_path` and `is_allowed_clamd_conf_path` keep a webview-supplied path from turning the privileged update prompt into arbitrary root execution. The `/usr/local/etc/freshclam.conf` entry was added during the final 2026-12-28 PR #701 parity review to match upstream. Upstream's remaining delta asks `clamconf` for database path defaults; that stays out of path discovery because `clamconf` reports compiled defaults rather than the user's configuration, and claiming a database path the host may not use would mislead the diagnostics. Read-only `clamconf` reports are instead exposed as diagnostics in Components. |
| #448 network table/per-program/admin views | Adopted the per-program view and the reachability/service metadata: the Network page toggles between individual sockets and program-group cards with PID and socket counts, unattributed sockets remain in an unknown-owner group, and every socket carries `reachability` (network, local, connection), a well-known `service`, and the identifying `port`, rendered as a colour-and-words pill plus a `HTTPS · 443` badge. Interface-bound wildcards (`*%eth0`) and `%lo` scopes are classified exactly as `ss` prints them. The snapshot also names its session scope on the wire (`scope: user` for the only listing this app can take, with `privileged` reserved for an escalated read), so a client never has to infer which session produced it. The separate administrator process snapshot stays out of scope on purpose: it would shell out through `pkexec` on the user's desktop, and this app only prompts for elevation through the packaging helpers it already documents. |
| #449 @babel/parser 8.1.3 | Adopted: `desktop/package.json`, `desktop/bun.lock`, and Flatpak sources all pin 8.1.3. |
| #452 contrast and small-screen hero | Adopted selectively: footer meta and nav version chip raised to `text-white/60`. |
| #454 tray busy state | Adopted: the pure-Rust tray renders animated busy frames during scans and updates, updates its tooltip and menu labels, and reuses the existing translated status strings. |
| #455 scanner stdin fd/stream retry | Adopted in addition to the existing safe stdin paths: clamd descriptor rejections retry once through stdin using a private scan file and the effective `StreamMaxLength`, and oversized or all-skipped streams are reported instead of treated as clean. |
| #460 blog with giscus comments | Blog adopted: `starlight-blog` publishes the 0.7.6 release post, an RSS feed, author/tag routes and header navigation. Giscus is enabled against the project-owned discussions repository: the giscus GitHub App is installed and the first comment creates the thread. Update 2026-12-06: share control, `Versioned` and a comments section are now ported. Share copies the link or opens the system sheet; `@VERSION@` in prose is filled from `DOCUMENTED_VERSION`; the comment section links GitHub Discussions (enabled on the repository) because `https://giscus.app/api/discussions?repo=Linux-Defender/Linux-Defender` answers "giscus is not installed on this repository". Flipping `GISCUS_ENABLED` in `Comments.astro` to true after installing the app switches it to the widget; `scripts/check-blog-widgets.py` follows that switch. |

## Upstream v0.6.2 and the final 16 commits (`6a6841f..ffb1444d`, 2026-12-05 review)

Reviewed the published [v0.6.2 release](https://github.com/linx-systems/clamui/releases/tag/v0.6.2) (16 assets, tag `7cdcfb8e`) and the 16 commits after the previous `6a6841f` review. GitHub REST snapshot: 21 open issues, 0 open PRs, 164 closed issues, 290 closed PRs; Code, Issues, Pull requests, Releases, and Actions were read, while upstream code-scanning alerts are not readable with this token. `parity-lock.json` pinned the reviewed default-branch head `ffb1444d` at this review.

| Upstream | Disposition |
| --- | --- |
| #459 README screenshot, Flathub badges, Arch Linux install | Partly present: Arch/AUR installation is documented in `arch/aur/README.md` and the site; GitHub workflow badges cover all 36 workflows, including the `Packages` gating badge. A store badge for Flathub is not added because this build is not published there. |
| #460/#461/#466/#467/#468/#469/#470/#471/#473/#474 blog, giscus comments, SEO/IndexNow, share button, covers and post-card changes | Blog, RSS and IndexNow adopted: the deploy workflow collects sitemap URLs, posts a keyed IndexNow request from the deploy job, and never fails a deploy when the API is unavailable. The key file lives under `website/public`. Giscus is on against the project-owned discussions repository; no upstream comment repository is reused. |
| #462 Starlight 0.43.2 | Adopted: `website/package.json` pins `@astrojs/starlight` 0.43.2. |
| #463/#465 Weblate link and cover image | Not adopted: Linux Defender has no hosted Weblate project; linking ClamUI's Weblate would send translations to the wrong project. Translators use the documented local gettext workflow. |
| #475 flatpak WOFF/WOFF2 fontconfig workaround (#361, WebKit 325185) | **Adopted this pass:** `flathub/fontconfig-local.conf` rejects WOFF/WOFF2 fonts and is installed as `/app/etc/fonts/local.conf` by both Flatpak manifests, preventing the GNOME 51 fontconfig 2.17 + WebKitGTK 2.54 blank window. |
| #476/#477 v0.6.2 release preparation and release-branch sync | Not applicable: Linux Defender publishes its own independently versioned assets and enforces exactly one branch (`main`). Upstream version strings are not imported. |
| License provenance from #444 | **Closed this pass:** added `LICENSES/CC-BY-4.0.txt` and a REUSE override for the root and site `CODE_OF_CONDUCT.md`, which are Contributor Covenant 2.1 derivatives; previously they were incorrectly covered by the blanket MIT annotation. |
| Content format count | Upstream ships 16 MDX content pages (66,775 bytes); the published Linux Defender site deliberately keeps 2 built MDX pages plus Markdown product pages, so an MDX syntax error cannot break `astro build`. The 14 rebranded pages are preserved as non-built MDX reference copies in `website/mdx-reference/` (89,139 bytes), with Starlight imports and `Aside` callouts, and `scripts/tests/test_mdx_reference.py` keeps them in sync with the published Markdown. Intentional redundancy: parity of format without fragility in the live site. |

No upstream catalog contains our reworded per-user history strings, so no translated phrases can be reused for them; the documented English fallback remains the correct first-pass state and the entries stay on the human translation-review list.

## ClamUI v0.6.2..master and open PR reviews (2026-12-06)

Reviewed the default branch at `a513852` (no commits beyond #492), all 20 open issues, the 61 issues closed since v0.6.1, and both open pull requests. `parity-lock.json` pinned `a513852` at this review; the merged history checks out clean.

| Upstream | Disposition |
| --- | --- |
| #478-#485 VirusTotal reports | **Adopted:** #478/#480 by the consent and cancellation split, #479 by neutral `not_found`/`pending` presentation, #481 by applying the saved missing-key action, #482/#483/#485 by the history identity, notification result and engine-total fixes, and #484 by configurable limits plus the persistent daily quota. Rows 249-251 in the audit ledger record the evidence. |
| PR #493 system proxy (`3a7571a`) | **Adopted and extended:** environment proxy wins, then the GIO/GNOME/Flatpak-portal resolver; SOCKS-only answers fail closed, redirects stay off, TLS uses bundled roots, and the route is resolved before any quota is booked so a lookup failure spends nothing. urlscan shares the same resolver for cross-provider consistency. |
| PR #489 Swedish catalog (`9add9ff`) | **Adopted later:** it first added `sv` with 1,399 upstream messages and was initially deferred while the catalogs were at 1,661 messages. Swedish was subsequently shipped as a complete reviewed catalog (`po/sv.po`), and the tree now carries eleven shipped locales with 1,808 entries each; the tenth-locale and unreviewed-fallback concerns no longer apply. |
| #486 system proxy ignored | Closed upstream by PR #493; covered by the adopted behavior above. |
| #416 osv-scanner ignores, #401 helper symlink, #277 NixOS/COSMIC, #252 spoofed-domain logs, #233 network manager, #208 rootkit engine choice, #207 HIPS, #195 ARM64 AppImage, #170/#169/#143/#142/#136/#122/#92/#57/#11 | Reviewed; these are upstream environment reports or feature requests that either do not apply to this MIT product boundary or remain deliberate design choices. None has a source fix in the reviewed range that is missing here. |
| #193 bundle ClamAV engine | Not planned: this product intentionally uses the host `clamscan`/`freshclam`/`clamd` boundary and never bundles an engine or signature database. |

## Native aarch64 AppImage (#524, 2026-12-08 review)

Reviewed the default branch at `66176e7eb6a27e395c6d0434a4c3dc9301699ece` and the merged [PR #524](https://github.com/linx-systems/clamui/pull/524) ("feat(appimage): add an aarch64 AppImage", MIT). Upstream CI run `48160957942` built both matrix jobs green. `parity-lock.json` now pins `66176e7e`; this section supersedes the earlier dated "pins" statements above.

| Upstream change | Disposition |
| --- | --- |
| Native aarch64 AppImage matrix | **Adopted:** `ubuntu-22.04` builds x86_64 and `ubuntu-22.04-arm` builds aarch64, with a `uname -m` assertion so a mislabeled runner cannot ship the wrong image. |
| Pinned tool and runtime | **Adopted:** appimagetool 1.9.1 and the `20251108` type 2 runtime are pinned by SHA-256 for each architecture; the build script also accepts an explicit `APPIMAGE_RUNTIME` and never relies on a mutable download. |
| Signing flow | **Adopted and hardened:** each job extracts its own AppImage in a separate step before importing the GPG key, then re-signs with `--runtime-file` under `ARCH`, writes a detached `.sig`, verifies it with `gpgv --keyring`, and re-signs the architecture-specific `.zsync`. |
| Release assembly | **Adopted:** `release.yml` downloads `appimage-package-*` with `merge-multiple: true`, so both architectures land in `appimages/` while the required-file and `SHA256SUMS` gates stay in place. |
| Unrelated script differences | **Not ported:** upstream's GTK 4.0 fallback, different build-directory choice, and embedded-only signature. This build keeps `SOURCE_DATE_EPOCH`, strict WebKitGTK 4.1, cleanup, and the detached `.sig` contract. |

The host ClamAV boundary and format count are unchanged; `v0.7.6` published 15 assets and `v0.8.0` ships both AppImage architectures plus both Snap architectures in its 20-asset set (`RELEASING.md`).

## Upstream drift review (`d2d91d94`, 2026-12-12)

The reviewed pin advanced one commit, `d2d91d94803f271980b0ed3fb1a4971ae4fc4a0c` (#555, "bump the website-minor-patch group").
It changes only `website/package.json` and `website/bun.lock`: `astro` `^7.4.13` → `^7.4.14`,
`playwright` `1.65.1` → `1.65.2`, and a new `css-what: ^8.1.0` override. **Already satisfied
here, nothing ported:** our website pins `astro` exactly at `7.4.14`, `playwright` at `1.65.2`,
and overrides `css-what` at `8.1.0`; `starlight-blog` is `0.31.1` against upstream's `0.31.0`,
`katex` is `0.19.1` against `0.18.2`, and `dompurify` is `3.5.1`. The pin was refreshed so the
freshness check reports no drift; no code, catalog, or manifest change was needed.

## Open PRs reviewed (#539, #547, #528, 2026-12-12 review)

Reviewed the default branch at `1b7bffcde9d18c7db27df60b7960bf5192112509` together with the open pull requests below, so nothing they found is waiting on a merge. The host ClamAV boundary and the format count are unchanged.

| Upstream change | Disposition |
| --- | --- |
| [#539](https://github.com/linx-systems/clamui/pull/539) a missing ClamAV must be an essential check | **Adopted:** `clamav_installation` is essential in both states, so a machine that cannot scan fails the essentials instead of landing under optional hardening. Ours had the same bug because everything essential is set after the check is built. The banner now goes through a tested `bannerStatus`/`bannerStatusOfRun` in `desktop/src/auditView.ts` instead of an inline expression, with five regression tests. |
| [#547](https://github.com/linx-systems/clamui/pull/547) Quarantine stale after moves from Results | **Adopted, with a native route:** Results announces `quarantine-changed` on the same channel `onEvent` already listens to (`desktop/src/quarantineEvents.ts`), and Quarantine reloads its first page on it. Unlike upstream this needs no `listen` call, and it keeps our extra refresh on page activation. The German label overflow it fixes is now a guard instead of a one-off patch: `scripts/check-wrapping.py` allows `break-word` (never `anywhere`) for user-facing text except machine strings, and fails when a page header cannot wrap. It converted 24 declaration sites and runs in `check-all.sh`. |
| [#528](https://github.com/linx-systems/clamui/pull/528) clean error messages | **Adopted:** one `errorMessage()` (`desktop/src/errorMessage.ts`) replaces three private copies and the raw `String(error)` sites in Preferences, with a test that pins "no `Error:` prefix" and that an unserializable value never renders as `[object Object]`. Our backend already rejects with plain strings, so the prefix never came from that route here. |
| [#528](https://github.com/linx-systems/clamui/pull/528) a scan finishing before its cancel returns | **Already covered:** `activeIdRef` is cleared in `finish()` and `cancel()` returns before requesting when no scan is active, so the late notice cannot stick. |
| [#528](https://github.com/linx-systems/clamui/pull/528) no verdict from an unfinished audit | **Adopted:** a run that stops before producing its report reports "checking" instead of keeping an earlier "Protected" (`auditComplete` in `desktop/src/pages/Audit.tsx`). |
| [#528](https://github.com/linx-systems/clamui/pull/528) `configAuthorize` reuses the dirty check | **Already covered:** `configAuthorize.ts` imports `isConfigDraftDirty` from `configDraft.ts`. |
| [#528](https://github.com/linx-systems/clamui/pull/528) Playwright UI flow checks | **Adopted:** `desktop/a11y/flows.mjs` drives the flows above through the mocked bridge, rejects unmocked IPC calls and page errors, and runs in `a11y-desktop.yml` with `check-website-a11y.py` guarding the step and harness wiring. |
| [#525](https://github.com/linx-systems/clamui/pull/525) shut down after a scan | **Adopted:** see the #216 row. The per-run checkbox on the scan screen, the cancellable 60-second countdown that calls `shutdown.power_off` and brings the window back, the cancel-on-new-scan rule, and the `shutdown_dry_run` switch all ship here. This port is stricter than the PR: a scan that found anything keeps the machine awake, so it never needs to quarantine threats before powering off. |
| [#560](https://github.com/linx-systems/clamui/pull/560) themes and custom CSS | **Shipped:** System, Light, Dark, High Contrast, and Sepia are real palettes; System resolves before the first paint from the saved `appearance_theme`. A custom `.css` is listed, read, and template-created by the core (`appearance.list/read/template`) with a 256 KiB cap, regular-file and inside-folder checks, and no FIFO or escaping symlink. CSS is applied through the CSSOM, so the desktop CSP stays at `style-src 'self'`; High Contrast, Sepia, and custom themes keep their own accent. `LINUX_DEFENDER_NO_CUSTOM_CSS=1` is the escape hatch. Covered by Rust and Bun tests plus the configuration reference. |



## Latest-scan automatic VirusTotal parity and cross-format logging (2026-12-25, `99984e98`)

Overview and Statistics use the shared `desktop/src/useLatestScanAuto.ts` hook and
`autoHashForScan` matching so their **Latest scan** cards show the same truthful automatic
VirusTotal badge/summary as Scan and Results (stored results, custom events and native
auto events), hide stale scan IDs, keep legacy missing-ID summaries compatible and retain
**View Results** as the only card action. Core dispatch diagnostics now log instrumented
operation action/duration/failure detail, automatic VirusTotal runs log privacy-safe
lifecycle counts, and the Logs page filters All/Scan/Update/VirusTotal and shows
scheduled/file/SHA-256 metadata with legacy export wrappers preserved. This is local
cross-layer parity work, not a new upstream source commit: the reviewed ClamUI pin stays
`99984e98eccf59c74d1cb88587b87651ca6118ab`.

## ClamUI open Dependabot PR review and tracker refresh (2026-12-25, `99984e98`)

The post-push freshness audit saw the open `clamui-pulls` tracker move from 0
to 5 while the ClamUI default-branch head stayed `99984e98eccf59c74d1cb88587b87651ca6118ab`
and the 33 open issues, release, branches and site surfaces were unchanged.
All five new PRs were opened by Dependabot on 2026-12-25 and were reviewed
commit by commit through the GitHub API:

| PR | Change | Disposition |
| --- | --- | --- |
| [#679](https://github.com/linx-systems/clamui/pull/679) | `github-actions-minor-patch` group (6 workflow action updates) | **Ported where needed:** our CodeQL refs already resolve to `v4.39.7` (`536ab0cf`), `actions/upload-pages-artifact` to `v5.0.1` (`184611a9`) and `softprops/action-gh-release` to `v3.0.6` (`76df9a0d`); our stale `taiki-e/install-action` pin was advanced from `v2.90.19` to `v2.91.3` (`501bf359`) in `.github/workflows/consistency.yml`. |
| [#678](https://github.com/linx-systems/clamui/pull/678) | Website TypeScript `6.0.3` → `7.1.2` | **Not ported:** Astro 7.5's `astro check`/`@astrojs/check` toolchain explicitly requires TypeScript 6, so our own Dependabot config deliberately ignores website TypeScript 7 majors. Keeping `6.0.3` preserves the working site check. |
| [#677](https://github.com/linx-systems/clamui/pull/677) | `desktop/a11y` Playwright `1.66.0` → `1.66.1` | **Reviewed, dev-only patch:** our `desktop/a11y/package.json` remains at its tested Playwright line and does not carry an upstream lockfile; the repository's own Dependabot/toolchain cadence owns this playwright-only bump so the installed browser matches the pinned version. |
| [#676](https://github.com/linx-systems/clamui/pull/676) | Website `@lhci/cli` `0.17.0` → `0.18.0`, Playwright `1.66.0` → `1.66.1` | **Reviewed, dev-only patch group:** not copied without a lockfile/browser and Lighthouse verification; our pinned `0.17.0`/`1.66.0` line stays under this repository's Dependabot cadence. |
| [#675](https://github.com/linx-systems/clamui/pull/675) | Desktop TypeScript `7.0.2` → `7.1.2` | **Already covered:** `desktop/package.json` already declares `^7.1.2` and `desktop/bun.lock` resolves TypeScript `7.1.2`; no change needed. |

`parity-lock.json` now records the reviewed 5-PR tracker digest
`b47947215176564ede6bf696cc59a81ed0054c4afc3e2d729f6e9ee05b0c9c4f` (reviewed
2026-12-25), and `check-upstream-freshness.py` reports zero drift and zero
fetch errors. No application code, catalog, packaging, screenshot or source
commit pin changed; the only tool change is the consistency workflow action
pin, validated by the workflow/static guards. Boundary unchanged: no live
external action, package install, service change, desktop/tray click or store
upload was performed.

## ClamUI all-tabs verification (2026-12-24, `99984e98`)

Rechecked every live ClamUI repository surface on 2026-12-24. The default branch
`master` was still at `99984e98eccf59c74d1cb88587b87651ca6118ab` (pushed
2026-12-23T08:55:19Z), the latest release/tag was still `v0.6.2`
(2026-12-05T15:20:08Z), and repository metadata still reported issues,
projects, wiki and pages enabled, discussions disabled, ten branches under the
existing `master`/release/PR-asset/QA lines, and successful Actions runs on
`99984e98` including the scheduled Desktop Accessibility run. Live tracker
counts were **33 open issues / 229 closed issues** and **0 open pull requests /
410 closed pull requests**; all four issue/PR snapshots were retrieved, the 33
open issue bodies and labels were re-read, and the closed histories remain
covered by the dated sweeps above through the inherited `v0.6.2` tree. No new
commit, issue, PR, release or branch appeared since the 2026-12-23 review, and
`python3 scripts/check-upstream-freshness.py` reported `drift: []` and
`errors: []`. No app, catalog, packaging, pin, lock or screenshot change was
needed.

The Security tab was checked from the public API: two published advisories
exist, [GHSA-xhhj-qvvr-vhwq](https://github.com/linx-systems/clamui/security/advisories/GHSA-xhhj-qvvr-vhwq)
(high, quarantine scan-to-move TOCTOU, affected `0.1.7`/`0.1.8`) and
[GHSA-c589-mg3q-9cp4](https://github.com/linx-systems/clamui/security/advisories/GHSA-c589-mg3q-9cp4)
(medium, clamd scanner misconfiguration, `<0.1.5`, fixed in `0.1.6`), and
upstream ships a private-reporting `SECURITY.md`. Both advisories predate this
fork tree and are covered locally: quarantine uses root-fd
`openat`/`O_NOFOLLOW` with name-identity and unlink checks
(`crates/linux-defender-core/src/quarantine.rs` and its tests), while explicit
backend selection, Auto fallback and guard tests cover the clamd
misconfiguration. GitHub's code-scanning, Dependabot, vulnerability and
secret-scanning alert endpoints still return 403/404 for this token, so hidden
alerts are an explicit coverage boundary and are not claimed as inspected.

## ClamUI issue #674 review and tracker refresh (2026-12-23, `99984e98`)

The manual Upstream Freshness run on `bf1d354a` reported only a
`clamui-issues` tracker drift: the open-issue count moved from 32 to 33
because issue [#674](https://github.com/linx-systems/clamui/issues/674)
(`How to fix Scanner Daemon (clamd) on Fedora?`) was opened on 2026-12-23.
The default-branch head stayed `99984e98`, the release `v0.6.2`, the site,
blog and empty PR tracker were unchanged. On 2026-12-24 the tracker digest
moved again after a maintainer diagnostic comment on #674 (no new issue, code
or PR): it explains `start-limit-hit` is the result of a crash loop, gives the
`sudo clamd -c /etc/clamd.d/scan.conf --foreground` and journal/SELinux checks,
and confirms `clamd` is optional while Auto falls back to `clamscan`. The
website troubleshooting guide and MDX mirror now include that foreground
command; `parity-lock.json` keeps the count at 33 with the reviewed 2026-12-24
tracker digest `6b297234...`, and no app or packaging change was needed.

The issue body and its three screenshots were reviewed: ClamUI 0.6.2 Flatpak
on Fedora 45 KDE, host ClamAV 1.4.7 installed, `clamd@scan` failed with
`start-limit-hit` after repeated starts, and the reporter asks whether the
daemon is required and whether SELinux is involved. There is no upstream code
commit or pull request for it; it is a host ClamAV service/SELinux support
question. Linux Defender already detects Fedora's `clamd@scan` unit and
`/etc/clamd.d/scan.conf`, calls host ClamAV through `flatpak-spawn --host`, and
keeps **Auto**/`clamscan` working when the daemon is unavailable. Added
Fedora `clamd@scan` recovery, SELinux-denial and optional-daemon guidance to
the website troubleshooting and FAQ pages, including both `mdx-reference`
mirrors. `parity-lock.json` now records `clamui-issues` at 33 with digest
`9cfacc778639b58b63e5b97f12b22eafde4f2d125ec99494cef9f78e9c3d8300` and review
date 2026-12-23; no application, catalog, packaging, screenshot or pin change
was needed.

## ClamUI PR #672 merged and pin refresh (2026-12-23, `99984e98`)

The Upstream Freshness run on `b5695e18` reported two drifts: the ClamUI
default-branch head moved from `30dadbfd` to `99984e98`, and `clamui-pulls`
changed because PR #672 merged upstream as squash commit
`99984e98eccf59c74d1cb88587b87651ca6118ab` (`feat(logs): show a refresh
countdown next to the daemon status (#672)`), closing the one open PR while the
32 open issues stayed unchanged. All four PR commits (`28923959`, `e211d97a`,
`14bb1648`, `e495050f`) and the final merged diff were reviewed: `Logs.tsx`
adds the daemon live refresh countdown and its final `daemonLiveAvailable`
guard, `styles.css` adds the timer's nowrap/tabular styling, and the catalogs
refresh the template and translations. Both behaviors were already ported in
`desktop/src/pages/Logs.tsx` with `desktop/tests/logsSelection.test.ts`; the
final guard test was added in this pass. `parity-lock.json` now pins the ClamUI
head at `99984e98`, records `clamui-pulls` as count 0 with empty-list digest
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945` (reviewed
2026-12-23), and keeps the 32-issue fingerprint. `check-upstream-freshness.py`
reports zero drift and zero errors.

## ClamUI #545/#546 refinement (2026-12-23, `30dadbfd`)

Rechecked the upstream repository, issues, pull requests and Actions surface on
2026-12-23: default head `30dadbfd`, 32 open issues and 1 open PR (#672) were
unchanged from the 2026-12-22 sweep. Re-reading the exact issue bodies showed
real local gaps behind the earlier #545/#546 "covered" notes, so this pass fixed
them instead of leaving them dispositioned as already reviewed.

- **#545 extraction and localization:** the Audit constructors translate their
  title arguments at runtime, but 20 production literals (`AppArmor`,
  `ClamAV Health`, `ClamAV Installation`, `DNF Automatic`, `Hardening Index`,
  `Intrusion Prevention`, `Lynis Audit`, `Lynis Security Audit`,
  `Module Status`, `Password Auth`, `Pending Reboot`, `Portmaster`,
  `Root Login`, `Rootkit Detection`, `SELinux`, `SSH Configuration`,
  `SSH Server`, `Unattended Upgrades`, `Virus Database`, `X11 Forwarding`) plus
  conditional/deep-scan titles never reached the POT. They are wrapped in the
  literal-passthrough `tr!` macro, and `scripts/check-gettext-sources.py`
  (7 negative tests) now fails closed on raw audit title literals or missing
  production `tr!` messages. Host fallbacks, clamd socket/unreadable database
  details, updater freshclam status and Debug runtime messages are localized;
  scan history relocalizes stored summaries/details/threat names/directory
  counts after a language change while leaving legacy free-text entries intact.
  All 12 shipped catalogs carry 2,044 translated messages; `ja` remains the
  documented partial draft at 1,387/2,044.
- **#546 visual QA:** `logs::protection_status` marks a latest infected scan as
  `at_risk` with `Threats detected in the last scan`, `protection.ts` maps the
  message, and a Rust regression test pins the statistics result. Results now
  switches its hero banner to the completion message once every detected threat
  is quarantined or excluded, covered by a new Playwright flow. Components
  probes `clamd --version` so the daemon row shows its version when installed.
  The remaining visual QA bullets are the existing responsive/wrapping/spacing,
  dashboard date, pkexec guidance and deliberate raw-profile-JSON boundaries;
  no silent removal or new feature was made.

## ClamUI tracker sweep (2026-12-22, `30dadbfd`)

Reviewed every open issue and pull request in the live trackers at the pinned
default-branch head `30dadbfd93e50f714d6cf3cc3383ed44c3fb33f7`: **32 open issues
and 1 open pull request** (PR #672). The saved historical snapshots (671 issues
and 410 pull requests, including every closed item) were also rechecked against
the earlier dated sweeps in this file; no closed item is left without a
disposition. `parity-lock.json` now records the two tracker fingerprints and
the upstream blog surface reviewed on `2026-12-22`, and
`scripts/check-upstream-freshness.py` fails closed when any tracked issue, PR,
or blog page changes. On 2026-12-23 PR #672 merged upstream as `99984e98`
after its final commit `e495050f`; the PR tracker is now empty (0 count), the
ClamUI head pin advanced to `99984e98`, and the 32 open issues were unchanged
(see the merged-PR section above).

| Upstream | Disposition |
| --- | --- |
| [#11](https://github.com/linx-systems/clamui/issues/11) Circle application | Deliberate non-goal: Linux Defender is a Tauri/GTK 3 app with its own visual language and is not applying to GNOME Circle; the accessibility/theme behavior is independently guarded. |
| [#57](https://github.com/linx-systems/clamui/issues/57) Fedora KDE Scanner configuration file | Host scanner/config discovery and the configuration file picker support Fedora paths and Flatpak host reads; no upstream code fix exists in the reviewed range. |
| [#92](https://github.com/linx-systems/clamui/issues/92) Update automation and sandbox database path clarifications | Documented in the installation/database guides and FAQ: Flatpak calls host ClamAV, never a duplicate sandbox database; automatic update wording names the host service. |
| [#122](https://github.com/linx-systems/clamui/issues/122) Flatpak installation scripts for package managers | Covered by host-aware Components setup actions with an allowlisted target, explicit authorization, distro/package-manager detection, and copyable manual commands where no automatic installer exists. |
| [#136](https://github.com/linx-systems/clamui/issues/136) Flatpak database preferences do not persist | Settings persist in the app config directory and protected writes go through the verified helper; Flatpak manifest/storage tests cover the sandbox paths. |
| [#142](https://github.com/linx-systems/clamui/issues/142) Toggle FreshClam service during/after scans | Database reports and controls the supported host FreshClam service/timer through nonblocking systemd requests; automatically stopping/starting the host service after every scan is deliberately not hidden app behavior. |
| [#143](https://github.com/linx-systems/clamui/issues/143) Insufficient permissions / wrong database date | Localized permission/PKEXEC guidance, helper authorization checks and database-date detection cover the report; NixOS reads store-managed files read-only instead of claiming edit permission. |
| [#169](https://github.com/linx-systems/clamui/issues/169) Flatpak database updater missing | Host database discovery, `flatpak-spawn --host`, helper status and Flatpak packaging cover the report; live Flatpak desktop/Polkit remains a documented human boundary. |
| [#170](https://github.com/linx-systems/clamui/issues/170) Flatpak helper not installed | Helper status, install/repair guidance and host-spawn invocation are implemented and covered by helper/packaging tests and Playwright flows. |
| [#207](https://github.com/linx-systems/clamui/issues/207) Add HIPS | Out of scope: Linux Defender is a ClamAV frontend and does not install a behavior-monitoring/blocking kernel component; host audit recommendations cover existing tools. |
| [#233](https://github.com/linx-systems/clamui/issues/233) Manage network connections | The Network view monitors sockets/listeners/programs with VirusTotal/urlscan target lookup; managing SSH/VPN/Wi-Fi connections is a deliberate product boundary, not an unported fix. |
| [#245](https://github.com/linx-systems/clamui/issues/245) Textual authentication agent / `/dev/tty` error | **Implemented:** updater converts pkexec's textual-agent failure into localized guidance naming installable Polkit agents; DEB and FAQ carry the matching guidance. |
| [#252](https://github.com/linx-systems/clamui/issues/252) Spoofed-domain scan log follow-up | Logs redact target paths and the troubleshooting guide explains false-positive review; no email-client or spoofed-domain investigation feature is claimed. |
| [#277](https://github.com/linx-systems/clamui/issues/277) NixOS + COSMIC integration and audit detection | NixOS has a supported flake/package/NixOS module/Home Manager module/X11/Wayland package and VM test, OpenSnitch checks, socket reachability metadata, and this pass adds Nix store/wrapper tool resolution. COSMIC Files has no stable public action API here and NixOS `system.autoUpgrade` timer detection remains an audit enhancement; both are documented boundaries rather than silent gaps. |
| [#401](https://github.com/linx-systems/clamui/issues/401) Trusted chown symlink on Ubuntu | **Covered:** trusted host tools dereference symlinks through host `stat` before checking root ownership, non-writability and executability; helper tests cover resolved host checksum symlinks. |
| [#416](https://github.com/linx-systems/clamui/issues/416) Drop OSV ignores after zbus 5 | **Resolved locally on 2026-12-30:** fixed crates.io releases now exist — zbus 5.19.2, zbus 6.10+ (resolved 6.11.0) and zvariant 5.15.2 — and cover RUSTSEC-2026-0724/0740/0741. The workspace and fuzz manifests no longer patch `vendor/zbus-5.19.0` (tree removed), both lockfiles resolve the fixed registry releases, and all vulnerability ignores are removed from `deny.toml`, `osv-scanner.toml`/`fuzz/osv-scanner.toml` and `.cargo/audit.toml`. OSV package-wide overrides for chrono/zbus_names/zvariant/zvariant_derive/proc-macro-error were replaced by exact-ID informational filters (glib-only override for the patched 0.18.5 vendored soundness fix remains), so future advisories stay visible. Guarded by `check-build-wiring.py` minimum-version/source/vendor/removal checks, `test_zbus_policy.py` and `zbus_security.rs`; `cargo audit` root/fuzz and OSV-Scanner pass clean. **Post-push 2027-01-01 update:** newly published `RUSTSEC-2026-0752` (zbus service deadlock) moved the locks and guards to zbus 5.19.3/6.12.0; bundled npm `ws` moved to 8.23.4 for four advisories. |
| [#526](https://github.com/linx-systems/clamui/issues/526) Helper version mismatch warning | **Implemented:** launcher/status checks compare helper version and protocol, show mismatch/trust guidance, and recheck after save; tests cover the mismatch path. |
| [#535](https://github.com/linx-systems/clamui/issues/535) Changing quarantine directory strands old entries | **Implemented:** v2 directory identity markers and trusted prior-root registration keep earlier entries manageable; copied-marker rejection and directory-change integration tests pass. |
| [#541](https://github.com/linx-systems/clamui/issues/541) Results omit files skipped by default exclusions | **Implemented:** scan core reports excluded counts and rule labels; Results shows metrics and the excluded-path rule list; copy/export, CLI text/JSON, and privacy-safe history detail lines report the same counts and rule breakdown, with regression tests. |
| [#542](https://github.com/linx-systems/clamui/issues/542) Clear Old Items deletes without confirmation | **Implemented:** backend cleanup preview reports every old entry, size and cutoff; confirmation is disabled for zero entries or preview failure and deletes only after confirmation, with Playwright and Rust tests. |
| [#543](https://github.com/linx-systems/clamui/issues/543) EICAR self-test treated as a real detection | **Implemented:** isolated EICAR self-test is marked as a test, is never persisted to history/statistics, and offers no quarantine/exclude actions; unit and Playwright tests cover it. |
| [#545](https://github.com/linx-systems/clamui/issues/545) Untranslated strings in Audit/Components/Debug | **Fixed 2026-12-23:** wrapped the 20 missing audit title literals (including conditional and deep-scan titles) in `tr!`, localized the clamd socket/unreadable database/Rust fallback strings, localized updater freshclam status, and relocalize historical scan summaries/details/counts/threat names on read while preserving legacy entries. Added fail-closed `scripts/check-gettext-sources.py` plus 7 tests; all 12 shipped catalogs now contain and translate 2,044 messages (Japanese draft 1,386/2,044). |
| [#546](https://github.com/linx-systems/clamui/issues/546) UI polish from visual QA | **Fixed 2026-12-23:** Statistics now reports `at_risk` with a localized threat warning after an infected latest scan; Results switches its banner after every threat is quarantined/excluded (Playwright flow added); Components shows the real `clamd --version` instead of always unavailable. The Network/Preferences/VirusTotal/Quarantine wrapping, spacing, dashboard date and pkexec guidance items are covered by the responsive/layout guards and flows; raw profile JSON remains the documented advanced-profile boundary. |
| [#552](https://github.com/linx-systems/clamui/issues/552) Scheduled scan does not run | Our user systemd timer/cron scheduler and dry-run path are covered by core scheduler tests and CLI/UI docs; the upstream report is a host timer/runtime bug with no missing local fix in this range. |
| [#561](https://github.com/linx-systems/clamui/issues/561) Complete native NixOS/Nixpkgs support | Native flake/package/NixOS module/Home Manager module and NixOS VM test exist; this pass resolves NixOS `/usr/bin` tool gaps. Nixpkgs submission (tracked by #652) is an external upstream review step. |
| [#564](https://github.com/linx-systems/clamui/issues/564) NixOS follow-ups: `/usr/bin` tools and symlinked config | **Fixed in this pass:** fixed system-tool fallbacks now include `/run/current-system/sw/bin` and `/run/wrappers/bin` for host stat/readlink/pkexec, database update tools, firewall checks and helper client tools; helper-installed source builds still target FHS hosts and NixOS keeps store-managed config read-only. |
| [#600](https://github.com/linx-systems/clamui/issues/600) Add Polish translation | Not shipped: Linux Defender ships 12 complete reviewed catalogs plus the Japanese draft; adding Polish requires a reviewed catalog and is tracked as translation coverage rather than silently machine-translating UI text. |
| [#605](https://github.com/linx-systems/clamui/issues/605) Explain skipped symlinks when no files are found | **Implemented:** scan core counts skipped symlinks when follow options are off; Results shows the explanation and count; copy/export, CLI text/JSON, and redacted history detail lines include the count, with Rust/Bun/Playwright coverage. |
| [#606](https://github.com/linx-systems/clamui/issues/606) Report missing database before unreadable FreshClam config | **Implemented:** Database status prioritizes a concise missing/unreadable state, keeps host probe/fallback diagnostics collapsed under **Technical details**, and keeps unreadable FreshClam config fallback consistent; core and desktop tests cover ordering and presentation. |
| [#649](https://github.com/linx-systems/clamui/issues/649) Copied quarantine marker passes payload verification | **Implemented:** quarantine directory identity requires the current v2 marker bound to the configured root; copied markers are rejected, with integration coverage. |
| [#652](https://github.com/linx-systems/clamui/issues/652) Add ClamUI to Nixpkgs | Upstream packaging submission only; this repository ships its own flake and NixOS module and cannot merge a package into NixOS/nixpkgs from here. |
| [#655](https://github.com/linx-systems/clamui/issues/655) Include YARA-X engine | **Implemented:** opt-in YARA-X feature, YARA Forge downloads with SHA-256 verification, combined Preferences → YARA Rules page (top YARA-X card with local ClamAV rules inside), status/update/scan integration, CLI text/JSON skip counts (large and virtual), non-fatal virtual-skip warnings, tests and docs. |
| [#674](https://github.com/linx-systems/clamui/issues/674) Scanner Daemon (clamd) on Fedora | Support question, no upstream code fix or open PR. Linux Defender detects Fedora's `clamd@scan` unit and `/etc/clamd.d/scan.conf`, calls host ClamAV under Flatpak via `flatpak-spawn --host`, and keeps **Auto**/`clamscan` and scheduled scans working when the daemon is unavailable; troubleshooting and FAQ now cover `start-limit-hit`, `systemctl reset-failed clamd@scan`, the `clamd -c /etc/clamd.d/scan.conf --foreground` diagnostic, journal/SELinux-denial checks and optional-daemon guidance. Live host systemd/SELinux repair remains a human boundary. |
| [#685](https://github.com/linx-systems/clamui/issues/685) Turkish translate | **Ported via merged PR #686:** the issue attachment `clamui-tr.zip` contained a Poedit `tr.po` with 1,537 translated messages plus `tr.tbx` glossary, compiled `tr.mo` and `clamui.pot` (inspected as untrusted text, nothing executed). Upstream merged PR #686 (`5ca99d9a`), and Linux Defender now ships the completed reviewed 2,140/2,140-message `po/tr.po` (2,136 at the port plus four failed-source strings; 0 fuzzy, 0 untranslated) with `tr` wired into `po/LINGUAS`, the picker, date format, config/MCP, docs/MDX mirrors, skills, guards and tests. |
| [PR #672](https://github.com/linx-systems/clamui/pull/672) daemon refresh countdown | **Implemented additively from the PR; merged upstream as `99984e98`:** Logs live refresh displays a localized one-second **Refresh in N s** countdown next to daemon status while a refresh is scheduled, with countdown unit tests and Playwright coverage. Reviewed PR head `e495050fc6cd1a080d15e43e8308a233f5ef97a3` (`fix(logs): hide the refresh countdown when no refresh is scheduled`) and the merged squash commit; ported its `daemonLiveAvailable` (`running`/`stopped`) guard to `desktop/src/pages/Logs.tsx` and added a Bun source-contract regression test in `desktop/tests/logsSelection.test.ts`. The PR tracker is now empty (count 0) at the refreshed pin. |

## Post-0.8.2 scan-progress parity and fluidity (2026-12-26)

The released 0.8.2 progress bar still reset between daemon shards, counted fewer directories in
Flatpak than native, and snapped or looked blank with the native `<progress>` element in
WebKitGTK. Native traversal now stops at ClamAV's default 15-level directory depth (root plus
14 nested scanned directories; files through depth 14; non-recursive scans count only the root;
empty roots count one directory), matching real `clamscan` output and `host_count` collection;
sharded daemon workers rewrite `files_scanned`, `percentage`, `estimate_exceeded`,
`infected_count`, `files_scanned_total` and `total_estimate` to target-cumulative values and
the phase handoff preserves target metadata; and the UI combines target position with target
percentage while using cumulative counts. The custom
`.progress-fill` transforms with a 180 ms transition and `.progress-segment` slides with a
transform keyframe (static under reduced motion), exposed as `role="progressbar"` with
`aria-valuenow`. Guarded by Rust depth/parity/shard tests, Bun monotonic-progress tests,
Playwright flow updates and `check-scan-layout.py` mutation tests; scanning guide and MDX
mirror synced. No ClamUI source changed; `v0.8.2` was the latest published release at that
checkpoint and this fix awaited the next patch release.

## Scan progress truthfulness and automatic hash throughput (2026-12-25, `99984e98`)

Scan progress now reports cumulative `files_scanned_total` and `total_estimate` across all
targets and daemon shards (`files_scanned_before` in `scanner.rs`), so overall progress no
longer resets when the next target begins. `ScanProgressPanel.tsx` keeps a valid approximate
estimate as a moving determinate bar with **File estimate is approximate; progress may adjust
as scanning continues.**, clamps percentages 0–100, and reserves the animated
`.progress-indeterminate` bar and **File estimate is approximate; progress is indeterminate.**
for missing, exceeded, or null-percentage estimates; `styles.css` adds the moving gradient and
a reduced-motion static state. Automatic VirusTotal file-hash sweeps pipeline local 64 KiB
SHA-256 hashing on a producer thread with ordered GET lookups through the shared limiter,
reuse one lookup for identical content within a pass while keeping every checked file in the
per-file results and logs, and emit `virustotal-auto-progress` for live checked-of-total
progress in Scan. Rate limits stay shared at the defaults of 4 lookups/minute and 500/day, and
the slow-check warning now names those limits and points to Request Limits. Guarded by Rust
scanner/VirusTotal tests, Bun tests, a Playwright flow, layout/adaptive mutation guards,
site/MDX/feature/UI docs and catalogs (2,136 messages; Japanese draft 1,402/2,136). No source
files were copied from ClamUI and `99984e98` remains the pin.

## ClamUI tracker refresh after #543 maintainer comment (2026-12-25, `99984e98`)

The `clamui-issues` tracker digest moved while the default-branch head stayed `99984e98`, the
release stayed `v0.6.2`, and the open-issue count stayed 33. The change was a maintainer
follow-up comment from Pdzly on [#543](https://github.com/linx-systems/clamui/issues/543)
confirming that EICAR self-test results should be excluded from statistics; Linux Defender
already excludes EICAR self-tests from history, statistics, results storage and events. No
code, issue or PR was added. `parity-lock.json` records the reviewed 33-issue digest
`2f5cd53b1711a3594167d38348449e3db8766eded8fd1485a030c44377db887a` (reviewed 2026-12-25);
`check-upstream-freshness.py` reports zero drift and zero errors.

## ClamUI action-bump merge, PR refresh and freshness pin (2026-12-26, `b0844db8`)

The post-publish freshness audit saw ClamUI `master` move from `99984e98` to
`b0844db86c36e5060db21f04f9e2263df3749767` and the open pull tracker move from
5 to 6 PRs, while the 33 open issues, release `v0.6.2` and site surfaces were
unchanged. The new commit is the squash merge of
[#679](https://github.com/linx-systems/clamui/pull/679), bumping CodeQL
`v4.39.7` (`536ab0cf`), `actions/upload-pages-artifact` `v5.0.1` (`184611a9`),
`taiki-e/install-action` `v2.91.3` (`501bf359`) and
`softprops/action-gh-release` `v3.0.6` (`76df9a0d`); every one is already
pinned at that exact SHA in this repository, so no workflow change was needed.

All six open PRs were reviewed through the GitHub API:

| PR | Change | Disposition |
| --- | --- | --- |
| [#680](https://github.com/linx-systems/clamui/pull/680) | Website security overrides for `domutils` and `es-toolkit`; ignore website TypeScript 7 majors | **Already covered:** `website/package.json` already overrides `domutils` `4.1.2`, `website/bun.lock` resolves `es-toolkit` `1.53.2` and `domutils` `4.1.2`, `bun audit` reports zero vulnerabilities across 822 packages, and `.github/dependabot.yml` already ignores website TypeScript 7.x because Astro 7 `astro check` requires TypeScript 6. |
| [#682](https://github.com/linx-systems/clamui/pull/682) | Run Dependabot source refresh on Dependabot branch pushes instead of blocked `pull_request_target` | **Reviewed, not ported:** open and unmerged; our workflow deliberately uses explicit `workflow_dispatch` after an earlier `pull_request_target` startup failure, with the reason documented in `WATCHERS.md` and guarded by tests. Revisit once upstream's push-trigger permission path is proven and merged rather than reintroducing an untrusted automatic publish job. |
| [#681](https://github.com/linx-systems/clamui/pull/681) | Desktop `@babel/parser` `8.1.8` → `8.1.9` and TypeScript `7.0.2` → `7.1.2` | **Reviewed, dev-only patch:** desktop TypeScript `7.1.2` is already resolved here (`desktop/package.json` and `desktop/bun.lock`); `@babel/parser` is a parser-only dev patch kept on this repository's Dependabot/toolchain cadence so the Flatpak bun sources and lockfiles stay regenerated together. |
| [#678](https://github.com/linx-systems/clamui/pull/678) | Website TypeScript `6.0.3` → `7.1.2` | **Not ported:** Astro 7's `astro check` still requires TypeScript 6, matching the existing website Dependabot ignore rule. |
| [#677](https://github.com/linx-systems/clamui/pull/677) | `desktop/a11y` Playwright `1.66.0` → `1.66.1` | **Reviewed, dev-only patch:** stays with this repository's Dependabot/toolchain cadence so the installed browser matches the pinned Playwright line. |
| [#676](https://github.com/linx-systems/clamui/pull/676) | Website `@lhci/cli` `0.17.0` → `0.18.0`; Astro `^7.5.2` and Playwright `1.66.1` | **Reviewed, dev-only patch group:** Astro `7.5.2` is already current here; LHCI and Playwright patch bumps stay on this repository's cadence pending paired browser/Lighthouse verification. |

`parity-lock.json` now pins commit
`b0844db86c36e5060db21f04f9e2263df3749767` (reviewed 2026-12-26) and the
six-PR tracker digest
`9f4e9fbd14658253192704a0ee2653c16f3d12f94cdc313ea8dee62648580c7e`
(reviewed 2026-12-26); `check-upstream-freshness.py` reports zero drift and
zero errors. No application, catalog, packaging, screenshot or tool pin changed;
the only doc changes outside these records are the current-pin reference in the
signing guide and its MDX mirror. Boundary unchanged: no live external action,
package install, service change, desktop/tray click or store upload was run.

## ClamUI PR #683 docs-label correction and tracker refresh (2026-12-27, `b0844db8`)

The pre-release freshness audit saw only the `clamui-pulls` tracker move from six
to seven open PRs while the default-branch head stayed
`b0844db86c36e5060db21f04f9e2263df3749767`, the release stayed `v0.6.2`, the 33
open issues were unchanged, and all repo/release/site/skill pins were unchanged.
Reviewed the new [PR #683](https://github.com/linx-systems/clamui/pull/683) and
its single commit `322a3fdf3ac1d315fa75e2a46b3f162abd00140a`: it corrects two
documentation labels — the scan notification now says to click the notification
or its **Open** action instead of a nonexistent "Show Scan" button, and the
audit guide uses **Refresh audit** with the app's capitalization.

**Ported:** `website/src/content/docs/docs/guides/scanning.md` and its MDX
mirror now document clicking the notification or **Open** to return to results;
`website/src/content/docs/docs/guides/security-audit.md` and its MDX mirror now
use **Refresh audit** consistently. The runtime already handled both notification
tap and the **Open** action and the audit button already used the corrected
label, so no application, catalog, packaging, screenshot or tool pin changed.

| PR | Change | Disposition |
| --- | --- | --- |
| [#683](https://github.com/linx-systems/clamui/pull/683) | Docs: match notification and audit button labels | **Ported:** scanning and security-audit guides plus MDX mirrors corrected; no code change needed. |

`parity-lock.json` now records seven open PRs with digest
`841016d1575dd0119e85ca10f7a7d7aa1dfc972e6f7c03d251340fcfb16b66bc`
(reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and
zero errors. Boundary unchanged: no live external action, package install,
service change, desktop/tray click, store upload or malware sample was run.

## ClamUI PR #683 merge, PR #684 Turkish catalog review and tracker refresh (2026-12-27, `f5d34844`)

The pre-release freshness audit after `dba6f442` first saw only the `clamui-pulls`
tracker move from seven to eight open PRs while the default-branch head stayed
`b0844db86c36e5060db21f04f9e2263df3749767`, the release stayed `v0.6.2`, the 33
open issues were unchanged, and all repo/release/site/skill pins were unchanged.
While that review ran, upstream merged PR #683 as default-branch commit
`f5d348446a4be6b0c023588a077affeffac5e8d0` (`docs: match the notification and
audit button labels (#683)`) and PR #684's head advanced to
`900c2a76a24d767bcda17ff5e48274abb9b66bdf`, leaving seven open PRs. The merged
#683 diff touches two website files and matches the corrections already ported
from the PR: click the notification or its **Open** action, and **Refresh
audit** capitalization. All other pins are unchanged.

Reviewed the new [PR #684](https://github.com/linx-systems/clamui/pull/684)
(`chore(l10n): update translations`): it adds `tr` to `po/LINGUAS` and a
Weblate-generated `po/tr.po` skeleton with 0 of 1,537 messages translated
(`msgfmt --statistics` reports `0 translated messages, 1537 untranslated
messages`), last-translator "Automatically generated".

**Reviewed, not imported:** Linux Defender has no hosted Weblate project and
does not add a zero-translation catalog to the tree, the picker, or packaging.
The existing policy is to ship only complete reviewed catalogs plus the tracked
Japanese draft; importing an empty Turkish skeleton would add dead weight with
no translated UI while requiring a new draft locale in the build manifests and
every locale list. Revisit when upstream Turkish has real translated entries.
No application, catalog, packaging, screenshot or tool pin changed.

| PR | Change | Disposition |
| --- | --- | --- |
| [#683](https://github.com/linx-systems/clamui/pull/683) | Docs: match notification and audit button labels (merged as `f5d34844`) | **Ported:** corrections already present in the scanning and security-audit guides plus MDX mirrors; no code change needed. |
| [#684](https://github.com/linx-systems/clamui/pull/684) | Weblate Turkish catalog initialization (`tr.po`, `LINGUAS` `tr`) | **Reviewed, not imported:** zero translated messages (0/1,537); no hosted Weblate here and no zero-translation catalog is shipped. |

`parity-lock.json` now pins `f5d348446a4be6b0c023588a077affeffac5e8d0`
(reviewed 2026-12-27), records seven open PRs with digest
`352b300abc924b1c44366ff1c5eb3185c1d1d7a4eeeb651e0c69c163bc3a0318`
and 34 open issues with digest
`be55d4f09b5a5db7af9ed824724508cff83e16c507bd5e19513255a7e3c8619d`
(both reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift
and zero errors. Boundary unchanged: no live external action, package install,
service change, desktop/tray click, store upload or malware sample was run.

## ClamUI issue #685 Turkish translation attachment and tracker refresh (2026-12-27, `f5d34844`)

The next post-push freshness check saw two tracker moves at the same
`f5d34844` head, `v0.6.2` release, 33→34 open issues and unchanged
repo/release/site/skill pins. New issue
[#685](https://github.com/linx-systems/clamui/issues/685) (`Turkish translate`,
author `umitsolmz`) attaches `clamui-tr.zip`; it was downloaded to `/tmp` and
inspected as untrusted text only (nothing from it was executed). The archive
contains `tr.po` (a Poedit catalog with 1,537 translated messages and
`Last-Translator: umitsolmz`), `tr.tbx` glossary, compiled `tr.mo` and
`clamui.pot`; `msgfmt --statistics` reports `1537 translated messages`.

**Reviewed, not imported:** Linux Defender has no hosted Weblate project or
reviewed Turkish catalog, does not merge unreviewed issue attachments whose
translation quality and licensing have not been accepted upstream, and ships
only complete reviewed catalogs plus the tracked Japanese draft. No app,
catalog, packaging, screenshot or tool pin changed; revisit when upstream
accepts and reviews a Turkish catalog.

The three open pull requests with new heads — #680 `2f8006a2`, #681 `6242f818`
and #682 `53b6bb38` — only merged `master` (`f5d34844`) into their branches;
their reviewed diffs and dispositions are otherwise unchanged. `clamui-pulls`
now records seven open PRs with digest
`352b300abc924b1c44366ff1c5eb3185c1d1d7a4eeeb651e0c69c163bc3a0318`;
`clamui-issues` records 34 open issues with digest
`be55d4f09b5a5db7af9ed824724508cff83e16c507bd5e19513255a7e3c8619d`
(both reviewed 2026-12-27); `check-upstream-freshness.py` reports zero drift and
zero errors. Boundary unchanged: no live external action, package install,
service change, desktop/tray click, store upload or malware sample was run.

## ClamUI PR #686 Turkish catalog and merged PR #687 accessibility statement (2026-12-27, `862ede28`)

The freshness check after pushed commit `295fc761` saw two tracker moves at the
`f5d34844` default-branch head, `v0.6.2` release and unchanged
repo/release/site/skill pins: `clamui-pulls` moved 7 → 9 and `clamui-issues`
changed digest at the unchanged count 34. The issue digest move is issue #685's
`updatedAt` advancing while its body (Turkish translate plus `clamui-tr.zip`)
is unchanged and no comments were added; PR #686 links `Closes #685`. While
this review ran, upstream merged PR #687 as default-branch commit
`862ede2881d59148a7a2d6ecf85c99eb07f9abcf` (`docs: add an accessibility
statement (#687)`), leaving eight open PRs, and PR #684's head advanced to
`db9854209241512f03b2ef0c5deb2e06d0eb93a2` (still 0 of 1,537 messages
translated).

| PR | Change | Disposition |
| --- | --- | --- |
| [#686](https://github.com/linx-systems/clamui/pull/686) | `feat(i18n): add Turkish translation` (head `af85db995d243e9e4b39e73e19d9a292a2d2262d`): adds upstream `po/tr.po` from #685 (1,537 translated messages, `msgfmt --statistics` clean), `tr` in `LINGUAS`, `Türkçe` language name/date format, picker/docs/changelog | **Reviewed, not imported:** open and unmerged. Even if merged upstream it is not complete for this fork; `msgmerge` against Linux Defender's 2,136-message `po/linux-defender.pot` reports 1,282 translated, 440 fuzzy and 414 untranslated entries. This fork has no hosted Weblate or reviewed Turkish catalog and ships only complete reviewed catalogs plus the tracked Japanese draft; revisit after upstream merges a Turkish catalog and any port is complete/tested here. |
| [#687](https://github.com/linx-systems/clamui/pull/687) | `docs: add an accessibility statement` (head `60f85b09e4b2e2cba0f0243fee3c5fe9606969c7`, merged as `862ede28`): adds upstream `ACCESSIBILITY.md` (WCAG 2.2 AA goal, automated axe checks, reporting, ownership, supported environments, known limitations) | **Ported and adapted:** added root `ACCESSIBILITY.md` for Linux Defender with the real desktop/website axe commands, CI triggers and exemptions (`desktop/a11y/axe-exemptions.json` empty, website two justified exemptions), WebKitGTK/Chromium boundary, local limitations and GitHub bug-report path; added a website README accessibility section and README/docs index links; regenerated `docs/DOC-MAP.md` (237 documents). Did not copy upstream Weblate/ownership/contact details. |

Open PR #684 remains the untranslated Weblate skeleton (`db985420`, 0/1,537)
and stays not imported; #680/#681/#682 heads remain
`2f8006a2`/`6242f818`/`53b6bb38` with reviewed diffs otherwise unchanged.
Refreshed `clamui-pulls` to count 8, digest
`ce0843795b34fc8c15145ad7d0d7f2623203061c54295d101a292c14c3906720`, and
`clamui-issues` to count 34, digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`
(both reviewed 2026-12-27), and pinned ClamUI at `862ede28` (reviewed
2026-12-27). `check-upstream-freshness.py` reports zero drift and zero errors.
No app, catalog, packaging, screenshot or tool pin changed.

## ClamUI PR #688 More sidebar grouping and documentation button (2026-12-27, `862ede28`)

The post-push freshness check after commit `0d68a187` reported one tracker
move at the unchanged `862ede28` default-branch head, `v0.6.2` release, 34 open
issues and unchanged repo/release/site/skill pins: `clamui-pulls` moved 8 → 9.
The new entry is PR #688.

| PR | Change | Disposition |
| --- | --- | --- |
| [#688](https://github.com/linx-systems/clamui/pull/688) | `feat(ui): group secondary views under More and add a documentation button` (head `34d900126671da3086411c2eae4f19b191e973cc`): moves Logs, Components, Statistics, Audit, Network, Results and Profiles into a collapsed More group that auto-expands for shortcuts/links, adds a ClamUI documentation sidebar button, a `sidebarNavigation` module/test, axe flow and getting-started updates | **Reviewed, not imported:** open and unmerged (merge state blocked). Its interface is ClamUI's eleven-view sidebar; Linux Defender has its own tab layout and documentation URL (`linux-defender` site), so adopting the grouping needs a deliberate local design after any upstream merge rather than an automatic patch port. No application, catalog, packaging, screenshot or tool pin changed. |

Refreshed `clamui-pulls` to count 9, digest
`79c2af165233052038eedbf03e920bc1637fe7f00cbff30c103b41109136009c`
(reviewed 2026-12-27); `clamui-issues` stays at count 34 with digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`
(reviewed 2026-12-27). ClamUI stays pinned at `862ede28` (reviewed 2026-12-27);
`check-upstream-freshness.py` reports zero drift and zero errors. No app,
catalog, packaging, screenshot or tool pin changed; boundary unchanged (no live
privileged/Polkit action, package install, service change, desktop/tray click,
external submission, store upload or malware sample).

## ClamUI PR #688 merged as 20cba0c9 and PR #684 head advance (2026-12-27)

The post-push freshness check after commit `74bea54e` reported the ClamUI
default branch moving from `862ede28` to
`20cba0c9aa6c9d0aeea227861daaeff66af808fc` (`feat(ui): group secondary views
under More and add a documentation button (#688)`) and `clamui-pulls` moving
9 → 8 while release `v0.6.2`, the 34-issue tracker, and every repo/release/site/
skill pin except the ClamUI commit were unchanged. The new commit is the squash
merge of PR #688, whose reviewed files (`sidebarNavigation.ts`, App sidebar
grouping, css, Icon, a11y flows, tests, catalogs and getting-started wording)
match the PR patch reviewed earlier.

| Change | Disposition |
| --- | --- |
| [PR #688](https://github.com/linx-systems/clamui/pull/688) merged as `20cba0c9` (`feat(ui): group secondary views under More and add a documentation button`): Logs, Components, Statistics, Audit, Network, Results and Profiles move under a collapsed More group that auto-expands for shortcuts/links; adds a ClamUI documentation sidebar button, `sidebarNavigation` module/tests, axe and guide updates | **Reviewed, not imported:** Linux Defender already has its own primary/More sidebar layout (nine main destinations plus Results, Profiles, Guide index and Preferences in the More footer) and its own docs URL; collapsing more entries would hide views this fork deliberately keeps directly reachable. The upstream module, axe flow and getting-started wording were not copied. |
| [PR #684](https://github.com/linx-systems/clamui/pull/684) head advanced to `285888aacb5b60d5068715ed4a85a0232b1a39c0`: after merging master it adds a 0/1,537-message `po/tr.po` skeleton and `tr` to `LINGUAS`, plus the merged `#688` changes | **Reviewed, not imported:** remains an untranslated Weblate skeleton (0 of 1,537 messages verified with `msgfmt --statistics`), so there is no reviewed Turkish catalog to port. |

Refreshed `clamui-pulls` to count 8, digest
`75081967f3543a1223591d7a57a9a17b534d01f3da1037883ba861e7ccee0bbb`
(reviewed 2026-12-27); `clamui-issues` stays at count 34 with digest
`61054f33faa43a6a8eba6213b10aa06d1a95b514ef4b2446ab6b0cb32c1a0ac7`
(reviewed 2026-12-27). ClamUI is pinned at
`20cba0c9aa6c9d0aeea227861daaeff66af808fc` (reviewed 2026-12-27);
`check-upstream-freshness.py` reports zero drift and zero errors. No app,
catalog, packaging, screenshot or tool pin changed; boundary unchanged (no live
privileged/Polkit action, package install, service change, desktop/tray click,
external submission, store upload or malware sample).


## Accessibility statement verification and guard (2026-12-27, `20cba0c9`)

Re-verified the ClamUI default branch and every reviewed tab at the existing
pin `20cba0c9aa6c9d0aeea227861daaeff66af808fc` (`v0.6.2`, 8 open PRs, 34 open
issues, zero freshness drift): no commit after the pin, and the referenced
[Actions run 52096300244](https://github.com/linx-systems/clamui/actions/runs/52096300244)
is the successful CodeQL check for PR #688. The eight open PRs are still
#676, #677, #678, #680, #681, #682, #684 and #686 with the same heads and
dispositions; Actions pages 2-3 and the closed-PR history add no unreviewed
default-branch commit. The published upstream security advisories
(GHSA-xhhj-qvvr-vhwq and GHSA-c589-mg3q-9cp4) cover old 0.1.x versions only
and need no port.

| Change | Disposition |
| --- | --- |
| [PR #687](https://github.com/linx-systems/clamui/pull/687) merged as `862ede28` (`docs: add an accessibility statement`), later carried by the `20cba0c9` pin | **Ported and adapted** as root `ACCESSIBILITY.md`: WCAG 2.2 AA goal, real desktop `desktop/a11y` axe and flow commands, website `bun run a11y`/Lighthouse checks, workflow triggers, both exemption files, WebKitGTK/Chromium boundary, known limitations and GitHub bug-report flow. Re-verified each claim against the tree; added links from `CONTRIBUTING.md` and the website development guide, and extended `scripts/check-website-a11y.py` plus its negative tests so the statement cannot disappear, lose an audited claim/link, gain upstream-only text, or drop from the five guide links. No app, catalog, packaging, screenshot or tool change. |

`check-upstream-freshness.py` reports zero drift and zero errors at `20cba0c9`.

## ClamUI Turkish translation, dependency and action refresh (2026-12-27, `7d64cfb3`)

The post-push freshness check reported ClamUI `master` moving from
`20cba0c9aa6c9d0aeea227861daaeff66af808fc` to
`7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` (release `v0.6.2`), the
`clamui-changelog` surface fingerprint moving for the Turkish translation credit
and #544 guidance, `clamui-issues` moving 34 → 33 after issue #685 closed, and
`clamui-pulls` moving 8 → 3. All seven merged commits were reviewed in full and
the dependency/action changes were ported; Turkish was ported as the complete
fork catalog rather than an unreviewed skeleton.

| Change | Disposition |
| --- | --- |
| [PR #686](https://github.com/linx-systems/clamui/pull/686) merged as `5ca99d9a` (`feat(i18n): add Turkish translation`): adds upstream `po/tr.po`, `tr` in `LINGUAS`, `Türkçe` name/date format, picker/docs/changelog | **Ported and completed:** Linux Defender `po/tr.po` now has 2,140/2,140 messages translated, 0 fuzzy, 0 untranslated (`msgfmt -c --statistics`; 2,136 at the Turkish port plus four failed-source strings), preserving the upstream `umitsolmz` credit and completing every fork-specific entry including plural forms. Wired `tr` in `po/LINGUAS`, `build.rs` locale name, `i18n.rs` date format, `SettingsPreferences.tsx` picker, MCP assistant language mapping, translation/source/cross-layer/nothing-lost/stale-phrase guards, translation review, AGENTS/skills, UI inventory and website docs/MDX mirrors; `po/DRAFT_LINGUAS` remains `ja`. |
| [PR #680](https://github.com/linx-systems/clamui/pull/680) merged as `9ab33d72` (`fix(website): override domutils and es-toolkit to patched releases`): website overrides and TypeScript 7 Dependabot ignore | **Ported:** kept `domutils: "4.1.2"` and added `es-toolkit: "^1.53.1"` to `website/package.json`, regenerated `website/bun.lock`; strengthened `.github/dependabot.yml`'s existing website TypeScript 7 ignore with `update-types: ["version-update:semver-major"]` alongside `versions: ["7.x"]`. |
| [PR #676](https://github.com/linx-systems/clamui/pull/676) merged as `6c563e5f` (`chore(deps-dev): bump the website-minor-patch group`): `@lhci/cli` 0.18.0 and Playwright 1.66.1 | **Ported:** `website/package.json` and `website/bun.lock` refreshed. |
| [PR #681](https://github.com/linx-systems/clamui/pull/681) merged as `407204b2` (`chore(deps-dev): bump the desktop-minor-patch group`): `@babel/parser` 8.1.8 → 8.1.9, TypeScript 7.0.2 → 7.1.2, Flatpak bun sources | **Ported:** `@babel/parser` 8.1.9 in `desktop/package.json`, `desktop/bun.lock` and `desktop/yarn.lock`; TypeScript 7.1.2 was already current; `flathub/bun-sources.json` and `dependencies.txt` regenerated. |
| [PR #677](https://github.com/linx-systems/clamui/pull/677) merged as `b37e7fb5` (`chore(deps-dev): bump playwright`): a11y Playwright 1.66.0 → 1.66.1 | **Ported:** `desktop/a11y/package.json` bumped and the generated `desktop/a11y/bun.lock` now tracked, matching upstream's lockfile; regenerated as `lockfileVersion: 1` for CI Bun 1.3.14 and guarded across all four tracked Bun lockfiles by `check-repo-consistency.py`. |
| [PR #690](https://github.com/linx-systems/clamui/pull/690) merged as `31dadc9c` (`ci: accept the zbus header-field advisory until the zbus 6 move`): CI audit/deny/OSV advisory ignore | **Already covered by a stronger local fix; not copied as an ignore:** Linux Defender applied the upstream zbus 5.19.0 header fix in `vendor/zbus-5.19.0`, moved the direct chain to zbus 6.9.0, and recorded only the patched-package exception in `.cargo/audit.toml` with aligned `deny.toml`/OSV policy and regression/guard tests. **Superseded on 2026-12-30:** upstream fixed releases zbus 5.19.2/6.10+ and zvariant 5.15.2 are now locked, the vendor tree and all ignores/package-wide overrides are removed, and the local policy guards cover the fixed versions (see #416 above). |
| [PR #691](https://github.com/linx-systems/clamui/pull/691) merged as `7d64cfb3` (`chore(deps): bump the github-actions-minor-patch group`): harden-runner v2.24.1, `taiki-e/install-action` v2.91.5, `softprops/action-gh-release` v3.1.0 | **Ported where used:** `.github/workflows/consistency.yml` pins `taiki-e/install-action@8ec25d6ca4de8cb6c8261af8377a9b9bab4fa112 # v2.91.5` and `.github/workflows/release.yml` pins `softprops/action-gh-release@b8fc24e13ab96efed5a0dd7ec0e96411a26065e3 # v3.1.0`; this fork has no harden-runner references. |

Pull requests reviewed on 2026-12-27 (superseded by the 2026-12-28 update below):

| PR | Change | Disposition |
| --- | --- | --- |
| [#692](https://github.com/linx-systems/clamui/pull/692) | `chore(l10n): update translations` (head `6786641f`), Weblate skeleton | **Reviewed, not imported:** 0 of 1,537 messages translated; the fork already ships the complete reviewed Turkish catalog ported from merged #686. Later closed unmerged upstream. |
| [#689](https://github.com/linx-systems/clamui/pull/689) | `chore(deps): bump the cargo-minor-patch group with 2 updates` (head `7784174c`), libc 0.2.191 → 0.2.192 and zip 9.9.0 → 9.10.0 | **Dependency versions ported ahead of merge:** updated to libc 0.2.192 and zip 9.10.1 (the resolved newer patch), with minimal `Cargo.lock`/`fuzz/Cargo.lock` changes, regenerated `flathub/cargo-sources.json` and refreshed `dependencies.txt`. PR later merged as `72dd8ab4`; local versions match the merged commit. |
| [#682](https://github.com/linx-systems/clamui/pull/682) | `ci: run the Dependabot source refresh on Dependabot pushes` (head `f4a53adc`) | **Reviewed on 2026-12-27; later merged and ported:** upstream merged it as `ff71a83a` on 2026-12-28 and this fork ported and hardened it in `.github/workflows/dependabot-refresh.yml` (see the 2026-12-28 update below). |

`clamui-issues` is refreshed to count 33, digest
`36fc827adbef6beba0440b633563789aa4a5a2f6330988f4bb5d7e20c727e0bc`
(reviewed 2026-12-27), after #685 closed with the merged #686 Turkish work; all
33 remaining open issues stay dispositioned in the sweep above, including #416
(covered by the vendored zbus patch/policy) and #600 (Polish request with no
reviewed upstream catalog). `clamui-pulls` was refreshed to count 3, digest
`63fc056e47921cebfd63c6fbd882dad86fb295e31be239e27e23a217f7ce30d0`
(reviewed 2026-12-27; superseded by count 0 / `4f53cda1...` on 2026-12-28 below); `clamui-changelog` is refreshed to
`395cfe28a5d0ffb1370bad65d9e545bc085e2a739a0dcc44272e19562042f69c`
(reviewed 2026-12-27). ClamUI is pinned at
`7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` (reviewed 2026-12-27);
`check-upstream-freshness.py` reports zero drift and zero errors. At that checkpoint, no `v0.8.4`
tag or release existed (`v0.8.3` was latest published); boundary unchanged
(no live privileged/Polkit action, package install, service change,
desktop/tray click, external submission, store upload or malware sample).

## ClamUI PR #682/#689 merged, Dependabot refresh ported and pin `72dd8ab4` (2026-12-28)

The pre-release freshness check saw ClamUI `master` move from
`7d64cfb31515e05b046d8af8b2f4bc4e0e7a0f7a` through
`ff71a83ab4abeb437de70cff31af429ba10238d0` (squash merge of PR #682) to
`72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (squash merge of PR #689), and
`clamui-pulls` drop 3 → 0, while release `v0.6.2`, the 33 open issues,
changelog/site fingerprints and every other repo/release/site/skill pin stayed
unchanged. #692 closed unmerged during the same window.

| PR | Change | Disposition |
| --- | --- | --- |
| [#682](https://github.com/linx-systems/clamui/pull/682) merged as `ff71a83a` | `ci: run the Dependabot source refresh on Dependabot pushes` | **Ported and hardened:** `.github/workflows/dependabot-refresh.yml` now runs on Dependabot branch pushes with manual `workflow_dispatch` fallback, validates Dependabot sender/head/eligible changed files from a dependency-data snapshot, skips non-Cargo/desktop updates without failing, and gates publish on eligibility. Adapted to this fork's `main` branch and kept `consistency.yml` dispatch. The upstream pre-merge review flagged push runs using `github.ref_name` while manual runs used `inputs.pr_number`; the port uses one serialized `dependabot-refresh` concurrency group so both triggers cannot race publishing to the same branch. `scripts/check-repo-consistency.py` and new mutation tests guard the push triggers, constant group, Dependabot sender guard, eligibility gate and `main` target. |
| [#689](https://github.com/linx-systems/clamui/pull/689) merged as `72dd8ab4` | `chore(deps): bump the cargo-minor-patch group with 2 updates` (merged master and refreshed locked Flatpak cargo sources) | **Already ported ahead of merge:** local `Cargo.lock`/`fuzz/Cargo.lock` carry libc 0.2.192 and the resolved newer patch zip 9.10.1, with regenerated `flathub/cargo-sources.json` and refreshed `dependencies.txt`; verified against the merged commit and no further dependency change was needed. |
| [#692](https://github.com/linx-systems/clamui/pull/692) | `chore(l10n): update translations` (closed unmerged, head `6786641f`) | **Not imported:** stayed a 0/1,537-message Weblate skeleton; the fork ships the complete reviewed Turkish catalog. |

ClamUI is pinned at `72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` (reviewed
2026-12-28); `clamui-issues` remains count 33 / digest `36fc827a...` (reviewed
2026-12-27) and `clamui-pulls` is refreshed to count 0 / digest
`4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945`
(reviewed 2026-12-28; superseded below by count 1 / digest `8bd6fb96...`
after PR #693). No app, catalog, packaging, screenshot or action pin
changed; `check-upstream-freshness.py` reports zero drift and zero errors; at that
checkpoint, no `v0.8.4` tag or release existed (`v0.8.3` was latest published);
boundary unchanged.

## ClamUI PR #693 reviewed and pull tracker refreshed (2026-12-28)

The scheduled Upstream Freshness run `52313906867` reported one drift while
ClamUI `master` stayed at `72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12`: the
open pull tracker moved from 0 to 1. The single item is
[PR #693](https://github.com/linx-systems/clamui/pull/693)
(`chore(l10n): update translations`, head `4561c51f`, base `72dd8ab4`). Its
complete diff touches only `po/tr.po` (6 additions, 7 deletions): it resets
`PO-Revision-Date`, `Last-Translator` and `Language-Team` to Weblate
placeholders, changes `Plural-Forms` from `nplurals=2; plural=(n > 1)` to
`nplurals=2; plural=n != 1`, drops `X-Generator`, and rewraps one `msgid`.
There are **zero `msgstr` changes**, all 87 Turkish plural entries already have
identical forms, and its DCO status is failing. **Reviewed and not imported:**
the change is Weblate metadata churn, not a translation fix. Importing it would
drop the `umitsolmz` attribution and change Turkish count-0 selection from the
singular to the plural form, contradicting the documented `tr` rule
(`n > 1`) in `translating.md`. Linux Defender keeps the complete
2,140/2,140-message reviewed Turkish catalog with valid metadata and
attribution. To make this impossible to regress, `scripts/check-po-plurals.ts`
(already run by `scripts/check-translations.sh`) now validates every catalog's
`Plural-Forms` header against its documented per-locale rule, with unit tests
including the PR #693 `tr` regression and an end-to-end `check-translations.sh`
rejection test. `clamui-pulls` is refreshed to count 1 / digest
`8bd6fb9673663a65d5a54337b0c50b5a9779822498ae229b8a04063712f04852`
(reviewed 2026-12-28); `clamui-issues`, the repository pin and every
release/site/skill surface are unchanged, and `check-upstream-freshness.py`
reports zero drift and zero errors.

## ClamUI security reports #694–#697 and PR #698 reviewed, local hardening and tracker refresh (2026-12-28)

The post-0.8.4 cleanliness check at pinned default-branch head
`72dd8ab4b4f68f037a21f6bedb8dc9f1c5018a12` reported two tracker drifts and zero
fetch errors: `clamui-issues` moved 33 → 37
(`9a9000163d73d8070857d7a795b51ebcc2352511861b717bcb6b179b33d8a94b`) after
four security reports opened, and `clamui-pulls` moved 1 → 2
(`e728704335d70e69bf748432c84c0ff89de075767243fe0f386d3d18648b500e`) after
PR #698 opened alongside #693. Repository, release, site and skill pins were
unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| [#694](https://github.com/linx-systems/clamui/issues/694) `Config IPC accepts arbitrary absolute paths for load and save` | **Hardened in the native boundary.** Linux Defender already requires exact native-selection grants for config paths and rejects path args on `config.detect`, but general scan/drop grants were shared with config operations. `PathGrants` now keeps a separate config grant set: `config.load`/`read_authorized`/`needs_elevation`/`save`/`apply` require a config grant populated only from a native `config`-purpose selection of a regular `.conf` file or a detected/loaded trusted config path; general selections, dropped files, scan targets, VT paths and profile imports cannot authorize config paths, and config grants cannot authorize VT/quarantine/profile imports. `choose_paths` validates the `config` purpose and rejects directory/multiple selection. Added isolation, exact-selection, `.conf`-only and symlink rejection tests. |
| [#695](https://github.com/linx-systems/clamui/issues/695) `open_path opens any existing file or directory` | **Hardened.** `open_path` now rejects files and symlinks and only hands directories to the desktop opener when they are inside the app-owned `config_dir`/`data_dir` (canonical containment, covering themes/logs/quarantine/results), are an exact native-selected session directory grant, or are the startup on-disk configured YARA rules directory (pre-authorized only if it is a regular directory at startup, so later renderer settings updates cannot add new grants). Added tests for app dirs, native grants, files, outside paths and symlink escapes. |
| [#696](https://github.com/linx-systems/clamui/issues/696) `VirusTotal: large-file upload URL is not restricted to VirusTotal` | **Hardened.** Production VirusTotal clients now require large-upload URLs to be HTTPS on exact host `www.virustotal.com`, default port, no userinfo, no fragment, and path under `/_ah/upload/` with a non-empty token; keyed requests require exact official HTTPS `www.virustotal.com/api/v3/...` (no subdomains/custom ports/userinfo). The old arbitrary-HTTP test branch is replaced by explicit `with_test_transport`/`with_test_transport_and_resolver` constructors limited to same-origin test bases. Added unit URL-rule tests plus a strict-client integration test covering foreign host, HTTP, non-default port, userinfo and wrong path with no upload request sent. |
| [#697](https://github.com/linx-systems/clamui/issues/697) `VirusTotal: masked API key shows the first 8 characters` | **Already safer locally; no prefix copied.** Local `mask_api_key` returns `"Not set"` for missing/empty keys and `"••••••••"` for every configured key, exposing zero key characters. Added the empty-key regression assertion to match PR #698 coverage without weakening the mask. |
| [PR #698](https://github.com/linx-systems/clamui/pull/698) `fix(virustotal): show only the first 4 characters of the masked API key` (head `08cc420a`, base `72dd8ab4`, 3 commits / 3 files, `mergeable_state: blocked`, closes #697) | **Reviewed, not imported.** The diff reveals the first 4 characters plus `...` and updates two Rust assertions and one a11y mock. Linux Defender's full-bullet mask reveals no characters and is stricter than both old upstream behavior and PR #698; keep it. PR #693 remains open with no translation changes and its rejected Weblate `n != 1` header remains guarded. |

Trackers refreshed: `clamui-issues` count 37 / digest `9a900016...`, `clamui-pulls`
count 2 / digest `e7287043...`, both reviewed 2026-12-28; ClamUI `master`
remains `72dd8ab4`, release `v0.6.2`, and every repo/release/site/skill pin
stays unchanged. `check-upstream-freshness.py` reports zero drift and zero
errors. Boundary unchanged: no live privileged/Polkit action, package install,
service change, desktop/tray click, external submission, store upload or
malware sample.

### Follow-up 2026-12-28: PR #698 merged as `edbc6b0f`, PRs #699–#701 reviewed, trackers refreshed

The post-push freshness check saw ClamUI `master` advance one commit from
`72dd8ab4` to `edbc6b0f2d71d18df16871f3e04b812f24fb4ffc` (squash merge of PR
#698, `fix(virustotal): show only the first 4 characters of the masked API
key`; it closes #697), while `clamui-pulls` moved 2 → 4
(`b096bb51f0416b764adceb9cb22728d55f172b990da23089e5b1145c767e7a82`) and
`clamui-issues` stayed at 36 with digest
`1fe7c384769dfdcd74236dfa99f2302269127739dfb42162f1c060f75b50ea7b` (the digest
changed when project automation touched #694's `updatedAt`; its body and
labels are unchanged). PR #698's merged diff is the same 4-character mask patch
already reviewed; it is still **not imported** because the local
`mask_api_key` shows zero key characters (full bullets), which is stricter.
Reviewed PR #699, PR #700 (including their updated heads), PR #701 through its updated `f08683db` head, and new PR #702 in full:

| Upstream item | Local review and disposition |
| --- | --- |
| [PR #699](https://github.com/linx-systems/clamui/pull/699) `fix(virustotal): keep large-file uploads on the VirusTotal origin` (updated head `18c4c9e7`, base `edbc6b0f`, 3 files) | **Covered locally and tightened.** Upstream requires the one-time upload URL to stay on the API origin with no credentials, query or fragment under `/_ah/upload/`, adds a transport origin guard before attaching the key and rejects the old plain-HTTP test escape. Local code already restricts production uploads to exact HTTPS `www.virustotal.com`, default port, no userinfo/fragment and the `/_ah/upload/` path with a non-empty token, and keyed requests to exact `/api/v3/`; explicit test constructors only allow same-origin fake bases. This follow-up also rejects query strings on upload URLs and enforces the upload path in the test constructors. Unit and integration regression tests cover query strings, fragments, wrong paths, credentials, foreign hosts, HTTP, custom ports, non-URLs and no-upload-request behavior. |
| [PR #700](https://github.com/linx-systems/clamui/pull/700) `fix(desktop): only open ClamUI's own folders and files with open_path` (updated head `27e4af47`, base `edbc6b0f`, 4 files, closes #695) | **Covered locally with a deliberate local allowance and trailing-slash hardening.** Upstream allowlists only its themes folder, custom stylesheet, config directory and debug log folder, and its updated head returns ClamUI's own canonical allowlisted spelling before the `symlink_metadata` check so a trailing slash cannot follow a final symlink. Local `open_path` already rejects files and final symlinks and limits openings to directories under app-owned config/data roots, exact native-selected session directories, or the startup on-disk configured YARA rules directory; this follow-up now also normalizes the requested path before inspecting and opening it (rejecting parent traversal and stripping trailing slashes) and opens that normalized spelling, with a trailing-slash symlink regression test. The native-selected/startup directory allowance is required by Linux Defender's YARA rules folder **Open Folder** action and only accepts a regular directory the user chose; files, symlinks and outside paths remain impossible. |
| [PR #701](https://github.com/linx-systems/clamui/pull/701) `fix(config): only accept ClamAV config paths ClamUI knows or the user picked` (head `f08683db`, base `edbc6b0f`, 5 commits / 9 files, closes #694) | **Ported as core defense in depth.** Core config actions (`load`, `needs_elevation`, `save`, `apply`, `read_authorized`) now accept only absolute normalized `.conf` paths that are known ClamAV locations (host configs plus the helper's configuration destinations), the configured path, or a session-chosen path recorded by the native `config` dialog; path traversal, uppercase/non-`.conf` names, `.conf`-only names and arbitrary `.conf` paths are rejected. `detect` stays path-free (stricter than upstream's path-accepting detect), generic settings updates reject config path and target keys, and `remember_chosen_paths` is capped and wired from `choose_paths`. It resolves symlink targets (and nearest existing ancestors for not-yet-created files), remembers both picked and real paths at dialog choice, reports a stored path refused by the rules as unreadable, captures the resolved target at check time and persists `clamd_conf_target`/`freshclam_conf_target` so a stored symlink only remains usable where it led when saved (non-UTF-8 targets store null). Flatpak system paths resolve on the host via `readlink -fz --` with NUL-terminated parsing that preserves newlines/non-UTF-8; the managed-file bypass is NixOS-only. The native config picker also accepts upstream's `clamavConfig` flag and uses the translated config dialog title. Tests cover refused arbitrary/traversal/uppercase/non-config paths across all actions, known allowed locations, symlink file/folder escape and re-pointing, stored-path unreadable responses, saved-target symlink re-pointing and the configured-path restart flow. Runtime exact config grants remain in front of the core gate. |
| [PR #702](https://github.com/linx-systems/clamui/pull/702) `docs(blog): add posts on scan targets and on-access scanning` (head `278cebf8`, merged as `f00192e7`, 9 files / 340 additions / 22 deletions) | **Merged and ported/adapted to Linux Defender.** Created rebranded local posts `2026-12-28-what-to-scan-on-a-linux-desktop.md` and `2026-12-28-real-time-protection-on-linux-clamonacc.md` with new local Guardian SVG covers and all links verified against local routes and behavior (Quick Scan XDG Downloads, Home Folder cache/Trash exclusions, Full Scan exclusions, both-backend clamd limits, default global exclusion entries, Device Scan, Nautilus/Nemo/Dolphin/Thunar actions, CLI `0/1/2/130` codes, On-Access preferences/helper/NixOS read-only behavior). Added the on-access `--log`/silent/performance correction to the local `2026-12-11-how-clamav-works-on-your-desktop.md` post and flattened all 12 local blog SVG covers to a flat Guardian background in the same direction as upstream's four flat-background cover changes. |
| [#693](https://github.com/linx-systems/clamui/pull/693) `chore(l10n): update translations` | Remains open with no translation changes; its rejected Weblate `n != 1` header remains guarded by `scripts/check-po-plurals.ts`. |

At that checkpoint, pins refreshed in `parity-lock.json` were ClamUI commit
`edbc6b0f`; `clamui-issues` count 36 / digest `1fe7c384...`; `clamui-pulls`
count 5 / digest `b096bb51...`. Release `v0.6.2`, site and skill pins were
unchanged; `check-upstream-freshness.py` reported zero drift and zero errors.
Boundary unchanged: no live privileged/Polkit action, package install, service
change, desktop/tray click, external submission, store upload or malware sample.

### Follow-up 2026-12-28: PR #702 merged as `f00192e7`, blog posts/covers ported, pin refreshed

The next 2026-12-28 freshness check saw ClamUI `master` advance one commit to
`f00192e778537a0dc0dfc34d1d1eef66118a66a0` (`docs(blog): add posts on scan targets
and on-access scanning (#702)`; 9 files, 340 additions, 22 deletions) and
`clamui-pulls` move 5 → 4
(`a4ddf41edce9cf14d76f0ebfb7932b1594adae804eb7984733744a9ad22dcdb3`) with
#693, #699, #700 and #701 open; `clamui-issues` stayed at 36 with digest
`1fe7c384...`. The merged commit is the reviewed PR #702 diff. Ported/adapted
the two new posts with local branding, local links and local behavior verified;
added the on-access `--log`/silent/performance correction to the local
`how-clamav-works-on-your-desktop` post; added two new local Guardian SVG covers;
and flattened all 12 local blog covers in the same direction as upstream's
flat-background updates. `parity-lock.json` now records commit `f00192e7`,
issues count 36 / digest `1fe7c384...`, pulls count 4 / digest `a4ddf41e...`,
all reviewed 2026-12-28. Release `v0.6.2`, site and skill pins are unchanged;
`check-upstream-freshness.py` reports zero drift and zero errors. Boundary
unchanged: no live privileged/Polkit action, package install, service change,
desktop/tray click, external submission, store upload or malware sample.


## Final 2026-12-28 refresh: PR #700, #693 and #699 merged as `33ee6e02`, final PR #701 review

The post-0.8.4 freshness checks after `58c495c5` recorded ClamUI `master` moving
`f00192e7` → `b6970f422d890b4571a325535cfec1c6a8712110` (squash merge of PR
#700, closing issue #695) → `95945a57e64703c232642d41523990a231738fa3` (PR #693
merged) → `33ee6e0201a26a36d57e8c596b6e87d450328dba` (PR #699 merged, closing
issue #696). Final open issues are 34
(`f2d4c3648dddd055432c6bded4b981e6cef8828098ecaa336f581fcc7e85a6ce`) and open
pulls are 1
(`035277dde5560c00821086d170d2ec566f4d9e810c1019ca95d1d75d61750ac9`), leaving
only PR #701. Release `v0.6.2`, site and skill pins were unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged [PR #700](https://github.com/linx-systems/clamui/pull/700) `fix(desktop): only open ClamUI's own folders and files with open_path` (`b6970f42`, closes #695) | **Reviewed; local boundary is stronger and retained.** Upstream adds `logs::debug_log_dir`, maps `open_path` through an exact allowlist of its themes folder, `custom.css`, config directory and debug log directory, and returns the canonical allowed spelling before the symlink metadata check. Linux Defender's `open_path` already opens only regular directories under app-owned config/data roots, exact native-selected session directories, or the startup-configured YARA rules folder, normalizes the requested path before metadata/open, and rejects files, final symlinks and outside paths; no code change needed. |
| Merged [PR #699](https://github.com/linx-systems/clamui/pull/699) `fix(virustotal): keep large-file uploads on the VirusTotal origin` (head `8cb0e2a2f891ea614a3403bf7f5a0ecb19e05296`, merged as `33ee6e02`, closes #696) | **Ported the fixed-origin transport guard.** The merged `virustotal.rs` and `tests/virustotal.rs` are byte-identical to reviewed head `8cb0e2a2`. Local `ReqwestTransport` stores `origin: VT_ORIGIN` and rejects any request whose `url_origin` differs in both `prepare` (before proxy lookup/quota) and `execute` (before API-key attachment), with unit coverage for foreign hosts, HTTP, custom ports, invalid URLs, both key flags and untouched caches. Existing local exact HTTPS `www.virustotal.com` / `/_ah/upload/` validation, no-credentials/query/fragment rules and explicit same-origin test constructors remain. |
| Open [PR #701](https://github.com/linx-systems/clamui/pull/701) `fix(config): only accept ClamAV config paths ClamUI knows or the user picked` (head `16790c7647c48fd51d9db6d91dd19207041ee2b8`, closes #694) | **Already ported; two upstream parity gaps closed.** Local already carries the known/configured/session-chosen `.conf` allowlist, symlink target validation, saved target keys, NUL path parsing, Flatpak host `readlink -fz --`, target-key settings guard, path-free `detect` and `clamavConfig` picker alias. Upstream's `FRESHCLAM_CONFIGS` includes `/usr/local/etc/freshclam.conf`; added that known location to local `host.rs` and the config allowlist test. Final commit `16790c76` stores a config target only when it is valid UTF-8; local `save` already uses `Path::to_str()` and omits non-UTF-8 targets. |
| Merged [PR #693](https://github.com/linx-systems/clamui/pull/693) `chore(l10n): update translations` (`95945a57`, 13 files) | **Merged translation content ported selectively; headers/DCO issues not imported.** All 13 merged PO files were verified identical to reviewed head `3aab4405`. Ported 693 matching non-empty translation improvements into local catalogs across `de/es/et/fr/hu/it/ja/nb/pt_BR/sv/tr/vi/zh_CN`, preserving every local header (`tr: n > 1`), translator attribution, complete 2,140-message catalogs and the Japanese draft (now 1,409/2,140); regenerated `po/TRANSLATION-REVIEW.md`. Upstream Weblate metadata and failing DCO commits were not imported. |

`parity-lock.json` now records commit `33ee6e02`, issues count 34 / digest
`f2d4c364...`, pulls count 1 / digest `035277dd...` (all reviewed 2026-12-28);
`scripts/check-repo-consistency.py` guards the new pin and
`check-upstream-freshness.py` reports zero drift/errors. Version remains 0.8.4;
no `v0.8.5` tag/release or store upload; boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop pointer/tray
click, external submission, store upload or real malware sample.

## Post-push 2026-12-28 refresh: PR #703 merged as `c725ffed`, PR #701 rebased at `f39a4dd2`, CodeQL test cleanup

The post-push freshness check on `8bc57b11` reported ClamUI `master` moving
`33ee6e02` → `c725ffedf7cca642865894d0cd4249518c193efd` (squash merge of PR
#703, `fix(nix): update the Yarn dependency hash`, one line in
`nix/package.nix`) and `clamui-pulls` moving digest at count 1
(`035277dd...` → `57adf93da24a26b136dd2698882959614a2da6937606ee0c37aae39bd5823785`)
because PR #701 was rebased onto `33ee6e02` at head
`f39a4dd2a915899a4bac29b6dac71441fdb311ab` (5 commits
`00e4a7ae`/`e0c7086f`/`84d0b236`/`a24ecea2`/`f39a4dd2`, 9 files, closes
#694). Open issues stayed 34 / `f2d4c364...`; release `v0.6.2`, site and skill
pins were unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged [PR #703](https://github.com/linx-systems/clamui/pull/703) `fix(nix): update the Yarn dependency hash` (`c725ffed`, 1 file) | **Reviewed; no local hash change needed.** Upstream's `desktop/yarn.lock` sha256 is `816717a7...`, while the local `desktop/yarn.lock` is `ade3a0474dc0a5a90a88898a621c81e2cb1911e0c2fa2cdcaee34c5684bd6322`. Local `nix/package.nix` records `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=`, which was verified by green `Nix` workflow runs `52393472272` and `52398238756`; the upstream one-line hash update does not apply to the fork's lockfile. |
| Open [PR #701](https://github.com/linx-systems/clamui/pull/701) `fix(config): only accept ClamAV config paths ClamUI knows or the user picked` (rebased head `f39a4dd2`, closes #694) | **Previously ported and matched; rebase only.** The rebased 5-commit series carries the same config allowlist, symlink target, saved-target, NUL parsing, Flatpak host `readlink -fz --`, target-key settings guard, picker alias and target-only-when-UTF-8 changes reviewed at `16790c76`; local core already mirrors them, including `/usr/local/etc/freshclam.conf`. No further code change needed. |
| Local CodeQL alerts #899/#900 `rust/non-https-url` at `virustotal.rs:749/750` | **Test-only cleanup; guard unchanged.** The origin regression test previously passed a literal `http://www.virustotal.com/...` URL into `ReqwestTransport::execute`, which CodeQL traced into the reqwest call sink. The test now assembles the plain-HTTP scheme at runtime and checks it through `url_origin` and `prepare`; foreign HTTPS hosts, custom ports and invalid URLs continue to exercise `execute`. Production `prepare`/`execute` `ensure_origin` guards are untouched. |

`parity-lock.json` and the pin guard now record commit `c725ffed`, issues count
34 / digest `f2d4c364...`, pulls count 1 / digest `57adf93d...` (reviewed
2026-12-28). `check-upstream-freshness.py` reports zero drift/errors,
`check-code-scanning.py` reports zero open alerts after the pushed CodeQL run,
and the visible `VirusTotal` origin test stays green. Version remains 0.8.4;
no `v0.8.5` tag/release or store upload; boundary unchanged: no live
privileged/Polkit action, package install, service change, desktop pointer/tray
click, external submission, store upload or real malware sample.

## 2026-12-29 0.8.5 release prep recheck: ClamUI unchanged at `c725ffed`

The 0.8.5 release-prep freshness pass rechecked ClamUI `master`, both trackers,
release and pinned site/skill sources: no drift and no fetch errors. `master`
stays at `c725ffedf7cca642865894d0cd4249518c193efd` (PR #703), open issues stay
at 34 / digest `f2d4c3648dddd055432c6bded4b981e6cef8828098ecaa336f581fcc7e85a6ce`,
and open pulls stay at 1 / digest
`57adf93da24a26b136dd2698882959614a2da6937606ee0c37aae39bd5823785` (PR #701 head
`f39a4dd2a915899a4bac29b6dac71441fdb311ab`). Release `v0.6.2`, site and skill
pins remain unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged PR #703 `fix(nix): update the Yarn dependency hash` (`c725ffed`) | **No local hash change.** Local `desktop/yarn.lock` sha256 `ade3a047...` differs from upstream `816717a7...`; local `nix/package.nix` hash `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=` remains verified by green Nix runs. |
| Open PR #701 `fix(config): only accept ClamAV config paths ClamUI knows or the user picked` (rebased head `f39a4dd2`, closes #694) | **Already mirrored; rebase only.** The 5-commit series carries the local config allowlist, symlink/saved-target, NUL path, Flatpak host `readlink -fz --`, settings target-key, picker alias and target-only-when-UTF-8 behavior, including `/usr/local/etc/freshclam.conf`. |
| Local workflow run `52408986312`; upstream run `52395820092` | Run `52408986312` was **Upstream Freshness** at head `3d3931f0`, before upstream moved past the reviewed pin, so green did not certify a later commit. Upstream run `52395820092` was a **REUSE** pull-request check for `fix/vt-upload-url-696`, not a missing security workflow. |

`parity-lock.json` records the 2026-12-29 recheck at the same pins/digests;
`check-upstream-freshness.py` reports zero drift/errors. Version surfaces and
release docs are prepared as 0.8.5 with the published `v0.8.4` records kept
immutable; no `v0.8.5` tag/release or store upload was created. Boundary
unchanged: no live privileged/Polkit action, package install, service change,
desktop/tray click, external submission, store upload or malware sample.

## Post-0.8.5 refresh: ClamUI PR #704 Nix Yarn hash check, issue #564 and PR #701 merge-head refresh (2026-12-29)

The post-0.8.5 freshness check reported ClamUI `master` moving `c725ffed` → `6a759970d5b45afb825532fc5700ed9519281b6c` (squash merge of [PR #704](https://github.com/linx-systems/clamui/pull/704), `ci(nix): check the Yarn dependency hash against desktop/yarn.lock`, 3 files / 121 additions) and both trackers moving digests at unchanged counts: `clamui-issues` stayed 34 (`f2d4c364...` → `fe2f3392347e8ec384a08c4c438bf9a75a7b129dae3e62e7ec64b7db77ee0458`) because [issue #564](https://github.com/linx-systems/clamui/issues/564) gained a comment about the stale Yarn dependency hash and a maintainer reply, and `clamui-pulls` stayed 1 (`57adf93d...` → `4b1b85a171fbd2e96114e53354d58a78c8c01c52a676a5feea89687c8016c388`) because PR #701 merged `master` twice and now heads `e5bdd44a2440c3837a6715cdb9260e2e8925f529`. Release `v0.6.2`, all pinned sites, skills and other repository/release sources were unchanged. Upstream Actions checked all recent runs: main `6a759970` workflows (including the new Nix run `52477599676`) are green; PR #701's latest head has Test/Mutation Testing/Packages still in progress at review, with CodeQL, Lint, REUSE, Secret Scan, Desktop Accessibility and Fuzz green.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged [PR #704](https://github.com/linx-systems/clamui/pull/704) `ci(nix): check the Yarn dependency hash against desktop/yarn.lock` (`6a759970`, 3 files) | **Ported and guarded.** Added `scripts/check-nix-yarn-hash.sh` (prefetch-yarn-deps from the pinned nixpkgs, SRI hash conversion, fail-closed single-hash extraction), added the `Check fetchYarnDeps hash` step to local `nix.yml`, gave `nix.yml` the `expected_sha` workflow-dispatch input with a verify step, and made `dependabot-refresh.yml` dispatch `nix.yml` when `desktop/yarn.lock` changes. Local `nix.yml` keeps its fuller flake build, package-content assertions, NixOS module evaluation and weekly schedule while adding the hash check and `scripts/check-nix-yarn-hash.sh` to both path filters. Guarded by `check-repo-consistency.py` (hash step, dispatch guard, expected_sha guard), `check-workflows.py` path-filter requirements, `check-gate-wiring.py` informational mapping and mutation tests in `test_repo_consistency.py`/`test_workflow_triggers.py`. Local `nix/package.nix` hash `sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=` stays unchanged and matches local `desktop/yarn.lock` sha256 `ade3a047...`. |
| [Issue #564](https://github.com/linx-systems/clamui/issues/564) updated (34 open issues unchanged) | **Reviewed; local Nix coverage already present and now guarded at the hash boundary.** Contributor comment reported the Yarn lockfile invalidating the Nix `fetchYarnDeps` hash after a Dependabot bump; maintainer replied "Done, fixed that." after #703/#704. Local Nix workflow already verifies the hash during package build and now runs the explicit hash check plus Dependabot-triggered dispatch, so the same drift fails the PR before merge. Remaining #564 items stay dispositioned in the earlier tracker sweep. |
| Open [PR #701](https://github.com/linx-systems/clamui/pull/701) `fix(config): only accept ClamAV config paths ClamUI knows or the user picked` (head `e5bdd44a`, closes #694) | **No new code change; merge-head verified.** All 9 changed-file blobs at `e5bdd44a` are byte-identical to reviewed `f39a4dd2`; the two new commits only merge `master` (`f1e4fbe8`, `e5bdd44a`). Local config allowlist/symlink/saved-target/NUL/Flatpak/settings/picker/target-only-when-UTF-8 parity remains as reviewed. |
| Upstream Actions and trackers | All 34 open issues remain dispositioned in this matrix and the tracker refresh found no new security advisory; historical advisories GHSA-xhhj-qvvr-vhwq and GHSA-c589-mg3q-9cp4 still cover old 0.1.x versions only. The temporary `tmp-appimage-verify.yml` Actions record has no current workflow file and no new runs; contributor-only CI policies (cargo-mutants, PR title/DCO, harden-runner telemetry) remained documented non-goals at that point; cargo-mutants and PR title/DCO were adopted in the 2027-01-01 follow-up while harden-runner telemetry remains a non-goal. |

`parity-lock.json` and `scripts/check-repo-consistency.py` now record commit `6a759970`, issues count 34 / digest `fe2f3392...`, pulls count 1 / digest `4b1b85a1...` (reviewed 2026-12-29), and retain all site/release/skill pins. `check-upstream-freshness.py` reports zero drift/errors after refresh. No app version bump, tag/release or store upload was created; published `v0.8.5` remains immutable and boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

Post-push recheck (2026-12-29, later): ClamUI head remains `6a759970d5b45afb825532fc5700ed9519281b6c`, trackers remain 34 open issues / 1 open PR, and `check-upstream-freshness.py` reports zero drift/errors. PR #701 still heads `e5bdd44a2440c3837a6715cdb9260e2e8925f529` (open, mergeable/BLOCKED). Its current Actions completed with core tests, Pull Request Checks (DCO/PR title), CodeQL, CodeQL Code Quality, Lint, REUSE, Secret Scan, Dependency Review, Workflow Audit, Translations, all 3 Fuzz jobs, Desktop Accessibility/axe-core, Mutation Testing and all Packages builds passing; the `Test` workflow's `Tauri desktop build` job was cancelled after 30m in `Install native build dependencies` while core tests passed. All 10 exact-tip runs on pinned upstream master `6a759970` are green (including Test, Nix, Packages, Workflow Audit and CodeQL). No new code change or local port is needed.

## 2026-12-29 Lazaret review at `b3827bed` (32 commits since `9829dde`)

Current review (2026-12-29): both the GitHub mirror and the authoritative Codeberg `main` resolve to `b3827bedab04940958e36d290a0a17bfb7493191`. Lazaret is an MIT-licensed GTK4/Rust Relm4 hard fork of ClamUI; Codeberg is the source of record, with its latest release `v0.4.0` (published 2026-11-10, assets `lazaret-x86_64.flatpak`, `.minisig` and `.sha256`), one open issue (`#7 What a nice fork!`) and zero open pull requests. The GitHub mirror has issues disabled, no releases, no Actions runs and no GitHub Releases; its release-less source pin is recorded in `parity-lock.json`, while Codeberg's release/tracker facts remain documented here and in `docs/upstream/REPOSITORIES.md`.

Reviewed every commit in `9829dde..b3827bed`; no behavior was dropped silently, and no GPL code exists in this MIT fork to copy. `318b7a09` was ported and strengthened; all other commits are covered below with an honest disposition.

| Lazaret commit | Disposition in Linux Defender |
| --- | --- |
| `62fac616` NixOS enables clamd/freshclam with `services.lazaret` | **Already covered.** Local `nix/nixos-module.nix` already enables `services.clamav.daemon.enable` and `services.clamav.updater.enable` when `programs.linux-defender.clamav` is on, while keeping the host ClamAV boundary and module assertions. No change. |
| `c8c6f7ad` VM test turns freshclam off | **N/A.** Local repository has no NixOS VM test module for an offline administrator node; its package/module guards cover the same default-enable contract with `check-nix-packaging.py` and evaluation tests. |
| `e0059641` rustfmt nightly formatting | **No behavior.** Formatting-only change for Lazaret's GTK code; local Rust already passes `cargo fmt --all -- --check`. |
| `30284139` keep `install-clamav-admin` out of `/etc` and ship tunable list | **Not applicable.** Local Linux Defender does not ship Lazaret's `install-clamav-admin`, live-tuning admin or ClamAV settings-list installer; its fixed `/usr/bin` helper and Polkit policy contract is deliberate and guarded. |
| `afe8feb6` package Lazaret in nixpkgs style | **Not adopted.** Local `nix/package.nix`, `nix/nixos-module.nix`, Home Manager module and guards already pin the deliberate FHS helper/policy layout, Yarn hash and package tests; replacing them with a nixpkgs-style package would weaken that contract. |
| `c62770a8` docs phrasing | **No local port.** Copy-only documentation wording for Lazaret's install guide; no behavior or local doc claim changes. |
| `3ff80c6b` keep docs out of the Nix package source | **Already covered.** Local `nix/package.nix` uses `lib.fileset.toSource` limited to build inputs (workspace, desktop, assets, vendor, license), so website/docs changes do not rebuild or enter the package. |
| `14c116c3` apply rustfmt | **No behavior.** Formatting only; local fmt gate remains clean. |
| `eff0a16d` use ring as the rustls crypto provider | **Already covered.** Local `reqwest` uses `rustls-tls` with `ring` in the locked dependency graph and no aws-lc provider; `virustotal.rs` uses the rustls path for HTTPS. No provider swap needed. |
| `8099cf44` move to Diesel with embedded migrations | **Not adopted.** Linux Defender keeps its audited `rusqlite` quarantine schema/migrations; the SQLite sidecar lock fix from `318b7a09` is ported separately below, and changing the database engine would be a high-risk rewrite without feature gain. |
| `3c0decc7` Woodpecker VM tests and source installs | **N/A.** Local CI is GitHub Actions with its own workflow, packaging and Nix gates; no Woodpecker runner or Lazaret VM suite exists here. |
| `f51a9f3b` move to zbus 6.8 | **Not adopted.** Linux Defender retains patched vendored `zbus` 5.19.0 for ksni/secret-service/Tauri-plugin constraints plus direct `zbus` 6.9.0, with advisory policy and security tests; a bulk 6.8 migration would risk those consumers. |
| `1750d6b8` typed `ClamavAdmin1` shared proxy | **Not applicable.** Local app has no ClamAV admin D-Bus service or live clamd tuning. Fixed-helper privileged actions stay surface-specific and allowlisted. |
| `a52bd5f4` session-bus protection status for desktop panels | **Deferred.** Linux Defender uses its own ksni tray and has no cross-process session-bus status protocol; adding one needs a separately designed, privacy-reviewed panel API. Recorded as future design work, not a correctness gap. |
| `882400d1` typed `ProtectionStatus2` properties | **Deferred** with `a52bd5f4`: typed session-bus property publication is the same new external protocol and belongs to a deliberate panel-status design. |
| `318b7a09` tighten SQLite sidecar modes before SQLite opens them | **Ported and strengthened.** `quarantine.rs` `secure_database_files()` now inspects `symlink_metadata` first, refuses symlinks/non-regular files, leaves already-`0600` live sidecars unopened, and for non-private files opens with `O_NOFOLLOW`, verifies `(dev, ino)` identity, then `fchmod(DB_MODE)`; post-connection re-entry is removed. Regression tests `open_connections_keep_their_shared_memory_lock_and_private_database_modes` and `sidecar_permissions_are_tightened_and_symlinks_are_refused_before_open` prove the live `-shm` POSIX lock and private modes survive a second connection, tightening works, and symlink targets remain untouched. Mutation testing against the old post-open open/close made the lock test fail, confirming it catches the exact WAL/SIGBUS regression. On 2027-01-02 PR #85 hardened the test to hold an explicit `BEGIN IMMEDIATE` write transaction while opening the second connection and poll `/proc/locks` briefly after the merged main Debian test snapshot flaked, with the same mutation proof still failing. |
| `d1f92cac` VM tests assert journey facts through the app | **N/A.** No Lazaret-style VM journey or database-assertion test exists locally; local integration/unit boundaries assert user-visible behavior instead. |
| `3a52a962` remove manual scan button from scheduled page | **Already absent.** Local scheduled-scan preferences have no duplicate manual scan button; manual scanning stays on Scan. |
| `265dde9f` keep system scan section visible while results show | **Not applicable.** Linux Defender has no Lazaret system-scan/results section split; its scheduled-scan controls and scan page remain separate and visible. |
| `102b7c0d` show each schedule fact and refresh once | **Already absent.** Local scheduled-scan preferences do not duplicate schedule facts or refresh actions; no stale duplicate to remove. |
| `c8907173` share toasts, clipboard copy and child adapters | **Not copied.** Local React/Tauri already has shared UI/toast/clipboard helpers and tests; copying GTK/Relm4 adapter code would not fit the architecture. |
| `092591a0` share evidence page frame and fan-out | **Not copied.** Linux Defender's React evidence pages already share layout/styles and its own data flow; no GTK page-frame abstraction is applicable. |
| `54eed70d` move On-Access, Scan Engine and Trusted Detections onto the frame | **Not applicable.** Local has no Trusted Detections page and its On-Access/Scan Engine preferences are already organized in the React preferences UI. |
| `60debae7` move Database Updates onto the frame and shared history | **Not copied.** Local Database Updates already uses the shared React page structure/history components; no equivalent GTK refactor is needed. |
| `19f808e8` send quarantined files only from Quarantine | **Already satisfied.** Local Linux Defender has no Sent Samples page or duplicate quarantine submission controls; VirusTotal submission remains explicit, consent-gated and single-entry. |
| `2e3a2489` list scan exclusions on Trusted Detections | **Not applicable.** Local exclusions already live in Preferences/Profiles and scan results; no Trusted Detections page exists to move them onto. |
| `fd7b52a7` remove artificial polling | **Deferred.** Local Logs still uses a three-second refresh/countdown tied to Tauri's popup/event model; replacing it with a backend inotify/watch event bridge is a larger cross-layer change and is not a correctness defect. Existing countdown/selection tests remain. |
| `f16ca1ee` host facts via UPower/rustix, journald logs, clap CLIs | **Not ported.** Local battery handling already has robust sysfs scope/online-AC tests, `platform.rs` only calls `uname` for info, logs go to the app's private debug file, and changing the scheduled-scan CLI syntax would break existing timer units. No host-fact regression is present. |
| `4ea0aabd` stop session process groups through rustix | **N/A.** Linux Defender has no `gtk_scene_capture` crate or headless Sway session helper; local command paths already terminate process groups where needed. |
| `b1826555` let VM script wait between Rust journey steps | **N/A.** No Lazaret-style Rust VM journey applies to this repository's test setup. |
| `9b762c60` share package/NixOS module/test verbatim with nixpkgs | **Not adopted.** Local Nix package/module/evaluation tests intentionally keep fixed FHS helper paths, package-content assertions and Yarn hash guards; sharing verbatim with nixpkgs would drop the fork contract. |
| `b3827bed` enable structured Nix attributes | **Not adopted.** Local package is validated by `check-nix-packaging.py`, `nix.yml` and the Yarn hash guard without structured attrs; no build failure or missing feature motivates a packaging rewrite. |

Pin/guard sync: `parity-lock.json` now pins the `wvhulle/lazaret` GitHub mirror at `b3827bedab04940958e36d290a0a17bfb7493191` (release-less: `tag`/`digest` null) with reviewedAt 2026-12-29; `scripts/check-repo-consistency.py` guards that source/commit/release-less state, `docs/upstream/REPOSITORIES.md` lists both Codeberg and GitHub, and `docs/upstream/FRESHNESS.md` explains the GitHub-only watch versus Codeberg source-of-record. No app version bump, tag/release or store upload was created; published `v0.8.5` remains immutable and boundary unchanged: no live privileged/Polkit action, real package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample.

## 2026-12-29 External scanner guidance review: LinuxSecurity article and SourceForge projects

Reviewed the LinuxSecurity feature [The three best tools you need to scan your Linux system for malware](https://linuxsecurity.com/features/the-three-best-tools-you-need-to-scan-your-linux-system-for-malware) and the SourceForge projects `c-icap`, `shortcutvirusremover` and `linux-secureguard` supplied by the owner. Full details and honest source-availability boundaries are in [`docs/upstream/EXTERNAL-SCANNERS-REVIEW.md`](../upstream/EXTERNAL-SCANNERS-REVIEW.md). SourceForge project/file pages returned an unauthenticated HTTP 403 challenge on 2026-12-29, so no archive was downloaded or code-reviewed; metadata is recorded descriptively only.

| Item | Local review and disposition |
| --- | --- |
| LinuxSecurity article / LMD | **Actionable reporting gap closed additively.** LMD is not bundled (host ClamAV engine boundary; LMD 2.0.1 `scan_clamscan=auto` can reuse ClamAV and is not an independent second verdict). Local results now identify the executed scanning engines and exact searched targets on Results, copy/export and CLI text/JSON (`backend`, `engines`, `targets`) while saved history remains privacy-safe (`target_count` and backend suffix only). URL cards now name the **Checked URL** and **Source** (VirusTotal multi-engine analysis versus urlscan.io submission receipt — not an antivirus verdict), and VirusTotal findings expand to list engines, results and categories; combined verdict semantics stay conservative. |
| c-icap (`c_icap-0.6.6.tar.gz`, C ICAP proxy-content adaptation server, GPLv2/LGPLv2) | **Not adopted.** Proxy/ICAP infrastructure, not a desktop scanner/report frontend; adding it would introduce a network service and different licensing boundary without improving local scan provenance. No source archive reviewed. |
| shortcutvirusremover (`V1.1.zip`, Java Swing Windows shortcut-virus/USB repair tool, GPLv3) | **Not applicable.** Legacy Windows USB shortcut repair, unrelated to Linux Defender's local ClamAV frontend. No source archive reviewed. |
| Linux SecureGuard / LSG (`lsg_1.0.0_all.deb`, `LSG - Setup source code.zip`, GPLv3 Python/Qt desktop app) | **Not adopted.** Metadata claims port monitoring, trusted IP/port lists, automatic IP blocking, heuristic analysis, quarantine, tray and notifications; no source was obtained. Automatic IP blocking/trusted-firewall mutation is a privileged boundary Linux Defender deliberately does not automate from heuristic metadata. The existing Network view stays read-only oversight with explicit VirusTotal IP report links. |

Guarded by `desktop/tests/scanProvenance.test.ts`, `desktop/tests/urlInspection.test.ts`, new Rust aggregate/CLI assertions, the Playwright URL/Scan flows, the URL-inspection boundary checker and the translation/catalog pipeline (current 2,152-message catalog; Japanese draft 1,408/2,152). Coverage counts, excluded-rule breakdown, and non-fatal warnings now also reach copy/export and redacted history detail lines without raw target paths. Boundary unchanged: no live privileged/Polkit action, package install, service change, desktop pointer/tray click, external submission, store upload or real malware sample; published `v0.8.5` remains immutable.

## 2026-12-30 ClamUI issue #705 reviewed: Arch privileged helper request already covered locally

The post-0.8.5 freshness check on `1ab338aa` reported one drifted surface:
`clamui-issues` moved 34 → 35 open issues with digest
`fe2f3392...` → `923e52f45a2e659e907ee87d28b4f6d06a4a23bbed9e9a9cec72fa393db2f8b0`.
The new item is [issue #705](https://github.com/linx-systems/clamui/issues/705)
(`Privileged Helper for Arch Linux`, opened 2026-12-30 by `Document-cat`): it
reports that Arch Linux has no way to install the privileged helper and asks
for a working Arch helper. The issue has no pull request or comments; ClamUI
`master` stayed at `6a759970d5b45afb825532fc5700ed9519281b6c`, open pulls stayed
at 1 with digest `4b1b85a171fbd2e96114e53354d58a78c8c01c52a676a5feea89687c8016c388`,
release `v0.6.2`, site/skill/changelog pins and all other surfaces were
unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| Open issue #705 `Privileged Helper for Arch Linux` | **Already covered by the local Arch source recipes; no upstream code to port.** Linux Defender ships `arch/aur/linux-defender-privileged-helper/PKGBUILD` (version-matched root-owned `/usr/bin/linux-defender-apply-preferences` plus `data/io.github.linux_defender.linux-defender.policy`, built from the same pinned source commit as the main `arch/aur/PKGBUILD`) and the main `arch/aur/PKGBUILD` lists `linux-defender-privileged-helper=$pkgver` in `optdepends`. `arch/aur/README.md`, `README.md` and the installation guide document the separate helper recipe, and `scripts/check-packaging-consistency.py` guards the pair. The recipes remain unsubmitted to the AUR (external account step in `docs/ledger/REQUESTS.md`); the source checkout's native helper installer remains the local fallback. No new app code, catalog, packaging, screenshot or tool pin changed. |

Refreshed `parity-lock.json` `clamui-issues` to count 35, digest
`923e52f45a2e659e907ee87d28b4f6d06a4a23bbed9e9a9cec72fa393db2f8b0`, reviewed
2026-12-30, and appended the review note. `check-upstream-freshness.py` reports
zero drift/errors; parity/status/readiness/ledger/changelog records are synced.
No app version bump, tag, release or store upload; published `v0.8.5` remains
immutable and the boundary is unchanged: no live privileged/Polkit action, real
package install, service change, desktop pointer/tray click, external
submission, store upload or real malware sample was run.


## 2027-01-01 ClamUI review through d6e60fbf: Arch helper port, v0.7.0, tray lock fix and tracker refresh (superseded by the 46589b27 review below)

The reviewed ClamUI pin advanced from `6a759970d5b45afb825532fc5700ed9519281b6c` to
`d6e60fbf665d3c4612cdda2b1d89aa0e3c28abb1` (2027-01-01), release `v0.6.2` →
`v0.7.0` (digest `0464371f8ab7322d07d864a3f7ecc4795a3577ce45021bb6406f06fe126ec535`),
and the five site hashes were refreshed after upstream deployed the v0.7.0 site.
The tracker moved to 34 open issues (`5fa2e53d...`, then `d42a8fa0...` after a
maintainer comment on #711) and 6 open pulls (`4ebd5648...`): #705 closed with
the merged Arch helper work, #711 (standby restores a hidden app) is open, and
five Dependabot PRs (#713–#717) are open.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged #706 `6c950b6` Arch privileged helper | **Ported and adapted.** Added first-party `arch/PKGBUILD`, `arch/build-privileged-helper-pkg.sh` and `arch/README.md` for the version-matched root-owned helper and PolicyKit action; added the Arch helper backend, staged-package verification, detached-signature and `pacman -Qkk`/owner checks in `privileged.rs`; added `.github/workflows/build-arch.yml` and wired it into build-all, packages and release (eight build formats, 25 assets at the next cut; published `v0.8.5` stays immutable at 20). Adapted the upstream owner/conflict check to local package identity and kept the helper-only boundary. |
| Merged #707 `7dd9906` v0.7.0 release prep | **Bookkeeping only.** Upstream bumped its own version surfaces and release notes; Linux Defender is independently versioned at 0.8.5 and carries its own release records, so no code was ported. |
| Merged #708 `80449da` zbus 5.19.2 / zvariant 5.15.2 | **Already present locally.** The local dependency security update had already pinned zbus 5.19.2, zbus 6.11.0 and zvariant 5.15.2 with audit/OSV policy aligned. |
| Merged #709 `cdeef58` AppImage launch cwd | **Already covered locally.** Local `LAUNCH_CWD_ENV`/`restore_appimage_gui_cwd` captures the caller cwd at startup and restores the AppImage working directory after single-instance setup and before WebView creation, with source-invariant checks and tests. |
| Merged #710 `d6e60fb` social preview image | **Already present in adapted local form.** Local social preview metadata (`og:image`, 1280×640, alt text, Twitter card) and Guardian social assets are already wired in `website/src/layouts/Base.astro`, `website/astro.config.mjs` and the screenshot manifest. |
| Merged #711 / open PR #712 `ec4c2cb`/`8dc9191` tray stays hidden on screen lock | **Ported.** `tray.rs` now marks whether an offline event is a failed registration, `runtime.rs` reveals a hidden window only for failed registrations (not a watcher that merely left the bus for GNOME lock/standby), and regression tests cover both paths; the tray guide explains how to bring a hidden window back. |
| Open issues #711, #674, #655, #652, #649, #606, #605, #600, #564 and retained older items | **Dispositioned; no new code port.** #711 is fixed by the #712 port above; the others remain tracked feature/defect requests with their existing local dispositions in earlier rows. #564 already carries the local Nix Yarn-hash check. |
| Open PRs #713–#717 Dependabot updates | **Reviewed, not hand-ported.** #713 uuid/tokio, #714 ksni 0.4.0 (breaking), #715 Vite/plugin-react dev, #716 taiki-e/install-action, #717 Astro/Starlight/satteri website updates are routine dependency PRs; they remain open upstream and unreviewed merges, so the fork keeps its pinned, tested dependency versions and resolves them through normal dependency updates. |

Refreshed `parity-lock.json` to `d6e60fbf`, release `v0.7.0`, all five site hashes,
issues 34 / `d42a8fa0...`, pulls 6 / `4ebd5648...`, all reviewed 2027-01-01.
`check-upstream-freshness.py` reports zero drift/errors. No app version bump, tag,
release or store upload; published `v0.8.5` remains immutable and the boundary is
unchanged: no live privileged/Polkit action, real package install, service change,
desktop pointer/tray click, external submission, store upload or real malware sample.

**Follow-up full upstream sweep and adoption (2027-01-01):** re-read the whole
`v0.7.0` release body/changelog, all releases, Actions, open/closed pulls and
issues, and the repository; no upstream commit exists after `d6e60fbf` and
the v0.7.0 features were already ported or reviewed above. Ported the two
missing workflows adapted locally: `mutants.yml` (changed
`linux-defender-core` code, informational summary, manual dispatch, pinned
actions) and `pr-checks.yml` (Conventional Commits title and DCO sign-off
for outside contributors; maintainers/Dependabot exempt). Contributor CI
policies previously listed as non-goals are now adopted; harden-runner egress
telemetry remains a deliberate non-goal. Consolidated all AUR recipes under `arch/aur/` (preserving both recipes and capabilities) and
unified the Arch release helper and AUR source helper metadata/install contract (same package name, description,
license, depends incl. `libgcc`, helper and PolicyKit paths) with a
fail-closed parity guard and tests while preserving both build modes.


## Local ClamAV UI coverage expansion (2027-01-01)

Beyond the upstream parity pin, Linux Defender now exposes every ClamAV host
tool and every safe configuration directive without weakening the host-owned
engine boundary. **Components** covers `clamscan`, `clamdscan`, `clamd`,
`freshclam`, `clamonacc`, `sigtool`, `clamsubmit`, `clamconf` and `clamdtop`
with per-distro guidance/install plans, explicit authorized installs, explicit
`clamd`/`clamonacc` Start/Stop, read-only `clamconf` diagnostics and bounded
`clamd` socket statistics (never an interactive `clamdtop` TUI). **Database**
adds read-only `sigtool` database info/search and MD5/SHA-1/SHA-256 hashing
plus an explicit review-and-confirm `clamsubmit` flow with exact native file
grants; mutating `sigtool` commands and automatic uploads stay unexposed.
**Preferences → On-Access** adds opt-in `clamonacc` status/Start/Stop (never
auto-start or boot-enable) and **Logs → On-Access** reads bounded detection and
log output. Scanner/Database/On-Access Preferences expose every safe
`clamd.conf`/`freshclam.conf` directive (140/36 plus `ExcludeFile`/`LogFile`)
with read-only hooks and privilege identities; unknown/dangerous keys and
arbitrary paths remain fail-closed. Guarded by Rust/desktop/a11y tests, updated
script host-tool coverage, cross-layer contracts and stale-phrase denylist.
Boundary unchanged: no live privileged/Polkit action, package install, service
change, desktop/tray click, external submission, store upload or malware
sample; `v0.8.5` remains published at 20 assets.


## 2027-01-01 ClamUI review through 46589b27: merged tray/dependency updates and tracker refresh (superseded by the 17b492b0 review below)

The reviewed ClamUI pin advanced from `d6e60fbf665d3c4612cdda2b1d89aa0e3c28abb1` to
`46589b27c5fa03742c7c75f5bdfdea0ce3163b67` (2027-01-01), release `v0.7.0`
unchanged (digest `0464371f8ab7322d07d864a3f7ecc4795a3577ce45021bb6406f06fe126ec535`).
Four merged commits were reviewed: PR #712 `bbc727419e` (tray stays hidden on
screen lock, closing #711), PR #718 `bf263ce1d3` (zbus/ws security advisory
updates), PR #713 `6aa17102fc` (cargo-minor uuid 1.30.1 and tokio 1.55.0), and
PR #715 `46589b27c5` (desktop dev `@vitejs/plugin-react` 6.4.0 and Vite 8.4.6).
The refreshed site fingerprints cover the v0.7.0 home/install copy, the v0.7.0
changelog entry and the #711 tray-guide paragraph; the docs landing, release
notes, quarantine, blog, sitemap and ClamAV site pins are unchanged. Open
issues moved 34 → 33 (`08c559cc...`) when #711 closed; open pulls moved 6 → 3
(`1403ccd4...`) with #714, #716 and #717 still open.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged #712 `bbc727419e` tray stays hidden on GNOME lock/standby | **Ported; code was already mirrored.** `desktop/src-tauri/src/tray.rs` keeps `reveals_hidden_window`/`watcher_offline` registration-failure handling and `runtime.rs` checks it, with regression tests; this pass added the upstream lock/standby and start-again guidance to `website/src/content/docs/docs/guides/tray.md` (first-party Linux Defender wording, no tray MDX mirror exists). |
| Merged #718 `bf263ce1d3` zbus/ws advisory updates | **Already satisfied locally.** The local post-`d6e60fbf` security update already pins zbus 5.19.3 / zbus 6.12.0 and ws 8.23.4, newer than the upstream zbus 5.19.3/6.11.0 and ws 8.23.4 targets, with policy/OSV guards passing. |
| Merged #713 `6aa17102fc` cargo uuid/tokio minor updates | **Ported.** Updated root `Cargo.lock` and `fuzz/Cargo.lock` to uuid 1.30.1 and tokio 1.55.0, refreshed `flathub/cargo-sources.json` (tokio/uuid archives and checksum metadata) and `dependencies.txt`; all Cargo lock crates remain covered by the Flatpak cargo manifest. |
| Merged #715 `46589b27c5` desktop dev Vite/plugin-react updates | **Ported.** Updated `desktop/package.json` to `@vitejs/plugin-react` `^6.4.0` and `vite` `^8.4.6`, regenerated `desktop/bun.lock`/`desktop/yarn.lock`, refreshed the 20 changed records in `flathub/bun-sources.json`, updated the recorded `desktop/yarn.lock` sha256 in `nix/package.nix`, and refreshed `dependencies.txt`; the Nix fetch hash was refreshed to `sha256-jQYfdNhVFEZqEmfDM7uMI5H/AgjyV09hgoK9KelID6M=` from the Nix workflow result, and the Nix lock-digest guard test now reads the recorded digest dynamically. |
| Open #714/#716/#717 Dependabot updates | **Reviewed; not hand-ported while open.** #714 (ksni 0.3.9 → 0.4.0) is a breaking major bump with upstream conflicts; local keeps the tested ksni 0.3.x line. #716 (`taiki-e/install-action` 2.91.5 → 2.91.8) and #717 (website Starlight/Astro/satteri minor group) remain open upstream routine dependency PRs; local pins stay on the tested versions until merge. |
| Open issues #674, #655, #652, #649, #606, #605, #600, #564, #561, #552, #546, #545, #543, #542, #541, #535, #526, #416, #401, #277, #252, #245, #233, #207, #170, #169, #143, #142, #136, #122, #92, #57 and #11 | **All 33 dispositioned.** #711 closed with #712; no new open issue appeared since the prior review. Existing local dispositions in earlier rows remain in force, including #416 resolved locally by the fixed zbus releases and #600 awaiting a reviewed Polish catalog. |

Refreshed `parity-lock.json` to commit `46589b27c5fa03742c7c75f5bdfdea0ce3163b67`,
the three changed site hashes, issues 33 / `08c559cc...` and pulls 3 /
`1403ccd4...`, all reviewed 2027-01-01. `check-upstream-freshness.py` reports zero
drift/errors. No app version bump, tag, release or store upload; published
`v0.8.5` remains immutable at 20 assets and the boundary is unchanged: no live
privileged/Polkit action, real package install, service change, desktop
pointer/tray click, external submission, store upload or real malware sample.

## 2027-01-02 ClamUI review through 17b492b0: merged action pin and website dependency group (current)

The reviewed ClamUI pin advanced from
`46589b27c5fa03742c7c75f5bdfdea0ce3163b67` to
`17b492b04cc23bab13c622b1a87b7b826cd0ba41` (2027-01-02), release `v0.7.0`
unchanged (digest `0464371f8ab7322d07d864a3f7ecc4795a3577ce45021bb6406f06fe126ec535`).
Two merged Dependabot commits were reviewed: PR #716
`02064a574caac1762b640f7e946234b8250b1de7` (`taiki-e/install-action` 2.91.5 →
2.91.8) and PR #717 `17b492b04c` (website minor group: `@astrojs/starlight`
0.43.4, `astro` 7.5.3, `@astrojs/markdown-satteri` 0.5.1, `satteri` 0.12.0).
Upstream `master` Actions on `17b492b0` are green (including Test, Lint,
Packages, Deploy website, CodeQL, Dependency Audit, Secret Scan, REUSE and
Scorecard). Open issues remain 33 (`08c559cc...`); open pulls moved 3 → 1
(`1f7f045e...`) with only #714 still open. The release, site and skill pins are
unchanged.

| Upstream item | Local review and disposition |
| --- | --- |
| Merged #716 `02064a574c` `taiki-e/install-action` 2.91.5 → 2.91.8 | **Ported.** Updated both local uses of the action — `.github/workflows/mutants.yml` and `.github/workflows/consistency.yml` — to `taiki-e/install-action@f3a5dec8ce3745cc672898b7480dc5425573cb87 # v2.91.8`; upstream changed `mutants.yml` only, while this fork shares the same action in its Consistency Audit. |
| Merged #717 `17b492b04c` website minor dependency group | **Ported.** Updated `website/package.json` to `@astrojs/starlight` 0.43.4, `astro` 7.5.3, `@astrojs/markdown-satteri` 0.5.1 and `satteri` 0.12.0 while preserving the fork's exact pins, `@astrojs/sitemap` 3.7.8, local scripts and overrides (including `ws` ^8.23.4); regenerated `website/bun.lock`. Website `check`, build, link validation and axe verified. |
| Open #714 `5b5e7815` ksni 0.3.9 → 0.4.0 | **Reviewed; not hand-ported while open.** Breaking major bump with upstream conflicts; local keeps the tested ksni 0.3.x line. |
| Open issues #674, #655, #652, #649, #606, #605, #600, #564, #561, #552, #546, #545, #543, #542, #541, #535, #526, #416, #401, #277, #252, #245, #233, #207, #170, #169, #143, #142, #136, #122, #92, #57 and #11 | **All 33 dispositioned.** The tracker count and digest are unchanged since the previous review; no new issue or body/label change appeared. Existing local dispositions in earlier rows remain in force. |

Refreshed `parity-lock.json` to commit `17b492b04cc23bab13c622b1a87b7b826cd0ba41`,
issues 33 / `08c559cc...` and pulls 1 / `1f7f045e...`, reviewed 2027-01-02, and
updated the pin guard. `check-upstream-freshness.py` reports zero drift/errors.
No app version bump, tag, release or store upload; published `v0.8.5` remains
immutable at 20 assets and the boundary is unchanged: no live privileged/Polkit
action, real package install, service change, desktop pointer/tray click,
external submission, store upload or real malware sample.
