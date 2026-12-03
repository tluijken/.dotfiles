{ config, lib, pkgs, ... }:
let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";

  py = pkgs.python3.withPackages (p: [ p.icalendar p.recurring-ical-events ]);

  # No -I: the sibling tc_*.py modules are imported from the script's directory.
  timechimp = pkgs.writeShellScriptBin "timechimp" ''
    exec ${py}/bin/python3 ${./claude-skills/timechimp/scripts}/timechimp.py "$@"
  '';
in
{
  # The weekday booking and the hours bot run on cloudbox (~/deploy/hermes);
  # the CLI stays here for looking at days from Claude Code.
  home.packages = [ timechimp ];

  sops.secrets = lib.mkIf sopsConfigured {
    "timechimp-baseflow" = { sopsFile = ./../secrets/timechimp.yaml; };
    "gcal-ical-url" = { sopsFile = ./../secrets/gcal.yaml; };
  };
}
