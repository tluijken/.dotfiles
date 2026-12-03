"""TimeChimp corrections as MCP tools over stdio, for agents without a shell.

Exposes exactly the commands a conversation may use; `book` and `auto` belong
to the timer and are deliberately absent. Each call runs timechimp.py, so the
CLI's own checks (ownership, Open status) still apply.
"""

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parent / "timechimp.py"
TIMEOUT = 120

DATE = {"type": "string", "description": "YYYY-MM-DD, 'vandaag' or 'gisteren'"}
HHMM = {"type": "string", "pattern": r"^\d{2}:\d{2}$"}

TOOLS = {
    "day": {
        "description": "Calendar events plus the time entries and trips booked on a day, with their ids.",
        "read_only": True,
        "properties": {"date": DATE},
        "required": ["date"],
    },
    "plan": {
        "description": "What the booking rules would book for a day, without booking.",
        "read_only": True,
        "properties": {"date": DATE},
        "required": ["date"],
    },
    "projects": {
        "description": "Project and task ids matching a search term.",
        "read_only": True,
        "properties": {"search": {"type": "string"}},
        "required": ["search"],
    },
    "add_time": {
        "description": "New time entry. start and end go together.",
        "properties": {
            "date": DATE,
            "project": {"type": "integer"},
            "task": {"type": "integer"},
            "hours": {"type": "number"},
            "notes": {"type": "string"},
            "start": HHMM,
            "end": HHMM,
        },
        "required": ["date", "project", "task", "hours", "notes"],
    },
    "add_trip": {
        "description": "New trip. from and to are 'thuis', 'kantoor', 'voortman' or an address.",
        "properties": {
            "date": DATE,
            "type": {"type": "string", "enum": ["Business", "HomeWork", "Private"]},
            "from": {"type": "string"},
            "to": {"type": "string"},
            "km": {"type": "number"},
            "project": {"type": "integer"},
            "notes": {"type": "string"},
        },
        "required": ["date", "type", "from", "to", "km", "project"],
    },
    "edit_time": {
        "description": "Change a time entry: hours only for untimed entries, start and end for timed ones.",
        "properties": {
            "id": {"type": "integer"},
            "hours": {"type": "number"},
            "start": HHMM,
            "end": HHMM,
            "notes": {"type": "string"},
        },
        "required": ["id"],
    },
    "delete": {
        "description": "Remove a time entry or a trip by id.",
        "properties": {
            "kind": {"type": "string", "enum": ["time", "trip"]},
            "id": {"type": "integer"},
        },
        "required": ["kind", "id"],
    },
}


class BadArguments(Exception):
    pass


def _options(args: dict, names: list[str]) -> list[str]:
    out = []
    for name in names:
        if args.get(name) is not None:
            out += [f"--{name}", str(args[name])]
    return out


def argv_for(name: str, args: dict) -> list[str]:
    spec = TOOLS.get(name)
    if spec is None:
        raise BadArguments(f"unknown tool {name}")
    unknown = set(args) - set(spec["properties"])
    if unknown:
        raise BadArguments(f"unknown arguments: {', '.join(sorted(unknown))}")
    missing = [k for k in spec["required"] if args.get(k) is None]
    if missing:
        raise BadArguments(f"missing arguments: {', '.join(missing)}")
    a = {k: v for k, v in args.items() if v is not None}

    if name in ("day", "plan"):
        return [name, a["date"]]
    if name == "projects":
        return ["projects", a["search"]]
    if name == "add_time":
        if ("start" in a) != ("end" in a):
            raise BadArguments("start and end go together")
        return ["add-time", a["date"], str(a["project"]), str(a["task"]), str(a["hours"]), a["notes"]] + _options(
            a, ["start", "end"]
        )
    if name == "add_trip":
        return ["add-trip", a["date"], a["type"], a["from"], a["to"], str(a["km"]), str(a["project"])] + _options(
            a, ["notes"]
        )
    if name == "edit_time":
        return ["edit", "time", str(a["id"])] + _options(a, ["hours", "start", "end", "notes"])
    return ["delete", a["kind"], str(a["id"])]


def call_tool(name: str, args: dict) -> dict:
    try:
        argv = argv_for(name, args)
    except BadArguments as e:
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    try:
        proc = subprocess.run(
            [sys.executable, str(CLI), *argv], capture_output=True, text=True, timeout=TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return {"content": [{"type": "text", "text": "timechimp timed out"}], "isError": True}
    text = (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip() or "(no output)"
    return {"content": [{"type": "text", "text": text}], "isError": proc.returncode != 0}


def tool_list() -> list[dict]:
    return [
        {
            "name": name,
            "description": spec["description"],
            "inputSchema": {
                "type": "object",
                "properties": spec["properties"],
                "required": spec["required"],
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": spec.get("read_only", False)},
        }
        for name, spec in TOOLS.items()
    ]


def handle(msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    if method == "initialize":
        result = {
            "protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "timechimp", "version": "1"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        params = msg.get("params", {})
        result = call_tool(params.get("name", ""), params.get("arguments") or {})
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
