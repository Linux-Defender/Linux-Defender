# Home Manager module: installs the Linux Defender GUI for one user.
#
# Protected settings need the helper and the polkit policy, which only exist
# through the NixOS module (`programs.linux-defender.enable`). Installing the
# GUI alone is enough to scan, quarantine, and read the configuration.
{ self }:
{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.programs.linux-defender;
in
{
  options.programs.linux-defender = {
    enable = lib.mkEnableOption "the Linux Defender desktop interface";

    package = lib.mkOption {
      type = lib.types.package;
      default = self.packages.${pkgs.stdenv.hostPlatform.system}.linux-defender;
      defaultText = lib.literalExpression "linux-defender.packages.\${system}.linux-defender";
      description = "The Linux Defender package.";
    };
  };

  config = lib.mkIf cfg.enable {
    home.packages = [ cfg.package ];
  };
}
