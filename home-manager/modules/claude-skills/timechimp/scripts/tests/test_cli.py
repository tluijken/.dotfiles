import pytest

import timechimp
from tc_booking import PartialRun

SECRET_URL = "https://calendar.example/private/abc123secret"


def run(monkeypatch, capsys, result):
    def fake_auto(client, ics, today):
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
