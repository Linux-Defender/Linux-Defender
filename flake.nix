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
        # a policy that no longer matches the helper without booting a VM.
        modules =
          let
            evaluate =
              extraModules:
              (import (nixpkgs.outPath + "/nixos/lib/eval-config.nix") {
                system = pkgs.stdenv.hostPlatform.system;
                modules = extraModules ++ [
                  {
                    nixpkgs.hostPlatform = pkgs.stdenv.hostPlatform.system;
                    system.stateVersion = "24.05";
                  }
                ];
              }).config.system.build.toplevel.drvPath;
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
