{ lib, ... }:
let
  # The office DHCP server (UniFi) has a fixed lease for this MAC, so the
  # initrd comes up on 10.0.1.8, reachable through the Baseflow tailnet's
  # subnet route on baseflowhq.
  wiredMac = "fc:5c:ee:4a:de:a4";
in
{
  boot.initrd.availableKernelModules = [ "e1000e" ];

  boot.initrd.network.enable = true;
  boot.initrd.systemd.network.networks."10-wired" = {
    matchConfig.MACAddress = wiredMac;
    networkConfig.DHCP = "yes";
  };

  boot.initrd.network.ssh = {
    enable = true;
    # Not 22, so the initrd's host key never clashes with the running
    # system's in known_hosts.
    port = 2222;
    # A key of its own: it sits unencrypted on the ESP, so it must not be
    # the main system's host key. Created once with
    #   sudo ssh-keygen -t ed25519 -N "" -f /etc/secrets/initrd/ssh_host_ed25519_key
    hostKeys = [ "/etc/secrets/initrd/ssh_host_ed25519_key" ];
    authorizedKeys = lib.splitString "\n" (lib.removeSuffix "\n" (builtins.readFile ./remote-unlock/authorized_keys));
  };

  # Logging in as root drops straight into the passphrase prompt; once the
  # disks are unlocked the boot continues and the session ends.
  boot.initrd.systemd.users.root.shell = "/bin/systemd-tty-ask-password-agent";
}
