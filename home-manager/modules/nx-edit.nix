{ nx-edit, pkgs, ... }:
{
  # Line 6 HX Stomp editor; brings its own .desktop entry and icon.
  home.packages = [ nx-edit.packages.${pkgs.stdenv.hostPlatform.system}.default ];
}
