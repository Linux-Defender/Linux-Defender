---
title: Keyboard shortcuts
description: Every keyboard shortcut in the Linux Defender desktop app, with focus and modal rules.
---

Shortcuts are handled by the desktop frontend and work in every window and on every distribution. They are disabled while a modal dialog is open, while you are typing in an input, and for repeated key-down events. The navigation shortcuts, `Escape`, and the tab-strip arrow keys are also listed in the app under **About → Keyboard shortcuts**.

| Shortcut | Action |
| --- | --- |
| `Ctrl+0` | Overview |
| `Ctrl+1` | Scan |
| `Ctrl+2` | Database |
| `Ctrl+3` | Logs |
| `Ctrl+4` | Components |
| `Ctrl+5` | Quarantine |
| `Ctrl+6` | Statistics |
| `Ctrl+7` | Audit |
| `Ctrl+8` | Network |
| `Ctrl+,` | Preferences (also available in the application menu) |
| `Ctrl+S` | Go to Scan and start a scan |
| `Ctrl+U` | Update the host ClamAV database |
| `Ctrl+Q` | Request quit (the close prompt still appears) |
| `Escape` | Close the open menu or dialog |
| `Arrow Down` / `Home` / `End` | Move through an open menu |
| `Arrow Left` / `Arrow Right` / `Home` / `End` | Move between tabs in the focused tab strip (Scan type or Logs view) |
| `Tab` / `Shift+Tab` | Move through controls; modal dialogs keep focus inside the dialog |

The sidebar footer also offers **Results**, **Profiles**, **Guide index**, and **Preferences**. Every data view adds a one-row **On this page** bar with section jump chips that fit naturally or a compact **On this page** select when they do not, plus the same **Guide index** route. Section chips and options appear only for sections present on the current page, so conditional blocks never show dead links; choosing a Logs section switches to the matching Logs tab. The header has a direct **About** button; the application menu keeps Preferences and Quit. `Ctrl+Q` never skips the close confirmation: an active scan first shows the scan-close dialog.

If a shortcut appears not to work, check that focus is not inside a text field and that no dialog is open. On Wayland, keyboard shortcuts belong to the focused window; click the Linux Defender window first.
