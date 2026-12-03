---
name: marktplaats
description: Use when Thomas wants to buy or sell something second-hand on Marktplaats or Facebook Marketplace ("zoek een ...", "wat kost een ... tweedehands", "verkoop mijn ...", "zet ... op Marktplaats"), asks what a fair price is, wants cheaper alternatives, wants an ad written or placed, wants bids placed and negotiated for him, or asks how a running search or sale is going.
---

# Marktplaats through marktbot on cloudbox

Buying and selling runs on cloudbox, in the `marktbot` agent (Hermes): its
own browser logged in to Marktplaats and Facebook, the searches and sales in
its state, and three rounds a day. Never search, bid or message from this
machine, also not with Claude in Chrome: the state lives on cloudbox and two
agents would contradict each other. Hand the request over and show the
answer.

    cloudbox-agent marktbot "<request>"

- Pass Thomas's request in his own words: the product, budget, region or
  delivery wishes he gave.
- The conversation continues across calls; start with `--new` for an
  unrelated item.
- **Every bid, counter-offer and ad needs Thomas's yes.** Pass "ja" or an
  amount only when Thomas himself said it in this conversation about that
  proposal. Never approve on his behalf. Thomas always closes a deal himself.
- Photos for an ad: copy them to the bot, then name the files in the request:

      scp -i ~/.ssh/cloudbox <files> thomas@cloudbox:deploy/hermes/marktbot-state/fotos/inbox/

  The bot sees them as `/state/fotos/inbox/<file>`. Sending them in the
  Marktplaats room in Matrix works too.
- Show the bot's answer as it is.

The skill lives in the deploy repo on cloudbox:
`~/deploy/hermes/marktbot/skills/marktplaats/`.
