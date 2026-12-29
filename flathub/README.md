# Flatpak / Flathub

`io.github.linux_defender.linux-defender.yml` is the Flatpak build recipe; the
`.local.yml` variant is for local development. Both use GNOME Platform/SDK 51,
the Rust stable and Node 24 extensions, and the rebranded
`io.github.linux_defender.linux-defender` app id. `cargo-sources.json` and
`bun-sources.json` are generated locked source manifests — do not hand-edit them.

`crates/linux-defender-core/assets/integrations/` is the source of the packaged file-manager actions and service menus (native formats use `assets/integrations-native/`).
The human-owned Flathub submission checklist, generated release manifest and
PR draft are prepared under `docs/release/STORES.md`; they are never uploaded or
opened by repository tooling.
Host ClamAV tools are reached through `flatpak-spawn --host`; no engine or
signature database is bundled in the sandbox. Database detection reads the
host's `DatabaseDirectory` read-only. The bundle grants home access so
quarantine and restore use the same fd-relative checks as native builds;
scanning outside home still needs a narrow `flatpak override --filesystem=...`
for local file operations.

The latest published release is `v0.8.5`, following `v0.8.4`. No Flatpak is
listed on Flathub, but the `v0.8.5` GitHub release publishes x86_64/aarch64
bundles. They are built by
CI and covered by `SHA256SUMS`; the Flatpak commits are not GPG-signed by the
release key.

**Old and new Flatpak both installed?** The retired ID `io.github.linuxdefender.linuxdefender` (used before 0.8.4) can stay installed beside the current ID.
Both launchers are named Linux Defender; About shows the version of the app that is actually running. After copying any settings you need, remove the legacy app with `flatpak uninstall io.github.linuxdefender.linuxdefender` (decline the sandbox-deletion prompt if you still need its files) and launch the current app with `flatpak run io.github.linux_defender.linux-defender`.

The Flatpak bundle has no bundled privileged helper, and the sandbox cannot
write host files directly. Protected host ClamAV settings need the
version-matched privileged helper installed on the host; on supported
Debian/Fedora hosts the app can fetch and install that signed helper package
only through an explicit graphical Polkit-authorized host action, and manual
host installation works too. Scanning, quarantine, history and the rest of the
app work without it. Nothing installs or starts when the app opens or exits.
See [installation](/Linux-Defender/docs/installation/) for current status and
the [development guide](/Linux-Defender/docs/contributing/development/) for
local build prerequisites.
