# Linux Defender for Nix.
#
# The GUI runs the privileged helper and reads the polkit policy from one fixed
# pair of FHS paths. Every other format installs that pair under /usr, and so
# does this derivation: the module links them into /etc and /usr on activation.
# Building the GUI against a store path instead would move what root executes
# whenever the package changes, which the core deliberately refuses to do.
#
# The share of the tree that the build reads is limited to a fileset so a change
# to, say, the website does not rebuild the GUI.
{
  lib,
  stdenv,
  rustPlatform,
  fetchYarnDeps,
  yarnConfigHook,
  nodejs,
  pkg-config,
  wrapGAppsHook3,
  gettext,
  dbus,
  glib,
  glib-networking,
  gtk3,
  libsoup_3,
  webkitgtk_4_1,
  librsvg,
  sqlite,
}:

let
  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [
      ../Cargo.toml
      ../Cargo.lock
      ../crates
      ../desktop
      ../data
      ../icons
      ../po
      ../LICENSE
      # Cargo.toml patches glib to this copy (RUSTSEC-2024-0429). Without it
      # the build stops at "patch location vendor/glib-0.18.5 does not exist".
      ../vendor
      # Compiled in with include_bytes!/include_str!: the signing key the
      # helper pins, the native file-manager integrations and the credits.
      ../assets
      ../AUTHORS
      ../signing-key.asc
    ];
  };
  version = (lib.importTOML ../Cargo.toml).workspace.package.version;
in
rustPlatform.buildRustPackage (finalAttrs: {
  pname = "linux-defender";
  inherit version src;

  cargoLock.lockFile = ../Cargo.lock;

  # desktop/yarn.lock is the committed Bun export that the Flatpak build also
  # consumes, so the frontend resolves to the same versions everywhere.
  yarnOfflineCache = fetchYarnDeps {
    yarnLock = ../desktop/yarn.lock;
    # desktop/yarn.lock sha256: ade3a0474dc0a5a90a88898a621c81e2cb1911e0c2fa2cdcaee34c5684bd6322
    # Produced by the Nix fetcher itself; Nix prints the real value with
    # "got:" when desktop/yarn.lock changes, so paste that back and update the
    # recorded lockfile sha256 above (check-nix-packaging.py enforces it).
    hash = "sha256-CXT/Ma+S4MCVniMZ2O5yXtZ7AH9wr8mkzLZ49aPibHs=";
  };
  # The hook expects yarn.lock in the source root; it runs in desktop/ below.
  dontYarnInstallDeps = true;

  # buildRustPackage supplies cargo, rustc and patchelf itself. Listing them
  # again puts their binaries on the hook path, and wrapGAppsHook3 then tries to
  # "fix up" vendored crate sources (it failed inside vendor/glib-0.18.5).
  nativeBuildInputs = [
    gettext
    nodejs
    pkg-config
    wrapGAppsHook3
    yarnConfigHook
  ];

  buildInputs = [
    dbus
    glib
    glib-networking
    gtk3
    libsoup_3
    librsvg
    sqlite
    webkitgtk_4_1
  ];

  postConfigure = ''
    pushd desktop
    yarnConfigHook
    popd
  '';

  preBuild = ''
    pushd desktop
    node_modules/.bin/tsc --noEmit
    node_modules/.bin/vite build
    popd
  '';

  # `host-power-off` is enabled exactly like the other package recipes: a plain
  # development build must never be able to power the machine off.
  cargoBuildFlags = [
    "--package"
    "linux-defender"
    "--package"
    "linux-defender-core"
    "--features"
    "host-power-off"
    "--bin"
    "linux-defender"
    "--bin"
    "linux-defender-scheduled-scan"
    "--bin"
    "linux-defender-apply-preferences"
  ];

  # The suite drives host tools through their FHS paths, which the build
  # sandbox does not have; CI runs it on a normal host instead.
  doCheck = false;

  postInstall = ''
    install -Dm644 data/io.github.linux_defender.linux-defender.desktop \
      -t $out/share/applications
    install -Dm644 data/io.github.linux_defender.linux-defender.metainfo.xml \
      -t $out/share/metainfo
    install -Dm644 data/io.github.linux_defender.linux-defender.policy \
      -t $out/share/polkit-1/actions
    install -Dm644 icons/io.github.linux_defender.linux-defender.svg \
      -t $out/share/icons/hicolor/scalable/apps
    install -Dm644 icons/io.github.linux_defender.linux-defender.png \
      -t $out/share/icons/hicolor/128x128/apps
    install -Dm644 LICENSE -t $out/share/doc/linux-defender
  '';

  # Only the GUI gets the GTK environment. The helper runs as root through
  # pkexec and must stay the ELF binary the policy names.
  dontWrapGApps = true;

  # Cargo's registry is vendored dependency source, not our files; keep every
  # fixup hook away from it.
  dontPatchVendor = true;
  postFixup = ''
    wrapGApp $out/bin/linux-defender
  '';

  meta = {
    description = "Desktop interface for the host ClamAV antivirus tools";
    homepage = "https://linux-defender.github.io/Linux-Defender/";
    license = lib.licenses.mit;
    mainProgram = "linux-defender";
    platforms = [
      "x86_64-linux"
      "aarch64-linux"
    ];
    sourceProvenance = with lib.sourceTypes; [ fromSource ];
  };
})
