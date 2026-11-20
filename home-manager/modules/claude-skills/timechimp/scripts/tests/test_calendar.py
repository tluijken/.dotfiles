from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tc_calendar import events_on, fetch_ics

FIX = Path(__file__).parent / "fixtures"
AMS = ZoneInfo("Europe/Amsterdam")


def load(name):
    return (FIX / name).read_bytes()


def titles(name, day):
    return [e.title for e in events_on(load(name), day)]


def test_recurring_regular_day():
    assert "Thomas @ Voortman" in titles("recurring.ics", date(2026, 11, 17))


def test_moved_occurrence_appears_on_new_day_at_eight():
    evs = events_on(load("recurring.ics"), date(2026, 11, 9))
    assert [e.start for e in evs] == [datetime(2026, 11, 9, 8, 0, tzinfo=AMS)]


def test_moved_occurrence_gone_from_old_day():
    assert titles("recurring.ics", date(2026, 11, 10)) == []


def test_exdate_removed():
    assert titles("recurring.ics", date(2026, 11, 24)) == []


def by_title(name, day, title):
    return next(e for e in events_on(load(name), day) if e.title == title)


def test_declined_partstat_and_other_attendees():
    e = by_title("attendees.ics", date(2026, 11, 12), "Declined sync")
    assert e.partstat == "DECLINED"
    assert e.other_attendees == 2
    assert not e.is_organizer


def test_organizer_without_attendees():
    e = by_title("attendees.ics", date(2026, 11, 13), "Own block")
    assert e.is_organizer
    assert e.other_attendees == 0
    assert e.partstat is None


def test_utc_converted_to_amsterdam():
    e = by_title("attendees.ics", date(2026, 11, 12), "UTC meeting")
    assert e.start == datetime(2026, 11, 12, 9, 15, tzinfo=AMS)
    assert e.start.tzinfo is not None


def test_all_day():
    e = by_title("attendees.ics", date(2026, 11, 16), "Day off")
    assert e.all_day
    assert e.start is None and e.end is None


def test_floating_transparent():
    e = by_title("attendees.ics", date(2026, 11, 18), "Floating free")
    assert e.transparent
    assert e.start == datetime(2026, 11, 18, 9, 0, tzinfo=AMS)


def test_fetch_ics_raises_on_non_200(monkeypatch):
    class R:
        status = 404

        def read(self):
            return b""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: R())
    with pytest.raises(RuntimeError):
        fetch_ics("https://example.test/x.ics")
