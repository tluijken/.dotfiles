{ pkgs, pkgs-unstable, superpowers, ... }:

let
  # fastmcp 3.2.3's stateful proxy tests fail in the sandbox with an anyio
  # cancel-scope RuntimeError; mcp-nixos does not use that proxy.
  python3Packages =
    (pkgs.python3.override {
      packageOverrides = _: prev: {
        fastmcp = prev.fastmcp.overridePythonAttrs (old: {
          disabledTestPaths = (old.disabledTestPaths or [ ]) ++ [
            "tests/server/providers/proxy/test_stateful_proxy_client.py"
          ];
        });
      };
    }).pkgs;
  mcp-nixos = pkgs.mcp-nixos.override { inherit python3Packages; };
in
{
  programs.claude-code = {
    enable = true;
    # Claude Code releases weekly; the 26.05 channel lags too far behind.
    package = pkgs-unstable.claude-code;
    context = ./claude-context.md;
    plugins = [ superpowers.outPath ];
    agents = {
      nix-pro = ./claude-agents/nix-pro.md;
    };
    skills = {
      nixos = ./claude-skills/nixos;
      baseflow-inbox = ./claude-skills/baseflow-inbox;
      slack-matrix = ./claude-skills/slack-matrix;
      timechimp = ./claude-skills/timechimp;
      marktplaats = ./claude-skills/marktplaats;
      agenda = ./claude-skills/agenda;
    };
    mcpServers = {
      nixos = {
        # Unstable's mcp-nixos needs fastmcp-slim, broken there since python mcp 2.x.
        command = "${mcp-nixos}/bin/mcp-nixos";
      };
      context7 = {
        command = "${pkgs-unstable.context7-mcp}/bin/context7-mcp";
      };
      sequential-thinking = {
        command = "${pkgs-unstable.mcp-server-sequential-thinking}/bin/mcp-server-sequential-thinking";
      };
    };
  };
}
