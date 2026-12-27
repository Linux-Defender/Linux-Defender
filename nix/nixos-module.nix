# NixOS module: installs Linux Defender and its privileged helper so polkit can
# match the shipped policy. ClamAV itself stays under services.clamav, which the
# app shows read-only: the module links those files from the store, and an edit
# made from the app would be undone by the next activation.
#
# The GUI runs the helper from a fixed FHS path, so the module links the
# package's helper, policy and system tools into the places every other format
# installs them. Nothing is copied and nothing leaves the store.
{ self }:
{
  config,
  options,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.programs.linux-defender;

  # The paths the core resolves at runtime; keep them in sync with
  # `crates/linux-defender-core/src/privileged.rs` (HELPER_PATH) and
  # `data/io.github.linux_defender.linux-defender.policy`.
  helperName = "linux-defender-apply-preferences";
  policyName = "io.github.linux_defender.linux-defender.policy";
in
{
  options.programs.linux-defender = {
    enable = lib.mkEnableOption "Linux Defender with its privileged helper and polkit policy";

    package = lib.mkOption {
      type = lib.types.package;
      default = self.packages.${pkgs.stdenv.hostPlatform.system}.linux-defender;
      defaultText = lib.literalExpression "linux-defender.packages.\${system}.linux-defender";
      description = "The Linux Defender package. Its GUI only runs the helper from this same package.";
    };

    clamav = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Whether to enable the ClamAV daemon and signature updater through
        `services.clamav`. Linux Defender never bundles ClamAV; turn this off
        when another module or an imperative install already provides it. The
        on-access scanner (`clamonacc`) is deliberately left to the system.
      '';
    };
  };

  config = lib.mkIf cfg.enable (lib.mkMerge [
    {
      environment.systemPackages = [ cfg.package ];

      # /usr is immutable on NixOS, so the fixed paths the core and the policy
      # name are provided by activation links into the store.
      systemd.tmpfiles.rules = [
        "L+ /usr/bin/${helperName} - - - - ${cfg.package}/bin/${helperName}"
        "L+ /usr/share/polkit-1/actions/${policyName} - - - - ${cfg.package}/share/polkit-1/actions/${policyName}"
      ];

      assertions = [
        # A shipped policy does nothing without polkit, so say so instead of
        # enabling it silently: the user's configuration stays theirs.
        {
          assertion = config.security.polkit.enable;
          message = ''
            programs.linux-defender needs security.polkit.enable = true, otherwise
            the desktop cannot authorize changes to protected settings.
          '';
        }
        # Enabled by default, so an independent ClamAV install only needs
        # programs.linux-defender.clamav = false.
        {
          assertion = cfg.clamav -> (options.services ? clamav);
          message = "programs.linux-defender.clamav requires the services.clamav module (NixOS 24.05 or newer).";
        }
      ];
    }

    (lib.mkIf cfg.clamav {
      services.clamav.daemon.enable = true;
      services.clamav.updater.enable = true;
      # `services.clamav.daemon.settings` is what the On-Access page edits;
      # clamonacc stays off unless the system enables it, because on-access
      # blocking changes how every file read on the host behaves.
    })

    # Polkit itself and the setuid pkexec wrapper (opt-in since NixOS 26.11)
    # stay the system's decision: turning subsystems on behind a user's back
    # would surprise an existing configuration, so this only reports the
    # combination that cannot work.
    (lib.optionalAttrs (options.security.polkit ? enablePkexecWrapper) {
      warnings = lib.optional (!config.security.polkit.enablePkexecWrapper) ''
        programs.linux-defender: security.polkit.enablePkexecWrapper is off, so
        Linux Defender cannot run its privileged helper. Set it to true to
        change protected settings from the app.
      '';
    })
  ]);
}
