# Nix

`flake.nix` builds Linux Defender and exposes a NixOS module and a Home Manager
module. ClamAV itself stays under `services.clamav`; the app never bundles the
engine or a signature database.

```bash
# Run the GUI without installing it.
nix run github:Linux-Defender/Linux-Defender

# Build the package.
nix build .#linux-defender
```

## NixOS

```nix
{
  imports = [ inputs.linux-defender.nixosModules.linux-defender ];

  programs.linux-defender.enable = true;

  # Needed for the privileged helper; the module warns when it is off.
  security.polkit.enable = true;
  security.polkit.enablePkexecWrapper = true;
}
```

`programs.linux-defender.enable` installs the package, ships the polkit policy,
and links the helper into the fixed path the app runs
(`/usr/bin/linux-defender-apply-preferences`), the same path every other format
installs. Nothing is copied out of the store. Host tools are also resolved from
the current generation in `/run/current-system/sw/bin` and the setuid wrapper
directory `/run/wrappers/bin` (for example `pkexec`), so database updates and
the security audit no longer assume every tool lives in `/usr/bin`.

`programs.linux-defender.clamav` (default `true`) turns on
`services.clamav.daemon` and `services.clamav.updater`. Set it to `false` when
ClamAV is already provided by another module or an imperative install. The
on-access scanner (`services.clamav.clamonacc`) is deliberately left to the
system, because it changes how every file read on the host behaves.

## Home Manager

`inputs.linux-defender.homeManagerModules.linux-defender` installs the GUI for
one user. Protected settings need the NixOS module, because only that installs
the helper and the policy.

## Checks

```bash
nix flake check   # package, module evaluation, and the NixOS VM test
```

The VM test boots a NixOS machine with the module enabled and checks the
installed files, the linked paths, the helper's `PKEXEC_UID` and protocol
checks, the CLI's refusal to install a second helper, and that no ClamAV binary
is bundled. `scripts/check-nix-packaging.py` keeps the flake, both modules, the
package and that test in agreement with the core's helper path, the polkit
policy, and the workspace version.

See [installation](/Linux-Defender/docs/installation/) for the other formats and
current release status.
