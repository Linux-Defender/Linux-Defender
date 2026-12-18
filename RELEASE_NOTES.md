# Linux Defender 0.7.6

Linux Defender 0.7.6 is a reachability and discoverability release on top of the signed 0.7.5 release. It keeps the same asset set: signed DEB app/helper, RPM helper, and AppImage artifacts, checksummed x86_64/aarch64 Flatpak bundles, a CycloneDX SBOM, and `SHA256SUMS`.

The DEB app/helper, RPM helper, AppImage, and both Flatpak bundles are built and verified by CI. Snap has no Snap Store publication yet and the AUR source recipes remain unsubmitted, while Nix installs from the flake at the repository root (`nix build .#linux-defender`, or the NixOS/Home Manager module) rather than from a release asset.

Download guide: on a normal x86_64 PC choose `Linux-Defender-0.7.6-x86_64.AppImage` and `linux-defender-x86_64.flatpak`. `linux-defender-aarch64.flatpak` is only for ARM64 machines and will not run on x86_64. Check every download with `sha256sum --ignore-missing -c SHA256SUMS`. The AppImage needs host FUSE 2 (`libfuse2`); where FUSE is unavailable, run it as `APPIMAGE_EXTRACT_AND_RUN=1 ./Linux-Defender-0.7.6-x86_64.AppImage`.

## Network

- Every socket now says whether it is reachable from the network, this computer only, or an outgoing/connected flow. The pill pairs colour with words, so it still reads in greyscale.
- Well-known ports are named beside the endpoint, for example `HTTPS · 443`. A connection shows the port that names its service instead of a meaningless ephemeral local port, and uncommon ports stay bare rather than mislabelled.
- Interface-bound wildcards (`*%virbr0`), `%lo` scopes, and IPv4-mapped loopback addresses are classified exactly as the system socket table prints them, and search matches the reachability, service, and port too.

## Discoverability

- The blog is linked from the site's primary navigation and an RSS shortcut, the home page lists the latest posts, and the documentation landing page links the archive and the feed.
- Every documentation page advertises the RSS feed, so a browser or feed reader offers the subscription from any page.

## Release engineering

- The tag-signer workflow now proves the release key decrypts and signs before a tag exists, pushes the signed tag through both the checkout's `origin` and the token URL, and compares the remote object with the local one.
- The documentation link gate resolves the generated blog feeds, and the upstream URL gate probes two independent hosts before it is allowed to defer.

## Release status

`v0.7.6` is the latest published release, following `v0.7.5`. Flatpak has no Flathub listing, Snap has no Snap Store publication, and the AUR recipes are not submitted to the AUR. Host ClamAV and FreshClam remain required; no engine or signature database is bundled.

Verify every published artifact with the checked-in release key, fingerprint `F0325E26C3FD0BD872B623D7507AED3D98148CD6`, and the release `SHA256SUMS` before installation. The Flatpak bundles are checksummed but not GPG-signed; the detached AppImage signature covers the AppImage asset. See the website's release-verification, installation, and troubleshooting pages for the exact per-format commands and current caveats.
