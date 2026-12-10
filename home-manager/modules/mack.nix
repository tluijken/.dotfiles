{ mack, pkgs, ... }:
{
  home.packages = [ mack.packages.${pkgs.stdenv.hostPlatform.system}.default ];
}
