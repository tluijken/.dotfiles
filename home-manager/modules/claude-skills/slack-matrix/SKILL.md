---
name: slack-matrix
description: Use whenever Thomas asks to read, search or send a Slack message, DM or reply to someone on Slack, or check what was said in a Slack channel. His Baseflow Slack is bridged to Matrix; go through this skill's script, never a Slack connector, and never ask for a token.
---

# Slack via Matrix

Thomas's Baseflow Slack is bridged to his Matrix server `https://chat.luijken.dev`
as `@werk:chat.luijken.dev`. The rooms are unencrypted, so the plain
client-server API is enough. The access token comes from sops
(`~/.config/sops-nix/secrets/matrix-werk`); never print it and never ask
Thomas for it. If the file is missing, home-manager has not been rebuilt yet.

```
node <skill-dir>/scripts/matrix.mjs <command>
```

| Command | Does |
|---|---|
| `whoami` | check the token works |
| `rooms` | `room_id \| name` for every joined room |
| `messages ROOM [LIMIT]` | last LIMIT messages (default 30): `time \| event_id \| sender \| body` |
| `search TERM [ROOM]` | full-text search, newest first, optionally within one room |
| `send ROOM [THREAD_EVENT_ID]` | send the text on stdin, as a thread reply when an event id is given |
| `dm USER_ID` | start a DM with a Slack ghost user (`@slack_...`); the bridge links it to Slack |

ROOM is a room id (`!...`) or a unique part of the room name.

## Sending

- Show Thomas the message text before sending, unless he dictated it.
- Before asking someone about a topic, `search` for an earlier exchange on it
  and reply in that thread, so the question does not come out of the blue.
- In a running DM or thread, start with the content: no "Hoi <naam>,".
  Greet only when opening a new conversation or after a long gap.

## Reading for ISO

When scanning Slack for ISO-relevant facts (incidents, new tools or suppliers,
people joining or leaving, access, devices, client agreements), propose each
finding first and update registers or tickets only after Thomas agrees. Copy
only the relevant fact into ISO documents, never private conversation.
