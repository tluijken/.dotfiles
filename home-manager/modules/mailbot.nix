{ config, lib, pkgs, pkgs-unstable, ... }:
let
  # The bot's access token is stored once by hand with mailbot/login.sh;
  # until its sops file exists the bot is left out so the config still builds.
  tokenFile = ./../secrets/mailbot.yaml;
  enabled = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt"
    && builtins.pathExists tokenFile;

  whisperModel = import ./whisper-model.nix { inherit pkgs; };

  tools = (import ./mail-tools.nix).bot;
in
lib.mkIf enabled {
  sops.secrets."matrix-mailbot" = { sopsFile = tokenFile; };

  systemd.user.services.mailbot = {
    Unit = {
      Description = "Matrix mail assistant (Claude)";
      After = [ "sops-nix.service" "network-online.target" ];
      Wants = [ "sops-nix.service" ];
    };
    Service = {
      Environment = [
        "PATH=/etc/profiles/per-user/${config.home.username}/bin:/run/current-system/sw/bin"
        "BOT_NAME=mailbot"
        ''"BOT_REPORT_PREFIX=Mail-triage "''
        ''"BOT_REPORT_CONTEXT=Sinds je vorige beurt in de kamer gepost door de automatische triage:"''
        "BOT_HOMESERVER=https://chat.luijken.dev"
        "BOT_ROOM=!8oxOJp3FhzuNutqJtfEkrPcmdAmOWspdnkdZ4A2M3L0"
        "BOT_OWNER=@werk:chat.luijken.dev"
        "BOT_TOKEN_FILE=${config.sops.secrets."matrix-mailbot".path}"
        "BOT_STATE_DIR=%S/mailbot"
        "BOT_CLAUDE=${pkgs-unstable.claude-code}/bin/claude"
        "BOT_SYSTEM_PROMPT=${./mailbot/system-prompt.md}"
        "BOT_WHISPER=${pkgs.whisper-cpp}/bin/whisper-cli"
        "BOT_WHISPER_MODEL=${whisperModel}"
        "BOT_WHISPER_PROMPT=${./mailbot/whisper-prompt.txt}"
        "BOT_FFMPEG=${pkgs.ffmpeg-headless}/bin/ffmpeg"
        "BOT_ALLOWED_TOOLS_FILE=${pkgs.writeText "mailbot-tools.json" (builtins.toJSON tools)}"
      ];
      ExecStart = "${pkgs.nodejs}/bin/node ${./matrix-claude-bot.mjs}";
      Restart = "always";
      RestartSec = 30;
    };
    Install.WantedBy = [ "default.target" ];
  };
}
