---
title: Set preferences
description: Choose app behavior, host ClamAV options, device scans, and diagnostics.
---

Open **Preferences** with `Ctrl+,`. Most app preferences and exclusions save immediately. **Scheduled** needs **Save & Apply** to persist their settings and provision the scheduler; changes to host `freshclam.conf` or `clamd.conf` also need **Save & Apply** and elevated host access. Non-privileged edits save on section exit, and all pending privileged edits are batched into one save when you leave Preferences or quit.

## Choose the right page

| Task | Page |
| --- | --- |
| Language, launch at login, close behavior, tray startup, live progress, limited local audit scan, manual update timeout, theme and desktop accent, window title bar | Behavior |
| Select ClamAV mode and socket | Scanner |
| Schedule recurring scans | Scheduled |
| Definition update settings | Database |
| Local YARA rules folder and optional YARA-X engine with YARA Forge rule package | YARA Rules (YARA-X card first, local ClamAV group inside) |
| Global exclusion records | Exclusions |
| Mounted-device scanning | Device Scan |
| On-access ClamAV monitoring | On-Access |
| VirusTotal API key | VirusTotal |
| Debug logging | Debug |
| urlscan.io API key | urlscan.io |
| Explicit batched save of pending privileged edits | Save |

For every raw key, default, location, and host boundary see [Configuration](/Linux-Defender/docs/reference/configuration/).

## Start at login

**Preferences → Behavior → Startup → Launch at login** writes a user autostart entry so Linux Defender starts when you sign in; turning it off removes the entry. Flatpak installs start through `flatpak run`. The choice is stored as `launch_at_login` and is separate from **Start in System Tray**, which only hides the window on an ordinary launch.

## Window appearance

**Preferences → Behavior → Window Appearance** has a **Use System Title Bar** checkbox. It is enabled by default, so the desktop keeps drawing the window title bar and controls. Clear it to let Linux Defender draw an in-window header bar with minimize, maximize or restore, and close controls; the header also remains a drag handle for moving the window. The choice is stored as `use_system_titlebar` and takes effect after restarting the app. Closing, minimizing, or maximizing still follows the same scan guard and close policy as the system controls.

## Theme and desktop accent

**Preferences → Behavior → Appearance** offers **Automatic (system theme)**, **Light**, **Dark**, **High Contrast**, **Sepia**, and a custom stylesheet. **Automatic (system theme)** follows the desktop colour preference before the first paint; the explicit choices do not. Tick **Match desktop accent color** to follow the desktop accent instead of the default Guardian green in the Automatic, Light and Dark themes. The choice is stored as `appearance_system_accent`, applies immediately and survives a restart; it is off by default. High Contrast, Sepia and custom stylesheets keep their own accent and disable the checkbox so the opt-in never promises a change the theme ignores.

## Entering numeric values

Number fields use a native, labelled input with themed pointer-only `−`/`+` helpers; arrow keys and typing work as usual. Values are committed on blur or Enter, and empty, non-numeric or out-of-range input is rejected instead of being coerced to zero. Bounds are 1–1440 minutes for update inactivity, 0–10000 GB for device size, and 0–60 seconds for scan delay.

## Diagnostics and system information

**Components** (`Ctrl+4`) starts with a **Host environment** card showing the detected host family, installation format (Flatpak, AppImage, Snap, DEB, RPM, AUR, or Nix), and whether automatic install is available for this host. Below it, host ClamAV binaries and daemon state carry **Install {name}** actions for missing components and **Start/Stop clamd** for the daemon, with the exact install/update commands for the current distribution as the manual fallback and **Learn more** links to the matching ClamAV manual pages. Detection works in every package format; unsupported and NixOS hosts keep the copyable setup commands as the manual path. Every install or service action asks for administrator authorization and runs only when you choose it. Other views also carry a **Learn more** link beside their header actions. In Preferences, a **Learn more** link at the top and beside Appearance, Language, the YARA-X card and its Local ClamAV YARA rules group, and System Information opens the matching settings or YARA guide. Preferences → **Debug** offers **System Information**, **Copy System Info** and **Export Logs**; include those in reports after redacting private paths. Device auto-scan skip reasons are recorded in the debug log as `auto-scan skipped: …`. At **Info** or **Debug** level, core operations also record their `domain.action` name, duration and failure detail, and an enabled automatic VirusTotal pass records scheduled, started, completed, skip and timeout lifecycle counts and warnings without logging file contents or API keys; the default remains **Warning**.

## Language

Open **Preferences → Behavior → Language** to use **Automatic (system language)** or choose `de`, `en`, `es`, `et`, `fr`, `hu`, `it`, `nb`, `pt_BR`, `sv`, `tr`, `vi`, or `zh_CN`. Restart Linux Defender after changing the selection so the core, CLI, tray, and desktop load the same catalog. The **Restart Now** button performs the restart in place and refuses while a scan is running. See [translation](/Linux-Defender/docs/contributing/translating/) for regional locale normalization and plural-form conventions.

## Database update timeout

In **Preferences → Behavior → Database Updates**, set **Update inactivity timeout (minutes)** to a whole number from 1 to 1440. It saves automatically and applies to manual and forced updates started afterwards. The default is 10 minutes; zero does not disable the timeout.

The timeout measures time without any `freshclam` standard-output or standard-error bytes, not total update duration. An update that continues producing output can run longer than the configured limit. Updates requested by signaling the existing service do not use this limit.

## Limited local malware scan

**Preferences → Behavior → Scan Behavior → Include limited local malware scan** sets `audit_limited_scan` and is off by default. When enabled, opening **Audit** or selecting **Refresh audit** also runs a bounded, non-recursive local ClamAV scan of top-level files in `/etc`, `/home`, and `/tmp` after the audit checks, then reports the file and threat counts. The same checkbox is in the Audit controls and the **Quick actions** header on **Overview**, and the three controls stay in sync. The limited scan uses the shared **Latest scan** and **Results** pipeline; when **Automatic hash check** is enabled, its eligible hash pass applies to the limited scan targets too, and it never triggers **Shut Down When Done**.

## Global scan exclusions

Open **Preferences → Exclusions**. Use **Add Files** or **Add Folders** to choose one or more files or folders with the native dialog. Alternatively, enter an absolute file path or a pattern such as `*.tmp`, then choose **Add**. Manual absolute paths are file exclusions; use **Add Folders** for directory exclusions.

Use an entry's checkbox to enable or disable it without removing it. Changes save immediately.

## Host configuration warning

Database, Scanner, and On-Access settings change host `/etc/clamav`, not Flatpak files. They need the trusted canonical native `/usr/bin/linux-defender-apply-preferences` helper and polkit approval. Native helper readiness does not depend on unavailable automatic-install support or installed-package metadata; a successfully reported version or architecture mismatch is reported as outdated and prompts repair, while every untrusted helper remains blocked. Flatpak continues to validate its host package state. See [Polkit approvals](/Linux-Defender/docs/reference/polkit/) for the policy action, the desktop agent each environment needs, and the checks that show whether the helper is installed correctly. Where offered, automatic setup requires explicit action and validates matching newly published, signed Rust release assets. Its protected-host protocol rejects unauthorized or invalid writes; if the helper is unavailable, saving fails without modifying host configuration. Exclusions and normal application settings remain local to Linux Defender.

In **Preferences → Scanner**, **Daemon Status** reports **Daemon connected** when the daemon answers, **Using clamscan because the daemon is unavailable** when the default Auto mode falls back to standalone scanning, and **Using clamscan** when that backend was chosen explicitly. The clamd connection error is reserved for an explicit daemon choice or a case where clamscan cannot take over.

## Local YARA rules

In the **Local ClamAV YARA rules** group of **Preferences → YARA Rules** (inside the top **YARA-X** card), choose a folder containing rules you trust. One MIT-authored, EICAR-test-only rule ships by default for standalone `clamscan` scans; clear or replace `<data-dir>/yara/linux-defender-default.yar` to disable it. Only regular `.yar` and `.yara` files with UTF-8 names are loaded, bounded to 1,000 files / 8 MiB each / 64 MiB total. ClamAV supports a subset of YARA syntax; the standalone `clamscan` backend passes the configured system database together with those rule files. Local YARA rules do not install or update third-party ClamAV feeds.

## YARA-X rules

**Preferences → YARA Rules → YARA-X** leads that page and configures the optional second engine. **Enable YARA-X Rules** is off by default; turning it on downloads the selected **Core**, **Extended**, or **Full** rule package from [YARA Forge](https://yarahq.github.io/) after GitHub's published SHA-256 checksum verifies it. Rules that YARA-X cannot compile are skipped and counted, and the rule source and compiled file are stored owner-only under `<data-dir>/yara/`. While Linux Defender runs it checks for a new package once a week; **Update Rules Now** checks immediately, and only one update runs at a time across windows and the CLI.

YARA-X runs after ClamAV on scans started in Linux Defender and on device scans, with the same exclusions. Scheduled scans use ClamAV only. Matches appear as **Rule match (YARA)** threats named `YARA.<rule>` and are indicators rather than confirmed malware: **Quarantine All**, device auto-quarantine, and `linux-defender scan --quarantine` leave them in place for individual review. See [Scan with YARA rules](/Linux-Defender/docs/guides/yara/) for tiers, file limits, licenses, and the `linux-defender yara` commands.

## Website URL inspection

**Website URL** in the Scan page checks the URL automatically with both VirusTotal and urlscan when both API keys are configured, or with the configured service when one is missing. One confirmation sends the URL to the services that will run, and the page shows a conservative **Combined assessment** followed by one detailed card per service with its status, details, errors and a direct **Open urlscan result** or **Open VirusTotal analysis** button; a missing key is shown inline with an **Add … API key** action and the result is marked **Partial** instead of clean. A VirusTotal detection wins, a still-pending or failed analysis is never called clean, and urlscan returns a submission receipt for later review, not a verdict. Every result card shows its URL SHA-256 with **Copy Hash**, its **Duration**, and a direct open-report link. The card names the **Checked URL** and **Source** (VirusTotal multi-engine URL reputation analysis and blocklists, or a urlscan.io remote browser visit and submission receipt — not an antivirus verdict), and VirusTotal findings expand to show each engine, result and category that reported something. URL checks can take a while — especially VirusTotal analysis and urlscan processing. The page and confirmation warn before you start, and a cancelled or pending check is never shown as clean. URL submissions are recorded in Logs: VirusTotal URL entries keep the VirusTotal filter/type and URL SHA-256, while urlscan entries use the urlscan.io filter, **URLSCAN LOG** heading, and URL SHA-256 without storing the raw URL. An optional **Advanced: choose one service** control allows a deliberate single-provider check. Configure or remove keys in **Preferences → VirusTotal** and **Preferences → urlscan.io**. If a key is missing, locked, or unavailable, or one service fails, its card explains why and the combined assessment stays **Partial** while the other configured service still runs; a locked or unavailable keyring is named instead of being treated as unconfigured. The **Automatic hash check** setting is shared by the full-width **Automatic VirusTotal hash check** card below **Latest scan** and **Details** on the Scan page and **Preferences → VirusTotal → Behavior**; both show the wait explanation and slow-check warning, the Scan card links to **VirusTotal preferences**, and the two controls stay synchronized. When enabled with a configured key, the scan waits for its eligible file-hash pass using the active profile's limits and exclusions (up to 100 files, 100 MiB per file, 512 MiB total), never uploads contents, separates the local verdict from the VirusTotal badge/summary (**No detections** only for clean results), and shows per-file results and skipped reasons in Results. The hash pass hashes candidates while earlier lookups run, shows live checked-of-total progress on the Scan panel, and reuses one lookup for identical file contents within the pass; every file is still listed and logged. VirusTotal's default shared rate limit is 4 lookups per minute and 500 per day, and both the Scan card and Preferences warning point to **Request Limits** in **Preferences → VirusTotal** for keys that allow more. Overview and Statistics show the same matching automatic badge and summary on their **Latest scan** cards. URL submission still waits for your confirmation; the separate opt-in hash check sends only hashes.



## Safe defaults

Use **Auto** backend unless you know you need daemon-only behavior; leave notifications on for scheduled scans; prefer narrow exclusions; and preserve finite archive limits. On-access scanning requires `clamd`, careful include paths, and exclusions for the scanner account to prevent loops. Start with a small path such as `~/Downloads`.

**Preferences → On-Access** shows the `clamonacc` service status and explicit **Start** / **Stop** controls; it never starts on its own. **Logs → On-Access** shows detections and log output from `clamonacc` with refresh, live updates, copy and text export. **Components** lists every host ClamAV tool, offers missing-package install actions and `clamd`/`clamonacc` controls, and provides read-only `clamconf` and `clamdtop`-style diagnostics. **Database** exposes read-only `sigtool` database inspection, signature search and file hashing, plus an explicit confirmed `clamsubmit` reporting flow. Scanner, Database and On-Access Preferences expose every safe `clamd.conf`/`freshclam.conf` directive in their advanced sections as readable cards labelled in plain language beside the exact directive key; command hooks and privilege-identity directives stay read-only.

VirusTotal and urlscan.io keys use the system keyring when available, not `settings.json`; the fallback requires explicit consent and seals the credential with a machine-bound AES-256-GCM key, so a copied settings file does not open elsewhere. Both key types are trimmed before storage: VirusTotal keys must be exactly 64 hexadecimal characters, and urlscan.io keys must be at least 16 characters with no spaces. File, folder, VirusTotal URL, and urlscan checks are optional and require confirmation. Do not submit private files or URLs you are not authorized to share.
