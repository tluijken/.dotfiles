{ config, lib, pkgs, ... }:
let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";

  py = pkgs.python3.withPackages (p: [ p.icalendar p.recurring-ical-events ]);

  # No -I: the sibling tc_*.py modules are imported from the script's directory.
  timechimp = pkgs.writeShellScriptBin "timechimp" ''
    exec ${py}/bin/python3 ${./claude-skills/timechimp/scripts}/timechimp.py "$@"
  '';

  room = import ./urenbot/room.nix;
  matrix = "${pkgs.nodejs}/bin/node ${./claude-skills/slack-matrix/scripts/matrix.mjs}";
  secrets = "${config.home.homeDirectory}/.config/sops-nix/secrets";

  boeken = pkgs.writeShellScript "uren-boeken" ''
    set -u
    export MATRIX_TOKEN_FILE="${secrets}/matrix-urenbot"
    err=$(mktemp)
    trap 'rm -f "$err"' EXIT
    if out=$(timechimp auto 2>"$err"); then
      if [ -n "$out" ]; then
        printf '%s\n' "$out" | ${matrix} send '${room}'
      fi
    else
      {
        printf 'Uren %s mislukt:\n%s\n' "$(date +%d-%m)" "$(tail -n 5 "$err")"
        [ -n "$out" ] && printf '\n%s\n' "$out"
      } | ${matrix} send '${room}'
      exit 1
    fi
  '';
in
{
  home.packages = [ timechimp ];

  sops.secrets = lib.mkIf sopsConfigured {
    "timechimp-baseflow" = { sopsFile = ./../secrets/timechimp.yaml; };
    "gcal-ical-url" = { sopsFile = ./../secrets/gcal.yaml; };
    "matrix-urenbot" = { sopsFile = ./../secrets/urenbot.yaml; };
  };

  systemd.user.services.uren-boeken = lib.mkIf sopsConfigured {
    Unit = {
      Description = "Book weekday hours and trips in TimeChimp";
      After = [ "sops-nix.service" "network-online.target" ];
      Wants = [ "sops-nix.service" ];
      StartLimitIntervalSec = 3600;
      StartLimitBurst = 4;
    };
    Service = {
      Type = "oneshot";
      Environment = "PATH=${lib.makeBinPath [ timechimp pkgs.nodejs pkgs.coreutils ]}";
      ExecStart = "${boeken}";
      Restart = "on-failure";
      RestartSec = "5min";
    };
  };

  systemd.user.timers.uren-boeken = lib.mkIf (sopsConfigured && builtins.pathExists ./../secrets/urenbot.yaml) {
    Unit.Description = "Book hours on weekday evenings";
    Timer = {
      OnCalendar = "Mon..Fri 17:30";
      Persistent = true;
    };
    Install.WantedBy = [ "timers.target" ];
  };
}
