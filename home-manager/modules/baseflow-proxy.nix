# Baseflow services such as git.baseflow.tech resolve to addresses on the
# Baseflow headscale tailnet, which this laptop only reaches through the SOCKS5
# proxy of the userspace tailscaled (nixos/tailscale-baseflow.nix).
{ config, ... }:

let
  socks5 = "localhost:1055";
  pacFile = "${config.xdg.configHome}/baseflow-proxy.pac";
in
{
  # hs.baseflow.tech stays direct so the headscale login page works even when
  # the Baseflow tailscaled is down.
  xdg.configFile."baseflow-proxy.pac".text = ''
    function FindProxyForURL(url, host) {
      if (host == "hs.baseflow.tech") return "DIRECT";
      if (dnsDomainIs(host, ".baseflow.tech")) return "SOCKS5 ${socks5}";
      return "DIRECT";
    }
  '';

  home.file.".config/zen/xpp7luma.Default Profile/user.js".text = ''
    user_pref("network.proxy.type", 2);
    user_pref("network.proxy.autoconfig_url", "file://${pacFile}");
    user_pref("network.proxy.socks_remote_dns", true);
  '';

  programs.git.settings.http."https://git.baseflow.tech/".proxy = "socks5h://${socks5}";
}
