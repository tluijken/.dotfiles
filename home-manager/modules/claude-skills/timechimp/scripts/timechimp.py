import argparse
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tc_config as cfg
from tc_api import Client, from_utc
from tc_booking import PartialRun, UserError, auto, book_day, describe, format_plan
from tc_calendar import events_on, fetch_ics
from tc_model import Event, TimeEntry, Trip
from tc_rules import plan_day

LOCAL = ZoneInfo(cfg.TIMEZONE)
SECRETS = Path.home() / ".config" / "sops-nix" / "secrets"


def _secret(env: str, name: str) -> str:
    path = Path(os.environ.get(env) or SECRETS / name)
    return path.read_text().strip()


def _client() -> Client:
    return Client(_secret("TIMECHIMP_KEY_FILE", "timechimp-baseflow"))


def _ics() -> bytes:
    try:
        return fetch_ics(_secret("GCAL_URL_FILE", "gcal-ical-url"))
    except Exception:
        raise UserError("agenda ophalen mislukt") from None


def parse_date(text: str) -> date:
    today = datetime.now(LOCAL).date()
    if text == "vandaag":
        return today
    if text == "gisteren":
        return today - timedelta(days=1)
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise UserError(f"ongeldige datum: {text[:20]}") from None


def _address(text: str) -> str:
    return cfg.LOCATIONS.get(text.lower(), text)


def _at(day: date, hhmm: str) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime(day.year, day.month, day.day, h, m, tzinfo=LOCAL)


def _span(day: date, args):
    if bool(args.start) != bool(args.end):
        raise UserError("geef --start en --end samen op")
    if not args.start:
        return None, None
    return _at(day, args.start), _at(day, args.end)


def _plan(day: date):
    return plan_day(day, events_on(_ics(), day))


def _event_line(e: Event) -> str:
    when = "hele dag" if e.all_day else f"{e.start:%H:%M}-{e.end:%H:%M}"
    status = [e.partstat or "geen uitnodiging"]
    if e.is_organizer:
        status.append("organisator")
    status.append(f"{e.other_attendees} anderen")
    if e.transparent:
        status.append("transparant")
    return f"agenda {when} {e.title} [{', '.join(status)}]"


def _span_text(entry: dict) -> str:
    if not (entry.get("start") and entry.get("end")):
        return ""
    return f"{from_utc(entry['start']):%H:%M}-{from_utc(entry['end']):%H:%M} "


def cmd_day(args) -> None:
    day = parse_date(args.date)
    times, trips = _client().day_entries(day)
    try:
        events = events_on(_ics(), day)
    except UserError as err:
        print(f"agenda: {err}")
    else:
        for e in sorted(events, key=lambda e: (not e.all_day, e.start or datetime.min.replace(tzinfo=LOCAL))):
            print(_event_line(e))
        if not events:
            print("Geen agenda-items")
    for t in times:
        print(f"tijd {t.get('id')}: {_span_text(t)}{t.get('hours')} u {(t.get('project') or {}).get('name')} "
              f"[{t.get('status')}] {t.get('notes') or ''}")
    for t in trips:
        print(f"rit {t.get('id')}: {t.get('type')} {t.get('distance')} km "
              f"{t.get('fromAddress')} naar {t.get('toAddress')} [{t.get('status')}]")
    if not times and not trips:
        print("Niets geboekt")


def cmd_plan(args) -> None:
    print(format_plan(_plan(parse_date(args.date))))


def cmd_book(args) -> None:
    day = parse_date(args.date)
    client = _client()
    times, trips = client.day_entries(day)
    if times or trips:
        raise UserError(f"{day.isoformat()} heeft al boekingen")
    plan = _plan(day)
    created = book_day(client, plan)
    print(format_plan(plan))
    print(f"{len(created)} boekingen aangemaakt")


def cmd_auto(args) -> None:
    try:
        report, booked = auto(_client(), _ics(), datetime.now(LOCAL))
    except PartialRun as run:
        print(run.report)
        raise
    if booked:
        print(report)


def cmd_projects(args) -> None:
    for p in _client().projects(args.search):
        tasks = ", ".join(f"{t['name']} ({t['id']})" for t in p["tasks"])
        print(f"{p['id']} {p['name']} [{p['customer']}] taken: {tasks}")


def cmd_add_time(args) -> None:
    day = parse_date(args.date)
    start, end = _span(day, args)
    entry = TimeEntry(args.project, args.task, args.hours, args.notes, start, end)
    print(f"tijd {_client().create_time(day, entry)} aangemaakt")


def cmd_add_trip(args) -> None:
    day = parse_date(args.date)
    trip = Trip(args.type, _address(args.from_), _address(args.to), args.km, args.project, args.notes)
    print(f"rit {_client().create_trip(day, trip)} aangemaakt")


def cmd_edit(args) -> None:
    client = _client()
    cur = client.get_time(args.id)
    raw_day = (cur.get("date") or "")[:10]
    day = date.fromisoformat(raw_day) if raw_day else datetime.now(LOCAL).date()
    if args.hours is not None and cur.get("start") and cur.get("end"):
        raise UserError(f"tijd {args.id} heeft een begin- en eindtijd; gebruik --start en --end in plaats van --hours")
    start, end = _span(day, args)
    hours = args.hours
    if start is not None:
        if args.hours is not None:
            raise UserError("geef --hours of --start en --end, niet allebei")
        if end <= start:
            raise UserError("--end moet na --start liggen")
        hours = round((end - start).total_seconds() / 3600, 2)
    client.update_time(args.id, hours=hours, start=start, end=end, notes=args.notes)
    print(f"tijd {args.id} aangepast")


def cmd_delete(args) -> None:
    client = _client()
    (client.delete_time if args.kind == "time" else client.delete_trip)(args.id)
    print(f"{'tijd' if args.kind == 'time' else 'rit'} {args.id} verwijderd")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="timechimp")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name, fn in (("day", cmd_day), ("plan", cmd_plan), ("book", cmd_book)):
        s = sub.add_parser(name)
        s.add_argument("date")
        s.set_defaults(fn=fn)
    sub.add_parser("auto").set_defaults(fn=cmd_auto)

    s = sub.add_parser("projects")
    s.add_argument("search")
    s.set_defaults(fn=cmd_projects)

    s = sub.add_parser("add-time")
    s.add_argument("date")
    s.add_argument("project", type=int)
    s.add_argument("task", type=int)
    s.add_argument("hours", type=float)
    s.add_argument("notes")
    s.add_argument("--start")
    s.add_argument("--end")
    s.set_defaults(fn=cmd_add_time)

    s = sub.add_parser("add-trip")
    s.add_argument("date")
    s.add_argument("type", choices=["Business", "HomeWork", "Private"])
    s.add_argument("from_", metavar="from")
    s.add_argument("to")
    s.add_argument("km", type=float)
    s.add_argument("project", type=int)
    s.add_argument("--notes", default="")
    s.set_defaults(fn=cmd_add_trip)

    s = sub.add_parser("edit")
    s.add_argument("kind", choices=["time"])
    s.add_argument("id", type=int)
    s.add_argument("--hours", type=float)
    s.add_argument("--start")
    s.add_argument("--end")
    s.add_argument("--notes")
    s.set_defaults(fn=cmd_edit)

    s = sub.add_parser("delete")
    s.add_argument("kind", choices=["time", "trip"])
    s.add_argument("id", type=int)
    s.set_defaults(fn=cmd_delete)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.fn(args)
    except Exception as err:
        print(f"Fout: {describe(err)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
