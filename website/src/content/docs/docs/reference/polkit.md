---
title: Polkit approvals
description: What Linux Defender asks Polkit to approve, which policy action guards it, why no graphical prompt appears on some desktops, and how to check the helper and the session yourself.
---

Linux Defender never edits `/etc/clamav` itself and never calls `pkexec`
directly. Everything that changes host configuration goes through one small,
root-owned Rust helper, and every call is authorised by the same Polkit action.
This page explains what that means in practice and how to diagnose a prompt
that does not appear.

## What needs approval

| Task | Path | Needs approval |
| --- | --- | --- |
| Saving Database, Scanner, or On-Access preferences | App → privileged helper → host ClamAV configuration | Yes |
| Approving a plain-text ClamAV configuration file from **Preferences → Save** | App → privileged helper → host ClamAV configuration | Yes |
| Scanning, quarantining, exports, exclusions, appearance, and every other app setting | App data directory only | No |
| Closing a scan that holds a host tool open | App only | No |
| Manual or forced database update from the app | Host `freshclam` | Only when the host tool itself is protected by Polkit |
| Scheduled scans and updates | Distribution's own service and timer | No |

The helper writes only inside the ClamAV configuration directories:
`/etc/clamav`, `/etc/clamd.d`, and `/etc/clamav-unofficial-sigs`. A path
anywhere else is refused, not followed.

The helper protocol rejects a write it cannot authorise; a refusal is reported
in the app with the reason, and nothing under `/etc/clamav` changes.

## The policy action

The package installs `io.github.linux_defender.linux-defender.policy`, which
declares one action:

```xml
<action id="io.github.linux_defender.linux-defender.apply-preferences">
  <defaults>
    <allow_any>auth_admin</allow_any>
    <allow_inactive>auth_admin</allow_inactive>
    <allow_active>auth_admin_keep</allow_active>
  </defaults>
  <annotate key="org.freedesktop.policykit.exec.path">/usr/bin/linux-defender-apply-preferences</annotate>
  <annotate key="org.freedesktop.policykit.exec.allow_gui">false</annotate>
</action>
```

- `auth_admin` for inactive and remote sessions: a change from another seat or
  over SSH needs an administrator password.
- `auth_admin_keep` for the active session: after one approval the same session
  can save again for a few minutes without another prompt.
- `allow_gui` is `false`, so the helper has no path to the display. It is a
  headless tool that reads its request on standard input and writes its result
  on standard output.
- The helper must run as root, refuses a root `PKEXEC_UID`, and answers only
  the `--protocol=4` request the app sends. The helper build must match the app
  build: a version or architecture mismatch is reported as an outdated helper
  and asks to repair it, and an untrusted helper is never executed. A refusal
  is reported as a failure, never as a saved change.

The DEB ships this policy with the app and the helper packages; the RPM helper
package ships the same file. An AppImage or a Snap carries the helper binary
itself and relies on the policy that is already installed, so prefer the
distribution package when you want host configuration to work out of the box.

## When no prompt appears

Polkit needs an *authentication agent* — the small dialog service a desktop
environment provides. A minimal desktop environment, a compositor session started
by hand, or the Flatpak sandbox often has none, and the prompt cannot be drawn:

- the helper fails with a missing controlling terminal instead of showing a
  password dialog;
- Linux Defender names this case in plain language instead of showing the raw
  `pkexec` error;
- the DEB suggests an agent that fits the detected desktop.

Install and start one agent for your desktop, then retry the save:

| Desktop | Agent package |
| --- | --- |
| GNOME | `polkit-gnome` (or the GNOME Shell agent, which ships with GNOME) |
| KDE Plasma | `polkit-kde-agent-1` |
| MATE | `mate-polkit` |
| Xfce | `xfce-polkit` |
| LXQt / LXDE | `lxpolkit` |

A well-behaved desktop starts its agent with the session. To check one is
running, look for a process such as `polkit-gnome-authentication-agent-1`,
`polkit-kde-authentication-agent-1`, or `lxpolkit`:

```bash
pgrep -af 'polkit.*agent|polkit-gnome|lxpolkit|xfce-polkit'
```

On a session started from a terminal or a custom window manager, start the agent
the same way your desktop’s autostart would; it must run inside the graphical
session, not in a systemd user service without access to the display.

## Checking it yourself

The policy and the helper can be inspected without starting the app:

```bash
# The installed action and its defaults
pkaction --action-id io.github.linux_defender.linux-defender.apply-preferences --verbose

# Root-owned and executable
ls -l /usr/bin/linux-defender-apply-preferences
# Run as your own user it must refuse instead of writing anything:
/usr/bin/linux-defender-apply-preferences --protocol=4 </dev/null; echo "exit: $?"
# expected: Error: PKEXEC_UID validation failed (exit 3)

# Which session Polkit sees
loginctl session-status "$XDG_SESSION_ID"
```

`pkaction` prints the resolved defaults, which is the quickest way to tell an
installed policy from a missing one. If the action is unknown, the policy file
did not land in `/usr/share/polkit-1/actions/`; reinstall the package rather than
editing files by hand.

## What Linux Defender will not do

- It does not ship or launch a graphical Polkit agent of its own: the agent is
  the desktop's job, and an approval the session cannot prompt for is an
  approval it does not take.
- It does not silently fall back to editing host files as the user, and it does
  not keep a session open after the work is done.
- It does not edit a file outside the ClamAV configuration directories, even
  when you point it at one; such a file is read and validated only.
- The app never invokes the helper's individual steps itself: every host change
  is one request, answered by one authorisation.

See [Configuration](/Linux-Defender/docs/reference/configuration/) for every
setting the helper writes and [Troubleshooting](/Linux-Defender/docs/troubleshooting/)
for the wider list of host-tool problems.
