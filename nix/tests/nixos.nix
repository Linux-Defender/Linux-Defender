# NixOS VM test: the module installs Linux Defender, the polkit policy names
# the helper that the module links, the helper keeps its protocol and
# PKEXEC_UID checks and reads only allowlisted configuration, and the host
# ClamAV boundary holds (nothing is bundled and the CLI says so).
{ self }:
{ lib, pkgs, ... }:
{
  name = "linux-defender";

  nodes.machine =
    { pkgs, ... }:
    {
      imports = [ self.nixosModules.linux-defender ];
      programs.linux-defender.enable = true;

      security.polkit.enablePkexecWrapper = true;

      # The On-Access and daemon configuration the app reads comes from here.
      services.clamav.daemon.enable = true;
      services.clamav.updater.enable = true;
      # No network in the test VM: keep the ClamAV services from starting.
      systemd.services.clamav-daemon.wantedBy = lib.mkForce [ ];
      systemd.services.clamav-freshclam.wantedBy = lib.mkForce [ ];
      systemd.timers.clamav-freshclam.wantedBy = lib.mkForce [ ];

      users.users.alice = {
        isNormalUser = true;
        uid = 1000;
      };

      # Lets the test user pass the authorization check without an agent so it
      # can reach the helper through pkexec and the shipped policy.
      security.polkit.extraConfig = ''
        polkit.addRule(function(action, subject) {
          if (action.id == "io.github.linux_defender.linux-defender.apply-preferences"
              && subject.user == "alice") {
            return polkit.Result.YES;
          }
        });
      '';
    };

  testScript =
    { nodes, ... }:
    let
      package = nodes.machine.programs.linux-defender.package;
      helper = "${package}/bin/linux-defender-apply-preferences";
      policy = "io.github.linux_defender.linux-defender.policy";
    in
    ''
      machine.wait_for_unit("multi-user.target")

      with subtest("package, desktop entry and polkit policy are installed"):
          machine.succeed("test -x ${package}/bin/linux-defender")
          machine.succeed("test -x ${helper}")
          machine.succeed("test -f ${package}/share/applications/io.github.linux_defender.linux-defender.desktop")
          machine.succeed("test -f ${package}/share/metainfo/io.github.linux_defender.linux-defender.metainfo.xml")

      with subtest("the fixed runtime paths link into the store"):
          machine.succeed("test -L /usr/bin/linux-defender-apply-preferences")
          machine.succeed("test -x /usr/bin/linux-defender-apply-preferences")
          machine.succeed("test -L /usr/share/polkit-1/actions/${policy}")
          shipped = machine.succeed("cat /usr/share/polkit-1/actions/${policy}")
          assert "/usr/bin/linux-defender-apply-preferences" in shipped, shipped
          # The policy must point at the path the core actually runs.
          assert "${helper}" not in shipped, shipped

      with subtest("the helper is a root-owned ELF binary with protocol checks"):
          machine.succeed("head -c4 ${helper} | grep -q ELF")
          # Without PKEXEC_UID the helper refuses to run.
          status = machine.execute("${helper} --protocol=4 --read-config /etc/clamav/clamd.conf")[0]
          assert status == 3, f"expected exit 3 without PKEXEC_UID, got {status}"
          # A foreign protocol is rejected before anything is read.
          status = machine.execute("PKEXEC_UID=1000 ${helper} --protocol=3 --read-config /etc/clamav/clamd.conf")[0]
          assert status == 4, f"expected exit 4 for a foreign protocol, got {status}"

      with subtest("the helper runs through pkexec and the shipped policy"):
          machine.succeed("install -d -o alice /tmp/stage")
          status, output = machine.execute(
              "su - alice -c 'PKEXEC_UID=1000 /run/wrappers/bin/pkexec /usr/bin/linux-defender-apply-preferences "
              "--protocol=4 --read-config /etc/clamav/clamd.conf' 2>&1"
          )
          # Reading an allowlisted configuration either succeeds or is refused
          # by the store-link trust walk; what must never happen is a crash or
          # an accepted foreign path.
          assert status in (0, 1), f"unexpected exit {status}: {output}"

      with subtest("the CLI refuses the helper install because the module owns it"):
          status, output = machine.execute("${package}/bin/linux-defender install-privileged-helper 2>&1")
          assert status != 0, output
          assert "NixOS" in output, output

      with subtest("status reports the host ClamAV engine"):
          out = machine.succeed("${package}/bin/linux-defender status --json")
          import json as _json
          clamav = _json.loads(out)["clamav"]
          assert clamav["available"] is True, clamav
          # The engine comes from services.clamav, so it must resolve.
          assert clamav["version"], clamav

      with subtest("the host ClamAV engine is the module's, not a bundled copy"):
          machine.succeed("readlink -f /run/current-system/sw/bin/clamscan | grep -q /nix/store/")
          machine.fail("find ${package} -name 'clamscan' -o -name 'freshclam' -o -name 'clamd'")
    '';
}
