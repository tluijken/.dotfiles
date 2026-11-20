from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import icalendar

from tc_api import ApiError, GuardError
from tc_calendar import events_on
from tc_model import DayPlan, TimeEntry, Trip
from tc_rules import plan_day

LOCAL = ZoneInfo("Europe/Amsterdam")
WEEKDAYS = ["ma", "di", "wo", "do", "vr", "za", "zo"]
WINDOW_DAYS = 7


def book_day(client, plan: DayPlan) -> list[tuple[str, int]]:
    created: list[tuple[str, int]] = []
    try:
        for entry in plan.times:
            created.append(("time", client.create_time(plan.day, entry)))
        for trip in plan.trips:
            created.append(("trip", client.create_trip(plan.day, trip)))
    except Exception:
        _rollback(client, created)
        raise
    return created


def _rollback(client, created) -> None:
    for kind, id in reversed(created):
        try:
            (client.delete_time if kind == "time" else client.delete_trip)(id)
        except Exception:
            pass


def _num(value: float) -> str:
    return f"{round(value, 2):g}".replace(".", ",")


def _time_text(entry: TimeEntry) -> str:
    if entry.start and entry.end:
        span = f"{entry.start:%H:%M}-{entry.end:%H:%M}"
        return f"{span} ({_num(entry.hours)} u)"
    return f"{entry.notes} {_num(entry.hours)} u"


def _km(trips: list[Trip]) -> str:
    return f"rit {_num(sum(t.distance for t in trips))} km"


def _day_summary(plan: DayPlan) -> str:
    if plan.kind == "voortman":
        parts = ["Voortman " + ", ".join(_time_text(t) for t in plan.times)]
    elif plan.kind == "holiday":
        parts = ["feestdag: " + ", ".join(_time_text(t) for t in plan.times)]
    else:
        parts = ["kantoor: " + ", ".join(f"{t.notes} {_num(t.hours)} u" for t in plan.times)]
    if plan.trips:
        parts.append(_km(plan.trips))
    return ", ".join(parts)


def _day_label(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day:%d-%m}"


def format_plan(plan: DayPlan) -> str:
    lines = [f"{_day_label(plan.day)} ({plan.kind})"]
    if not plan.times and not plan.trips:
        lines.append("Niets te boeken")
    for t in plan.times:
        when = f" {t.start:%H:%M}-{t.end:%H:%M}" if t.start and t.end else ""
        lines.append(f"- tijd{when} {_num(t.hours)} u project {t.project} taak {t.task}: {t.notes}")
    for t in plan.trips:
        lines.append(f"- rit {t.type} {_num(t.distance)} km {t.from_address} naar {t.to_address}")
    if plan.not_booked:
        lines.append("Niet geboekt (geen reactie op uitnodiging): " + ", ".join(plan.not_booked))
    return "\n".join(lines)


def _is_booked(client, day: date) -> bool:
    times, trips = client.day_entries(day)
    return bool(times or trips)


def _window(today: date) -> list[date]:
    days = [today - timedelta(days=n) for n in range(WINDOW_DAYS, -1, -1)]
    return [d for d in days if d.weekday() < 5]


class UserError(Exception):
    pass


class PartialRun(Exception):
    def __init__(self, report: str, cause: Exception):
        super().__init__(describe(cause))
        self.report = report


def describe(err: Exception) -> str:
    if isinstance(err, (UserError, GuardError, ApiError)) and str(err):
        return str(err).splitlines()[0][:200]
    return f"uren verwerken mislukt ({type(err).__name__})"


def _book_if_missing(client, cal, day: date) -> DayPlan | None:
    if _is_booked(client, day):
        return None
    plan = plan_day(day, events_on(cal, day))
    if not plan.times and not plan.trips:
        return None
    book_day(client, plan)
    return plan


def _report(now: datetime | None, lines: list[str], unanswered: list[str]) -> list[str]:
    now = now or datetime.now(LOCAL)
    report = [f"Uren {now:%d-%m %H:%M}", *lines]
    if unanswered:
        report.append("Niet geboekt (geen reactie op uitnodiging): " + ", ".join(unanswered))
    return report


def auto(client, ics: bytes, today: date, now: datetime | None = None) -> tuple[str, bool]:
    cal = icalendar.Calendar.from_ical(ics)
    lines: list[str] = []
    unanswered: list[str] = []
    for day in _window(today):
        try:
            plan = _book_if_missing(client, cal, day)
        except Exception as err:
            if not lines:
                raise
            report = _report(now, lines, unanswered)
            report.append(f"Mislukt: {_day_label(day)}, {describe(err)}")
            raise PartialRun("\n".join(report), err) from err
        if plan is None:
            continue
        lines.append(f"- {_day_label(day)} {_day_summary(plan)}")
        unanswered += [t for t in plan.not_booked if t not in unanswered]
    if not lines:
        return "", False
    return "\n".join(_report(now, lines, unanswered)), True
