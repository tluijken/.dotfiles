# API token for Coolify on coolify.baseflow.tech (Baseflow headscale tailnet,
# reached through the SOCKS5 proxy on localhost:1055).
{ config, lib, ... }:
let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";
in
{
  sops.secrets = lib.mkIf sopsConfigured {
    "coolify-baseflow" = { sopsFile = ./../secrets/coolify.yaml; };
  };
}
