{ config, lib, pkgs, pkgs-unstable, ... }:
let
  # The bot's access token is stored once by hand with mailbot/login.sh;
  # until its sops file exists the bot is left out so the config still builds.
  tokenFile = ./../secrets/mailbot.yaml;
  enabled = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt"
    && builtins.pathExists tokenFile;

  whisperModel = pkgs.fetchurl {
    url = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin";
    sha256 = "1qm7zxamlvac564c3270wqqqks5wc7532q3fqi01zbfmkiq22hir";
  };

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
        "MAILBOT_HOMESERVER=https://chat.luijken.dev"
        "MAILBOT_ROOM=!8oxOJp3FhzuNutqJtfEkrPcmdAmOWspdnkdZ4A2M3L0"
        "MAILBOT_OWNER=@werk:chat.luijken.dev"
        "MAILBOT_TOKEN_FILE=${config.sops.secrets."matrix-mailbot".path}"
        "MAILBOT_STATE_DIR=%S/mailbot"
        "MAILBOT_CLAUDE=${pkgs-unstable.claude-code}/bin/claude"
        "MAILBOT_SYSTEM_PROMPT=${./mailbot/system-prompt.md}"
        "MAILBOT_WHISPER=${pkgs.whisper-cpp}/bin/whisper-cli"
        "MAILBOT_WHISPER_MODEL=${whisperModel}"
        "MAILBOT_WHISPER_PROMPT=${./mailbot/whisper-prompt.txt}"
        "MAILBOT_FFMPEG=${pkgs.ffmpeg-headless}/bin/ffmpeg"
        "MAILBOT_ALLOWED_TOOLS_FILE=${pkgs.writeText "mailbot-tools.json" (builtins.toJSON tools)}"
      ];
      ExecStart = "${pkgs.nodejs}/bin/node ${./mailbot/mailbot.mjs}";
      Restart = "always";
      RestartSec = 30;
    };
    Install.WantedBy = [ "default.target" ];
  };
}
