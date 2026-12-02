# Round

A round runs unattended a few times a day; nobody answers questions during
it. Everything that needs Thomas goes into the report.

1. **Check the browser.** Open marktplaats.nl. Not reachable: report
   `BROWSER: niet bereikbaar` and stop the round. Logged out: report
   `BROWSER: uitgelogd`, skip steps 3 and 5 and the approaching in step 4,
   and report good new listings as `VOORSTEL` instead; searching needs no
   login.
2. **Read the searches.** Every file in `~/.local/state/marktplaats/zoekopdrachten/`
   with status `actief`.
3. **Messages.** Open the Marktplaats inbox and go through conversations with
   a new message. Link each to its candidate in a search file (by listing
   link). For each:
   - answer within the approved limits, following [negotiate.md](negotiate.md)
   - seller agreed: holding message, `DEAL KLAAR`
   - question for Thomas: "Ik laat het je zo snel mogelijk weten", `VRAAG`
   - candidate `deal klaar`: do not answer; that conversation is Thomas's
   - a conversation you cannot link to a search: leave it alone, it is
     Thomas's own
4. **New listings.** For each active search, look for new listings since the
   last round (sort on date). Judge them, add the good ones as candidates.
   Within the approved maximum and the tempo rules you may approach them
   yourself. Better than anything so far but above the maximum: `VOORSTEL`.
5. **Expired.** Listings that are gone get `verkocht`. A seller who has not
   answered for 3 days gets one friendly follow-up, after that nothing.
6. **Write the files** with everything you did and saw, and set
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
dropped). Leave out empty parts and never write that nothing happened.
