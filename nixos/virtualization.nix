{ config, pkgs, ... }:

{

  # Enable dconf (System Management Tool)
  programs.dconf.enable = true;

  # Add user to libvirtd group
  users.users.thomas.extraGroups = [ "libvirtd" "wireshark" ];

  # Install necessary packages
  environment.systemPackages = with pkgs; [
    virt-manager
    virt-viewer
    spice spice-gtk
    spice-protocol
    virtio-win
    win-spice
    adwaita-icon-theme
  ];

  # Manage the virtualisation services
  virtualisation = {
      docker = {
          # Rootless only: the daemon runs per-user, so no root-equivalent
          # docker group is needed. Images/volumes live under ~/.local/share.
          enable = false;

          rootless = {
              enable = true;
              setSocketVariable = true;
          };
      };
    libvirtd = {
      enable = true;
      qemu = {
        swtpm.enable = true;
      };
    };
    spiceUSBRedirection.enable = true;
  };
  services.spice-vdagentd.enable = true;

  # Builds the Patina tablet's NixOS (TB-J616F) locally: the system's own small derivations need an
  # aarch64 builder; the big packages come from cache.nixos.org.
  boot.binfmt.emulatedSystems = [ "aarch64-linux" ];

  # USB captures of HX Edit talking to the HX Stomp in the VM (nx-edit reverse engineering).
  # usbmon sees every USB device, keyboards included, so access stays limited to the wireshark group.
  boot.kernelModules = [ "usbmon" ];
  programs.wireshark = {
    enable = true;
    dumpcap.enable = false;
    usbmon.enable = true;
  };

  # Line 6 HX Stomp: rootless QEMU (quickemu) passes it to the Windows VM for HX Edit.
  # Not extraRules: that lands in 99-local.rules, after 73-seat-late applies uaccess.
  services.udev.packages = [
    (pkgs.writeTextDir "lib/udev/rules.d/70-line6.rules" ''
      SUBSYSTEM=="usb", ATTR{idVendor}=="0e41", TAG+="uaccess"
      # NXP bootloader the HX Stomp reboots into for firmware updates
      SUBSYSTEM=="usb", ATTR{idVendor}=="1fc9", ATTR{idProduct}=="000c", TAG+="uaccess"
    '')
  ];
  services.flatpak.enable = true;
}
