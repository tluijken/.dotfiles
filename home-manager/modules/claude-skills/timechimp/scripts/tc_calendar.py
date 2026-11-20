import urllib.request
from dataclasses import replace
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import icalendar
import recurring_ical_events

from tc_config import OWNER_EMAIL
from tc_model import Event

TZ = ZoneInfo("Europe/Amsterdam")


def fetch_ics(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as resp:
        if resp.status != 200:
            raise RuntimeError(f"calendar feed returned HTTP {resp.status}")
        return resp.read()


def _addr(value) -> str:
    return str(value).strip().lower().removeprefix("mailto:")


def _attendees(component) -> list:
    raw = component.get("ATTENDEE")
    if raw is None:
        return []
    return raw if isinstance(raw, list) else [raw]


def _local(value) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=TZ)
    return value.astimezone(TZ)


def _to_event(component) -> Event:
    start = component.get("DTSTART").dt
    all_day = not isinstance(start, datetime)
    end = component.get("DTEND")
    owner = OWNER_EMAIL.lower()

    partstat = None
    others = 0
    for att in _attendees(component):
        if _addr(att) == owner:
            partstat = str(att.params.get("PARTSTAT", "NEEDS-ACTION")).upper()
        else:
            others += 1

    organizer = component.get("ORGANIZER")
    return Event(
        title=str(component.get("SUMMARY", "")),
        start=None if all_day else _local(start),
        end=None if all_day or end is None else _local(end.dt),
        all_day=all_day,
        partstat=partstat,
        is_organizer=organizer is not None and _addr(organizer) == owner,
        other_attendees=others,
        transparent=str(component.get("TRANSP", "OPAQUE")).upper() == "TRANSPARENT",
    )


def _midnight(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=TZ)


def _covers_all_day(component, day: date) -> bool:
    start = component.get("DTSTART").dt
    end = component.get("DTEND")
    end = end.dt if end is not None else start + timedelta(days=1)
    return start <= day < end


def events_on(ics, day: date) -> list[Event]:
    cal = ics if isinstance(ics, icalendar.Calendar) else icalendar.Calendar.from_ical(ics)
    lo, hi = _midnight(day), _midnight(day + timedelta(days=1))
    out = []
    # A wider window than the day itself, because at(day) misses the part after
    # midnight of an event that started the evening before.
    for c in recurring_ical_events.of(cal).between(day - timedelta(days=1), day + timedelta(days=2)):
        if str(c.get("STATUS", "")).upper() == "CANCELLED":
            continue
        event = _to_event(c)
        if event.all_day:
            if _covers_all_day(c, day):
                out.append(event)
            continue
        start = max(event.start, lo)
        end = min(event.end or event.start, hi)
        if start < end:
            out.append(replace(event, start=start, end=end))
    return out
