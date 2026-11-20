import re
import unicodedata
from datetime import date, timedelta

import tc_config as cfg
from tc_holidays import holiday_name
from tc_model import DayPlan, Event, TimeEntry, Trip

WORK_DAY_HOURS = 8.0
VOORTMAN_MIN_HOURS = 4.0
FREE_WORDS = {"vakantie", "vrij", "verlof", "ziek"}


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
    return any(t.startswith("@voor") or _levenshtein(t.lstrip("@"), "voortman") <= 2 for t in tokens)


def _hours(delta: timedelta) -> float:
    return round(delta.total_seconds() / 3600, 2)


def _is_free(event: Event) -> bool:
    return event.all_day and bool(FREE_WORDS & set(re.findall(r"\w+", event.title.lower())))


def _is_voortman_day(event: Event) -> bool:
    if not is_voortman(event.title):
        return False
    return event.all_day or _hours(event.end - event.start) >= VOORTMAN_MIN_HOURS


def _voortman_plan(day: date, event: Event) -> DayPlan:
    if event.all_day:
        entry = TimeEntry(cfg.VOORTMAN_PROJECT, cfg.VOORTMAN_TASK, WORK_DAY_HOURS, "Thomas @ Voortman")
    else:
        entry = TimeEntry(
            cfg.VOORTMAN_PROJECT, cfg.VOORTMAN_TASK, _hours(event.end - event.start),
            "Thomas @ Voortman", event.start, event.end,
        )
    trips = [
        Trip("Business", cfg.HOME, cfg.VOORTMAN, cfg.VOORTMAN_KM, cfg.VOORTMAN_PROJECT),
        Trip("Business", cfg.VOORTMAN, cfg.HOME, cfg.VOORTMAN_KM, cfg.VOORTMAN_PROJECT),
    ]
    return DayPlan(day, "voortman", [entry], trips, [])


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
    has_localhost = False
    for group in _merge(meetings):
        localhost = any(_is_localhost(e.title) for e in group)
        has_localhost = has_localhost or localhost
        notes = " + ".join(e.title for e in group) + (" (ISO)" if localhost else "")
        start = group[0].start
        end = max(e.end for e in group)
        times.append(TimeEntry(cfg.INTERN_PROJECT, cfg.INTERN_TASK, _hours(end - start), notes, start, end))
    remainder = round(WORK_DAY_HOURS - sum(t.hours for t in times), 2)
    if remainder > 0:
        notes = "ISO" if has_localhost else "Operationele zaken / ISO"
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
    if any(_is_free(e) for e in active):
        return DayPlan(day, "free", [], [], [])
    for e in active:
        if _is_voortman_day(e):
            return _voortman_plan(day, e)
    return _office_plan(day, events)
