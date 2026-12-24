---
title: Find your way with the Guide index
description: Use the in-app Guide index and On this page bars to reach every view, section, preference, and guide without hunting for hidden content.
---

Linux Defender keeps every existing view in its original sidebar position and adds a book-style **Guide index** to make the whole app easier to scan.

## Open the Guide index

**Guide index** sits in the sidebar footer directly above **Preferences**. The same destination is available from the compact **On this page** bar at the top of every data view and from the Preferences help row.

The search and result-count toolbar sits directly below the index summary, above **Start here**, so filtering stays visible before the longer lists. The index has four parts:

1. **Start here** cards for a first scan, reviewing findings, checking system security, and tuning settings with direct guide links.
2. **App views** in sidebar order. Each card opens the view and lists its sections as direct jump links.
3. **Preferences** grouped exactly as in Preferences, with a direct link to every one of the 12 categories, including the combined YARA Rules page.
4. **Documentation and guides** grouped exactly as the documentation sidebar, with every guide, reference, and contributing page opening in your browser.

Use the search field to filter views, sections, preference categories, and guides by any word. Clearing the field restores the full index.

## Layout on different window sizes

The same destinations and section order stay in place at every supported window size. **Start here** stays a balanced two-by-two grid on ordinary windows, becomes four across when the window is 1100px wide or more, and stacks in one column on narrow windows. The **On this page** bar stays one thin row everywhere: the label and **Guide index** button keep their ends fixed while the middle lane shows every visible section chip only when all of them fit at natural width. When they do not fit, the lane becomes a compact **On this page** select listing the same sections, so nothing is clipped, faded, or scrolled off-screen and the bar never wraps a thicker second row; at 440px and narrower **Guide index** keeps its open-book icon and accessible name. At 720px and narrower the sidebar remains one horizontally scrollable rail in its original order, and opening a view scrolls its active item into view. Wider controls follow the same content-width logic: Scan Profile fields and preference, result, and config rows wrap their controls below copy instead of crushing it, Preferences keeps its wrapped category tabs open at every width instead of a compact category select, Scan actions stay single-column except between 600–720px and at 740px and wider, and the header at 600px or narrower keeps an icon-only folder button, a short **Quick Scan** label, and compact window controls on one non-wrapping row. In the default system-titlebar mode the page title ellipsizes rather than overlap the actions, and the folder action stays icon-only at 721–880px beside the full sidebar so the widest title stays whole when Cantarell falls back to DejaVu Sans; preference field controls keep an 18rem flex basis so selects and longer translations stay unclipped, and the Preferences Back/title/Save header remains on one row down to 360px with 32px controls in the compact grid.

## Jump within a page

Every data view now starts with a compact **On this page** bar below its header. Its buttons scroll straight to that section and move keyboard focus there, so lower cards stay easy to find without moving or removing them. The bar also carries a **Guide index** button for jumping to the complete table of contents.

Section links include the Protection Status, Latest scan, Protection checks, and Quick Actions blocks on Overview; scan overview, targets, latest scan, shutdown, and Full System Check on Scan; definitions, update, and log on Database; history and daemon logs on Logs; host tools on Components; storage and files on Quarantine; trends and metrics on Statistics; Audit's status, Deep scans, Essentials, Hardening checks, and Acknowledged sections; network snapshot and filters; Profiles; and Results panels. Chips appear only when their section exists on the page: **Latest scan** appears after a scan, **Acknowledged** after a check is acknowledged, and Results panels after a result is available (the latest scan stays visible if the result has not been saved yet). Choosing a Logs chip switches to the matching Logs tab, and Scan chips leave Website URL selected for the shared scan overview while switching to Files & Folders for sections inside that panel.

## Contextual guides in Preferences

Each Preferences category now selects its matching **Learn more** destination in the help row: behavior and scanner guidance, exclusions, device scanning, database timeout, scheduling, on-access safety, the combined YARA Rules page (YARA-X card with local rules inside), online checks, urlscan URL inspection, diagnostics, and host configuration save. Appearance, Language, and System Information keep their own section-level **Learn more** links in Behavior, while the combined YARA Rules page keeps **Learn more** links on its top YARA-X card and its Local ClamAV YARA rules group. Choosing a preference from the Guide index opens Preferences, selects that category, scrolls its panel into view, and moves keyboard focus there.

## What stays the same

The Guide index is additive. Sidebar item order, page headers, cards, and lower sections keep their existing order and behaviour; responsive rules only adapt how those same items wrap or scroll in narrower windows. Keyboard shortcuts and the About dialog keep their existing navigation behaviour. The index does not send anything externally; it only opens documentation pages in your default browser when you choose them.
