---
title: Scan files and folders
description: Select targets, interpret results, and test detection safely.
---

## Start a scan

In **Scan**, use **Scan File or Folder** in the header to add a target, select a saved profile, or drag local targets into the window. Choose **Scan System (Quick Scan)** in the header to scan `~/Downloads`; the application menu contains the window's common actions. Folders scan recursively. Invalid, missing, inaccessible, or protected targets are rejected before the scan begins.

Before starting a scan, Linux Defender checks the host scanner. If the required ClamAV command (`clamscan`, or `clamdscan` for a daemon-only setup) is missing, the Scan page explains how to install it, links to **Components**, and disables **Start Scan** and **Run EICAR Test** until the scanner is available instead of failing with “No such file or directory (os error 2)”. Choose **Refresh status** after installing it.

**Scan overview** sits directly below **On this page** and above the **Files & Folders** / **Website URL** tabs, before any notice, profile, or target controls, so the tab values sit under the overview like they do in other views. Choosing Quick Scan from another view switches to **Files & Folders** so the result is never hidden under the Website tab.

For one-off integrations, launch with paths:

```bash
linux-defender /path/to/file /path/to/folder
```

The source build now ships the canonical `linux-defender` command, and the pre-rename `clamui-scheduled-scan` and `clamui-apply-preferences` commands remain accepted as compatibility aliases. The latest published release is `v0.8.5`, following `v0.8.4`.
The `v0.8.5` GitHub release publishes x86_64/aarch64 Flatpak bundles and classic amd64/arm64 Snap packages; no Flathub or Snap Store listing exists. Headless use is available through `linux-defender scan`; run `linux-defender scan --help` for the current options. Its standard ClamAV exit codes are `0` clean, `1` infected, `2` error, and `130` cancelled. Most Linux Defender subcommands accept `--json` for scripts.

## Select the right scan

| Need | Best choice |
| --- | --- |
| New download | Scan the file or use **Quick Scan** |
| Personal files | **Home Folder** profile |
| System-wide review | **Full Scan** when the machine is idle |
| Recurring work | [Scheduled scan](/Linux-Defender/docs/guides/scheduling/) |
| New removable media | Scan its mount point, or enable device auto-scan |

**Quick Scan** targets `~/Downloads`. **Full Scan** targets `/` and excludes `/proc`, `/sys`, `/dev`, `/run`, `/tmp`, `/var/cache`, and `/var/tmp`. **Home Folder** targets `~` and excludes `~/.cache` and `~/.local/share/Trash`.

## Results and detections

**Latest scan** stays below the scan action row and above the **Shut Down When Done** and **Full System Check** cards. When a scan finishes, Linux Defender scrolls the **Latest scan** card into view and moves keyboard focus there; **On this page** can return to it at any time.

While a scan runs, the progress panel shows the current file and target, the files scanned in the current target, and cumulative files scanned overall across all selected targets. The bar combines the target position with the current target percentage, so it stays monotonic across target boundaries and between daemon shards instead of resetting; native and Flatpak scans use the same ClamAV directory-depth limit so their totals match. A valid approximate file estimate keeps a smoothly moving determinate bar and notes **File estimate is approximate; progress may adjust as scanning continues.** When the estimate is unknown, missing, or exceeded, the bar switches to a visible animated indeterminate state with **File estimate is approximate; progress is indeterminate.** so it never looks blank or stuck.

Linux Defender displays clean, infected, error, or cancelled results with a file path and ClamAV detection name. Every local result also identifies the scanning engines that ran and where searches were conducted: **Results** shows **Engines** (`ClamAV`, plus `YARA-X` when the optional pass ran) and **Scanned locations** (the exact selected targets), while **Copy or Export** includes those metadata lines and the coverage diagnostics below. Headless output prints `Engines:` and `Target:` lines and reports coverage totals and warnings; JSON adds `backend`, `engines`, and `targets` alongside `skipped_count`, `excluded_count`, `skipped_symlink_count`, and optional `excluded_rules`, `skipped_files`, `warning_message`, and `nonfatal_warnings`. Saved history remains privacy-safe and stores the target count, backend suffix, redacted coverage counts, and warnings without raw target paths, so a partial or excluded scan is not mistaken for a clean scan of every target. If optional YARA-X is enabled, matches appear after ClamAV with a **Rule match (YARA)** badge and a `YARA.<rule>` name; treat them as indicators that need review, not confirmed malware, and check them individually before quarantining. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/). A cancelled scan keeps the partial result collected before cancellation. Severity badges are guidance derived from detection names, not proof of actual malware behavior. Treat critical/high detections urgently; for uncertain, low, or heuristic detections, quarantine first and investigate.

When a scan skips paths, **Results** reports the inaccessible, excluded, and skipped-symlink counts, lists the exclusion rules that matched with their counts, and explains skipped symlinks when no follow option is enabled, so an empty or partial scan is not mistaken for a clean one. The same counts, excluded-rule breakdown, and warnings are included in **Copy or Export**, headless text and JSON output, and the redacted history record. **Quarantine** moves the file to owner-only storage, hashes it with SHA-256, and verifies that hash when restoring. It is safer than deleting immediately. See [quarantine](/Linux-Defender/docs/guides/quarantine/).

Open **Fullscreen** for an expanded result view. In the **Scan details** dialog, choose **Copy** to place the displayed details on the clipboard.

The **Scan details** dialog keeps focus inside it: use `Tab` and `Shift+Tab` to move between **Copy** and **Close**. `Escape` closes it and returns focus to its **Fullscreen** opener.

When notifications are enabled and permitted by the desktop, a completed scan sends a native notification. Click the notification or use its **Open** action to return to the scan results.

## Shut down when an unattended scan finishes

In the **Shut Down When Done** card, turn on **Shut down after a clean scan** before starting a long scan, or turn on `shutdown_after_scan` for scheduled scans. When the scan finishes normally with no threats, Linux Defender asks the desktop's logind service to power off after a one-minute countdown that you can cancel, and the result is saved first. A scan that is cancelled, errors, or finds anything keeps the machine on so you can review it; a desktop that would require a password reports that instead of waiting. `shutdown_dry_run` rehearses the whole countdown without powering off.

## Optional online reputation checks

Choose **Website URL** in Scan to inspect a URL with the best available services automatically: both VirusTotal and urlscan when both API keys are configured, or whichever configured service is available. Linux Defender asks you to confirm before sending the URL to the services that will actually run it. If one key is missing, the available service still runs and the result is marked **Partial**, with an inline **Add … API key** action; no provider switch or second scan is needed. If a key is locked or unavailable, or one service fails, the ready area, confirmation and service card name the problem while the other configured service still runs. An optional **Advanced: choose one service** control is available for deliberate single-provider checks. VirusTotal URL submissions are added to its analysis dataset and may be shared with its security partners; urlscan offers **Private**, **Unlisted**, and **Public** visibility choices. Every result card shows its URL SHA-256 with **Copy Hash**, its **Duration**, and a direct open-report link. Each card also names the **Checked URL** and its **Source** — VirusTotal multi-engine URL reputation analysis and blocklists, or a urlscan.io remote browser visit and submission receipt that is not an antivirus verdict — and VirusTotal findings list the engines that reported detections with each result and category, so it is clear what checked the URL and what each provider returned. URL checks can take a while — especially VirusTotal analysis and urlscan processing. The page and confirmation warn before you start, and a cancelled or pending check is never shown as clean. URL submissions are recorded in Logs: VirusTotal URL entries keep the VirusTotal filter/type and URL SHA-256, while urlscan entries use the urlscan.io filter, **URLSCAN LOG** heading, and URL SHA-256 without storing the raw URL. Read the provider's terms and choose the visibility deliberately: [VirusTotal data use](https://docs.virustotal.com/docs/how-it-works), [urlscan visibility](https://docs.urlscan.io/pages/visibility).

VirusTotal also supports file lookups and uploads, including a bounded, user-confirmed folder-upload flow with visible progress. The single-file VirusTotal action enables only for one regular file and shows the reason next to the button when the target is a folder, symlink, unreadable path or multiple selection; folders use the separate folder-upload action. Any uploaded file leaves your device. Its result is an online reputation report, not the local ClamAV scan result. The app never uploads files or URLs automatically. Separately, the opt-in **Automatic VirusTotal hash check** card sits with the other post-scan cards below **Latest scan** on the Scan page. Its **Automatic hash check** switch is the same saved setting as the toggle in **Preferences → VirusTotal → Behavior**, where the same wait explanation and slow-check warning appear; the Scan card carries a **VirusTotal preferences** shortcut so the setting is easy to find from either place. It sends only eligible scanned file hashes — never contents — after a local scan using the active profile's rules and limits. When enabled, every scan waits for the hash check before finishing, so the scan itself does not finish until that hash pass completes or is cancelled; the progress panel names the hash phase and shows live checked-of-total progress such as **Checking file hashes with VirusTotal: 2 of 4…**. Candidate hashes are computed locally while earlier VirusTotal lookups run so hashing overlaps rate-limit waits, and identical file contents within one pass reuse the first lookup instead of spending extra quota; every checked file is still listed and logged. The check stays GET-only and never uploads contents. VirusTotal's default shared limits are 4 hash lookups per minute and 500 per day; the slow-check warning names these limits and points to **Request Limits** in **Preferences → VirusTotal** for keys that allow more. Latest scan separates the local verdict from the VirusTotal badge (**No detections** only for clean results; **Detections found**, **Not found on VirusTotal**, **Pending**, **Completed with errors** and skipped labels otherwise), and an online detection blocks **Shut Down When Done** like a local finding. The **Latest scan** cards on Overview and Statistics show the same matching VirusTotal badge and summary as Scan and Results. The automatic hash card warns that checks can take a while, especially with many eligible files or a slow network. When both providers run, the **Combined assessment** gives the short verdict first and then one detailed card per service with its status, details (urlscan visibility or VirusTotal engine counts and errors) and its own direct **Open urlscan result** or **Open VirusTotal analysis** button: a VirusTotal detection wins (urlscan returns a receipt, not a verdict), a pending analysis is not clean, and a single answered service or missing key is only partial. When one service fails, its card reports the error and the other service's details and open-report button stay available; a locked or unavailable keyring is named rather than treated as simply not configured.

## Test with EICAR

Use the built-in **Run EICAR Test** button after installation. It creates a temporary harmless, standard detection test, scans it, and removes the temporary file afterward. The result is marked **EICAR self-test** in **Latest scan** and in the unsaved **Results** view: it is not written to scan history or statistics and offers no quarantine or exclude actions. If the test file is not detected, the result says so plainly. Do not test with real malware.

## Removable and network storage

Enable **Preferences → Device Scan** to scan `removable`, `external`, and optionally `network` mounts. Set a maximum size (`0` means unlimited), a post-mount delay, notifications, optional auto-quarantine, and battery skipping. Review targets and results before opening files; never disconnect a device during its scan. Files on FUSE mounts are routed through clamd `--stream`; no configuration is required. If a mount does not start a scan, the debug log records the reason as `auto-scan skipped: … (<mount point>)` — for example disabled, disallowed type, over the size limit, on battery, or already scanned/queued.

## Speed and safety

A daemon keeps signatures in memory and is better for repeated scans. Exclusions can reduce work, but never exclude the whole target, Downloads, or documents just to make a scan finish faster. Archive limits protect against resource-exhaustion archives; configure them in [Configuration](/Linux-Defender/docs/reference/configuration/).
