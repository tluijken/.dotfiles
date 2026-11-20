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
TODAY_FROM_HOUR = 17


class BookingFailed(Exception):
    def __init__(self, day: date, cause: Exception, leftover: list[tuple[str, int]]):
        super().__init__(f"booking {day.isoformat()} failed")
        self.day = day
        self.cause = cause
        self.leftover = leftover


def book_day(client, plan: DayPlan) -> list[tuple[str, int]]:
    created: list[tuple[str, int]] = []
    try:
        for entry in plan.times:
            created.append(("time", client.create_time(plan.day, entry)))
        for trip in plan.trips:
            created.append(("trip", client.create_trip(plan.day, trip)))
    except Exception as err:
        raise BookingFailed(plan.day, err, _rollback(client, created)) from err
    return created


def _rollback(client, created) -> list[tuple[str, int]]:
    leftover = []
    for kind, id in reversed(created):
        try:
            (client.delete_time if kind == "time" else client.delete_trip)(id)
        except Exception:
            leftover.append((kind, id))
    return leftover


def _num(value: float) -> str:
    return f"{round(value, 2):g}".replace(".", ",")


def _pause_text(entry: TimeEntry) -> str:
    return f" ({_num(entry.pause)} u pauze)" if entry.pause else ""


def _time_text(entry: TimeEntry) -> str:
    if entry.start and entry.end:
        span = f"{entry.start:%H:%M}-{entry.end:%H:%M}"
        return f"{span} {_num(entry.hours)} u{_pause_text(entry)}"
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
    lines = [f"{_day_label(plan.day)} ({plan.kind}{': ' + plan.reason if plan.reason else ''})"]
    if not plan.times and not plan.trips:
        lines.append("Niets te boeken")
    for t in plan.times:
        when = f" {t.start:%H:%M}-{t.end:%H:%M}" if t.start and t.end else ""
        lines.append(f"- tijd{when} {_num(t.hours)} u{_pause_text(t)} project {t.project} taak {t.task}: {t.notes}")
    for t in plan.trips:
        lines.append(f"- rit {t.type} {_num(t.distance)} km {t.from_address} naar {t.to_address}")
    if plan.not_booked:
        lines.append("Niet geboekt (geen reactie op uitnodiging): " + ", ".join(plan.not_booked))
    return "\n".join(lines)


def _is_booked(client, day: date) -> bool:
    times, trips = client.day_entries(day)
    return bool(times or trips)


def _window(now: datetime) -> list[date]:
    today = now.astimezone(LOCAL).date()
    first = 0 if now.astimezone(LOCAL).hour >= TODAY_FROM_HOUR else 1
    days = [today - timedelta(days=n) for n in range(WINDOW_DAYS, first - 1, -1)]
    return [d for d in days if d.weekday() < 5]


class UserError(Exception):
    pass


class PartialRun(Exception):
    def __init__(self, report: str, cause: Exception):
        super().__init__(describe(cause))
        self.report = report


def describe(err: Exception) -> str:
    if isinstance(err, BookingFailed):
        text = f"{describe(err.cause)}; controleer {_day_label(err.day)} in TimeChimp, mogelijk deels geboekt"
        if err.leftover:
            names = ", ".join(f"{'tijd' if kind == 'time' else 'rit'} {id}" for kind, id in err.leftover)
            text += f" (niet teruggedraaid: {names})"
        return text
    if isinstance(err, (UserError, GuardError, ApiError)) and str(err):
        return str(err).splitlines()[0][:200]
    return f"uren verwerken mislukt ({type(err).__name__})"


def _plan_if_missing(client, cal, day: date) -> DayPlan | None:
    if _is_booked(client, day):
        return None
    plan = plan_day(day, events_on(cal, day))
    if plan.times or plan.trips:
        book_day(client, plan)
    return plan


def _report(now: datetime, lines: list[str], unanswered: list[str]) -> list[str]:
    report = [f"Uren {now.astimezone(LOCAL):%d-%m %H:%M}", *lines]
    if unanswered:
        report.append("Niet geboekt (geen reactie op uitnodiging): " + ", ".join(unanswered))
    return report


def auto(client, ics: bytes, now: datetime) -> tuple[str, bool]:
    cal = icalendar.Calendar.from_ical(ics)
    lines: list[str] = []
    unanswered: list[str] = []
    booked = False
    for day in _window(now):
        try:
            plan = _plan_if_missing(client, cal, day)
        except Exception as err:
            if not booked:
                raise
            report = _report(now, lines, unanswered)
            report.append(f"Mislukt: {_day_label(day)}, {describe(err)}")
            raise PartialRun("\n".join(report), err) from err
        if plan is None:
            continue
        if plan.kind == "free":
            lines.append(f"- {_day_label(day)} vrij ({plan.reason}), niets geboekt")
            continue
        if not plan.times and not plan.trips:
            continue
        booked = True
        lines.append(f"- {_day_label(day)} {_day_summary(plan)}")
        unanswered += [t for t in plan.not_booked if t not in unanswered]
    if not booked:
        return "", False
    return "\n".join(_report(now, lines, unanswered)), True
