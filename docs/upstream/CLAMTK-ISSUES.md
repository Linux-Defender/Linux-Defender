# ClamTk revival issue and PR ledger

Review snapshot: 2026-11-11. Upstream: [dave-theunsub/clamtk](https://github.com/dave-theunsub/clamtk). The ClamTk Perl reference tree was retired on 2026-11-16 after its behavior parity was captured in the revival records; this tracker keeps the findings. The single-app branch is `main` in this repository.

## Open issues (23)

| Issue | Finding / disposition | State |
|---|---|---|
| [#167](https://github.com/dave-theunsub/clamtk/issues/167) crash on close | Core dump points into Glib/GObject destruction and signal teardown; insufficient reproduction details to identify cause. | Open; not reproduced |
| [#164](https://github.com/dave-theunsub/clamtk/issues/164) missed cron scan when device is off | Cron does not catch up after downtime; an Anacron-like scheduler is a feature request. | Open; not implemented |
| [#163](https://github.com/dave-theunsub/clamtk/issues/163) maintainer retirement | Project status discussion, not a code defect. Kira's fork starts at the same upstream snapshot. | Context reviewed |
| [#159](https://github.com/dave-theunsub/clamtk/issues/159) not responding during scan | Clamscan can reload signatures; clamdscan is suggested where a daemon is available. Needs an optional backend/design and reproducible timing tests. | Open; not fixed |
| [#158](https://github.com/dave-theunsub/clamtk/issues/158) verbose scan log | Optional persistent all-file log; privacy, retention, and disk usage need product decisions. | Open; not implemented |
| [#149](https://github.com/dave-theunsub/clamtk/issues/149) invisible buttons in dark mode | Theme-specific screenshot report; no GUI reproduction available in this headless environment. | Open; not reproduced |
| [#147](https://github.com/dave-theunsub/clamtk/issues/147) toggle automatic DB update / scan on launch | The Assistant now exposes status, enable/disable, and run-now controls for Arch's `clamav-freshclam-once` system timer when that unit is installed. Systemctl requests use `--no-block` so downloading definitions does not hold the UI open. Scheduled scans remain a separate feature. | Local UI control added; system authorization and desktop behavior need CachyOS validation |
| [#146](https://github.com/dave-theunsub/clamtk/issues/146) discussion board | Repository hosting configuration request; community `clamtk/clamtk` has Discussions enabled. | Hosting-level, not app code |
| [#142](https://github.com/dave-theunsub/clamtk/issues/142) tray icon | Requires desktop-shell-specific status/tray support and distro coverage. | Open; not implemented |
| [#140](https://github.com/dave-theunsub/clamtk/issues/140) show scheduled scan time | Current upstream code already displays localized daily-scan status with a zero-padded time. | Appears addressed in code; issue remains open |
| [#139](https://github.com/dave-theunsub/clamtk/issues/139) ClamAV binary paths | `App.pm` now detects `clamscan`, `clamdscan`, `freshclam`, and `sigtool` in common locations or through `PATH`; it also recognizes `/etc/clamav/freshclam.conf`. | Fix committed `854f3e4`; helper tests cover custom `PATH` and missing tools; distro package cases still need validation |
| [#138](https://github.com/dave-theunsub/clamtk/issues/138) update UI glitches | PR #170 handles a redraw after update completion. Local change also checks FreshClam's exit status and leaves failures visible with a retry button. Reported Mint/XFCE layout still needs a GUI reproduction. | Local status fix committed `5ef5282`; GUI layout not verified |
| [#137](https://github.com/dave-theunsub/clamtk/issues/137) Cinnamon window controls | Old Cinnamon/GTK decoration behavior; not reproduced on target desktop. | Open; not reproduced |
| [#127](https://github.com/dave-theunsub/clamtk/issues/127) automatic update confusion | Assistant explains shared vs per-user signatures and now reports/manages the supported Arch daily FreshClam timer. | Clarification committed `7d0bd08`; new controls are local and still need CachyOS UI/auth validation |
| [#125](https://github.com/dave-theunsub/clamtk/issues/125) force quit / not responding | Older long-scan and signature-load reports overlap #159; not reproduced against current local versions. | Open; not fixed |
| [#124](https://github.com/dave-theunsub/clamtk/issues/124) VirusTotal integration | Replaced the source-embedded key in the working tree with a personal key stored through Secret Service, migrated lookups/uploads to API v3, added a confirmation before hash lookup plus a separate confirmation before file upload, and switched hashing to a streaming implementation. | Local implementation and mocked API/keyring tests pass; GUI and live API need desktop validation. The old key remains in inherited Git history and its owner should rotate it if still active. |
| [#121](https://github.com/dave-theunsub/clamtk/issues/121) Timeshift/hard links | Current scanner excludes directories named `timeshift`; general hard-link explanation/support is not added. | Reported scenario appears covered; broader request open |
| [#119](https://github.com/dave-theunsub/clamtk/issues/119) hard-coded source path | Old help request no longer matches current code, which uses `App->get_path`. | Stale against current source |
| [#91](https://github.com/dave-theunsub/clamtk/issues/91) Update Assistant confusion | Added explanatory mode-specific help in the Assistant. | UI clarification committed `7d0bd08`; not GUI-verified |
| [#68](https://github.com/dave-theunsub/clamtk/issues/68) high CPU during scan | Scan UI previously updated detail labels and requested redraw per scanner output line. Locally throttled detail refreshes to 10 Hz. Scanner invocation now uses direct argument passing rather than a shell command, preserving scan paths with spaces and shell metacharacters. | Local fixes; throttling committed `42c6f77`, argument hardening committed `a1f4e6e`; needs desktop CPU/GUI validation |
| [#53](https://github.com/dave-theunsub/clamtk/issues/53) duplicate quarantine names | Quarantine destination previously used only `basename`, allowing collisions and a failure path that could unlink the destination. Local fix now generates a content-specific unique storage name and keeps both restore records. | Local fix committed `b277d85`; 14 related tests pass |
| [#39](https://github.com/dave-theunsub/clamtk/issues/39) scheduled report in tray | Legacy desktop notification feature request. | Open; not implemented |
| [#36](https://github.com/dave-theunsub/clamtk/issues/36) bulk result actions | Blind bulk deletion risks false-positive damage; any batch action needs explicit selection and review. | Open; not implemented |

## Open pull requests (4)

| PR | Decision | State |
|---|---|---|
| [#168](https://github.com/dave-theunsub/clamtk/pull/168) clear icon selection on pointer leave | Cherry-picked exact change to local `lib/GUI.pm` (`ca6a727`); syntax checked, but no desktop GUI runtime available. | Local only; not submitted |
| [#169](https://github.com/dave-theunsub/clamtk/pull/169) reset FreshClam cooldown for PrivateMirror | Cherry-picked (`cd83510`) and added isolated tests (`5a81a5e`). Five tests pass; actual private mirror update not run. | Local only; not submitted |
| [#170](https://github.com/dave-theunsub/clamtk/pull/170) redraw update window after completion | Cherry-picked exact change (`7c27d2c`); syntax checked, GUI behavior not available here. | Local only; not submitted |
| [#141](https://github.com/dave-theunsub/clamtk/pull/141) scheduled time in status text | Not cherry-picked: current upstream already implements the requested status using a localized static message and padded time; PR version is older and less suitable for translation. | Redundant against current code |

## Local verification

- `prove -r t`: 76 tests pass across ten test files; coverage includes custom PATH discovery, literal scanner arguments, YARA-rule discovery, FreshClam timer status and nonblocking service arguments, VirusTotal v3/keyring behavior, and urlscan privacy/validation behavior.
- `perl -Ilib -c lib/Scan.pm`: syntax OK.
- `lib/Assistant.pm` syntax check passes using a temporary staged module tree matching the installed Perl module layout.
- ClamAV 1.5.4 local smoke check loaded a test YARA rule alongside `/var/lib/clamav` and detected the matching harmless test string. No rule feed was downloaded.
- The Assistant exposes the installed Arch/CachyOS FreshClam daily timer, enable/disable controls, and a run-now action. Those controls queue the systemd operation with `--no-block`; tests verify all commands are restricted to the known ClamAV units.
- Settings exposes a local YARA rules directory. Rules are user-managed and never downloaded automatically; ClamAV's YARA implementation has compatibility limits.
- Analysis exposes VirusTotal API v3 hash lookup and file upload, with separate consent dialogs and keys stored in Secret Service where available. It exposes urlscan URL submission with a Private default and a separate consent step. Neither service was contacted with a real account, key, file, or URL.
- PR-derived `GUI.pm` and `Update.pm` syntax checks passed earlier; GTK emitted sandbox dconf warnings.
- No GUI display is available, so visual behavior, dark themes, Cinnamon/Mint, and CPU impact on Kira's desktop remain unverified.
- Nothing has been pushed to GitHub. No system ClamAV database or services were modified.

## Packaging and support matrix

- The first target remains CachyOS/Arch, using the distribution's ClamAV/FreshClam package and system signature database. This project does not bundle or replace the Cisco-Talos ClamAV engine.
- A reproducible install package is not ready. The current checkout lacks the translation catalogs present in the Arch `clamtk` package, and the new integrations add optional runtime dependencies (`libsecret`/`secret-tool`, `polkit`/`pkexec`, and `xdg-utils`/`xdg-open`). Restore and verify translation sources and packaging metadata before building a replacement package.
- Other Linux distributions still need package/path mapping and CI smoke coverage. No “all Linux” claim is made until those distro-family checks exist.
- Research lead: [Fangfrisch](https://github.com/rseichter/fangfrisch) is an optional unprivileged updater for third-party ClamAV databases (including Sanesecurity and URLhaus). Provider trust, license/terms, keys, false positives, update status, and separate database paths need review before any UI-managed integration; nothing is enabled or downloaded.

## Fork network review

The GitHub forks API returned 55 forks. Compared each fork's default-branch head against upstream base `694833d`; most are identical to or behind that base. This is a default-branch/history comparison, not a review of every private or non-default branch.

| Fork | Finding | Disposition |
|---|---|---|
| Linux-Defender/clamtk-REBORN (formerly SAFETY-CHAT; repository not currently published — GitHub returns 404) | Default branch was exactly upstream commit `694833d`; no unique changes at review time. This was the user's fork. | Historical note; no live link available |
| [clamtk/clamtk](https://github.com/clamtk/clamtk) | Same upstream code snapshot; README still says unmaintained. | No newer code to merge |
| [piposeimandi/clamtk](https://github.com/piposeimandi/clamtk) | Four commits ahead. Update UI rewrite points its version check to the fork and reports completion without checking the FreshClam exit status; removed earlier status/error paths. Other changes mostly move modules and update release metadata. | Reviewed; do not merge wholesale; selective fixes may be worthwhile after tests |
| [64BitUniverse/clamtk](https://github.com/64BitUniverse/clamtk) | Three commits of an unfinished PySide6/Python UI experiment; includes generated `__pycache__` binaries. | Not a drop-in fork; do not merge |
| [vitlav/clamtk](https://github.com/vitlav/clamtk) | Recently pushed, but default branch is exactly `694833d`; no unique code changes. | Nothing to merge |
| [datumbox/clamtk](https://github.com/datumbox/clamtk) | One 2020 commit ahead on a much older base; adds `Encrypted.PDF` as a clean scanner status. | Historical one-line change; inspect compatibility before any adoption |
| Other forks | Default branches were the same as or behind the upstream base; some are substantially behind. | No newer implementation identified in default-branch comparisons |

## Related UI and desktop integrations

The full point-in-time review of [ClamUI, its 60 open and 12 closed issues, both open PRs, the KDE/GNOME/Nemo/Thunar integrations and their issues/PRs, and MidnightBSD mports PR #1935](../revival/RELATED-PROJECT-REVIEW.md) is in the companion report. ClamUI is now the Rust/Tauri/React application at this repository's root; ClamTk is preserved as a migration reference subtree and is not part of the packaged runtime.

The chosen target is one installable product with one main UI and preserved ClamTk capabilities/data/CLI behavior, tracking both upstreams and reviewing updates individually. ClamUI master at `32270d5` is the selected base. The separate `main` branch head `6836eea` is an ancestor of master; its changes were not merged because later master commits restore scanner error/path handling and tests. This branch comparison is point-in-time and does not replace a future complete branch review.

ClamUI's changelog records fixes for #264, #285, and #286 although the issues remain open; its GitHub CI reported the core tests and major package/security checks passing at the snapshot. Open #304/#305/#282 still need release/desktop validation. A local port of ClamTk's user-managed YARA folder is committed in the unified repo as `ec133dc`; it is enabled only for standalone `clamscan`, never downloads rule feeds, and rejects explicit daemon mode instead of silently skipping rules. The remaining ClamTk findings have not all been ported or closed.

The ClamTk reference launcher still reads only the first argument despite companion launchers using `%F`. Linux Defender's managed Thunar Send To actions now pass `%F` to its own multi-target startup parser; focused tests verify the action definitions and install/remove behavior. Validate selection of multiple files in a real Thunar session before release. The upstream plugins themselves are not bundled.

The primary working checkout is `/home/kiras/Linux-Defender`. It contains the ClamUI app foundation, the YARA port, and the behavior-parity record in `docs/revival/`; the ClamTk Perl reference tree was retired on 2026-11-16 and is no longer in-repo. Kira removed the duplicate `/home/kiras/Documents/Codex/Linux-Defender`, `/home/kiras/Documents/Codex/ClamUI-REBORN`, `/home/kiras/ClamTk`, and `/home/kiras/ClamTk-REBORN` folders after consolidation. The ClamUI revival's only unique source commit is the YARA port, integrated into this checkout.

A weekly upstream-review automation is active for ClamAV, ClamTk, ClamUI, and the linked file-manager integrations. It reports changes for review; it does not merge or push updates.

## Unified runtime parity notes (2026-11-16)

These map ClamTk reports to the Rust/Tauri implementation. They do not close the upstream ClamTk reports.

| ClamTk issue | Unified runtime behavior | Status |
|---|---|---|
| [#164](https://github.com/dave-theunsub/clamtk/issues/164) missed cron scan after downtime | The preferred scheduler backend writes a systemd timer with `Persistent=true`, so a missed run starts after the next boot/login. The cron fallback has no anacron catch-up. | Covered on systemd; cron fallback open |
| [#159](https://github.com/dave-theunsub/clamtk/issues/159) / [#125](https://github.com/dave-theunsub/clamtk/issues/125) not responding during a scan | Scans run off the UI thread with cancellable child processes, streamed output, and progress coalescing; daemon mode is available when host `clamd` is configured. | Covered in code; desktop timing validation open |
| [#158](https://github.com/dave-theunsub/clamtk/issues/158) verbose all-file scan log | Live progress and per-scan logs exist, but no opt-in persistent log of every clean file. | Open product decision |
| [#147](https://github.com/dave-theunsub/clamtk/issues/147) automatic database update toggle | The Update Assistant reports and controls the host FreshClam service/timer, including Arch’s `clamav-freshclam-once.timer`, using nonblocking systemd requests. | Covered; authorization validation open |
| [#142](https://github.com/dave-theunsub/clamtk/issues/142) tray icon | Rust SNI tray publishes an icon pixmap, toggles the window on primary click, and offers Show, Quick/Full Scan, Update, profiles, and Quit on secondary click. | Covered; KDE/GNOME click validation open |
| [#140](https://github.com/dave-theunsub/clamtk/issues/140) scheduled scan status time | Scheduler status returns the backend, active state, and next run when systemd reports it; the Schedules page renders the configured frequency/time. | Covered |
| [#138](https://github.com/dave-theunsub/clamtk/issues/138) update UI glitches | Failed updates keep their error text and retry path instead of reporting success; the interactive layout still needs a real desktop check. | Covered in code; GUI validation open |
| [#127](https://github.com/dave-theunsub/clamtk/issues/127) / [#91](https://github.com/dave-theunsub/clamtk/issues/91) update confusion | The Database/Assistant text distinguishes the shared host database from a per-user store and reports service/timer ownership. | Covered |
| [#68](https://github.com/dave-theunsub/clamtk/issues/68) high CPU during a scan | Scanner detail updates are throttled and output is coalesced; arguments are passed directly rather than through a shell. | Covered in code; CPU validation open |
| [#53](https://github.com/dave-theunsub/clamtk/issues/53) duplicate quarantine names | Quarantine storage names are content-specific and collision-safe, restore records are preserved, and payload operations are no-follow and integrity-checked. | Covered; 17 quarantine tests |
| [#124](https://github.com/dave-theunsub/clamtk/issues/124) VirusTotal integration | API v3 hash lookup and streaming upload with separate consent steps and keyring-backed keys. | Covered; live API validation open |
| [#39](https://github.com/dave-theunsub/clamtk/issues/39) scan report in tray | Desktop notifications are emitted for scan/update completion. | Covered in code |
| [#36](https://github.com/dave-theunsub/clamtk/issues/36) bulk result actions | Deliberately not implemented: quarantine/threat actions stay per-item and reviewed to avoid destructive bulk false-positive handling. | Intentional |

