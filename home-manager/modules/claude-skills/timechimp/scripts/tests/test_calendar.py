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


ME = "ATTENDEE;PARTSTAT=ACCEPTED:mailto:thomas@baseflow.com\nATTENDEE;PARTSTAT=ACCEPTED:mailto:collega@example.test\n"


def cal(*vevents):
    body = "".join("BEGIN:VEVENT\n" + v + "END:VEVENT\n" for v in vevents)
    return ("BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:test\n" + body + "END:VCALENDAR\n").replace("\n", "\r\n").encode()


def test_cancelled_event_skipped():
    ics = cal("UID:a\nSUMMARY:Klantmeeting\nSTATUS:CANCELLED\nDTSTART:20261117T090000Z\nDTEND:20261117T100000Z\n" + ME,
              "UID:b\nSUMMARY:Sync\nSTATUS:CONFIRMED\nDTSTART:20261117T110000Z\nDTEND:20261117T120000Z\n" + ME)
    assert [e.title for e in events_on(ics, date(2026, 11, 17))] == ["Sync"]


def test_cancelled_recurrence_override_skipped():
    ics = cal("UID:r\nSUMMARY:Weekly\nDTSTART:20261109T090000Z\nDTEND:20261109T100000Z\nRRULE:FREQ=WEEKLY\n" + ME,
              "UID:r\nRECURRENCE-ID:20261116T090000Z\nSTATUS:CANCELLED\nSUMMARY:Weekly\n"
              "DTSTART:20261116T090000Z\nDTEND:20261116T100000Z\n" + ME)
    assert events_on(ics, date(2026, 11, 16)) == []
    assert [e.title for e in events_on(ics, date(2026, 11, 23))] == ["Weekly"]


def test_multi_day_timed_event_clipped_to_each_day():
    ics = cal("UID:a\nSUMMARY:Offsite\nDTSTART:20261116T080000Z\nDTEND:20261117T160000Z\n" + ME)
    mon = events_on(ics, date(2026, 11, 16))
    tue = events_on(ics, date(2026, 11, 17))
    assert [(e.start, e.end) for e in mon] == [(datetime(2026, 11, 16, 9, 0, tzinfo=AMS), datetime(2026, 11, 17, 0, 0, tzinfo=AMS))]
    assert [(e.start, e.end) for e in tue] == [(datetime(2026, 11, 17, 0, 0, tzinfo=AMS), datetime(2026, 11, 17, 17, 0, tzinfo=AMS))]


def test_event_crossing_midnight_split_over_both_days():
    ics = cal("UID:a\nSUMMARY:US call\nDTSTART:20261116T220000Z\nDTEND:20261117T003000Z\n" + ME)
    mon = events_on(ics, date(2026, 11, 16))
    tue = events_on(ics, date(2026, 11, 17))
    assert [(e.start, e.end) for e in mon] == [(datetime(2026, 11, 16, 23, 0, tzinfo=AMS), datetime(2026, 11, 17, 0, 0, tzinfo=AMS))]
    assert [(e.start, e.end) for e in tue] == [(datetime(2026, 11, 17, 0, 0, tzinfo=AMS), datetime(2026, 11, 17, 1, 30, tzinfo=AMS))]


def test_three_day_voortman_block_books_within_each_day():
    from datetime import timedelta
    from tc_rules import plan_day
    ics = cal("UID:a\nSUMMARY:Thomas @ Voortman\nDTSTART:20261116T070000Z\nDTEND:20261118T160000Z\n")
    for n in (16, 17, 18):
        day = date(2026, 11, n)
        plan = plan_day(day, events_on(ics, day))
        assert plan.kind == "voortman"
        midnight = datetime(2026, 11, n, tzinfo=AMS) + timedelta(days=1)
        for t in plan.times:
            assert t.start.date() == day and t.end <= midnight and t.start < t.end
            assert t.hours <= 24


def test_multi_day_all_day_event_on_each_day():
    ics = cal("UID:c\nSUMMARY:Vakantie\nDTSTART;VALUE=DATE:20261118\nDTEND;VALUE=DATE:20261121\n")
    assert [len(events_on(ics, date(2026, 11, n))) for n in (17, 18, 19, 20, 21)] == [0, 1, 1, 1, 0]
