---
name: agenda
description: Use when Thomas wants to make, move, cancel or delete an appointment, invite someone, or respond to an invitation, in his Baseflow (Google) or private (Nextcloud) calendar ("zet ... in mijn agenda", "verplaats ...", "zeg ... af", "nodig ... uit", "accepteer de uitnodiging"). Calendar changes are handled by the agendabot agent on cloudbox.
---

# Calendar changes through agendabot on cloudbox

Calendar changes run on cloudbox, in the `agendabot` agent (Hermes). It
manages five calendars: `baseflow` is his work calendar in Google, and
`persoonlijk`, `iso`, `scheiding` and `boodschappen` are his private
calendars in Nextcloud. Never create,
change, delete or answer events from this machine, also not with the
claude.ai Google Calendar connector: two agents writing to the same calendar
would contradict each other. Reading the calendar with that connector is
fine. Hand every change over and show the answer.

    cloudbox-agent agendabot "<request>"

- Pass Thomas's request in his own words: what, when, which calendar, who to
  invite.
- The conversation continues across calls; start with `--new` for an
  unrelated request.
- The bot always answers with a proposal first: a 4-letter code, the details
  and who gets a mail. **Nothing is changed until Thomas confirms.** Pass
  "ja" or "ja <CODE>" only when Thomas himself said it in this conversation
  about that proposal. Never approve on his behalf.
- Show the bot's answer as it is.

The skill lives in the deploy repo on cloudbox:
`~/deploy/hermes/agendabot/`.
