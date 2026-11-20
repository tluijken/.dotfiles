import re
import unicodedata
from dataclasses import replace
from datetime import date, timedelta

import tc_config as cfg
from tc_holidays import holiday_name
from tc_model import DayPlan, Event, TimeEntry, Trip

WORK_DAY_HOURS = 8.0
VOORTMAN_MIN_HOURS = 4.0
VOORTMAN_PAUSE_FROM_HOURS = 9.0
VOORTMAN_PAUSE = 1.0
VRIMIBO_HOURS = 1.0
FREE_TOKENS = {"vrij", "vrije"}
FREE_PREFIXES = ("vakantie", "verlof", "ziek")


def _normalise(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def is_voortman(title: str) -> bool:
    text = _normalise(title)
    if "voortman" in text:
        return True
    tokens = re.findall(r"@?\w+", text)
    return any(t.startswith("@voor") or _levenshtein(t.lstrip("@"), "voortman") <= 1 for t in tokens)


def _hours(delta: timedelta) -> float:
    return round(delta.total_seconds() / 3600, 2)


def _is_free(event: Event) -> bool:
    if not event.all_day or not (event.partstat is None or event.is_organizer):
        return False
    tokens = re.split(r"[^a-z]+", _normalise(event.title))
    return any(t in FREE_TOKENS or t.startswith(FREE_PREFIXES) for t in tokens if t)


def _voortman_entry(start, end, note: str) -> TimeEntry:
    gross = _hours(end - start)
    pause = VOORTMAN_PAUSE if gross >= VOORTMAN_PAUSE_FROM_HOURS else 0.0
    return TimeEntry(cfg.VOORTMAN_PROJECT, cfg.VOORTMAN_TASK, round(gross - pause, 2), note, start, end, pause)


def _voortman_plan(day: date, events: list[Event]) -> DayPlan | None:
    blocks = [(g[0].start, max(e.end for e in g))
              for g in _merge([e for e in events if not e.all_day and is_voortman(e.title)])]
    note = "Thomas @ Voortman"
    if sum(_hours(end - start) for start, end in blocks) >= VOORTMAN_MIN_HOURS:
        times = [_voortman_entry(start, end, note) for start, end in blocks]
    elif any(e.all_day and is_voortman(e.title) for e in events):
        times = [TimeEntry(cfg.VOORTMAN_PROJECT, cfg.VOORTMAN_TASK, WORK_DAY_HOURS, note)]
    else:
        return None
    trips = [
        Trip("Business", cfg.HOME, cfg.VOORTMAN, cfg.VOORTMAN_KM, cfg.VOORTMAN_PROJECT),
        Trip("Business", cfg.VOORTMAN, cfg.HOME, cfg.VOORTMAN_KM, cfg.VOORTMAN_PROJECT),
    ]
    return DayPlan(day, "voortman", times, trips, [])


def _select_meetings(events: list[Event]) -> tuple[list[Event], list[str]]:
    meetings, not_booked = [], []
    for e in events:
        if e.all_day or e.transparent or e.partstat == "DECLINED" or e.other_attendees < 1:
            continue
        if e.partstat == "NEEDS-ACTION":
            not_booked.append(e.title)
        elif e.partstat in ("ACCEPTED", "TENTATIVE") or (e.partstat is None and e.is_organizer):
            meetings.append(e)
    return meetings, not_booked


def _is_vrimibo(title: str) -> bool:
    return "vrimibo" in _normalise(title)


def _cap_vrimibo(event: Event) -> Event:
    limit = event.start + timedelta(hours=VRIMIBO_HOURS)
    if _is_vrimibo(event.title) and event.end > limit:
        return replace(event, end=limit)
    return event


def _merge(meetings: list[Event]) -> list[list[Event]]:
    groups: list[list[Event]] = []
    group_end = None
    for e in sorted(meetings, key=lambda m: m.start):
        if groups and e.start < group_end:
            groups[-1].append(e)
            group_end = max(group_end, e.end)
        else:
            groups.append([e])
            group_end = e.end
    return groups


def _is_localhost(title: str) -> bool:
    return "localhost" in title.lower()


def _office_plan(day: date, events: list[Event]) -> DayPlan:
    meetings, not_booked = _select_meetings(events)
    times = []
    for group in _merge([_cap_vrimibo(e) for e in meetings]):
        localhost = any(_is_localhost(e.title) for e in group)
        notes = " + ".join(e.title for e in group) + (" (ISO)" if localhost else "")
        start = group[0].start
        end = max(e.end for e in group)
        times.append(TimeEntry(cfg.INTERN_PROJECT, cfg.INTERN_TASK, _hours(end - start), notes, start, end))
    remainder = round(WORK_DAY_HOURS - sum(t.hours for t in times), 2)
    if remainder > 0:
        notes = "ISO" if any(_is_localhost(e.title) for e in events) else "Operationele zaken / ISO"
        times.append(TimeEntry(cfg.INTERN_PROJECT, cfg.INTERN_TASK, remainder, notes))
    trips = [
        Trip("HomeWork", cfg.HOME, cfg.OFFICE, cfg.OFFICE_KM_THERE, cfg.INTERN_PROJECT),
        Trip("HomeWork", cfg.OFFICE, cfg.HOME, cfg.OFFICE_KM_BACK, cfg.INTERN_PROJECT),
    ]
    return DayPlan(day, "office", times, trips, not_booked)


def plan_day(day: date, events: list[Event]) -> DayPlan:
    if day.weekday() >= 5:
        return DayPlan(day, "weekend", [], [], [])
    holiday = holiday_name(day)
    if holiday:
        entry = TimeEntry(cfg.HOLIDAY_PROJECT, cfg.HOLIDAY_TASK, WORK_DAY_HOURS, holiday)
        return DayPlan(day, "holiday", [entry], [], [])
    active = [e for e in events if e.partstat != "DECLINED"]
    free = next((e for e in active if _is_free(e)), None)
    if free:
        return DayPlan(day, "free", [], [], [], free.title)
    return _voortman_plan(day, active) or _office_plan(day, events)
