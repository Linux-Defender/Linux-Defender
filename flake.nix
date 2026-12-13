{
  description = "Linux Defender, a desktop interface for the host ClamAV antivirus tools";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAllSystems (pkgs: rec {
        linux-defender = pkgs.callPackage ./nix/package.nix { };
        default = linux-defender;
      });

      overlays.default = final: _prev: {
        linux-defender = final.callPackage ./nix/package.nix { };
      };

      nixosModules = rec {
        linux-defender = import ./nix/nixos-module.nix { inherit self; };
        default = linux-defender;
      };

      homeManagerModules = rec {
        linux-defender = import ./nix/home-manager-module.nix { inherit self; };
        default = linux-defender;
      };

      checks = forAllSystems (pkgs: {
        # The package itself: `nix flake check` builds it, so a broken
        # derivation fails here instead of at the first user's rebuild.
        linux-defender = self.packages.${pkgs.stdenv.hostPlatform.system}.linux-defender;
        # Evaluating the modules catches a renamed option, a missing import or
        # an assertion that no longer holds without booting a VM. Only our own
        # options and files are read: a whole-system drvPath would also demand a
        # root filesystem and a bootloader, which a module test has no business
        # inventing.
        modules =
          let
            evaluate =
              extraModules:
              let
                config = (import (nixpkgs.outPath + "/nixos/lib/eval-config.nix") {
                  system = pkgs.stdenv.hostPlatform.system;
                  modules = extraModules ++ [
                    {
                      nixpkgs.hostPlatform = pkgs.stdenv.hostPlatform.system;
                      system.stateVersion = "24.05";
                    }
                  ];
                }).config;
              in
              {
                enable = config.programs.linux-defender.enable;
                clamav = config.programs.linux-defender.clamav;
                package = config.programs.linux-defender.package.name;
                polkit = config.security.polkit.enable or false;
                clamav-daemon = config.services.clamav.daemon.enable;
                clamav-updater = config.services.clamav.updater.enable;
                linked = config.systemd.tmpfiles.rules;
              };
          in
          {
            disabled = evaluate [{ }];
            enabled = evaluate [
              { imports = [ self.nixosModules.linux-defender ]; }
              { programs.linux-defender.enable = true; }
            ];
            managed-clamav-off = evaluate [
              { imports = [ self.nixosModules.linux-defender ]; }
              {
                programs.linux-defender.enable = true;
                programs.linux-defender.clamav = false;
              }
            ];
          };
        nixos = pkgs.testers.runNixOSTest (import ./nix/tests/nixos.nix { inherit self; });
      });

      formatter = forAllSystems (pkgs: pkgs.nixfmt);
    };
}
