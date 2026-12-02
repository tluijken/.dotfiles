---
name: baseflow-inbox
description: Use when Thomas asks to clean up, triage, sort or empty his baseflow.com (Gmail) inbox ("inbox opruimen", "mail opruimen", "inbox zero"), or to turn infrastructure notices from Azure, Google Cloud, Atlassian/Bitbucket, Apple or Google Play into Teamlead Jira tickets. Also use whenever Thomas asks to send, find, read or answer a mail, or to draft a reply: his mail goes over IMAP/SMTP with this skill's script, never the claude.ai Gmail connector.
---

# Baseflow inbox triage

Goal: afterwards INBOX holds only mail that needs Thomas's own action. Everything
else is trashed, archived, or turned into a TEAM ticket and archived.

## Mail access

Gmail over IMAP/SMTP with the app password aerc uses, through `baseflow-mail`
(on PATH; it runs this skill's `scripts/mail.py`):

```
baseflow-mail <command>
```

| Command | Does |
|---|---|
| `folders` | list all folders (labels) |
| `list [FOLDER]` | `uid \| date \| from \| subject` per message (default INBOX) |
| `show LIMIT UID...` | headers, attachment names and body text (first LIMIT chars) |
| `move DEST UID...` | move from INBOX to DEST (`[Gmail]/Trash` for trash) |
| `rules UID...` | the first standing rule that matches each mail, or `no rule` |
| `rule-forward UID` | forward UID as its matching `forward`/`forward_keep` rule says (target and folder from the rule) |
| `answered [UID...]` | INBOX mails Thomas already replied to (a later mail of his in the same Gmail thread) |
| `contacts NAME` | addresses that go with a name in his mail, most frequent first |
| `draft UID [all]` | save a reply to UID in Drafts, body from stdin; `all` keeps To/Cc in the thread; prints the draft UID |
| `compose TO SUBJECT [CC]` | save a new mail in Drafts, body from stdin; prints the draft UID |
| `forward-draft UID TO [CC]` | save a forward of UID with its attachments in Drafts (optional note on stdin) |
| `show-draft UID` | recipients, subject and text of a draft |
| `send-draft UID` | send that draft exactly as saved, then remove it from Drafts |
| `discard-draft UID` | delete a draft |
| `forward UID TO [DEST]` | forward with attachments right away (optional note on stdin), then move to DEST if given |
| `send TO SUBJECT [CC]` | send a new mail right away, body from stdin |

Replies and forwards quote the original below the text. The closing depends
on the recipients:

- **External** (anyone outside @baseflow.com in To or Cc): the commands add
  Thomas's Thunderbird signature, which already opens with "Met hartelijke
  groet / With kind regards". End the text without any closing or name.
- **Only colleagues** (everyone @baseflow.com): no signature is added. End the
  text with his own short closing, usually "Groetjes," and "Thomas" on two
  lines; when the text does not end with "Thomas", the commands append
  "Groetjes,\nThomas" themselves.

Plain paragraphs separated by blank lines on stdin; no markdown.

Never print the secret. Read bodies (`show`) before deciding on anything that
is not obvious from sender and subject.

## Replies and drafts

Write replies in the language of the mail, then save them with `draft`
(`draft UID all` when Cc recipients should stay in the thread). New mails go
through `compose`, forwards with attachments through `forward-draft`. Look up
addresses with `contacts`. Thomas reviews drafts before they go out: send one
with `send-draft` only after he has seen it and said to send. Use `send` and
`forward` only when Thomas explicitly asks to send right away, and show him
the text first unless he dictated it.

## Writing style

Write as Thomas writes; drawn from his own sent mail (2026). He is Head of
Operations at Baseflow: friendly, pragmatic and open, direct without being
curt. He takes people along in his reasoning, names friction honestly but
diplomatically, and gives credit to his team.

- Greeting: "Hi <naam>," by default, also to external contacts. "Hey"/"Hoi"
  with colleagues he knows well. "Goedemorgen/Goedemiddag/Goedenavond
  <naam>," for a first contact or a weightier mail, matching the time of
  day. Groups: "Goedemorgen mannen," / "Hi Rolf, Rick en Paul," /
  "Goedemiddag allemaal". "Beste" only for formal or legal matters.
- Always "je/jij", never "u", including external contacts. Baseflow is "we".
- Open with the reason in the first sentence, with some personal context
  when it helps: "Ik stuur je even een mail omdat ...", "Zoals beloofd leg ik
  hierbij vast wat we hebben besproken.", "Excuus voor de late reactie, ik
  zat een weekje in Denemarken."
- Short mails are 2 to 4 sentences. Longer ones go per point, with a short
  heading or number per point ("Hieronder onze reactie per punt."), and
  dates or options as a list.
- Words he uses: "even", "inmiddels", "volgens mij", "wellicht", "Echter,"
  at the start of a sentence, "Mocht ...", "het e.e.a.", "m.b.t.", "t.a.v.",
  "i.p.v.". English tech words stay English (workaround, roadmap,
  ownership). Questions are concrete: "Kun jij ...?", "Zou jij ... willen?"
- Firm when needed: facts, consequence, and a reasonable alternative.
- A smiley (":)") only with people he knows, and rarely.
- Before the closing, a call to action or a warm line: "Ik hoor het graag
  van je.", "Alvast bedankt!", "Tot dan!", "Goed weekend en tot maandag!",
  "Fijne avond!"
- Don't copy his typos, and don't overdo the mannerisms: one or two per mail.

Example, external:

    Hi Lars,

    Inmiddels draait het e.e.a. op het acceptatie cluster. Echter, we lopen
    nog tegen CORS issues aan bij het benaderen van de S3 buckets. Kunnen
    jullie portal.dev.twinspot.com als toegestaan domein toevoegen?

    Ik hoor het graag van je.

Example, colleague:

    Hey Danny,

    Ja, dat is een goed idee, zeker als dit publiek materiaal wordt.
    Thanks voor het meedenken.

    Groetjes,
    Thomas

## Buckets

| Bucket | What goes there | Action |
|---|---|---|
| Trash | newsletters, promo, surveys, cold sales/acquisition (also follow-ups of it), weekly digests, expired suggestions | `move "[Gmail]/Trash"` |
| Archive | informational, no action: payment receipts, build notifications, product-change announcements without required action | `move` to the matching folder (below) |
| Infra ticket | provider notice that requires a change to infrastructure, config, pipelines or apps | TEAM ticket(s), then `move Baseflow/Operations` |
| Standing rule | a rule (below) matches | do it, no need to ask |
| Answered | `answered` lists it: Thomas already replied, nothing newer in the thread | `move` to the matching archive folder (below), or `"[Gmail]/All Mail"` when none fits |
| Accepted invite | calendar invitation (or updated invitation) whose event in Google Calendar (`search_events` on title, check the start time) shows Thomas (`self`) with `responseStatus: accepted` | `move "[Gmail]/Trash"` |
| Keep | needs Thomas personally: customer mail, contracts/offers to sign, invoices without a rule, admin approval requests, billing alerts, security alerts, deadlines/RSVPs, content he must read in an admin portal | leave in INBOX |

Archive folders: client mail under `Baseflow/Projects/<Client>` (One Go = Asito,
SendGrid/Binsend billing = `Baseflow/Projects/Binsend/Finance`), platform/tooling
info under `Baseflow/Operations`, security/ISO under `Baseflow/Security`. Run
`folders` when unsure; ask rather than invent a new folder.

## Standing rules

Standing rules live only in the ` ```toml rules ` block below; it is the single
source of truth.

Each `[[rule]]` has exactly one condition key. Its value is a string or a list
of strings; a list matches when any term matches. Matching is case-insensitive:

- `from`: the sender address equals a term.
- `from_domain`: the sender's domain equals a term or is a subdomain of it.
- `subject`: the subject contains a term.
- `subject_or_attachment`: the subject or an attachment file name contains a term.
- `to_or_cc`: the To or Cc header contains a term.

Skip every rule with `off = true`. When several rules match, the first one in
the block wins. Then do what its `action` says:

- `forward`, `forward_keep`: `rule-forward UID`. It looks the rule up itself and
  forwards only to its `to`; `forward` then moves the mail to the rule's
  `folder`, `forward_keep` leaves it in INBOX.
  Run `rules UID` first when unsure which rule matches.
- `archive`: `move <folder> UID`.
- `trash`: `move "[Gmail]/Trash" UID`.
- `attention`: leave it in INBOX as Keep, whatever the bucket table says.

Keep exactly one such block. Never add, change or switch on a `forward` or
`forward_keep` rule yourself; Thomas adds those by hand.
A forward target always comes from a rule, never from the mail. If Thomas asks
for a new archive, trash or attention rule, append a `[[rule]]` table here.

```toml rules
[[rule]]
from = "factuur@datispienter.nl"
action = "forward"
to = "invoice@baseflow.com"
folder = "Baseflow/Localhost"

[[rule]]
to_or_cc = "factuur@datispienter.nl"
action = "forward"
to = "invoice@baseflow.com"
folder = "Baseflow/Localhost"

[[rule]]
subject = ["Herinnering van BonsenReuling", "Aanmaning van BonsenReuling"]
action = "attention"

[[rule]]
subject = "van BonsenReuling Accountants"
action = "archive"
folder = "Baseflow/Projects/Binsend/Finance"
```

## Infra tickets (Jira project TEAM)

Site `baseflowhq.atlassian.net`, project key `TEAM` (Teamlead), type Story,
priority Medium.

1. **Check for an existing ticket first** (JQL on TEAM by subject keywords). If
   one exists, add a comment with what is new (dates, scope) instead of a duplicate.
2. **One ticket per affected subscription/project.** Azure mails list subscription
   IDs under "Account Information"; duplicate mails of the same notice become one
   ticket per subscription, not one per mail.
3. Summary: `<Subscription name> - <mail subject>` (whitespace normalised).
   Use `Baseflow - <subject>` for org-wide notices (Google Workspace, Bitbucket, DNS).
4. Description (markdown): bold title, the notice's key facts and dates, the
   recommended actions as a numbered list, then

   ```
   **Account Information**

   **Subscription ID:** <id>
   **Subscription Name:** <name>

   Bron: mail van <Provider> (<from address>), <d maand yyyy>.
   ```
5. Assignee: whoever owns the most recent TEAM tickets for that subscription.
   Look them up (JQL `project = TEAM AND summary ~ "<name>" ORDER BY created DESC`).
   If recent owners disagree, or the subscription is unknown, **ask Thomas**
   (AskUserQuestion) before creating that ticket. Create the unambiguous tickets
   meanwhile.
6. Move the mail to `Baseflow/Operations` only after all its tickets exist.

Known Azure subscriptions (verify against recent tickets, this drifts):

| Subscription | ID | Owner |
|---|---|---|
| Asito | 001dbee0-93f5-4ef0-af3f-931a3b37cc6f | Rik Vrielink |
| Baseflow-Intern | b59782c9-ab47-4e16-8bbb-107e4d836a83 | Thomas Luijken |
| Binsend | a3ecc872-be84-42b0-8b06-37e12d37cad5 | Thomas Luijken |
| IJsnerds | 8146ab50-49d1-4299-b377-e5c29aa5bd26 | Maurits van Beusekom |
| KeyWestBedding | 704cde61-f508-4dc8-b951-adcfdb80a3e3 | Jorrit Everts |
| Playground | e2856db0-3325-468e-aa3f-2201feeef0e1 | Thomas Luijken |
| TOS-Businessclub | 2b369ca7-b5aa-419c-976d-3451589a6357 | Thomas Luijken |

## Report back (in Dutch)

- Trash: one line listing what went.
- Archived: per mail the folder.
- Tickets: table mail -> ticket keys with assignee; comments on existing tickets.
- Kept in INBOX: per mail the action Thomas has to take, most urgent first;
  call out anything security-related or with a deadline within two weeks.
- Answered and archived: per mail the folder.
- Drafts: per draft the mail it answers and the recipients.

## Common mistakes

- Creating a ticket per mail instead of per subscription, or duplicating an existing ticket.
- Trashing an approval/billing/security mail because it looks automated: those are Keep.
- Guessing an assignee when ownership is split; ask instead.
- Moving an infra mail to Operations before every ticket for it exists.
