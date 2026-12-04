# tea and forgejo-mcp for git.baseflow.tech, which is only reachable through
# the SOCKS5 proxy of the Baseflow headscale tailscaled.
{ config, lib, pkgs, pkgs-unstable, ... }:

let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";
  url = "https://git.baseflow.tech";
  proxy = "socks5://localhost:1055";

  tea = pkgs.writeShellScriptBin "tea" ''
    export HTTPS_PROXY=${proxy}
    exec ${pkgs-unstable.tea}/bin/tea "$@"
  '';

  forgejo-mcp = pkgs.writeShellScript "forgejo-mcp-baseflow" ''
    export HTTPS_PROXY=${proxy}
    export FORGEJO_URL=${url}
    FORGEJO_ACCESS_TOKEN="$(cat ${config.sops.secrets."forgejo-baseflow".path})"
    export FORGEJO_ACCESS_TOKEN
    exec ${pkgs-unstable.forgejo-mcp}/bin/forgejo-mcp "$@"
  '';
in
lib.mkIf sopsConfigured {
  sops.secrets."forgejo-baseflow" = { sopsFile = ./../secrets/forgejo.yaml; };

  sops.templates."tea-config.yml" = {
    path = "${config.xdg.configHome}/tea/config.yml";
    content = ''
      logins:
        - name: baseflow
          url: ${url}
          token: ${config.sops.placeholder."forgejo-baseflow"}
          default: true
          user: thomas
    '';
  };

  home.packages = [ tea ];

  programs.claude-code.mcpServers.forgejo-baseflow.command = "${forgejo-mcp}";
}
