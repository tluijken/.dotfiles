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
| `draft UID [all]` | save a reply to UID in Drafts, body from stdin; `all` keeps To/Cc in the thread |
| `compose TO SUBJECT [CC]` | save a new mail in Drafts, body from stdin |
| `forward UID TO [DEST]` | forward with attachments (optional note on stdin), then move to DEST if given |
| `send TO SUBJECT [CC]` | send a new mail right away, body from stdin |

Every mail these commands write ends with Thomas's Thunderbird signature (HTML
with the Baseflow logo, plus a plain-text version), and replies quote the
original below it. Write only the message itself on stdin: no greeting line
at the end, no name, no signature. Plain paragraphs separated by blank lines.

Never print the secret. Read bodies (`show`) before deciding on anything that
is not obvious from sender and subject.

## Replies and drafts

Write replies in the language of the mail, then save them with `draft`
(`draft UID all` when Cc recipients should stay in the thread). New mails go
through `compose`. Thomas reviews and sends drafts himself from Gmail. Use
`send` only when Thomas explicitly asks to send rather than draft, and show
him the text first unless he dictated it.

## Buckets

| Bucket | What goes there | Action |
|---|---|---|
| Trash | newsletters, promo, surveys, cold sales/acquisition (also follow-ups of it), weekly digests, expired suggestions | `move "[Gmail]/Trash"` |
| Archive | informational, no action: payment receipts, build notifications, product-change announcements without required action | `move` to the matching folder (below) |
| Infra ticket | provider notice that requires a change to infrastructure, config, pipelines or apps | TEAM ticket(s), then `move Baseflow/Operations` |
| Standing rule | a rule (below) matches | do it, no need to ask |
| Answered | `answered` lists it: Thomas already replied, nothing newer in the thread | `move` to the matching archive folder (below), or `"[Gmail]/All Mail"` when none fits |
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
