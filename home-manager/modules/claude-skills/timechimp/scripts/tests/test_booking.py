import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

import tc_config as cfg
from tc_booking import auto, book_day, format_plan
from tc_model import DayPlan, TimeEntry, Trip

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 11, 20)


class FakeClient:
    def __init__(self, fail_on_create=None, fail_day_entries=False):
        self.times = {}
        self.trips = {}
        self.next_id = 1
        self.creates = 0
        self.fail_on_create = fail_on_create
        self.fail_day_entries = fail_day_entries

    def _new(self, store, day, payload):
        self.creates += 1
        if self.creates == self.fail_on_create:
            raise RuntimeError("boom")
        store[self.next_id] = (day, payload)
        self.next_id += 1
        return self.next_id - 1

    def day_entries(self, day):
        if self.fail_day_entries:
            raise RuntimeError("down")
        return (
            [{"id": i} for i, (d, _) in self.times.items() if d == day],
            [{"id": i} for i, (d, _) in self.trips.items() if d == day],
        )

    def create_time(self, day, entry):
        return self._new(self.times, day, entry)

    def create_trip(self, day, trip):
        return self._new(self.trips, day, trip)

    def delete_time(self, id):
        del self.times[id]

    def delete_trip(self, id):
        del self.trips[id]


def office_plan(day):
    return DayPlan(
        day, "office",
        [TimeEntry(cfg.INTERN_PROJECT, cfg.INTERN_TASK, 8, "ISO")],
        [Trip("HomeWork", cfg.HOME, cfg.OFFICE, 34.04, cfg.INTERN_PROJECT),
         Trip("HomeWork", cfg.OFFICE, cfg.HOME, 34.64, cfg.INTERN_PROJECT)],
        [],
    )


def test_book_day_rolls_back_when_third_create_fails():
    client = FakeClient(fail_on_create=3)
    with pytest.raises(RuntimeError):
        book_day(client, office_plan(date(2026, 11, 19)))
    assert client.day_entries(date(2026, 11, 19)) == ([], [])
    assert client.times == {} and client.trips == {}


def test_book_day_returns_created_ids():
    client = FakeClient()
    created = book_day(client, office_plan(date(2026, 11, 19)))
    assert [kind for kind, _ in created] == ["time", "trip", "trip"]


def seeded_client():
    client = FakeClient()
    client.create_time(date(2026, 11, 13), TimeEntry(1, 1, 8, "x"))
    client.create_trip(date(2026, 11, 16), Trip("Business", "a", "b", 1, 1))
    client.creates = 0
    return client


def booked_days(client):
    return sorted({d for d, _ in client.times.values()} | {d for d, _ in client.trips.values()})


def test_auto_books_missing_workdays_only_and_is_idempotent():
    client = seeded_client()
    ics = (FIXTURES / "attendees.ics").read_bytes()
    report, booked = auto(client, ics, TODAY)
    assert booked
    assert booked_days(client) == [date(2026, 11, d) for d in (13, 16, 17, 18, 19, 20)]
    second, booked_again = auto(client, ics, TODAY)
    assert not booked_again and second == ""


def test_auto_propagates_day_entries_error_and_creates_nothing():
    client = FakeClient(fail_day_entries=True)
    with pytest.raises(RuntimeError):
        auto(client, b"BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n", TODAY)
    assert client.creates == 0


def test_report_format():
    client = seeded_client()
    report, _ = auto(client, b"BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n", TODAY)
    lines = report.splitlines()
    assert re.fullmatch(r"Uren \d\d-\d\d \d\d:\d\d", lines[0])
    assert "- di 17-11 kantoor: Operationele zaken / ISO 8 u, rit 68,68 km" in lines
    assert not set(report) & set("*#|")


def test_format_plan_voortman_and_office_lines():
    tz = datetime(2026, 11, 17, 8, 0).astimezone().tzinfo
    voortman = DayPlan(
        date(2026, 11, 17), "voortman",
        [TimeEntry(cfg.VOORTMAN_PROJECT, cfg.VOORTMAN_TASK, 9, "Thomas @ Voortman",
                   datetime(2026, 11, 17, 8, 0, tzinfo=tz), datetime(2026, 11, 17, 17, 0, tzinfo=tz))],
        [Trip("Business", cfg.HOME, cfg.VOORTMAN, 30.6, cfg.VOORTMAN_PROJECT),
         Trip("Business", cfg.VOORTMAN, cfg.HOME, 30.6, cfg.VOORTMAN_PROJECT)],
        [],
    )
    text = format_plan(voortman)
    assert "08:00-17:00" in text and "30,6" in text


def test_report_lists_unanswered_meetings(monkeypatch):
    import tc_booking
    plan = office_plan(date(2026, 11, 19))
    plan.not_booked = ["Sync A", "Sync B"]
    monkeypatch.setattr(tc_booking, "plan_day", lambda day, events: plan if day == date(2026, 11, 19) else DayPlan(day, "weekend", [], [], []))
    report, booked = auto(FakeClient(), b"BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n", TODAY)
    assert "Niet geboekt (geen reactie op uitnodiging): Sync A, Sync B" in report.splitlines()


def test_auto_partial_failure_reports_booked_days():
    from tc_booking import PartialRun
    client = FakeClient(fail_on_create=7)
    empty = b"BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n"
    with pytest.raises(PartialRun) as exc:
        auto(client, empty, TODAY)
    lines = exc.value.report.splitlines()
    assert lines[0].startswith("Uren ")
    assert any("13-11" in l for l in lines) and any("16-11" in l for l in lines)
    assert lines[-1].startswith("Mislukt: di 17-11")
    assert "boom" not in exc.value.report
    assert client.day_entries(date(2026, 11, 17)) == ([], [])
