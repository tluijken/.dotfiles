from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Event:
    title: str
    start: datetime | None
    end: datetime | None
    all_day: bool
    partstat: str | None
    is_organizer: bool
    other_attendees: int
    transparent: bool


@dataclass(frozen=True)
class TimeEntry:
    project: int
    task: int
    hours: float
    notes: str
    start: datetime | None = None
    end: datetime | None = None
    pause: float = 0.0


@dataclass(frozen=True)
class Trip:
    type: str
    from_address: str
    to_address: str
    distance: float
    project: int
    notes: str = ""


@dataclass
class DayPlan:
    day: date
    kind: str
    times: list[TimeEntry]
    trips: list[Trip]
    not_booked: list[str]
    reason: str = ""
