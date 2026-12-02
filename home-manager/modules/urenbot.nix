{ config, lib, pkgs, pkgs-unstable, ... }:
let
  tokenFile = ./../secrets/urenbot.yaml;
  enabled = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt"
    && builtins.pathExists tokenFile;

  whisperModel = import ./whisper-model.nix { inherit pkgs; };

  tools = [ "Skill(timechimp)" ]
    ++ map (c: "Bash(timechimp ${c}:*)") [ "day" "plan" "projects" "add-time" "add-trip" "edit" "delete" ];
in
lib.mkIf enabled {
  systemd.user.services.urenbot = {
    Unit = {
      Description = "Matrix hours assistant (Claude)";
      After = [ "sops-nix.service" "network-online.target" ];
      Wants = [ "sops-nix.service" ];
    };
    Service = {
      Environment = [
        "PATH=/etc/profiles/per-user/${config.home.username}/bin:/run/current-system/sw/bin"
        "BOT_NAME=urenbot"
        ''"BOT_REPORT_PREFIX=Uren "''
        ''"BOT_REPORT_CONTEXT=Sinds je vorige beurt in de kamer gepost door de automatische urenboeking:"''
        "BOT_REPORT_FROM_SELF=1"
        "BOT_HOMESERVER=https://chat.luijken.dev"
        "BOT_ROOM=${import ./urenbot/room.nix}"
        "BOT_OWNER=@werk:chat.luijken.dev"
        "BOT_TOKEN_FILE=${config.sops.secrets."matrix-urenbot".path}"
        "BOT_STATE_DIR=%S/urenbot"
        "BOT_CLAUDE=${pkgs-unstable.claude-code}/bin/claude"
        "BOT_SYSTEM_PROMPT=${./urenbot/system-prompt.md}"
        "BOT_WHISPER=${pkgs.whisper-cpp}/bin/whisper-cli"
        "BOT_WHISPER_MODEL=${whisperModel}"
        "BOT_WHISPER_PROMPT=${./urenbot/whisper-prompt.txt}"
        "BOT_FFMPEG=${pkgs.ffmpeg-headless}/bin/ffmpeg"
        "BOT_ALLOWED_TOOLS_FILE=${pkgs.writeText "urenbot-tools.json" (builtins.toJSON tools)}"
      ];
      ExecStart = "${pkgs.nodejs}/bin/node ${./matrix-claude-bot.mjs}";
      Restart = "always";
      RestartSec = 30;
    };
    Install.WantedBy = [ "default.target" ];
  };
}
