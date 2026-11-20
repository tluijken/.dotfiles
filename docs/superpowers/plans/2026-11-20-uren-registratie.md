# Urenregistratie Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every workday a timer books Thomas's hours and trips in TimeChimp from his Google Calendar, posts what it booked to a Matrix room, and a separate Matrix bot ("urenbot") handles his corrections.

**Architecture:** A Python CLI `timechimp` holds all rules (pure functions over expanded calendar events) plus a thin TimeChimp v2 client. A systemd user timer runs `timechimp auto` with no LLM and posts the report as urenbot. The urenbot is a second instance of the existing Matrix/Claude bot (renamed to a generic script), with a skill and an allowlist that only reach `timechimp`.

**Tech Stack:** Python 3 (stdlib `urllib`, `zoneinfo`, `dataclasses`) + `icalendar` 6.x + `recurring-ical-events` 3.x from nixpkgs; pytest; home-manager modules; Node bot (`mailbot.mjs`, existing).

**Spec:** `docs/superpowers/specs/2026-11-20-uren-registratie-design.md`

## Global Constraints

- All IDs, addresses and distances come from the spec's "Vaste waarden" table, and live in `tc_config.py` only:
  user 97674; Voortman project 4420785 task 116403; Intern 132777 task 107912; Feestdag project 4239092 task 284566; Thuiswerkdag project 2832227 task 107912; vehicle 7289;
  HOME `Elsmansdijk 7a, Neede, Nederland`; VOORTMAN `Ozonstraat 1, 7463 PK Rijssen, Nederland` 30.6 km each way; OFFICE `Gronausestraat 710, Enschede` 34.04 km there, 34.64 km back.
- API base `https://v2.api.timechimp.com`, header `api-key`. `start`/`end` are sent and read as naive UTC ISO strings (`2026-11-02T07:00:00`), and `timezone` is `Europe/Amsterdam`.
- Secrets are read at runtime from `~/.config/sops-nix/secrets/timechimp-baseflow` and `.../gcal-ical-url`. Never print, log or post them, and never put them in the Nix store.
- `edit`/`delete` refuse any entry whose user id ≠ 97674 or whose `status` ≠ `Open`.
- The calendar owner email is `thomas@baseflow.com`. Keep it in `tc_config.py`; it is only used to find his own ATTENDEE line.
- Reports and bot text: Dutch, plain text, no markdown.
- Do not commit fixtures that contain real calendar or TimeChimp data.
- Code style per the user's CLAUDE.md: no comments that restate the code, no emoji, conventional commits, no Co-Authored-By trailer. Never push.
- The tests command (TEST), run from `home-manager/modules/claude-skills/timechimp/scripts`:
  `nix shell --impure --expr 'with (builtins.getFlake "nixpkgs").legacyPackages.x86_64-linux; python3.withPackages (p: [p.pytest p.icalendar p.recurring-ical-events])' -c python -m pytest -q tests`

## Review Focus

1. Daylight-saving switches (25-10-2026, 28-03-2027): an 08:00 local meeting must be sent as `07:00:00` in winter and `06:00:00` in summer. The test lives in Task 3.
2. A recurring event with one moved occurrence (RECURRENCE-ID) shows up only on its new day, and an EXDATE'd occurrence does not show up at all. The test lives in Task 2.
3. Running `auto` twice on the same day (timer plus a manual run, or `Persistent=true` catch-up) books nothing the second time. The test lives in Task 4.
4. The iCal feed or the API is unreachable at 17:30. `auto` exits non-zero, posts a failure line and books nothing partial, and the next run catches up. The test lives in Task 4.
5. "Thomas @ Voortman" as an all-day event (instead of 08:00–17:00) still makes a Voortman day: 8 hours without start/end, plus the trips. The test lives in Task 1.

---

## File Structure

All new Python code goes in `home-manager/modules/claude-skills/timechimp/scripts/`:

| File | Responsibility |
|---|---|
| `tc_config.py` | constants from Global Constraints, `LOCATIONS` map |
| `tc_model.py` | dataclasses `Event`, `TimeEntry`, `Trip`, `DayPlan` |
| `tc_holidays.py` | Dutch holidays Baseflow observes |
| `tc_rules.py` | `plan_day(day, events) -> DayPlan` (pure) |
| `tc_calendar.py` | iCal bytes → `Event`s for a date |
| `tc_api.py` | TimeChimp client (HTTP, UTC conversion, owner/status guard) |
| `tc_booking.py` | `book_day` (all or nothing), `auto`, report text |
| `timechimp.py` | argparse CLI |
| `tests/` | pytest with hand-made `.ics` fixtures and a fake client |

Other files:

- `claude-skills/timechimp/SKILL.md`: the skill.
- `modules/timechimp.nix`: secrets, CLI on PATH, timer.
- `modules/urenbot.nix` and `modules/urenbot/system-prompt.md`: the bot.
- `modules/mailbot/mailbot.mjs` moves to `modules/matrix-claude-bot.mjs`, with env generalized.
- `modules/mailbot.nix` and `modules/claude-code.nix`: updated.
- `home.nix`: imports `urenbot.nix`.

### Interfaces (shared by all tasks)

```python
# tc_model.py
@dataclass(frozen=True)
class Event:
    title: str
    start: datetime | None      # tz-aware Europe/Amsterdam; None when all_day
    end: datetime | None
    all_day: bool
    partstat: str | None        # Thomas's PARTSTAT, None if he is not an attendee
    is_organizer: bool
    other_attendees: int        # attendees other than Thomas
    transparent: bool

@dataclass(frozen=True)
class TimeEntry:
    project: int
    task: int
    hours: float
    notes: str
    start: datetime | None = None   # tz-aware local
    end: datetime | None = None

@dataclass(frozen=True)
class Trip:
    type: str          # "Business" | "HomeWork" | "Private"
    from_address: str
    to_address: str
    distance: float
    project: int
    notes: str = ""

@dataclass
class DayPlan:
    day: date
    kind: str                     # "voortman" | "office" | "holiday" | "free" | "weekend"
    times: list[TimeEntry]
    trips: list[Trip]
    not_booked: list[str]         # titles of NEEDS-ACTION meetings, for the report
```

---

### Task 1: Rules and holidays (pure, no I/O)

**Files:**
- Create: `scripts/tc_config.py`, `scripts/tc_model.py`, `scripts/tc_holidays.py`, `scripts/tc_rules.py`
- Test: `scripts/tests/conftest.py` (adds `scripts/` to `sys.path`), `scripts/tests/test_holidays.py`, `scripts/tests/test_rules.py`

**Interfaces:**
- Produces: `holiday_name(day: date) -> str | None`, `plan_day(day: date, events: list[Event]) -> DayPlan`, `is_voortman(title: str) -> bool`

- [ ] **Step 1: Write failing holiday tests.** `holiday_name` returns:
  - `"Nieuwjaarsdag"` for 2027-01-01;
  - `"2e Paasdag"` for 2026-04-06;
  - `"Koningsdag"` for 2026-04-27, and for 2025-04-26 because 27-4-2025 is a Sunday;
  - `"Hemelvaartsdag"` for 2026-05-14;
  - `"2e Pinksterdag"` for 2026-05-25;
  - `"1e Kerstdag"` / `"2e Kerstdag"` for 2026-12-25/26;
  - `None` for 2026-04-03 (Goede Vrijdag), 2025-05-05 and 2030-05-05 (Bevrijdingsdag), and 2026-11-20.
- [ ] **Step 2: Write failing rule tests** in `test_rules.py`. Build `Event`s directly with a helper `ev(title, "HH:MM", "HH:MM", partstat="ACCEPTED", others=2, ...)`. Assertions:
  - `is_voortman` is true for "Thomas @ Voortman", "Thomas @Voorrman" and "Detachering/Voortman overleg", and false for "Localhost meeting". `plan_day` only treats an event as a Voortman day when `is_voortman` holds **and** it is all-day or lasts ≥ 4 hours. So a Wednesday with only "Detachering/Voortman overleg" 13:00–14:00 is an office day, and that event is booked as a meeting.
  - Voortman day 2026-11-17 with "Thomas @Voorrman" 08:00–17:00 plus "LT Operations" 11:00–12:00: kind `voortman`; exactly one TimeEntry (4420785, 116403, 9.0 h, "Thomas @ Voortman", 08:00–17:00); two Trips (`Business`, HOME→VOORTMAN and back, 30.6 km each, project 4420785).
  - All-day "Thomas @ Voortman": one TimeEntry of 8.0 h with start/end None, plus the same trips. (Review Focus 5)
  - Office day 2026-11-19 with "Localhost meeting" 09:00–12:30 ACCEPTED (others=5) and "Rolbeschrijvingen" 15:00–15:45 ACCEPTED:
    - TimeEntries on 132777/107912: "Localhost meeting (ISO)" 3.5 h with times, "Rolbeschrijvingen" 0.75 h with times, and remainder "ISO" 3.75 h without times;
    - Trips `HomeWork` HOME→OFFICE 34.04 and OFFICE→HOME 34.64, project 132777.
  - Office day without localhost: remainder notes "Operationele zaken / ISO".
  - Filtering: excluded are DECLINED; TRANSPARENT; others=0 (e.g. "Workout met Niels", "Block / Localhost stuff fixen"); and NEEDS-ACTION, whose title does land in `not_booked`. Included: TENTATIVE, and `is_organizer=True, partstat=None, others≥1`.
  - Overlap: "A" 10:00–11:00 and "B" 10:30–11:30 make one TimeEntry "A + B" 10:00–11:30, 1.5 h; remainder 6.5 h.
  - Meetings totalling ≥ 8 h: no remainder entry.
  - 2026-04-27: kind `holiday`, one TimeEntry 4239092/284566 8.0 h "Koningsdag", no trips.
  - All-day event "Vakantie" (or "vrij", "verlof", "ziek", case-insensitive): kind `free`, nothing booked.
  - Saturday: kind `weekend`, nothing booked.
- [ ] **Step 3: Run TEST.** Expected: fails with ImportError.
- [ ] **Step 4: Implement.** Easter via the anonymous Gregorian algorithm. Normalisation for `is_voortman`: lowercase, strip accents (`unicodedata`), then match if "voortman" is a substring, or a token starting with `@voor`, or any token within Levenshtein distance ≤ 2 of "voortman". Order in `plan_day`: weekend → holiday → free → voortman → office. Hours are rounded to 2 decimals.
- [ ] **Step 5: Run TEST.** Expected: all pass.
- [ ] **Step 6: Commit** `feat(timechimp): day rules and holidays for hour booking`

### Task 2: Calendar expansion

**Files:**
- Create: `scripts/tc_calendar.py`, plus `scripts/tests/fixtures/*.ics` (hand-made, fictitious)
- Test: `scripts/tests/test_calendar.py`

**Interfaces:**
- Consumes: `Event` (Task 1), `tc_config.OWNER_EMAIL`
- Produces: `events_on(ics: bytes, day: date) -> list[Event]`, `fetch_ics(url: str) -> bytes`

- [ ] **Step 1: Write failing tests** with a fixture `recurring.ics`. It contains a weekly Tuesday "Thomas @ Voortman" 08:00–17:00 Europe/Amsterdam from 2026-09-01, plus:
  - one occurrence moved via RECURRENCE-ID from 2026-11-10 to 2026-11-09;
  - an EXDATE on 2026-11-24.

  Assertions:
  - `events_on(.., 2026-11-09)` contains it at 08:00;
  - 2026-11-10 does not contain it (Review Focus 2);
  - 2026-11-24 does not contain it;
  - 2026-11-17 does.

  Fixture `attendees.ics`:
  - an event with `ATTENDEE;PARTSTAT=DECLINED:mailto:thomas@baseflow.com` → `partstat == "DECLINED"`, `other_attendees` counted correctly;
  - an event with ORGANIZER thomas and no attendees → `is_organizer=True, other_attendees=0`;
  - a UTC-timed event (`DTSTART:20261112T081500Z`) → start is 09:15 Europe/Amsterdam;
  - an all-day event → `all_day=True`, start None;
  - `TRANSP:TRANSPARENT` → `transparent=True`.
- [ ] **Step 2: Run TEST.** Expected: fails.
- [ ] **Step 3: Implement** with `recurring_ical_events.of(cal).at(day)`. Match the email case-insensitively on `mailto:`. `fetch_ics` uses `urllib.request` with a 30 s timeout and raises on non-200.
- [ ] **Step 4: Run TEST.** Expected: pass.
- [ ] **Step 5: Smoke-test against the real feed (do not commit the output).** Run `python -c 'import tc_calendar,datetime;...'` with the URL from the sops path. For 2026-11-17 the result must include "Thomas @Voorrman".
- [ ] **Step 6: Commit** `feat(timechimp): expand Google Calendar iCal feed per day`

### Task 3: TimeChimp client

**Files:**
- Create: `scripts/tc_api.py`
- Test: `scripts/tests/test_api.py` (stub the transport; no network)

**Interfaces:**
- Consumes: `TimeEntry`, `Trip`, `tc_config`
- Produces a `class Client(key: str, transport=None)`. `transport(method, path, params, body) -> dict` defaults to urllib. Methods:
  - `day_entries(day) -> tuple[list[dict], list[dict]]`: times and mileages of user 97674 on `day`, with `$expand=project,task`;
  - `create_time(day, e: TimeEntry) -> int`;
  - `create_trip(day, t: Trip) -> int`;
  - `get_time(id) -> dict` / `get_trip(id) -> dict`;
  - `update_time(id, hours=None, start=None, end=None, notes=None) -> None`, which does a GET and then a PUT with the merged body;
  - `delete_time(id)` / `delete_trip(id)`;
  - `projects(search: str) -> list[dict]` (project id, name, customer name, tasks).
  - It raises `GuardError` from update/delete when `user.id != 97674` or `status != "Open"`.

- [ ] **Step 1: Write failing tests.** Assertions:
  - `create_time` for 2026-11-19 08:00 local sends `start == "2026-11-19T07:00:00"`; for 2026-10-05 08:00 local it sends `"2026-10-05T06:00:00"` (Review Focus 1);
  - the body contains `user: {id: 97674}`, `project: {id}`, `task: {id}`, `date: "2026-11-19"`, `hours`, `notes` and `timezone: "Europe/Amsterdam"`;
  - an entry without times sends no `start`/`end`;
  - `create_trip` sends `type`, `fromAddress`, `toAddress`, `distance`, `project: {id}`, `vehicle: {id: 7289}`, `billable: false`, `user` and `date`;
  - `delete_time` on a stub returning `{"user": {"id": 1}, "status": "Open"}` raises `GuardError` and sends no DELETE; the same with status `"Approved"`;
  - `day_entries` sends `$filter=user/id eq 97674 and date eq 2026-11-19`.
- [ ] **Step 2: Run TEST.** Expected: fails.
- [ ] **Step 3: Implement.** Check the exact request bodies against `https://v2.api.timechimp.com/swagger/v2/swagger.json` (`TimeAddDtoV1` / `MileageAddDtoV1`, and the PUT DTOs). Fix the tests if a field name differs.
- [ ] **Step 4: Run TEST.** Expected: pass.
- [ ] **Step 5: Live check, read-only.** `Client(key).day_entries(date(2026,11,13))` returns the 3 known entries (3.5 + 3.5 + 1.0 h).
- [ ] **Step 6: Commit** `feat(timechimp): TimeChimp v2 client with owner and status guard`

### Task 4: Booking, auto run, report, CLI

**Files:**
- Create: `scripts/tc_booking.py`, `scripts/timechimp.py`
- Test: `scripts/tests/test_booking.py` (`FakeClient` in memory that implements the Task 3 methods and can fail on the Nth create)

**Interfaces:**
- Consumes: everything above
- Produces:
  - `book_day(client, plan: DayPlan) -> list[tuple[str,int]]`: the created ("time"|"trip", id) pairs. All or nothing: on an exception it deletes the ones created so far and re-raises.
  - `auto(client, ics: bytes, today: date) -> tuple[str, bool]`: (report, something_booked).
  - `format_plan(plan) -> str`.
  - CLI subcommands, each printing plain text:
    - `day DATE`
    - `plan DATE`
    - `book DATE`
    - `auto`
    - `projects ZOEK`
    - `add-time DATE PROJECT TASK HOURS NOTES [--start HH:MM --end HH:MM]`
    - `add-trip DATE TYPE FROM TO KM PROJECT [--notes ..]`
    - `edit time ID [--hours H] [--start HH:MM --end HH:MM] [--notes ..]`
    - `delete time|trip ID`

    DATE accepts `YYYY-MM-DD`, `vandaag` and `gisteren`. FROM/TO also accept the keys of `LOCATIONS` (`thuis`, `kantoor`, `voortman`).

- [ ] **Step 1: Write failing tests:**
  - `book_day` where the 3rd create raises: the FakeClient has 0 entries left for that day, and the exception propagates.
  - `auto` with today = Fri 2026-11-20, and FakeClient already holding entries on 2026-11-13 plus one *trip only* on 2026-11-16. It books the workdays 2026-11-17 … 2026-11-20 (not 11-13 or 11-16, not the weekend 14/15, not after today). A second `auto` call books nothing and returns `something_booked=False` (Review Focus 3).
  - `auto` when the client raises on `day_entries`: the exception propagates, and nothing is created (Review Focus 4).
  - Report: the first line is `Uren <dd-mm HH:MM>`, followed by one line per booked day, e.g. `- di 17-11 Voortman 08:00-17:00 (9 u), rit 61,2 km`, `- do 19-11 kantoor: Localhost meeting (ISO) 3,5 u, Rolbeschrijvingen 0,75 u, ISO 3,75 u, rit 68,68 km`, plus a line `Niet geboekt (geen reactie op uitnodiging): ...` when `not_booked` is non-empty. The report contains no markdown characters `*`, `#` or `|`.
- [ ] **Step 2: Run TEST.** Expected: fails.
- [ ] **Step 3: Implement.** `auto` fetches the ICS once. The window is `today - 7 days … today`, ascending. A day counts as booked if `day_entries` returns any time **or** trip. The CLI reads the secrets from the sops paths in Global Constraints, and `auto` exits 1 on any exception, with a one-line Dutch error on stderr.
- [ ] **Step 4: Run TEST.** Expected: pass.
- [ ] **Step 5: Dry run against real data.** `python timechimp.py plan 2026-11-17` and `plan 2026-11-19` match the expected plans from Task 1. Do **not** run `book`/`auto` yet.
- [ ] **Step 6: Commit** `feat(timechimp): booking with rollback, auto run and CLI`

### Task 5: Skill, Nix wiring and timer

**Files:**
- Create: `claude-skills/timechimp/SKILL.md`
- Modify: `modules/timechimp.nix`, `modules/claude-code.nix` (add `timechimp = ./claude-skills/timechimp;` to `skills`)

**Interfaces:**
- Produces: `timechimp` on PATH (via `home.packages`), and the user units `uren-boeken.service` / `uren-boeken.timer`.

- [ ] **Step 1: SKILL.md.**
  - Frontmatter `name: timechimp`. The description triggers on uren, urenregistratie, TimeChimp, ritten, kilometers and thuisgewerkt.
  - Body (English, like the other skills):
    - the rules from the spec;
    - the CLI table;
    - how to resolve common corrections (the spec's examples), always `day DATE` first;
    - never edit or delete without first showing what changes in the reply;
    - unknown trip distance → look at earlier trips to that address with `day` on dates Thomas names, or ask;
    - addresses never go to external services.
- [ ] **Step 2: timechimp.nix.**
  - `sops.secrets."gcal-ical-url" = { sopsFile = ./../secrets/gcal.yaml; };`
  - `timechimp = pkgs.writeShellScriptBin "timechimp" ''exec ${py}/bin/python3 ${./claude-skills/timechimp/scripts/timechimp.py} "$@"''`, where `py = pkgs.python3.withPackages (p: [ p.icalendar p.recurring-ical-events ]);`. The interpreter runs without `-I`, because the sibling modules have to be importable from the store dir.
  - The service is a oneshot after `sops-nix.service network-online.target`.
    - Its script runs `out=$(timechimp auto)`.
    - On success with something booked (the CLI exits 0 and prints nothing when nothing was booked), it pipes the report into `node ${./claude-skills/slack-matrix/scripts/matrix.mjs} send '<URENROOM>'` with `MATRIX_TOKEN_FILE` set to the urenbot secret path.
    - On failure it posts `Uren <date> mislukt:` plus the last stderr lines.
  - The timer is `OnCalendar = "Mon..Fri 17:30"` with `Persistent = true`.
  - Everything is gated on `sopsConfigured`, and the timer additionally on `builtins.pathExists ./../secrets/urenbot.yaml`.
- [ ] **Step 3: Build.** Run `nix eval --impure --raw .#nixosConfigurations.nixos.config.home-manager.users.thomas.systemd.user.timers.uren-boeken.Timer.OnCalendar`; expected `Mon..Fri 17:30`. Then `nix build .#nixosConfigurations.nixos.config.system.build.toplevel --dry-run` succeeds. Stage new files first.
- [ ] **Step 4: Commit** `feat(timechimp): skill, CLI on PATH and weekday booking timer`

### Task 6: Generic Matrix bot and urenbot

**Files:**
- Move: `modules/mailbot/mailbot.mjs` → `modules/matrix-claude-bot.mjs`
- Modify: `modules/mailbot.nix`
- Create: `modules/urenbot.nix`, `modules/urenbot/system-prompt.md`
- Modify: `home.nix` (import `./modules/urenbot.nix` after `mailbot.nix`)

**Interfaces:**
- Consumes: `timechimp` on PATH (Task 5), the secret `matrix-urenbot` in `secrets/urenbot.yaml`, the room `!E7Ot2mJmXLtdlyEqeY2YVymtBKAgnIbZtlxG-UQvG2g`.

- [ ] **Step 1: Generalize the bot script.**
  - Rename every `MAILBOT_*` env var to `BOT_*`.
  - Add `BOT_NAME` (used for the tmpdir prefix and the log line).
  - Add `BOT_REPORT_PREFIX` (replaces the hardcoded `"Mail-triage "`).
  - Add `BOT_REPORT_CONTEXT` (replaces "Sinds je vorige beurt in de kamer gepost door de automatische triage:").
  - Behaviour is unchanged otherwise.
  - Update `mailbot.nix` to the new path and env names, with `BOT_NAME=mailbot`, `BOT_REPORT_PREFIX="Mail-triage "` and the old context text.
- [ ] **Step 2: urenbot.nix.**
  - Same shape as `mailbot.nix`: same whisper model, ffmpeg and claude binary.
  - `BOT_NAME=urenbot`, `BOT_ROOM` as above, `BOT_OWNER=@werk:chat.luijken.dev`, token from `sops.secrets."matrix-urenbot"`.
  - `BOT_REPORT_PREFIX="Uren "`, `BOT_REPORT_CONTEXT="Sinds je vorige beurt in de kamer gepost door de automatische urenboeking:"`.
  - The allowlist is `[ "Skill(timechimp)" ]` plus `"Bash(timechimp <cmd>:*)"` for `day plan projects add-time add-trip edit delete`.
  - Gate it on the sops key and `secrets/urenbot.yaml`.
  - Move the whisper `fetchurl` into a shared let-binding file `modules/whisper-model.nix`, so the model is not declared twice.
- [ ] **Step 3: system-prompt.md** (Dutch).
  - Copy the structure of `mailbot/system-prompt.md`: the room is one running conversation, transcriptions contain errors, plain text only, one question at a time.
  - Thomas reports deviations from the automatic booking. Use the timechimp skill; first look up the day with `timechimp day`, then make the change and say briefly what changed.
  - Reports with "Uren " come from the timer and are context.
  - Absence (sick, holiday) and the home-working day are booked as the skill says.
- [ ] **Step 4: Build** as in Task 5, Step 3. Check that both `systemd.user.services.mailbot` and `.urenbot` evaluate, and that the mailbot `ExecStart` points to `matrix-claude-bot.mjs`.
- [ ] **Step 5: Commit** `feat(urenbot): Matrix bot for hour corrections, generic bot script`

### Task 7: Activate and first real run (with Thomas)

- [ ] **Step 1:** Ask Thomas to accept the invite to the "Uren" room and to approve the rebuild. Then run `sudo nixos-rebuild switch --flake .#nixos` (or the repo's usual rebuild command).
- [ ] **Step 2:** `timechimp plan` for 2026-11-16 … 2026-11-20. Show the plans to Thomas and get his OK on the content.
- [ ] **Step 3:** `systemctl --user start uren-boeken.service`. Then check `timechimp day` for each of those dates, and check that the report arrived in the Uren room.
- [ ] **Step 4:** Send a test correction in the room ("maandag LT online bijgewoond"). The urenbot must answer and adjust the booking. Check with `timechimp day 2026-11-16`.
- [ ] **Step 5:** `systemctl --user list-timers uren-boeken.timer` shows the next run on a weekday at 17:30.
