{ config, lib, ... }:
let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";
in
{
  sops.secrets = lib.mkIf sopsConfigured {
    "grafana-baseflow" = { sopsFile = ./../secrets/grafana.yaml; };
  };
}
