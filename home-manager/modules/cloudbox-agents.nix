{ pkgs, ... }:
let
  # The mail, private mail, hours, Marktplaats and calendar agents run on cloudbox (Hermes, ~/deploy/hermes);
  # this hands a request to one of them and prints its answer. Each bot keeps
  # one ongoing laptop session, so follow-ups like "ja, verstuur" have context.
  cloudboxAgent = pkgs.writeShellScriptBin "cloudbox-agent" ''
    set -euo pipefail
    usage() {
      echo "gebruik: cloudbox-agent assistent|agendabot|mailbot|privemail|marktbot|urenbot|webbot [--new] [verzoek...]" >&2
      echo "         zonder verzoek op de regel wordt het van stdin gelezen" >&2
      exit 2
    }
    bot=''${1:-}
    case "$bot" in assistent|agendabot|mailbot|privemail|marktbot|urenbot|webbot) shift ;; *) usage ;; esac

    state="''${XDG_STATE_HOME:-$HOME/.local/state}/cloudbox-agent"
    mkdir -p "$state"
    if [ "''${1:-}" = "--new" ]; then
      shift
      echo "laptop-$(date +%Y%m%d-%H%M%S)" > "$state/$bot"
    fi
    session=$(cat "$state/$bot" 2>/dev/null || echo laptop)

    if [ $# -gt 0 ]; then
      request="$*"
    else
      request=$(cat)
    fi
    [ -n "$request" ] || usage

    # The request travels on stdin, so nothing in it is ever shell-interpreted remotely.
    printf '%s\n' "$request" | ${pkgs.openssh}/bin/ssh -o LogLevel=ERROR -o ConnectTimeout=15 \
      -i "$HOME/.ssh/cloudbox" thomas@cloudbox \
      "PATH=\$HOME/.local/bin:\$PATH $bot chat -Q --continue $session --create-if-missing --query-file - 2>&1" \
      | ${pkgs.gnugrep}/bin/grep -v -E '^(session_id:|↻ Resumed session|Session .* found but has no messages)'
  '';
in
{
  home.packages = [ cloudboxAgent ];
}
