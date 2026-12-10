{ config, lib, ... }:
let
  # The encrypted secrets file is committed (sops keeps it safe); the age private
  # key that decrypts it lives only at ~/.config/sops/age/keys.txt and is never
  # in the repo. Until that key exists the account (and its sops secret) is
  # skipped so the whole config still evaluates and rebuilds. pathExists on a
  # $HOME path needs the impure eval this flake already requires.
  mailConfigured = builtins.pathExists "${config.home.homeDirectory}/.config/sops/age/keys.txt";
in
{
  sops = lib.mkIf mailConfigured {
    age.keyFile = "${config.home.homeDirectory}/.config/sops/age/keys.txt";
    defaultSopsFile = ./../secrets/mail.yaml;
    secrets."baseflow-mail" = { };
  };

  accounts.email.accounts.baseflow = lib.mkIf mailConfigured {
    primary = true;
    flavor = "gmail.com";
    address = "thomas@baseflow.com";
    realName = "Thomas Luijken";
    passwordCommand = [ "cat" config.sops.secrets."baseflow-mail".path ];
    thunderbird.enable = true;
    himalaya = {
      enable = true;
      settings = {
        folder.aliases = {
          inbox = "INBOX";
          sent = "[Gmail]/Sent Mail";
          drafts = "[Gmail]/Drafts";
          trash = "[Gmail]/Trash";
        };
        # Gmail files every message sent over SMTP under Sent Mail itself.
        message.send.save-copy = false;
        # The account signature is Thunderbird's HTML one; Himalaya writes
        # plain-text bodies and would paste that HTML in verbatim.
        signature-delim = "-- \n";
        signature = ''
          Met hartelijke groet / With kind regards,

          Thomas Luijken
          Head of Operations | Baseflow
          +31 53 203 2429'';
      };
    };
  };

  programs.himalaya.enable = mailConfigured;
}
