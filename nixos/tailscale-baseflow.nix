# A second tailscaled for the Baseflow headscale tailnet, next to the personal
# tailnet on tailscale0. It runs in userspace mode because two kernel-mode
# instances fight over 100.64.0.0/10, routing table 52 and MagicDNS. Outbound
# traffic to Baseflow peers goes through the SOCKS5/HTTP proxy; inbound
# connections from Baseflow peers are forwarded to localhost by netstack.
{ config, pkgs, ... }:

let
  socket = "/run/tailscale-baseflow/tailscaled.sock";
  port = 41642;
  socks5 = "localhost:1055";
  httpProxy = "localhost:1056";

  tailscale-bf = pkgs.writeShellScriptBin "tailscale-bf" ''
    exec ${config.services.tailscale.package}/bin/tailscale --socket=${socket} "$@"
  '';

  ssh-bf = pkgs.writeShellScriptBin "ssh-bf" ''
    exec ssh -o ProxyCommand="${pkgs.netcat-openbsd}/bin/nc -X 5 -x ${socks5} %h %p" "$@"
  '';
in
{
  systemd.services.tailscaled-baseflow = {
    description = "Tailscale node agent (Baseflow headscale)";
    wantedBy = [ "multi-user.target" ];
    wants = [ "network-online.target" ];
    after = [ "network-online.target" ];
    serviceConfig = {
      ExecStart = ''
        ${config.services.tailscale.package}/bin/tailscaled \
          --tun=userspace-networking \
          --statedir=/var/lib/tailscale-baseflow \
          --socket=${socket} \
          --port=${toString port} \
          --socks5-server=${socks5} \
          --outbound-http-proxy-listen=${httpProxy}
      '';
      StateDirectory = "tailscale-baseflow";
      RuntimeDirectory = "tailscale-baseflow";
      Restart = "on-failure";
    };
  };

  networking.firewall.allowedUDPPorts = [ port ];

  environment.systemPackages = [ tailscale-bf ssh-bf ];

  # Chrome no longer accepts file:// PAC URLs, a data: URL it does.
  programs.chromium.enable = true;
  programs.chromium.extraOpts.ProxySettings = {
    ProxyMode = "pac_script";
    ProxyPacUrl = "data:application/x-ns-proxy-autoconfig;base64,"
      + builtins.readFile (pkgs.runCommand "baseflow-proxy.pac.b64" { } ''
        base64 -w0 ${../home-manager/modules/baseflow-proxy.pac} > $out
      '');
  };
}
