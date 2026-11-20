from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from tc_api import ApiError, Client, GuardError
from tc_model import TimeEntry, Trip

AMS = ZoneInfo("Europe/Amsterdam")


class Stub:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = responses or {}

    def __call__(self, method, path, params, body):
        self.calls.append((method, path, params, body))
        return self.responses.get((method, path), {"result": [{"id": 5}]})


PROJECT_GET = {("GET", "/projects/10"): {"result": [{"id": 10, "customer": {"id": 777}}]},
               ("GET", "/projects/11"): {"result": [{"id": 11, "customer": {"id": 888}}]},
               ("GET", "/projects/1"): {"result": [{"id": 1, "customer": {"id": 555}}]}}


def client(responses=None):
    stub = Stub({**PROJECT_GET, **(responses or {})})
    return Client("k", transport=stub), stub


def posts(stub):
    return [call for call in stub.calls if call[0] == "POST"]


def test_create_time_converts_local_to_utc_winter_and_summer():
    c, stub = client()
    e = TimeEntry(1, 2, 1.0, "x", datetime(2026, 11, 19, 8, 0, tzinfo=AMS), datetime(2026, 11, 19, 9, 0, tzinfo=AMS))
    assert c.create_time(date(2026, 11, 19), e) == 5
    body = posts(stub)[0][3]
    assert (posts(stub)[0][0], posts(stub)[0][1]) == ("POST", "/times")
    assert body["start"] == "2026-11-19T07:00:00"
    assert body["end"] == "2026-11-19T08:00:00"
    e = TimeEntry(1, 2, 1.0, "x", datetime(2026, 10, 5, 8, 0, tzinfo=AMS), datetime(2026, 10, 5, 9, 0, tzinfo=AMS))
    c.create_time(date(2026, 10, 5), e)
    assert posts(stub)[1][3]["start"] == "2026-10-05T06:00:00"


def test_create_time_body_fields():
    c, stub = client()
    c.create_time(date(2026, 11, 19), TimeEntry(10, 20, 3.5, "notitie"))
    body = posts(stub)[0][3]
    assert body["user"] == {"id": 97674}
    assert body["project"] == {"id": 10}
    assert body["task"] == {"id": 20}
    assert body["date"] == "2026-11-19"
    assert body["hours"] == 3.5
    assert body["notes"] == "notitie"
    assert body["timezone"] == "Europe/Amsterdam"
    assert "start" not in body and "end" not in body


def test_create_trip_body():
    c, stub = client()
    t = Trip("Business", "A", "B", 30.6, 10, "n")
    assert c.create_trip(date(2026, 11, 19), t) == 5
    method, path, _, body = posts(stub)[0]
    assert (method, path) == ("POST", "/mileages")
    assert body == {
        "type": "Business",
        "fromAddress": "A",
        "toAddress": "B",
        "distance": 30.6,
        "project": {"id": 10},
        "customer": {"id": 777},
        "vehicle": {"id": 7289},
        "billable": False,
        "user": {"id": 97674},
        "date": "2026-11-19",
        "notes": "n",
    }


@pytest.mark.parametrize("entry", [
    {"user": {"id": 1}, "status": "Open"},
    {"user": {"id": 97674}, "status": "Approved"},
])
def test_delete_time_guard(entry):
    c, stub = client({("GET", "/times/9"): entry})
    with pytest.raises(GuardError):
        c.delete_time(9)
    assert all(call[0] != "DELETE" for call in stub.calls)


def test_delete_trip_guard():
    c, stub = client({("GET", "/mileages/9"): {"result": [{"user": {"id": 1}, "status": "Open"}]}})
    with pytest.raises(GuardError):
        c.delete_trip(9)
    assert all(call[0] != "DELETE" for call in stub.calls)


def test_delete_time_ok():
    c, stub = client({("GET", "/times/9"): {"user": {"id": 97674}, "status": "Open"}})
    c.delete_time(9)
    assert stub.calls[-1][:2] == ("DELETE", "/times/9")


def test_update_time_merges_and_puts():
    existing = {
        "id": 9, "date": "2026-11-19", "hours": 1.0, "pause": 0.0, "notes": "oud",
        "start": "2026-11-19T07:00:00", "end": "2026-11-19T08:00:00",
        "timezone": "Europe/Amsterdam", "status": "Open",
        "user": {"id": 97674, "userName": "x"}, "project": {"id": 10, "name": "p"},
        "task": {"id": 20}, "customer": {"id": 30}, "tags": [],
        "externalName": "jira", "externalUrl": "https://x/1",
    }
    c, stub = client({("GET", "/times/9"): {"result": [existing]}})
    c.update_time(9, hours=2.0, notes="nieuw")
    method, path, _, body = stub.calls[-1]
    assert (method, path) == ("PUT", "/times/9")
    assert body["hours"] == 2.0 and body["notes"] == "nieuw"
    assert body["start"] == "2026-11-19T07:00:00"
    assert body["project"] == {"id": 10} and body["task"] == {"id": 20}
    assert body["user"] == {"id": 97674} and body["customer"] == {"id": 30}
    assert body["externalName"] == "jira" and body["externalUrl"] == "https://x/1"
    assert "status" not in body and "id" not in body


def test_update_time_new_start_end_utc():
    existing = {"date": "2026-11-19", "hours": 1.0, "user": {"id": 97674}, "status": "Open",
                "project": {"id": 10}, "task": {"id": 20}, "start": None, "end": None}
    c, stub = client({("GET", "/times/9"): {"result": [existing]}})
    c.update_time(9, start=datetime(2026, 11, 19, 9, 0, tzinfo=AMS), end=datetime(2026, 11, 19, 10, 0, tzinfo=AMS))
    body = stub.calls[-1][3]
    assert body["start"] == "2026-11-19T08:00:00" and body["end"] == "2026-11-19T09:00:00"


def test_update_time_guard():
    c, stub = client({("GET", "/times/9"): {"user": {"id": 97674}, "status": "Approved"}})
    with pytest.raises(GuardError):
        c.update_time(9, hours=2)
    assert all(call[0] != "PUT" for call in stub.calls)


def row(id, day="2026-11-19T00:00:00", user=97674):
    return {"id": id, "date": day, "user": {"id": user}}


def test_day_entries_filter():
    c, stub = client({("GET", "/times"): {"result": [row(1)]}, ("GET", "/mileages"): {"result": [row(2)]}})
    times, trips = c.day_entries(date(2026, 11, 19))
    assert times == [row(1)] and trips == [row(2)]
    expand = {"/times": "project,task", "/mileages": "project"}
    for _, path, params, _ in stub.calls:
        assert params["$filter"] == "user/id eq 97674 and date eq 2026-11-19"
        assert params["$expand"] == expand[path]


def test_projects_search():
    plist = {"result": [
        {"id": 1, "name": "Beams2 CNC", "customer": {"name": "Voortman Steel"}},
        {"id": 2, "name": "Intern", "customer": {"name": "Baseflow"}},
    ]}
    detail = {"result": [{"id": 1, "projectTasks": [{"task": {"id": 116403, "name": "Support"}}]}]}
    c, stub = client({("GET", "/projects"): plist, ("GET", "/projects/1"): detail})
    assert c.projects("voortman") == [
        {"id": 1, "name": "Beams2 CNC", "customer": "Voortman Steel", "tasks": [{"id": 116403, "name": "Support"}]}
    ]
    assert c.projects("BEAMS")[0]["id"] == 1


def test_day_entries_rejects_row_of_other_day():
    c, _ = client({("GET", "/times"): {"result": [row(1), row(2, day="2026-11-18T00:00:00")]},
                   ("GET", "/mileages"): {"result": []}})
    with pytest.raises(ApiError):
        c.day_entries(date(2026, 11, 19))


def test_day_entries_rejects_row_of_other_user():
    c, _ = client({("GET", "/times"): {"result": []},
                   ("GET", "/mileages"): {"result": [row(2, user=1)]}})
    with pytest.raises(ApiError):
        c.day_entries(date(2026, 11, 19))


def test_create_time_sends_pause():
    c, stub = client()
    c.create_time(date(2026, 11, 19), TimeEntry(10, 20, 8.0, "n", pause=1.0))
    c.create_time(date(2026, 11, 19), TimeEntry(10, 20, 3.5, "n"))
    assert posts(stub)[0][3]["pause"] == 1.0
    assert posts(stub)[1][3]["pause"] == 0.0


def test_create_time_sends_project_customer():
    c, stub = client()
    c.create_time(date(2026, 11, 19), TimeEntry(10, 20, 3.5, "n"))
    post = next(call for call in stub.calls if call[0] == "POST")
    assert post[3]["customer"] == {"id": 777}


def test_create_trip_sends_project_customer():
    c, stub = client()
    c.create_trip(date(2026, 11, 19), Trip("Business", "A", "B", 30.6, 11, "n"))
    post = next(call for call in stub.calls if call[0] == "POST")
    assert post[3]["customer"] == {"id": 888}


def test_project_customer_fetched_once_per_project():
    c, stub = client()
    d = date(2026, 11, 19)
    c.create_time(d, TimeEntry(10, 20, 1.0, "a"))
    c.create_time(d, TimeEntry(10, 20, 1.0, "b"))
    c.create_trip(d, Trip("Business", "A", "B", 1.0, 10, "n"))
    c.create_time(d, TimeEntry(11, 20, 1.0, "c"))
    gets = [call[1] for call in stub.calls if call[0] == "GET"]
    assert sorted(gets) == ["/projects/10", "/projects/11"]


def test_project_without_customer_raises():
    c, _ = client({("GET", "/projects/10"): {"result": [{"id": 10, "customer": None}]}})
    with pytest.raises(ApiError):
        c.create_time(date(2026, 11, 19), TimeEntry(10, 20, 1.0, "a"))
