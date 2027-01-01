---
title: Development and packaging
description: Build and validate the Linux Defender Rust core, Tauri desktop, packages, tests, and website.
---

## Prerequisites

Python 3 is required for the built-site link checker, catalog tools, and Flatpak source generation. Linux Defender 0.8.5 is the latest published release, built on the reviewed ClamUI Rust/Tauri/React source baseline.
The previous published release was `v0.8.4`.
It follows the previous published release `v0.8.3`. It has a headless Rust core (`crates/linux-defender-core`) and a Tauri 2 desktop (`desktop/src-tauri`) with a React/TypeScript frontend (`desktop/`). The desktop needs the Linux WebKitGTK **4.1** API and GTK 3 development libraries. Python is not an application build or runtime dependency. The `Release` workflow builds the attached DEB, RPM, Arch helper (next cut), AppImage, Flatpak, classic Snap, and SBOM artifacts; Nix and the AUR recipes remain separate source paths.

### Debian or Ubuntu

```bash
sudo apt update
sudo apt install build-essential pkg-config libssl-dev libgtk-3-dev \
  libwebkit2gtk-4.1-dev librsvg2-dev libxdo-dev curl wget file \
  flatpak-builder
```

### Fedora

```bash
sudo dnf install webkit2gtk4.1-devel openssl-devel curl wget file \
  libappindicator-gtk3-devel librsvg2-devel libxdo-devel
sudo dnf group install "c-development"
```

### Fedora Atomic

```bash
sudo rpm-ostree install webkit2gtk4.1-devel openssl-devel curl wget file \
  libappindicator-gtk3-devel librsvg2-devel libxdo-devel gcc gcc-c++ make
sudo systemctl reboot
```

### openSUSE Tumbleweed / Leap

```bash
sudo zypper in webkit2gtk3-devel libopenssl-devel curl wget file \
  libappindicator3-1 librsvg-devel
sudo zypper in -t pattern devel_basis
```

Package names vary by release; confirm `pkg-config --modversion webkit2gtk-4.1`
reports a 4.1 API before building. Arch/CachyOS prerequisites are listed in the
[installation guide](/Linux-Defender/docs/installation/). All distributions
still need current stable Rust and Bun.

Install current stable Rust with `rustup` and Bun using your distribution package manager or their official installers. Confirm the tools before continuing:

```bash
rustc --version
cargo --version
bun --version
```

The Flatpak recipes use the GNOME Platform/SDK 51 and build for the host's native Flatpak architecture (`x86_64` or `aarch64`). Add Flathub and install the SDK plus the extensions into the explicit user installation before a local build:

```bash
flatpak remote-add --if-not-exists --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user --arch="$(flatpak --default-arch)" flathub \
  org.gnome.Sdk//51 \
  org.freedesktop.Sdk.Extension.node24//26.08 \
  org.freedesktop.Sdk.Extension.rust-stable//26.08
```

Clone the Linux-Defender repository and switch to `main`, the single development and release branch:

```bash
git clone https://github.com/Linux-Defender/Linux-Defender.git
cd Linux-Defender
git switch main
```

The inherited native package workflows use an Ubuntu 22.04-compatible baseline to retain the intended glibc floor. Linux Defender's modified packages still need clean builds and installation tests before any distribution claim; a local build on a newer distribution does **not** establish compatibility with Ubuntu 22.04 or older hosts.

`scripts/check-build-wiring.py` verifies this whole dev path in the static checks: `tauri.conf.json` must invoke the desktop Vite server on the pinned `127.0.0.1:1420`, `desktop/bun.lock` must exist for the frozen install, and the patched `vendor/glib-0.18.5` crate must stay wired through `[patch.crates-io]` with its soundness fix intact. `cargo machete` also runs there so unused Rust dependencies (declared but never used by any crate) fail the check.

`cargo check` and `tauri dev` stay free of vendored `glib` warnings. `vendor/glib-0.18.5` is a pinned, patched copy of the EOL glib 0.18 line required by the GTK3/WebKitGTK 4.1 Tauri stack; upstream published no 0.18.6, and the patch carries the RUSTSEC-2024-0429 soundness fix. Its crate root suppresses the two newer-Rust style lints (`mismatched_lifetime_syntaxes` and `unused_parens`) without rewriting the vendored source. `scripts/check-build-wiring.py` verifies both the reviewed tree hash and those attributes, so a future refresh cannot silently bring back the 34 warnings. The workspace manifest intentionally declares only dependencies that a crate actually uses, so the dev build stays free of unused-dependency warnings.

## Work on the app

From the repository root, install the locked frontend dependencies and start Tauri:

```bash
./scripts/local-run.sh --pull          # one command: fast-forward pull, sync deps, free port 1420, start Tauri
./scripts/local-run.sh                 # same run without pulling
./scripts/local-run.sh --verify        # every local build, test, format and static gate
./scripts/local-run.sh --audit         # canonical deep audit
./scripts/local-run.sh --pull --integrations  # pull, self-contained build, file-manager actions, dev run
```

`local-run.sh` is the single canonical command. Running `cd desktop && bun run tauri dev`
or `bun run --cwd desktop tauri dev` directly is equivalent through the same `scripts/tauri-graceful.sh` wrapper, but it does not free a stale Vite
server on port 1420, which makes `tauri dev` fail with "Port 1420 is already in use". The wrapper isolates the Tauri dev session and turns the terminal interrupt (SIGINT), SIGTERM or SIGHUP into one graceful SIGINT, waits for Vite, cargo/rustc and the app to stop, and exits 0 instead of printing `script "dev" exited with code 143` or a non-zero `beforeDevCommand` error. Neither command installs file-manager actions; run `./scripts/local-run.sh --pull --integrations` (or `./scripts/install-dev-integrations.sh` once from the repository root) if you need the Nautilus, Nemo, Dolphin/Konqueror or Thunar context menus while developing. The generated launcher starts Vite when needed, so the actions work without a separate terminal (see [Desktop integrations](/Linux-Defender/docs/reference/desktop-integrations/)).

Use the Tauri command for desktop development; do not substitute direct `cargo run`. Tauri development uses its configured `build.devUrl`, while the native custom-protocol production binary embeds `frontendDist`. `scripts/local-run.sh` wraps the same workflow from the repository root (`--deps` syncs locked
dependencies, `--run -- /path` passes a target, `--verify` runs everything and `--audit`
runs the canonical static audit); it never replaces the CI validation below.

For a **visual-only** check of the React layout without launching Tauri, start `bun run --cwd desktop dev` and open `http://127.0.0.1:1420/visual-harness.html` in a browser. That page is a development-only entry that injects mocked native IPC before the app mounts, so the real components and CSS render in a normal browser and can be inspected with screenshots, the accessibility tree, and Lighthouse. It is not part of the production build (Vite only builds `index.html`) and its mock data is not a substitute for exercising the host ClamAV bridge, helper, or event stream in the real app.

To see the **real Tauri/WebKitGTK window** (native form controls can render differently from Chromium), run the app with `bun run --cwd desktop tauri dev`, focus its window, and run `bash scripts/capture-app-window.sh [out.png]`. The script uses Spectacle on KDE/Wayland, gnome-screenshot on GNOME, grim on wlroots/Sway/Hyprland, and ImageMagick/scrot/ffmpeg on X11, then prints the PNG path; open that file with an image-capable tool. Supported assistants expose this as a `/capture-app` command, so any agent can inspect the actual desktop UI rather than assuming the browser rendering matches.

### Deep audit

Run `./scripts/deep-audit.sh` for the canonical exhaustive review (generated artifacts, every static gate, full builds/tests, parity, signatures, images, CI status, and a 23-domain agent-fleet brief). `--quick` runs only static checks and is safe from a chat turn; `--fleet` prints the brief. Any coding agent can trigger it with the `/deep-audit` command or the read-only `ld_deep_audit` MCP tool. Every failure should be fixed with a fail-closed guard in `scripts/check-all.sh`.

### Run and capture flow

The shortest known-good local flow, verified on this host, is:

```bash
cd ~/Linux-Defender && git pull --ff-only
cd desktop && bun run tauri dev
```

One command then captures **every** surface for review:

```bash
./scripts/capture-all.sh [out-dir] [--verify] [--agent]   # default /tmp/opencode/captures
./scripts/test-close-dialog.sh [out-dir]          # real X11 close-dialog test
# Wayland/WebKit content is not exposed to agent-desktop here; use the X11
# window-targeted test for the app and the browser/Lighthouse for the site.
```

It merges both capture paths: `scripts/capture-app-window.sh` for the real WebKitGTK window (native rendering), and `scripts/capture-browser.mjs` for all twelve React views through the visual harness plus the built site in both color schemes. A missing source is skipped with a message rather than failing the whole review; set `HARNESS_URL` and `SITE_URL` to use other previews. Captures go to the output directory, never into the repository — the checked-in `screenshots/` set is regenerated separately with the procedure in [DESIGN.md](https://github.com/Linux-Defender/Linux-Defender/blob/main/DESIGN.md#ui-screenshots). This gives contributors, reviewers, and coding agents the same visual evidence.

The GUI runs through Tauri/WebKitGTK. For the headless core CLI, use the native binary directly; this route must not initialize a WebKit window:

```bash
cargo run -p linux-defender-core --bin linux-defender-cli -- help
cargo run -p linux-defender-core --bin linux-defender-cli -- scan --help
cargo run -p linux-defender-core --bin linux-defender-scheduled-scan -- --dry-run
```

The `linux-defender` command preserves seven subcommands: `scan`, `quarantine`, `profile`, `status`, `history`, `help`, and `install-privileged-helper`. Keep their flags, JSON/text output, standard streams, and exit semantics compatible. `linux-defender-scheduled-scan` remains a separate executable.

The CLI accepts conventional bundled scan flags and compatible attached `history` arguments. Use `--` before a target whose name looks like an option, for example `linux-defender scan -- --virustotal`; this keeps it a scan target rather than treating it as a flag.

The installed command surface is:

```bash
linux-defender scan /path/to/target
linux-defender quarantine list --json
linux-defender profile list --json
linux-defender status --json
linux-defender history --limit 20 --json
linux-defender help scan
sudo linux-defender install-privileged-helper
linux-defender-scheduled-scan --dry-run
```

`install-privileged-helper` is the inherited manual native/source-host path. Its real installation requires root and stages a compiled helper with its polkit policy; retain it only for **mutable** source hosts. The `v0.8.5` helper packages are signed and attached to its release. Never pair a helper with a GUI from a different version. Fedora Atomic contributors must use verified RPM layering and reboot for manual repair, never this source installer against immutable `/usr`. The Flatpak rejects this host command, so do not use `sudo flatpak`.

For source-host development, build only the headless binaries, then use the non-privileged staging mode in a directory you own:

```bash
cargo build --locked -p linux-defender-core --bins
stage_dir="$(mktemp -d)"
./target/debug/linux-defender-cli install-privileged-helper --prefix "$stage_dir"
```

On a mutable native host, the actual installation is a separate, privileged action; do not run Cargo as root:

```bash
sudo ./target/debug/linux-defender-cli install-privileged-helper
```

### Debugging

Use structured Rust logging while starting the desktop:

```bash
RUST_LOG=linux_defender_core=debug,linux_defender=debug bun run --cwd desktop tauri dev
```

Use the Tauri/WebKit developer tools for frontend state and the terminal for Rust/core diagnostics. Never replace native IPC with a browser filesystem, shell, or process permission. The only frontend request boundary is Tauri's allowlisted `request` command and `linux-defender-event` event stream.

### Optional coding-agent skills

These optional, project-local skills assist compatible coding agents; they are not application dependencies and do not change the build or runtime requirements. From the repository root, install only the selected skills:

```bash
bunx skills@1.7.4 add apollographql/skills --skill rust-best-practices
bunx skills@1.7.4 add vercel-labs/agent-skills --skill vercel-react-best-practices
bunx skills@1.7.4 add addyosmani/web-quality-skills --skill accessibility
```

Do not use `-g` or bulk-install an upstream repository. Imported payloads belong in `ai/skills`; `.claude/skills` provides compatibility links. The three imported skills are locally adapted with Linux Defender enforcement rules. `skills-lock.json` records each source, selected `skillPath`, the reviewed upstream hash (`upstreamHash`), the enforced local payload hash (`computedHash`), a `locallyAdapted` flag, and the review date. Refresh only a named skill intentionally: review the upstream diff, update the imported file, and refresh both hashes and the date in the same change. `bash scripts/check-all.sh` verifies every imported skill still matches its locked local hash and that every skill is named in `AGENTS.md`, `CLAUDE.md`, or this guide, so no skill is forgotten. The `linux-defender-docs` skill owns the documentation layout: external research in `docs/upstream/`, release records in `docs/release/`, evidence in `docs/ledger/`, ClamUI fork status in `docs/clamui-fork/`, and published guides here; follow it before adding, moving, or renaming a document, then regenerate `docs/DOC-MAP.md`.

### Blog comments and the website security headers

Every `Linux Defender X.Y.Z released` post follows the [release blog post template](https://github.com/Linux-Defender/Linux-Defender/blob/main/docs/release/BLOG-POST-TEMPLATE.md) and the shape of the existing release posts: a dated slug, a local SVG cover, release/notes/download intro links, `What changed`, `Upgrading` and `Verify before you install` sections, and `featured: true` so release posts stay pinned in the blog's Featured posts group. `scripts/check-release-blog.py` fails closed when the current version has no post, when any release post drifts, or when the release-notes page is missing or misorders it; the same guard runs in `check-all.sh`, `release-readiness.py` and the Release workflow preflight before package builds or a draft release.

Blog posts carry a share control and a comment section; docs pages have neither, and `scripts/check-blog-widgets.py` fails if that flips either way. Comments are stored as
GitHub Discussions through [giscus](https://giscus.app), which needs the giscus GitHub App
installed on this repository - without it the widget renders an installation notice, so
the switch lives in `website/src/components/Comments.astro` (`GISCUS_ENABLED`).
When it is on, `website/public/_headers` must allow `frame-src https://giscus.app`,
and `scripts/check-site-security-headers.py` keeps the two in step. GitHub Pages ignores
that file and serves the widget anyway; Cloudflare or Netlify honour it, so the allowance
matters for anyone hosting the static bundle elsewhere.

The widget follows the page theme in both directions, including the theme selector
Starlight adds to docs and blog pages; the switch reads `<html data-theme>` on the client
because a static build cannot know a reader's choice.

### Automatic consistency enforcement

`ai/AI-ENFORCEMENT.md` is the canonical rules file for every assistant; the `linux-defender-enforcement` skill points to it. Everything AI lives in the `ai/` hub (see `ai/README.md`): rules, shared vocabulary, skills, commands, the Claude Code plugin, and the editor enforcement module. Only **Claude Code** and **DeepAI Code** have adapters, and both are thin links into the hub; they never replace `AGENTS.md`, git hooks, and CI. The rules are enforced, not merely documented:

- `bash scripts/check-all.sh` is the single source of truth for static checks: broken doc links, orphaned files anywhere in the repo, cross-layer contracts, version and app-identity agreement, checker-to-gate wiring, executable-bit and maintainer-script modes, source invariants (explicit Save & Apply, retired event channel, restrictive CSP), host signature database health (presence, age, EICAR), gettext (including the generated `po/TRANSLATION-REVIEW.md` human-review report, host-tool guidance, and static integration assets), skill hashes and wiring, stale branding, dead frontend modules, all eight packaging formats (including the Arch helper package, the AUR pin's ancestry and the Nix flake), format-correct file-manager assets, host-ClamAV setup guidance in app and site, Sway wiring, and website sidebar/component wiring.
- `bash scripts/audit-consistency.sh` adds the heavy builds, tests, clippy, git sync, and CI status.
- `./scripts/update-all.sh` is the single regeneration entry point: it refreshes the POT, all catalogs, the translation review report, and the documentation map, then runs `check-all.sh` to prove the tree is still consistent. Use `--full` to also regenerate locked Flatpak and Dependabot sources. Run it before committing after any source, doc, or site change so generated files cannot drift (for example, moving a translated string changes its POT line references).
- `./scripts/hooks/install-hooks.sh` installs a pre-commit hook (all static checks plus Rust format and TypeScript type-check) and a pre-push hook (the full audit).
- Consistency Audit CI runs both scripts on every push and pull request, and weekly on `main`.
- CodeQL CI analyzes all shipped languages with security and quality queries: GitHub Actions workflows, TypeScript, Python maintenance scripts, and Rust. This is the checked-in equivalent of the dynamic "CodeQL - Code Quality" analysis; `check-source-invariants.py` enforces the language set.
- Every external action in `.github/workflows` is pinned to a 40-hex commit SHA with a version comment; `check-workflows.py` fails mutable refs. Dependabot can update pinned actions while keeping the comments.

Cross-layer features are declared in `scripts/cross-layer-contracts.json`. Add an entry whenever a feature spans two or more layers (core, native runtime, frontend, website docs, packaging); `scripts/check-cross-layer.py` also derives Tauri commands, CLI subcommands, and active locales from source so a feature cannot land in only one layer.

Several scheduled workflows keep dependencies, skills, signatures, documentation links, and packaging fresh. `Refresh Dependabot sources` (`dependabot-refresh.yml`) rebuilds locked Flatpak dependency sources for Dependabot pull requests. `Upstream Freshness` (`upstream-freshness.yml`) runs `scripts/check-upstream-freshness.py` weekly: it compares each imported skill against the current upstream file and opens a review issue on drift. `Signature Database` (`signature-database.yml`) installs host ClamAV, runs `freshclam`, and executes `scripts/check-signatures.py` and `scripts/check-signature-feeds.py` weekly. Each format has a peer workflow badge, including `Build AUR` (`build-aur.yml`), which validates the app/helper PKGBUILDs and `.SRCINFO`, and `Build Arch Linux Helper Package` (`build-arch.yml`), which builds, installs, and signature-tests the x86_64 `arch/` package; `Build All Packages` calls the seven native build workflows plus Nix; `Nix` (`nix.yml`) is its own workflow because a flake build does not produce a release asset. `Packaging Sync` (`packaging-sync.yml`) runs `scripts/check-repo-consistency.py` and `scripts/check-packaging-consistency.py` weekly (with a named `check-aur-consistency.py` wrapper kept for AUR-only work), so every package format (DEB, RPM, Arch helper, Flatpak, AppImage, Snap, AUR app and helper) keeps the same version and app id, and compares reviewed packaging references from `packaging-lock.json` via `scripts/check-packaging-freshness.py`. Upstream content is never auto-merged — review provenance and license first, and never bundle an engine or signature database in any package. The URLhaus Auth-Key is redacted from all output.

ClamAV and gettext guidance is authored for this project; the contributor rules and the existing [architecture](/Linux-Defender/docs/contributing/architecture/) and [translation](/Linux-Defender/docs/contributing/translating/) pages remain authoritative. The React guidance applies to the client UI: exclude Next.js and other server-only changes. Check native accessibility in Tauri/WebKitGTK—Chrome accessibility scores alone do not prove the desktop application is accessible.

### Data compatibility

Linux Defender uses the following XDG layouts. On first startup it moves the prior ClamUI directories to these names without deleting their contents. If both old and new data directories are non-empty, startup merges the legacy files into the current tree and renames the old directory `<name>.migrated` (nothing is deleted):

```text
$XDG_CONFIG_HOME/linux-defender/settings.json
$XDG_CONFIG_HOME/linux-defender/profiles.json
$XDG_DATA_HOME/linux-defender/logs/
$XDG_DATA_HOME/linux-defender/quarantine.db
$XDG_DATA_HOME/linux-defender/quarantine/
$XDG_DATA_HOME/linux-defender/debug/
```

The Flatpak equivalents live beneath `~/.var/app/io.github.linux_defender.linux-defender/`. The first launch also checks the previous Flatpak app directory and moves the old settings and data subdirectories when the new paths are empty. Preserve atomic settings writes, unknown settings keys, existing JSON/SQLite schemas, privacy migrations, restrictive file modes, and profile/import compatibility. The core must remain GTK-widget and Tauri independent so these behaviors also work through the CLI.

### Host and privilege boundaries

Linux Defender uses host `clamscan` and `freshclam`; daemon mode also uses host `clamd` and `clamdscan`. Under Flatpak, calls cross the explicit `flatpak-spawn --host` boundary. Do not bundle or emulate ClamAV.

Protected configuration changes use the inherited authenticated protocol-v4 helper at `/usr/bin/linux-defender-apply-preferences` and `io.github.linux_defender.linux-defender.policy`. Preserve its allowlists, `PKEXEC_UID` validation, exit codes, and compatibility with an already-installed trusted helper. The helper is native Rust, not a Python wrapper. The `v0.8.5` release publishes its own signed helper packages for Debian/Ubuntu and Fedora/RHEL; the next cut adds the signed x86_64 Arch Linux helper package. The in-app installer uses published assets when available, and installing the matching package manually always works. Never bypass a failed signature check. Keep the trust boundary fail-closed; never bypass a missing or invalid signature.

## Test before a pull request

Use the [bug report or feature request forms](https://github.com/Linux-Defender/Linux-Defender/issues/new/choose) for issues, and summarize your changes and actual verification in the pull request template.

Run the applicable checks from the repository root:

```bash
bun run --cwd desktop check
bun run --cwd desktop build
cargo fmt --all -- --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

Clippy compiles the production Tauri crate, whose `generate_context!` embeds `desktop/dist`; build the frozen frontend assets before running it.

For a single command that also checks gettext catalogs, stale branding, dead frontend modules, git sync, and GitHub Actions status, run the full local audit:

```bash
bash scripts/audit-consistency.sh
```

This is the same check the weekly Consistency Audit workflow runs. Fix every failure before pushing.

Accessibility expectations, the automated axe suites, known limitations and the barrier-reporting flow are documented in Linux Defender's [accessibility statement](https://github.com/Linux-Defender/Linux-Defender/blob/main/ACCESSIBILITY.md). Run `bun run a11y` in `desktop/a11y/` for desktop changes and in `website/` for site changes; both suites check light and dark mode and fail on new violations unless an exemption records a narrow reason. Native WebKitGTK behavior still needs a manual keyboard and screen-reader check; Chromium results alone do not prove it.

Exercise the real CLI and persisted compatibility fixtures in addition to unit tests. Test clean, EICAR, cancellation, scheduling dry-run, privileged-helper rejection, and compatible CLI output. For desktop work, manually verify Tauri startup, navigation, events, native dialogs, tray behavior, and file-argument forwarding.

Recorded migration evidence includes Rust workspace tests and strict Clippy, real Tauri/AppImage/Flatpak EICAR scans through the host bridge, prior XDG JSON/SQLite/keyring compatibility, and desktop copy/ZIP-export coverage. It is not a zero-regression guarantee and does not claim exercised protected host writes, VirusTotal uploads, physical-device hardware, Wayland, or an interactive aarch64 desktop session.

## Packaging boundaries

Linux Defender currently has build definitions for all eight formats: Debian application and privileged-helper packages (amd64/arm64), a Fedora/RHEL privileged-helper RPM (x86_64/aarch64), an x86_64 Arch Linux helper-only package in `arch/` built with `makepkg`, native x86_64 and aarch64 AppImages, a GNOME 51 Flatpak (x86_64/aarch64) with Flathub manifests, a classic-confinement Snap (amd64/arm64), a Nix flake with NixOS and Home Manager modules (`flake.nix`, `nix/`), and CachyOS/Arch AUR source recipes in `arch/aur/` for the app and matching helper (x86_64/aarch64); the AUR recipes are not submitted to the AUR yet. These are packaging targets, not a tested all-distro support guarantee; the `v0.8.5` release publishes the signed native, AppImage, Flatpak, and Snap artifacts (20 assets), and the next release cut adds the signed Arch helper package, signed Flatpak bundles and `SHA256SUMS.asc` (25 assets).

A Debian release is a version- and architecture-matched application/helper pair. Flatpak declares GNOME 51 and dependencies for `x86_64` and `aarch64`, but a local build validates only its native architecture. AppImage builds natively for `x86_64` and `aarch64`; there is no cross-compilation. Fedora RPMs and the x86_64 Arch Linux helper package are helper-only. The Snap uses classic confinement so it can call host ClamAV directly, and the AUR recipes build from the pinned source commit. Every format retains the host ClamAV boundary and the same version and application id.

Build with the maintained native packaging entry points:

```bash
./debian/build-deb.sh
# Package the three binaries built on the Ubuntu 22.04-compatible baseline.
LINUX_DEFENDER_ARTIFACT_DIR=/absolute/path/to/ubuntu22/target/release ./debian/build-deb.sh dist
UPDATE_INFORMATION="gh-releases-zsync|Linux-Defender|Linux-Defender|latest|Linux-Defender-*-$(uname -m).AppImage.zsync" ./appimage/build-appimage.sh
# CI pins the embedded runtime; set APPIMAGE_RUNTIME=/absolute/path/to/runtime-$(uname -m)
# to do the same locally.
```

### Arch Linux helper packaging

`arch/build-privileged-helper-pkg.sh` is the Arch Linux helper entry point. It
builds `linux-defender-apply-preferences` with Cargo (or takes a prebuilt binary
from `LINUX_DEFENDER_ARTIFACT_DIR`), checks the ELF architecture, stages the
helper, the canonical Polkit policy and `LICENSE`, and runs `makepkg` against
`arch/PKGBUILD`. It requires a Rust toolchain plus `makepkg`, `pacman`,
`bsdtar` (libarchive), `base-devel`, `glib2` development files and `pkg-config`
on an x86_64 host, and writes
`linux-defender-privileged-helper-<version>-1-x86_64.pkg.tar.zst` to the output
directory. The package is helper-only (no GUI, no ClamAV) and does not conflict
with the app package; the AUR helper recipe uses the same package name, so
`pacman` upgrades between them.

```bash
./arch/build-privileged-helper-pkg.sh dist
LINUX_DEFENDER_ARTIFACT_DIR=/absolute/path/to/target/release \
  ./arch/build-privileged-helper-pkg.sh dist
```

A locally built package is unsigned; only a matching release package with its
detached `.pkg.tar.zst.asc` signature is eligible for the in-app installer.
`build-arch.yml` builds the package, installs it in the pinned Arch container
(`pacman -Udd`, `pacman -Qkk`, permissions and `ldd` checks), and runs the ignored
`arch_bootstrap_rejects_invalid_signature` test against a real built package.

### Fedora helper RPM packaging

```bash
./rpm/build-privileged-helper-rpm.sh dist
LINUX_DEFENDER_ARTIFACT_DIR=/absolute/path/to/ubuntu22/target/release LINUX_DEFENDER_RPM_ARCH=x86_64 ./rpm/build-privileged-helper-rpm.sh dist
```

The scripts can produce local `x86_64` or `aarch64` helper artifacts when built for the matching target; they contain the Rust helper and canonical policy, not the GUI or ClamAV. A local RPM is unsigned and is not an eligible installer asset. Only a matching signed RPM published with its detached signature can be used by the in-app Fedora installer. The RPM builder requires Cargo, `readelf` from `binutils`, and the `rpm`/`rpmbuild` package tools; a local source compilation also needs the usual Rust C toolchain, `pkg-config`, and GLib development files. It builds only the helper, so it needs neither Python nor the Bun/Tauri GUI toolchain. `LINUX_DEFENDER_ARTIFACT_DIR`, `CARGO_TARGET_DIR`, and `CARGO_BUILD_TARGET` select a prebuilt or nondefault Cargo artifact; `LINUX_DEFENDER_RPM_ARCH` asserts `x86_64` or `aarch64` against the helper ELF.

`debian/build-deb.sh` is the authoritative Debian entry point: it produces the application/helper pair and stages the policy and scheduled-scan payload. `LINUX_DEFENDER_ARTIFACT_DIR` must contain executable `linux-defender`, `linux-defender-scheduled-scan`, and `linux-defender-apply-preferences` binaries from the baseline build. The AppImage build produces `Linux-Defender-<VERSION>-x86_64.AppImage` or `Linux-Defender-<VERSION>-aarch64.AppImage` for the host architecture; when `UPDATE_INFORMATION` points to a published Linux Defender release feed, it also produces `.zsync` metadata. Signed release feeds publish both architectures and their `.sig` and `.zsync` files, so the AppImage update feed can update users.

### Dependabot and Flatpak sources

Dependabot checks Cargo, the desktop and website Bun projects, and GitHub Actions weekly. Minor and patch version updates are grouped per project; major updates and security updates remain separate.

`desktop/bun.lock` is the canonical desktop lockfile; `desktop/yarn.lock` is only its Bun-generated export for Flatpak's offline source generator. Eligible Cargo and desktop Dependabot pull requests automatically refresh the coupled lockfile export and Flatpak source JSON files; website and Actions updates do not need this refresh. The Dependabot branch must include current `main`; for an older pull request, comment `@dependabot rebase` first. If a refresh fails or an existing Dependabot pull request needs one, run **Dependabot source refresh** in GitHub Actions with its pull request number as `pr_number`, or use the command below, replacing `123` with that number:

```bash
gh workflow run dependabot-refresh.yml --ref main -f pr_number=123
```

Review the generated changes and the verification workflow results on the pull request. For a manual local refresh, export the Yarn lockfile and regenerate both Flatpak source lists using the generator prerequisites described below:

```bash
( cd desktop && bun install --frozen-lockfile --yarn )
scripts/generate-flatpak-sources.sh
```

## Flatpak builds and Flathub releases

### Local Flatpak checkout build

`flathub/io.github.linux_defender.linux-defender.local.yml` is a developer checkout recipe. It uses `type: dir`, includes the working tree, and is not an immutable release manifest. Use a fresh directory under the checkout so the build target, Builder state, and exported repository are owned by you and on the same filesystem. This command neither installs nor replaces an existing Flatpak, and it does not delete an existing build directory:

```bash
mkdir -p target
flatpak_workdir="$(mktemp -d "$PWD/target/flatpak.XXXXXX")"
flatpak-builder --user --arch="$(flatpak --default-arch)" \
  --state-dir="$flatpak_workdir/state" \
  --repo="$flatpak_workdir/repo" \
  "$flatpak_workdir/build" \
  flathub/io.github.linux_defender.linux-defender.local.yml
```

The checked-in Flatpak manifest currently has the same checkout-source form. It is useful for local development, but neither checkout YAML is the immutable manifest required for an official release.

### Immutable Flatpak release packaging

An official Rust Flatpak submission requires exactly three checked-in packaging inputs: a canonical YAML whose application source is a concrete public Git URL and full commit pin, `flathub/cargo-sources.json`, and `flathub/bun-sources.json`. `cargo-sources.json` derives from the settled `Cargo.lock`; `bun-sources.json` derives from the canonical `desktop/bun.lock` and its Bun-produced `desktop/yarn.lock` export. Do not hand-edit their checksums or retain legacy Python source JSON as a Rust packaging input.

When updating a Rust dependency, constrain the resolver to the intended package (for example, `cargo update -p <crate> --precise <version>`) before regenerating the Cargo source input. Do not refresh the whole Cargo graph merely to update one dependency.

The product lockfile remains `desktop/bun.lock`. After settling frontend dependencies, intentionally export its paired Yarn lockfile before generating Flatpak sources:

```bash
( cd desktop && bun install --frozen-lockfile --yarn )
```

Run the generator from a clean checkout whose intended source commit is already public and whose lockfiles match that commit. It requires `flatpak-cargo-generator.py` plus `flatpak-node-generator` (the node generator requires Python 3.11+):

```bash
release_commit="$(git rev-parse HEAD)"
scripts/generate-flatpak-sources.sh \
  --release-url https://github.com/Linux-Defender/Linux-Defender.git \
  --release-commit "$release_commit" \
  --release-output flathub/io.github.linux_defender.linux-defender.release.yml
```

This rewrites both checked-in source JSON files and writes the Git-pinned release manifest explicitly. Review all three files together: the generated manifest replaces the complete checkout `dir` source block, including its exclusions, with the URL and exact commit while retaining the other source entries and JSON includes. This produces GitHub Flatpak release packaging input and a candidate Flathub submission manifest; it does not update the live Flathub store.

Build that generated manifest locally only in a fresh directory below the checkout, so Builder state, the build directory, and exported repository stay on the same filesystem and are owned by you:

```bash
mkdir -p target
flatpak_release_dir="$(mktemp -d "$PWD/target/flatpak-release.XXXXXX")"
flatpak-builder --user --arch="$(flatpak --default-arch)" \
  --state-dir="$flatpak_release_dir/state" \
  --repo="$flatpak_release_dir/repo" \
  "$flatpak_release_dir/build" \
  flathub/io.github.linux_defender.linux-defender.release.yml
```

This local build neither installs nor replaces a Flatpak, and it proves only the host architecture. The manifest retains legacy compatibility identifiers. The `v0.8.5` release publishes x86_64/aarch64 bundles built by the same workflow; no Flathub listing is published. Validate `x86_64` and `aarch64`, obtain Flathub review, and keep the application-ID/data migration behavior under continuity tests before publishing a Flathub listing.

Before publishing, inspect package payloads for the right architecture, native command names, helper/policy paths, and absence of a Python application runtime. Build compatibility still requires proof from the baseline environment and target package/OS; do not infer it from this development guide.

## Write documentation

The Starlight source is `website/src/content/docs/docs/`. Reuse the existing focused pages, use repository-page `/Linux-Defender/docs/.../` links, and keep the existing sidebar structure unless navigation truly changes. Root `README.md` and `CONTRIBUTING.md` are short discovery pointers; `CHANGELOG.md` and `RELEASE_NOTES.md` remain canonical release sources rendered by MDX imports.

Website commands:

```bash
( cd website && bun install --frozen-lockfile )
bun run --cwd website check
bun run --cwd website build
```

Do not edit generated `website/public/` or `website/dist/`. Keep the active `de`, `es`, `et`, `fr`, `hu`, `it`, `nb`, `pt_BR`, `sv`, `tr`, `vi`, and `zh_CN` gettext catalogs in `po/` and listed in `po/LINGUAS` (the source language `en` is not listed); `po/DRAFT_LINGUAS` names tracked catalogs that are not ready to ship (currently `ja`). Rust build tooling and packaging export each catalog in `LINGUAS` except drafts for the core and UI. Localized historical scan-summary recognition is embedded build data, not an archived catalog source, and catalog extraction, loading, and packaging have no Python runtime dependency. See [translation](/Linux-Defender/docs/contributing/translating/) for the catalog workflow.

## Update the application icon

`icons/io.github.linux_defender.linux-defender.svg` is the source icon; `icons/io.github.linux_defender.linux-defender.png` is its checked-in 128×128 rendering. When the SVG changes, regenerate and commit both files once. Builds install the committed PNG and never convert it at runtime.
