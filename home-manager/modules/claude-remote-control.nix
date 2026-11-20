{ config, pkgs-unstable, ... }:
let
  home = config.home.homeDirectory;
in
{
  # Keeps this machine available as a Remote Control environment, so sessions
  # can be started on it from the Claude app or claude.ai/code while the
  # laptop stays at the office.
  systemd.user.services.claude-remote-control = {
    Unit = {
      Description = "Claude Code Remote Control server";
      After = [ "network-online.target" ];
    };
    Service = {
      WorkingDirectory = "${home}/projects/baseflow";
      # Sessions run the same tools as an interactive shell would.
      Environment = "PATH=/etc/profiles/per-user/${config.home.username}/bin:/run/wrappers/bin:/run/current-system/sw/bin";
      ExecStart = "${pkgs-unstable.claude-code}/bin/claude remote-control --spawn same-dir";
      StandardInput = "null";
      Restart = "always";
      RestartSec = 30;
    };
    Install.WantedBy = [ "default.target" ];
  };
}
