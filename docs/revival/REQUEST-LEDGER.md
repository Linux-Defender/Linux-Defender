# Request ledger

The same asks were resent many times because earlier runs lost them between
provider failures. This page is the answer to "did you actually do it": one row
per request, the file that carries it, and the check or measurement that proves
it. If a row says **open**, it is not done and should not be described as done.

Rows are additive. Nothing is removed when a later request supersedes it; the
superseded row says so and points at the replacement.

## Release

| Request | Landed in | Proof |
| --- | --- | --- |
| Publish 0.7.6 with all formats | GitHub release `v0.7.6` | 15 assets, same names as 0.7.3-0.7.5; `sha256sum -c SHA256SUMS` 14/14; RPM `.asc` good signature |
| Flatpak must actually ship | `linux-defender-x86_64.flatpak`, `-aarch64` | Bundle imported into a throwaway ostree repo, checked out (30 MB), `files/bin/linux-defender --version` prints `linux-defender 0.7.6` |
| AUR recipes re-pinned after the release | `aur/*/PKGBUILD`, `.SRCINFO` | `scripts/pin-aur-release.py v0.7.6`, `pkgver=0.7.6`, `_commit=ae87804a...` |
| Do not repeat the unsigned-tag mistake | `ai/skills/linux-defender-release/SKILL.md` | Skill dispatches the signer and verifies `git tag -v` before Release; recovery path documented |

## Site

| Request | Landed in | Proof |
| --- | --- | --- |
| Install is the primary action, like clamui.com | `website/src/components/Hero.astro` | Live page: `Install Linux Defender`, `Star on GitHub`, `Open the repository` |
| Keep the old build/test destination, as a secondary area | `InstallTabs.astro#build-and-test` | Section still present; hero chip links to it |
| Format chips above the install buttons | `Hero.astro` | `Flathub · Flatpak · .deb · Arch Linux · AppImage · Source` |
| Engine / Runtime / License facts | `Hero.astro` `dl` | Live page carries `Host ClamAV, never bundled`, `GTK 3 + WebKitGTK 4.1`, `MIT` |
| No development wording on the front page | `ProductPreview.astro` | `scripts/check-release-copy.py` (proven to fail on the old sentence) |
| Site and app must share one palette | `website/src/styles/global.css`, `--status-*` | `scripts/check-palette-parity.py` compares accent, foreground, warning, danger and seven status tokens in both schemes |
| Explain what the states mean | `ProtectionStates.astro` | Home page section "How to read protection status" in the app colours |
| RSS feed must work | `website/astro.config.mjs` | Channel link now carries `/Linux-Defender`; `scripts/check-rss-feed.py` asserts it |
| Header must not overflow on phones | `Nav.astro` | Playwright `hOverflow: 0` at 360/390/640/768/1024/1280/1440; `scripts/check-button-display.py` guards the `hidden` trap |

## App

| Request | Landed in | Proof |
| --- | --- | --- |
| No pink on a healthy machine | `desktop/src/styles.css` | Caution states use amber; harness measurement in light and dark shows cream/amber caution and red only for error; `scripts/check-semantic-colors.py` |
| Accent parity with the site | `desktop/src/styles.css` | `#157f3d` / `#7ce38b` with matching foregrounds, asserted by the parity check |

## Repository

| Request | Landed in | Proof |
| --- | --- | --- |
| Guards instead of promises | `scripts/check-*.py`, `scripts/check-all.sh` | Every new guard was proven by reintroducing the defect and watching it fail |
| Record everything | `docs/revival/CHAT-AND-PROJECT-AUDIT.md` | Rows 263-270 cover the release, the recovery, the caption, the skill, the RSS root and the caution colours |
| Documentation for every script | `docs/documentation/SCRIPTS.md` | New entries for each guard |

## Open

| Request | Why it is open |
| --- | --- |
| Regenerate every screenshot for the current UI | The shipped set predates the amber change. Refreshing it needs a new capture pass plus an AppStream re-pin to the commit that adds the images (the pin is a blob at a full SHA), so it is a two-commit change, not an edit. |
| Port the remaining upstream components (`ShareButton`, `Comments`, `Versioned`) | Additive ports, not started; comments need a giscus decision. |
| Translation parity (#497/#498) | Catalogues lag the newest strings. |
| Upload the repo to DeepWiki | The repository is not indexed there yet, so the tool answers "Repository not found". |
