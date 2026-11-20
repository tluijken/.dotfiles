#!/usr/bin/env bash
# One-time setup: log the mail bot in and store its access token, encrypted
# with sops, in home-manager/secrets/mailbot.yaml. The token is never printed.
# Run from a terminal (the password is read without echo):
#   nix shell nixpkgs#sops nixpkgs#jq nixpkgs#curl -c bash home-manager/modules/mailbot/login.sh
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"

hs=https://chat.luijken.dev
read -rp "Bot user [mailbot]: " user
user=${user:-mailbot}
read -rsp "Password for @$user: " pw
echo

body=$(jq -n --arg u "$user" --arg p "$pw" \
  '{type: "m.login.password", identifier: {type: "m.id.user", user: $u}, password: $p, initial_device_display_name: "mailbot"}')
unset pw
token=$(curl -sf "$hs/_matrix/client/v3/login" -H 'content-type: application/json' --data-binary "$body" | jq -r '.access_token // empty')
unset body
[ -n "$token" ] || { echo "Login failed." >&2; exit 1; }

printf 'matrix-mailbot: %s\n' "$token" \
  | sops --encrypt --filename-override home-manager/secrets/mailbot.yaml \
      --input-type yaml --output-type yaml /dev/stdin > home-manager/secrets/mailbot.yaml
unset token
echo "Token stored encrypted in home-manager/secrets/mailbot.yaml."
