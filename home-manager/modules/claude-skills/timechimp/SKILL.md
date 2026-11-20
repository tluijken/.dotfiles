---
name: timechimp
description: Use when Thomas asks about his hours, uren, urenregistratie, TimeChimp, ritten or kilometers, or says he worked from home (thuisgewerkt), was ill, attended a meeting that is not booked, or went to a client; and whenever a booked day has to be looked at or corrected.
---

# TimeChimp hours and trips

A weekday timer (`uren-boeken`, 17:30) runs `timechimp auto`, which books hours and
trips from Thomas's Google calendar with fixed rules and posts a report to the Uren
room. No LLM is involved there. This skill is for looking at days and correcting them
afterwards. `book` and `auto` are the timer's; never run them from a conversation.

## Rules the timer applies

A workday is Mon-Fri without an all-day event with "vrij", "vakantie", "verlof" or
"ziek" in the title. A day that already has a time entry or a trip of user 97674, in
any project, is left alone. Booking a day is all or nothing.

- Holiday (Nieuwjaarsdag, 2e Paasdag, Koningsdag, Hemelvaartsdag, 2e Pinksterdag, 1e
  and 2e Kerstdag): one 8 hour entry on Feestdag, the holiday name as note, no trips.
  Goede Vrijdag and Bevrijdingsdag are workdays.
- Voortman day (a timed event whose title says Voortman, typos included): one entry on
  Beams2 CNC / Development with the event's times, note "Thomas @ Voortman", plus trips
  Thuis -> Voortman and back (Business, project Beams2 CNC, not billable, 30.6 km each
  way). Other events that day are ignored.
- Office day (any other workday): every meeting becomes an Intern entry with the event's
  times and its title as note (overlaps merged). Meetings are timed events where Thomas
  is ACCEPTED or TENTATIVE, or organizer with at least one other attendee; blocks without
  attendees, DECLINED, NEEDS-ACTION and transparent events are skipped. Then one
  untimed Intern entry for `max(0, 8 - meeting hours)`, note "Operationele zaken / ISO"
  (or "ISO" when a "localhost" event is that day; the Localhost meeting itself gets
  "(ISO)" after its title). Trips Thuis -> Kantoor (34.04 km) and back (34.64 km), type
  HomeWork, project Intern, not billable.
- Ill is not detected: an absence missing at 17:30 gives a normal day.

## CLI

`timechimp <command>`, dates as `YYYY-MM-DD`, `vandaag` or `gisteren`. Locations `thuis`,
`kantoor` and `voortman` are known addresses; any other text is used as the address.

| Command | Does |
|---|---|
| `day DATE` | calendar events (local time, PARTSTAT, attendees) plus existing time entries and trips |
| `plan DATE` | the plan the rules give for that day, without booking |
| `projects SEARCH` | project and task ids matching SEARCH |
| `add-time DATE PROJECT TASK HOURS NOTES [--start HH:MM --end HH:MM]` | new time entry; `--start` and `--end` go together |
| `add-trip DATE {Business,HomeWork,Private} FROM TO KM PROJECT [--notes N]` | new trip |
| `edit time ID [--hours H] [--start HH:MM --end HH:MM] [--notes N]` | change a time entry |
| `delete time ID` / `delete trip ID` | remove an entry or trip |

`edit` and `delete` refuse entries that are not Thomas's (user 97674) or whose status
is not Open. Report that to Thomas; do not work around it.

Fixed ids: user 97674; Beams2 CNC project 4420785 task 116403; Intern project 132777
task 107912; Feestdag project 4239092 task 284566; Thuiswerkdag project 2832227 task
107912 (0 hours); vehicle Own Car. Look up anything else with `projects`.

## Corrections

Always run `day DATE` first and base the change on what is actually booked, with the
entry ids it shows.

- "dinsdag thuisgewerkt": `delete trip` for that day's trips, then `add-time DATE
  2832227 107912 0 "Thuiswerkdag"`.
- "vandaag ziek": `projects ziek` (or `afwezigheid`) for the absence task, delete that
  day's entries and trips, then `add-time` 8 hours on it.
- "maandag LT online bijgewoond": `add-time` the meeting on Intern with its times, then
  `edit time` the Voortman entry down by the same number of hours (adjust `--end`, or
  `--hours` for untimed entries).
- "woensdag naar klant X in Y": delete the standard trips, then `add-trip` the new ones
  with the real addresses. Use the Business type for client visits.

## Rules for you

- Never edit or delete without first showing in your reply exactly what changes (ids,
  hours, notes) and for which day.
- Unknown trip distance: look at earlier trips to that address with `day` on dates
  Thomas names; if there are none, ask him for the kilometers. Do not estimate.
- Addresses never go to external services (no route planners, no web search).
- Reply in Dutch, plain text, short.
