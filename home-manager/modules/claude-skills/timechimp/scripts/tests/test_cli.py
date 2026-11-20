import pytest

import timechimp
from tc_booking import PartialRun

SECRET_URL = "https://calendar.example/private/abc123secret"


def run(monkeypatch, capsys, result):
    def fake_auto(client, ics, now):
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(timechimp, "_client", lambda: object())
    monkeypatch.setattr(timechimp, "_ics", lambda: b"")
    monkeypatch.setattr(timechimp, "auto", fake_auto)
    rc = timechimp.main(["auto"])
    out = capsys.readouterr()
    return rc, out.out, out.err


def test_nothing_booked_is_silent(monkeypatch, capsys):
    assert run(monkeypatch, capsys, ("", False)) == (0, "", "")


def test_booked_prints_report(monkeypatch, capsys):
    rc, out, err = run(monkeypatch, capsys, ("Uren 20-11 17:00\n- x", True))
    assert (rc, out, err) == (0, "Uren 20-11 17:00\n- x\n", "")


def test_partial_failure_prints_report_and_exits_1(monkeypatch, capsys):
    rc, out, err = run(monkeypatch, capsys, PartialRun("Uren 20-11 17:00\n- x\nMislukt: wo", RuntimeError("x")))
    assert rc == 1
    assert out.startswith("Uren 20-11 17:00")
    assert err.startswith("Fout:") and len(err.strip().splitlines()) == 1


def test_valueerror_text_never_reaches_stderr(monkeypatch, capsys):
    rc, out, err = run(monkeypatch, capsys, ValueError(f"unknown url type: '{SECRET_URL}'"))
    assert rc == 1 and out == ""
    assert "secret" not in err and "example" not in err


def test_fetch_failure_is_wrapped(monkeypatch, capsys, tmp_path):
    key = tmp_path / "u"
    key.write_text(SECRET_URL)
    monkeypatch.setenv("GCAL_URL_FILE", str(key))
    monkeypatch.setenv("TIMECHIMP_KEY_FILE", str(key))
    monkeypatch.setattr(timechimp, "fetch_ics", lambda url: (_ for _ in ()).throw(ValueError(url)))
    assert timechimp.main(["auto"]) == 1
    assert "secret" not in capsys.readouterr().err


DAY_ICS = (
    "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:test\r\n"
    "BEGIN:VEVENT\r\nUID:a\r\nSUMMARY:Sync\r\nDTSTART:20261119T080000Z\r\nDTEND:20261119T090000Z\r\n"
    "ATTENDEE;PARTSTAT=TENTATIVE:mailto:thomas@baseflow.com\r\n"
    "ATTENDEE;PARTSTAT=ACCEPTED:mailto:a@example.test\r\n"
    "ATTENDEE;PARTSTAT=ACCEPTED:mailto:b@example.test\r\nEND:VEVENT\r\n"
    "BEGIN:VEVENT\r\nUID:b\r\nSUMMARY:Verjaardag\r\nDTSTART;VALUE=DATE:20261119\r\nDTEND;VALUE=DATE:20261120\r\nEND:VEVENT\r\n"
    "END:VCALENDAR\r\n"
).encode()


class DayClient:
    def __init__(self, entry=None):
        self.entry = entry or {}
        self.updates = []

    def day_entries(self, day):
        return ([{"id": 7, "hours": 1.0, "project": {"name": "Intern"}, "status": "Open", "notes": "Sync",
                  "start": "2026-11-19T08:00:00", "end": "2026-11-19T09:00:00"},
                 {"id": 8, "hours": 7.0, "project": {"name": "Intern"}, "status": "Open", "notes": "ISO",
                  "start": None, "end": None}], [])

    def get_time(self, id):
        return self.entry

    def update_time(self, id, **kw):
        self.updates.append(kw)


def test_day_shows_calendar_events_and_entry_times(monkeypatch, capsys):
    monkeypatch.setattr(timechimp, "_client", lambda: DayClient())
    monkeypatch.setattr(timechimp, "_ics", lambda: DAY_ICS)
    assert timechimp.main(["day", "2026-11-19"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "agenda hele dag Verjaardag [geen uitnodiging, 0 anderen]" in out
    assert "agenda 09:00-10:00 Sync [TENTATIVE, 2 anderen]" in out
    assert any(l.startswith("tijd 7: 09:00-10:00 1.0 u Intern") for l in out)
    assert any(l.startswith("tijd 8: 7.0 u Intern") for l in out)


TIMED = {"date": "2026-11-19T00:00:00", "start": "2026-11-19T08:00:00", "end": "2026-11-19T16:00:00",
         "hours": 8.0, "user": {"id": 97674}, "status": "Open"}


def test_edit_hours_on_timed_entry_refused(monkeypatch, capsys):
    client = DayClient(TIMED)
    monkeypatch.setattr(timechimp, "_client", lambda: client)
    assert timechimp.main(["edit", "time", "9", "--hours", "7"]) == 1
    assert "--start" in capsys.readouterr().err
    assert client.updates == []


def test_edit_hours_on_untimed_entry_allowed(monkeypatch):
    client = DayClient({**TIMED, "start": None, "end": None})
    monkeypatch.setattr(timechimp, "_client", lambda: client)
    assert timechimp.main(["edit", "time", "9", "--hours", "7"]) == 0
    assert client.updates[0]["hours"] == 7


def test_edit_start_end_sets_hours_from_span(monkeypatch):
    client = DayClient(TIMED)
    monkeypatch.setattr(timechimp, "_client", lambda: client)
    assert timechimp.main(["edit", "time", "9", "--start", "09:00", "--end", "15:30"]) == 0
    assert client.updates[0]["hours"] == 6.5


def test_day_without_calendar_still_shows_bookings(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("GCAL_URL_FILE", str(tmp_path / "missing"))
    monkeypatch.setattr(timechimp, "_client", lambda: DayClient())
    assert timechimp.main(["day", "2026-11-19"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert "agenda: agenda ophalen mislukt" in out
    assert any(l.startswith("tijd 7:") for l in out)
