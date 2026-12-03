{ config, pkgs, ... }:
let
  baseflowMail = pkgs.writeShellScriptBin "baseflow-mail" ''
    exec ${pkgs.python3}/bin/python3 -I ${./claude-skills/baseflow-inbox/scripts/mail.py} "$@"
  '';

  slackGeneral = pkgs.writeShellScriptBin "baseflow-slack-general" ''
    export MATRIX_TOKEN_FILE="${config.home.homeDirectory}/.config/sops-nix/secrets/matrix-werk"
    exec ${pkgs.nodejs}/bin/node ${./claude-skills/slack-matrix/scripts/matrix.mjs} send '!7EJ5hcsPBdwEGHck2B66qqup39hrcqXLV76QjiM3V6o'
  '';

  incident = pkgs.writeShellScriptBin "baseflow-incident" ''
    exec ${pkgs.nodejs}/bin/node ${./claude-skills/baseflow-inbox/scripts/incident.mjs} "$@"
  '';
in
{
  # The hourly triage and the mail bot run on cloudbox (~/deploy/hermes/mail);
  # these commands stay for working on mail from Claude Code here.
  home.packages = [ baseflowMail slackGeneral incident ];
}
