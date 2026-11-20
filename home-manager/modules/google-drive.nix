{ pkgs, ... }:
let
  # The store binary lacks the setuid bit and can't unmount; NixOS provides
  # the setuid wrapper.
  fusermount = "/run/wrappers/bin/fusermount3";

  mkGDriveService = { name, description, teamDriveId ? null }: {
    Unit = {
      Description = "Google Drive – ${description}";
      # No network-online.target: it doesn't exist in the user manager, so it
      # can't be waited on; the Restart loop below rides out early failures.
    };
    Service = {
      Type = "notify";
      # Clears a stale endpoint left by a mount that died, otherwise mkdir
      # fails with "Transport endpoint is not connected" on every restart.
      ExecStartPre = [
        "-${fusermount} -uz %h/GoogleDrive/${name}"
        "${pkgs.coreutils}/bin/mkdir -p %h/GoogleDrive/${name}"
      ];
      ExecStart = "${pkgs.rclone}/bin/rclone mount gdrive: %h/GoogleDrive/${name}"
        + " --vfs-cache-mode full --vfs-cache-max-size 1G"
        + (if teamDriveId != null then " --drive-team-drive ${teamDriveId}" else "");
      ExecStop = "${fusermount} -u %h/GoogleDrive/${name}";
      ExecStopPost = "-${fusermount} -uz %h/GoogleDrive/${name}";
      Restart = "on-failure";
      RestartSec = "10s";
    };
    Install = {
      WantedBy = [ "default.target" ];
    };
  };
in
{
  home.packages = [ pkgs.rclone ];

  systemd.user.services.google-drive-personal = mkGDriveService {
    name = "Personal";
    description = "Personal";
  };

  systemd.user.services.google-drive-baseflow = mkGDriveService {
    name = "Baseflow";
    description = "Baseflow";
    teamDriveId = "0AF8eNvwTF3jfUk9PVA";
  };

  systemd.user.services.google-drive-baseflow-products = mkGDriveService {
    name = "Baseflow-Products";
    description = "Baseflow - Products";
    teamDriveId = "0AErQVe4r26iHUk9PVA";
  };

  systemd.user.services.google-drive-handboek-baseflow = mkGDriveService {
    name = "Handboek-Baseflow";
    description = "Handboek Baseflow";
    teamDriveId = "0AAy9Ht_YBguhUk9PVA";
  };

  systemd.user.services.google-drive-industrial-management = mkGDriveService {
    name = "Industrial-Management";
    description = "Industrial - Management";
    teamDriveId = "0AO31SPXLgrBgUk9PVA";
  };
}
