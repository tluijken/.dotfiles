---
name: baseflow-inbox
description: Use when Thomas asks to clean up, triage, sort or empty his baseflow.com (Gmail) inbox or his private Proton mail (thomas@luijken.dev, "privémail") ("inbox opruimen", "mail opruimen", "inbox zero"), or to turn infrastructure notices from Azure, Google Cloud, Atlassian/Bitbucket, Apple or Google Play into Teamlead Jira tickets. Also use whenever Thomas asks to send, find, read or answer a mail, or to draft a reply, or to change an inbox rule: his work mail is handled by the mailbot agent on cloudbox and his private mail by the privemail agent, never the claude.ai Gmail connector.
---

# Mail through mailbot on cloudbox

Thomas's mail work runs on cloudbox, in the `mailbot` agent (Hermes). It has
the full baseflow-inbox skill, the standing rules, IMAP/SMTP, incident
reports, #general, Jira TEAM and the calendar. This machine has none of that:
hand the request over and show the answer.

    cloudbox-agent mailbot "<request>"

- Pass Thomas's request in his own words, plus what the bot cannot know from
  this conversation (which mail he means, what he decided). Do not
  rephrase his decisions into stronger ones.
- The conversation with the bot continues across calls, so a follow-up
  ("die tweede", "maak het korter") is just the next call. Start with
  `--new` when Thomas begins an unrelated mail task.
- **Sending is Thomas's decision.** The bot drafts first and only sends after
  an explicit yes. Pass "verstuur" or "ja" only when Thomas himself said it
  in this conversation about that draft, and quote him. Never approve,
  send or confirm anything on his behalf.
- Show the bot's answer as it is (short, Dutch). Do not redo its work here.


## Private mail

His private mail at Proton (thomas@luijken.dev) has its own agent with its
own triage and rules, under his personal Matrix account. Use it when he talks
about private mail, Proton, "privémail" or luijken.dev; the rules above for
passing requests and sending apply the same way:

    cloudbox-agent privemail "<request>"

It works only while this laptop is on, since the Proton Bridge runs here.
Its private triage rules are in `~/deploy/hermes/privemail/skills/prive-inbox/SKILL.md`.

## Rules and the skill itself

The source is the deploy repo on cloudbox:
`~/deploy/hermes/mail/skills/baseflow-inbox/SKILL.md` (standing rules in its
` ```toml rules ` block). To change it: edit that file over ssh
(`ssh -i ~/.ssh/cloudbox thomas@cloudbox`), copy it to
`~/.hermes/profiles/mailbot/skills/baseflow-inbox/SKILL.md`, and commit in
`~/deploy`. The hourly triage (`hermes/bin/mail-triage`) uses it on its next
run.
