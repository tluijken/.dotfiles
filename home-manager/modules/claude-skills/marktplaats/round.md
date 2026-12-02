# Round

A round runs unattended a few times a day; nobody answers questions during
it. Everything that needs Thomas goes into the report.

1. **Check the browser.** Open marktplaats.nl and Facebook Marketplace. Not reachable: report
   `BROWSER: niet bereikbaar` and stop the round. Logged out: report
   `BROWSER: uitgelogd`, skip steps 3 and 6, and only search and propose
   in step 4; searching needs no login.
2. **Read the state.** Every search in `zoekopdrachten/` with status
   `actief`, every sale in `verkoop/` with status `online` or
   `in onderhandeling`.
3. **Messages.** Open the Marktplaats inbox and the Facebook Marketplace inbox and go through conversations with
   a new message. Link each to a candidate in a search file or to a sale
   file (by listing link). For each:
   - buying: answer within what Thomas approved, following
     [negotiate.md](negotiate.md)
   - selling: handle the buyer as in [selling.md](selling.md) step 7
   - the other side agreed: holding message, `DEAL KLAAR`
   - question for Thomas: "Ik laat het je zo snel mogelijk weten", `VRAAG`
   - status `deal klaar`: do not answer; that conversation is Thomas's
   - a conversation you cannot link to a file: leave it alone, it is
     Thomas's own
4. **New listings.** For each active search, look for new listings on both platforms since the
   last round (sort on date). Judge them and add the good ones as
   candidates. Each new seller you would approach is a `VOORSTEL` with the
   opening bid; approach only the ones Thomas said yes to.
5. **Approved proposals.** Act on what Thomas approved since the last round
   (in the files): send approved first bids and counters, place approved
   ads.
6. **Follow-up.** Listings that are gone get `verkocht`. A seller or buyer
   who has not answered for 3 days gets one friendly follow-up, after that
   nothing. Sales as in [selling.md](selling.md) step 8.
7. **Write the files** with everything you did and saw, and set
   `Laatste ronde` to now.

## Report

The final message of the round starts with exactly one line:

```
MELDEN: N
```

N is the number of items Thomas needs to see: every `DEAL KLAAR`,
`VOORSTEL`, `VRAAG`, `LET OP` and `BROWSER` line. Nothing else goes on that
line. After it, the report for Matrix as described in SKILL.md: first what
needs his decision, then in a few short lines what you did (sent, bid,
placed, dropped). Leave out empty parts and never write that nothing
happened. Do not repeat a `VOORSTEL` from an earlier round that Thomas has
not answered yet; mention once at the end how many are still open.
