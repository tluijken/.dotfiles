---
name: timechimp
description: Use when Thomas asks about his hours, uren, urenregistratie, TimeChimp, ritten or kilometers, or says he worked from home (thuisgewerkt), was ill, attended a meeting that is not booked, or went to a client; and whenever a booked day has to be looked at or corrected.
---

# Hours through urenbot on cloudbox

Thomas's hours run on cloudbox: the weekday booking timer and the `urenbot`
agent (Hermes) with the full timechimp skill and its TimeChimp tools. This
machine has no TimeChimp access: hand the request over and show the answer.

    cloudbox-agent urenbot "<request>"

- Pass Thomas's request in his own words, with the dates he means.
- The conversation continues across calls; start with `--new` for an
  unrelated question.
- The bot proposes every edit or delete and waits for a yes. Pass "ja" only
  when Thomas himself said it in this conversation about that proposal.
  Never approve a change on his behalf.
- Show the bot's answer as it is.

The skill and booking rules live in the deploy repo on cloudbox:
`~/deploy/hermes/urenbot/skills/timechimp/SKILL.md` and
`~/deploy/hermes/timechimp/` (the script, with tests).
