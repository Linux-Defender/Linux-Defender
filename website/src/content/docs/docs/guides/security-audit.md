---
title: Run the security audit
description: Review host-security signals, automatic setup actions, explicit service controls, and optional authorized deep scans.
---

The **Audit** view reports host-security signals, explains each finding, and offers explicit actions. Most checks are read-only; opening Audit runs the standard audit and **Refresh audit** runs it again without administrator authentication. The header also carries the primary **Run all security scans** action, and the **Deep scans** card offers each tool individually. Explicit actions — installing a missing allowlisted security package with **Install {name}**, starting or stopping an installed fail2ban, CrowdSec, or ClamAV daemon service, reading UFW status with administrator access, Portmaster authorization, and deep scans — ask for administrator authorization only when you choose them. Package names come only from a fixed per-distribution allowlist and are passed directly to the trusted package manager with no shell; unsupported systems still show the copyable manual command. Linux Defender never edits unrelated host configuration or remediates findings, and it never starts or stops services or installs packages when the app opens or exits.

The status card shows the Protected, Checking, or Action recommended state alongside labeled **Issues / Warnings / Passed / Unknown** counters. Reports are ordered for quick review: **Essentials** (the checks that decide the Protected status) comes first, followed by compact attention-first **Optional hardening** categories, then the **Deep scans** card, and the **Acknowledged** archive at the bottom. Optional categories and saved deep results start collapsed so checks stay visible; click a disclosure chevron or title, or press <kbd>Enter</kbd> or <kbd>Space</kbd> while it is focused, to expand or collapse details. Opening an optional category reveals its short description, one **Learn more** link to the matching heading here, and compact check rows whose warning or unknown details stay folded until opened; the page controls also carry **Learn more** guidance. Each actionable check row has **Learn more** for upstream documentation plus Install, Start/Stop, Copy, Open, or Authorize when applicable.

## How the page is organized

The status card is followed by **Essentials** in a flat list because those checks drive the Protected status. **Optional hardening** follows as compact expandable category cards covering automatic updates, firewall details, access control, intrusion detection, SSH security, and application firewalls. Cards are sorted attention first (fail, warning, unknown, checking, pass, skipped) so warning badges sit at the top, but every category starts collapsed with only its title, status mark, and chevron; opening one shows its scope description, one compact **Learn more** link, and its check rows. Warning and unknown rows inside a category also start collapsed, while actionable Install, Start/Stop, Open, or Authorize rows stay ready to use; expanded categories stay open across a refresh or service action. Its results never change the Protected status. The **Deep scans** card follows with individual Lynis, chkrootkit, and rkhunter buttons and a **Latest deep scan results** disclosure: saved results start collapsed with each tool's status, a fresh scan opens the disclosure, and repeated deep **Finding** rows start collapsed until expanded. The **Acknowledged** disclosure closes the page as a reviewed archive.

## Essentials

The flat **Essentials** list contains the checks that decide the Protected status: ClamAV installation, virus database age, the ClamAV daemon, and the active firewall manager. A missing or outdated essential item keeps the status at Action recommended; optional hardening findings do not change it. Each row expands to show its recommendation, an upstream **Learn more** link, and Install or Start/Stop when the host supports the action. Acknowledging a warning removes it from the Protected/Action summary and moves it to the bottom **Acknowledged** archive.

## Optional hardening

The informational **Optional hardening** categories are compact cards sorted attention first: a category with a warning, failure, unknown result, or explicit action sits near the top, while quiet passing categories follow and skipped categories sit last. Every card starts collapsed to keep the page compact, showing its title, status mark, and chevron; opening a card reveals a short scope description, one compact **Learn more** link to its detailed section below, and the check rows. Open or close a category with its title button (or <kbd>Enter</kbd>/<kbd>Space</kbd>); single-check categories hide the repeated row title, and warning or unknown rows reveal their recommendation and actions when expanded. Findings here are informational and never change the Protected status.

## Acknowledging findings

A warning can be **Acknowledged** from its row. Linux Defender stores a fingerprint of the finding and stops counting acknowledged items toward the Protected/Action summary; **Revoke** restores them. Acknowledged findings stay visible in the **Acknowledged** disclosure at the bottom of the page as a reviewed archive. This is a local record only — it does not change the underlying host setting.

## Show or hide optional items

Select **Hide missing optional items** to hide only optional entries reported as missing or not detected. This changes the view, not the audit totals: installed or inactive components, unknown results, essential findings and the Protected/Action recommended summary stay unchanged. Clear the checkbox to show them again.

## ClamAV health

This section reviews ClamAV installation, virus definitions, the ClamAV daemon, the Freshclam automatic-update service, and optional scheduled scans. The Components view carries the per-component status, **Install {name}** for missing ClamAV components, **Start/Stop clamd** for the daemon, and copyable per-distribution setup commands as the manual fallback, with a **Learn more** link to the matching upstream ClamAV manual page.


## Firewall inventory

The firewall check inventories supported host components independently: UFW, firewalld, native nftables rules, legacy or compatibility `iptables` rules for IPv4 and IPv6, and the optional Gufw, Firewall Config, and Plasma Firewall interfaces. A package, graphical interface, startup setting, active-exited service, or non-empty ruleset is not by itself evidence that the host accepts or blocks incoming traffic.

[Plasma Firewall](https://github.com/KDE/plasma-firewall) is a KDE settings module that manages UFW or firewalld; it is not a separate firewall. Its presence, like Gufw or Firewall Config, is inventory only and does not make the host protected or require an interface to be installed.

For UFW, the audit reads `ufw status verbose` and accepts only its explicit runtime state. It reports the stated default incoming policy and qualifies any rule exceptions; it does not infer that UFW is active from its configuration file, package, or service state. For firewalld, the audit makes only a non-activating system-bus ownership query. A bus owner establishes that firewalld is present on the bus, not that its runtime is ready or that zones protect this host. It deliberately does not call firewalld methods, `firewall-cmd`, KDE helpers, polkit, or KAuth: upstream firewalld authorization may request interactive authorization. See the [UFW manual](https://manpages.ubuntu.com/manpages/jammy/man8/ufw.8.html), [firewalld authorization implementation](https://raw.githubusercontent.com/firewalld/firewalld/main/src/firewall/server/decorators.py), and [firewalld command reference](https://firewalld.org/documentation/man-pages/firewall-cmd.html).

Where the host permits access, native kernel rules are examined independently. nftables inspection considers only live, non-dormant filter base chains attached to `input`; `iptables-save` and `ip6tables-save` inspect each family's filter `INPUT` policy. IPv4 and IPv6 remain separate evidence. A restrictive default policy supports only that default-policy finding, and permitted or custom rule exceptions remain qualified. NAT, `FORWARD`, Docker or other non-empty rules, ordinary named chains, and comments do not prove host-input protection; neither does this bounded inspection prove full network reachability. See the [nftables manual](https://netfilter.org/projects/nftables/manpage.html) and [iptables-save manual](https://man7.org/linux/man-pages/man8/iptables-save.8.html).

Missing policy-inspection tools, permission denial, malformed or incomplete output, and timeouts are **Unknown**, not proof that a firewall is disabled. Unconfirmed optional graphical interfaces are **Skipped**. UFW and a firewalld bus owner can indicate a potential concurrent-manager situation, but do not prove a rule conflict. nftables and iptables are overlapping kernel-rule engines rather than competing firewall managers. These firewall probes never enable an alternative firewall, acquire root access, open an authorization dialog, or change firewall configuration.

Expand **Open Ports** for a table of TCP listeners and bound UDP sockets with protocol, numeric port, local bind address, address family and any process name/PID the host exposes. The summary counts distinct port numbers, so one port can have more table rows when several addresses or protocols bind it. A listening socket is not proof of reachability through a firewall; partial observations retain available rows, and unavailable observations are not treated as an empty result. Process attribution may be unavailable because host permissions do not expose it or the process exited during the snapshot.

When UFW is **Unknown** and a trusted host executable is available, **Check UFW with administrator access** explicitly asks for a graphical administrator prompt to read the fixed `ufw status verbose` command. It does not change firewall settings, does not authorize the other probes, and cancellation leaves the existing findings unchanged. A successful result applies only to the current view; **Refresh Audit** performs the standard unprivileged audit again.

## Access control

The audit reviews the mandatory-access-control indicators: AppArmor `enabled` plus a mounted securityfs interface, and SELinux via `getenforce` with `/sys/kernel/security/lsm` and `/sys/fs/selinux/enforce` as fallbacks. Only one major LSM can be active; if Smack or TOMOYO is active, the SELinux row is omitted rather than reported as a false negative; the AppArmor row is omitted only when SELinux is active or its parameter cannot be read. The AppArmor row is also omitted when its `enabled` parameter is unreadable or SELinux reports enforcing/permissive; an unmounted securityfs yields a Warning row. Failed or unavailable SELinux probes omit the SELinux row; an unrecognized mode is reported **Unknown**.

Other host permissions and distribution differences can also produce **Unknown**. A passing status summarizes only checks Linux Defender could perform, not a security guarantee.

## Automatic updates

This section checks `unattended-upgrades` (`APT::Periodic::Unattended-Upgrade`), `dnf-automatic.timer` when `dnf` is present, or openSUSE's `os-update.timer`, and reports pending reboot markers from `/var/run/reboot-required` or `/run/reboot-needed`. A missing or undetermined updater is **Unknown** rather than a pass, and optional scheduled scans are informational.

## Service controls

An installed **fail2ban** or **CrowdSec** row shows a primary **Start fail2ban** / **Start CrowdSec** button while the service is stopped and a **Stop fail2ban** / **Stop CrowdSec** button while it is active. A missing Intrusion Prevention row offers **Install fail2ban** through the fixed package-install allowlist, and the ClamAV daemon row offers the matching install or Start/Stop control. Choosing one opens graphical administrator authorization for only that fixed allowlisted target or unit and action (`systemctl start|stop fail2ban|crowdsec|clamd`). Linux Defender invokes trusted root-owned system paths directly with no shell, changes nothing when authorization is cancelled, and reports and refreshes the audit on success. Fedora Atomic package installs report that a reboot is needed to finish applying the change; unsupported systems keep the copyable distribution command.

These controls are always explicit and manual. Linux Defender never starts or stops fail2ban or CrowdSec when the app opens, refreshes, minimizes, or exits, so closing the app leaves the service running. A running service can still be reviewed and stopped from its Audit row; **Refresh audit** rechecks the current unit state.

## SSH security

SSH rows report whether the SSH server is active, read the effective configuration when available, and flag root login, password authentication, and X11 forwarding settings. A stopped SSH server reports no remote SSH attack surface rather than claiming the configuration was checked.

## Application firewalls

The application-firewall checks report Portmaster and OpenSnitch independently. OpenSnitch's service and local graphical interface have separate rows: a running service does not prove traffic is filtered, and an installed GUI does not prove a connected daemon. When a GUI target is found, **Open OpenSnitch** explicitly requests a host GUI launch; a successful launch request does not prove a window appeared. Unconfirmed optional components are **Skipped** and unavailable probes are **Unknown**, not proof of absence.

Portmaster is optional and inventory-only when not detected. When Portmaster rejects a stored token, Linux Defender clears it so authorization can be requested again; **Authorize** remains an explicit action.

## Network connections

**Network** is a separate sidebar view, not an Audit check. It takes a current snapshot when opened and when you choose **Refresh**; it does not change the Audit summary or the opt-in deep-scan behavior. The snapshot lists listening or bound TCP and UDP sockets and observed connections with protocol, state, reachability, service, local endpoint, remote endpoint when there is one, and the available process name and PID. A reachability pill states whether a listener is **Reachable from the network**, **This computer only** (loopback, or bound to the `lo` interface), or an **Outgoing or connected** flow, and a well-known port is named beside the endpoint, for example `HTTPS · 443`. Search matches ports, service names, numeric addresses, process names, and PIDs; **All**, **Listening and bound**, and **Connections** narrow the current snapshot. Switch between **By Socket** and **By Program** to group the same snapshot either as individual endpoints or as one card per owning process, with each program card showing its PID and socket count. Sockets without process attribution remain visible in a dedicated unknown-owner group instead of disappearing.

Each endpoint has its own copy control. Copies retain the port, use brackets around IPv6 addresses, and retain a valid interface qualifier where the host reports one. A remote endpoint is explicitly unavailable for an unconnected or wildcard socket; it is never guessed. Process attribution can be unavailable because host permissions do not expose it, or because the process exited while the snapshot was taken. It is not evidence that no process owned the socket.

The labels **Local address** and **Remote address** describe socket ends only. A snapshot cannot reliably establish who initiated a connection; a listening or bound port does not establish reachability through a firewall; and it cannot show NAT/WAN mappings, traffic, packet captures, persistent monitoring, or the destinations of UDP `sendto` calls. It also does not perform remediation, persist snapshots, prompt for root access, or inspect command lines, environments, or executable paths. The snapshot names its session scope (`user` for every listing this app takes, with `privileged` reserved for an escalated read), so a consumer never has to guess; no administrator listing is requested.

The view uses the host [`ss` socket inventory](https://manpages.ubuntu.com/manpages/jammy/man8/ss.8.html) supplied by `iproute2` through the existing host wrapper, including Flatpak's host route. Missing tools or permission, invalid or incomplete output, timeouts, and output limits are shown honestly as partial or unavailable rather than as an empty or complete result. A partial snapshot preserves valid rows and says when its socket limit was reached.

For an eligible public, unscoped IP address, the VirusTotal icon opens that IP's report in the browser only after a confirmation names the exact address and explains the external disclosure; cancellation opens nothing. The browser request shares that IP with VirusTotal/browser services; it sends no port, process data, or API key and is never automatic. Private, special-purpose, scoped, or wildcard addresses retain a disabled VirusTotal icon whose reason is available in its tooltip rather than inline prose. Do not use the report for sensitive addresses: [VirusTotal's IP documentation](https://docs.virustotal.com/reference/ip-info) warns that queried indicators enter its dataset. The conservative eligibility rules exclude special-purpose space documented by the [IANA IPv4](https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml) and [IPv6](https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml) registries. A report is contextual information, not a safety, reputation, reachability, or security guarantee.

## Deep scans

The **Run all security scans** action in the page header performs [Lynis](https://cisofy.com/lynis/), `chkrootkit`, and [rkhunter](https://rkhunter.sourceforge.io/) in sequence; the **Deep scans** card also starts each tool with **Run {tool}**. Nothing runs automatically on page open, and one tool failing no longer hides the results of the other scans. Missing tools show **Install {name}** in their result alongside the copyable command; after a successful install the matching deep scan starts. Expect an administrator prompt where the host requires one and several minutes of run time, and run them only on systems you are authorized to assess. Deep-scan tools are resolved only from trusted root-owned system paths, never from `PATH`; the same trust rule accepts root-only executables such as Arch's `0700 root:root` rkhunter, so an installed tool is not misreported as missing. Cancelled authorization reports **Skipped**. `chkrootkit` and `rkhunter` share one **Rootkit Detection** section; both results stay visible when scans run in sequence, and refreshing the standard audit preserves completed deep-scan results. Restored results appear in the collapsed **Latest deep scan results** disclosure with each tool's status; a fresh scan opens it, and repeated **Finding** rows stay collapsed until you expand them for the recommendation, upstream **Learn more**, and **Acknowledge** action. `chkrootkit` also needs `netstat` from `net-tools` on the host — without it the scan reports "can't detect netstat variant" and the view offers **Install net-tools** plus the matching manual command. Missing tools are marked optional and never make the audit fail by themselves. These are complementary checks, not replacements for host ClamAV, and their results are not a security guarantee.

| Status | Meaning |
| --- | --- |
| Pass | Expected condition or no actionable deep-scan finding |
| Warning | Reviewable condition |
| Fail | Condition or finding needing attention |
| Unknown | State could not be determined |
| Skipped | Inapplicable, unavailable, optional, or not authorized |

Review upstream documentation and back up configuration before acting on a recommendation.
