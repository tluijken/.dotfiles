import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

import tc_config as cfg
from tc_model import TimeEntry, Trip

UTC = ZoneInfo("UTC")
LOCAL = ZoneInfo(cfg.TIMEZONE)


class GuardError(Exception):
    pass


class ApiError(Exception):
    pass


def to_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")


def from_utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC).astimezone(LOCAL)


def _ref(obj):
    return {"id": obj["id"]} if obj and obj.get("id") is not None else None


def _first(resp):
    if isinstance(resp, dict) and "result" in resp:
        result = resp["result"] or []
        return result[0] if result else {}
    return resp


class Client:
    def __init__(self, key: str, transport=None):
        self._key = key
        self._transport = transport or self._http
        self._customers: dict[int, int] = {}

    def _http(self, method, path, params, body):
        url = cfg.API_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("api-key", self._key)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as err:
            raise ApiError(f"{method} {path}: HTTP {err.code} {err.read().decode(errors='replace')}") from None
        return json.loads(raw) if raw else {}

    def _call(self, method, path, params=None, body=None):
        return self._transport(method, path, params, body)

    def day_entries(self, day: date) -> tuple[list[dict], list[dict]]:
        flt = f"user/id eq {cfg.USER_ID} and date eq {day.isoformat()}"
        times = self._call("GET", "/times", {"$filter": flt, "$expand": "project,task"})["result"] or []
        trips = self._call("GET", "/mileages", {"$filter": flt, "$expand": "project"})["result"] or []
        for row in times + trips:
            if (row.get("date") or "")[:10] != day.isoformat() or (row.get("user") or {}).get("id") != cfg.USER_ID:
                raise ApiError(f"filter op {day.isoformat()} gaf een boeking van een andere dag of gebruiker")
        return times, trips

    def _customer(self, project: int) -> dict:
        if project not in self._customers:
            customer = _ref(_first(self._call("GET", f"/projects/{project}")).get("customer"))
            if customer is None:
                raise ApiError(f"project {project} heeft geen klant")
            self._customers[project] = customer["id"]
        return {"id": self._customers[project]}

    def create_time(self, day: date, e: TimeEntry) -> int:
        body = {
            "user": {"id": cfg.USER_ID},
            "project": {"id": e.project},
            "customer": self._customer(e.project),
            "task": {"id": e.task},
            "date": day.isoformat(),
            "hours": e.hours,
            "pause": e.pause,
            "notes": e.notes,
            "timezone": cfg.TIMEZONE,
        }
        if e.start is not None:
            body["start"] = to_utc(e.start)
        if e.end is not None:
            body["end"] = to_utc(e.end)
        return _first(self._call("POST", "/times", body=body))["id"]

    def create_trip(self, day: date, t: Trip) -> int:
        body = {
            "type": t.type,
            "fromAddress": t.from_address,
            "toAddress": t.to_address,
            "distance": t.distance,
            "project": {"id": t.project},
            "customer": self._customer(t.project),
            "vehicle": {"id": cfg.VEHICLE_ID},
            "billable": False,
            "user": {"id": cfg.USER_ID},
            "date": day.isoformat(),
            "notes": t.notes,
        }
        return _first(self._call("POST", "/mileages", body=body))["id"]

    def get_time(self, id: int) -> dict:
        return _first(self._call("GET", f"/times/{id}"))

    def get_trip(self, id: int) -> dict:
        return _first(self._call("GET", f"/mileages/{id}"))

    @staticmethod
    def _guard(entry: dict) -> None:
        if (entry.get("user") or {}).get("id") != cfg.USER_ID:
            raise GuardError("entry belongs to another user")
        if entry.get("status") != "Open":
            raise GuardError(f"entry status is {entry.get('status')!r}, not 'Open'")

    def update_time(self, id: int, hours=None, start=None, end=None, notes=None) -> None:
        cur = self.get_time(id)
        self._guard(cur)
        body = {
            "date": cur.get("date"),
            "hours": cur.get("hours") if hours is None else hours,
            "pause": cur.get("pause"),
            "externalName": cur.get("externalName"),
            "externalUrl": cur.get("externalUrl"),
            "notes": cur.get("notes") if notes is None else notes,
            "timezone": cur.get("timezone") or cfg.TIMEZONE,
            "start": to_utc(start) if start is not None else cur.get("start"),
            "end": to_utc(end) if end is not None else cur.get("end"),
            "user": _ref(cur.get("user")),
            "project": _ref(cur.get("project")),
            "task": _ref(cur.get("task")),
            "customer": _ref(cur.get("customer")),
            "tags": [_ref(t) for t in cur.get("tags") or []],
        }
        self._call("PUT", f"/times/{id}", body=body)

    def delete_time(self, id: int) -> None:
        self._guard(self.get_time(id))
        self._call("DELETE", f"/times/{id}")

    def delete_trip(self, id: int) -> None:
        self._guard(self.get_trip(id))
        self._call("DELETE", f"/mileages/{id}")

    def projects(self, search: str) -> list[dict]:
        needle = search.lower()
        params = {"$filter": "active eq true", "$expand": "customer", "$top": 1000}
        out = []
        for p in self._call("GET", "/projects", params)["result"] or []:
            customer = (p.get("customer") or {}).get("name") or ""
            if needle not in (p.get("name") or "").lower() and needle not in customer.lower():
                continue
            detail = _first(self._call("GET", f"/projects/{p['id']}", {"$expand": "projectTasks"}))
            tasks = [
                {"id": pt["task"]["id"], "name": pt["task"].get("name")}
                for pt in detail.get("projectTasks") or []
                if pt.get("task")
            ]
            out.append({"id": p["id"], "name": p["name"], "customer": customer, "tasks": tasks})
        return out
