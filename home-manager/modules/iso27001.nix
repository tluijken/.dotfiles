{ config, lib, ... }:
let
  sopsConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";
in
{
  sops.secrets = lib.mkIf sopsConfigured {
    "iso27001-service-account" = { sopsFile = ./../secrets/iso27001.yaml; };
  };
}
