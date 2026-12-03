import json
import subprocess
import sys
from pathlib import Path

import pytest

import mcp_server
from mcp_server import BadArguments, argv_for

SERVER = Path(mcp_server.__file__)


def test_only_correction_commands_are_exposed():
    names = {t["name"] for t in mcp_server.tool_list()}
    assert names == {"day", "plan", "projects", "add_time", "add_trip", "edit_time", "delete"}


def test_read_only_tools_are_annotated():
    hints = {t["name"]: t["annotations"]["readOnlyHint"] for t in mcp_server.tool_list()}
    assert [n for n, ro in hints.items() if ro] == ["day", "plan", "projects"]


def test_add_time_with_times():
    args = {"date": "2026-12-01", "project": 132777, "task": 107912, "hours": 1.5, "notes": "LT", "start": "09:00", "end": "10:30"}
    assert argv_for("add_time", args) == [
        "add-time", "2026-12-01", "132777", "107912", "1.5", "LT", "--start", "09:00", "--end", "10:30",
    ]


def test_add_time_needs_start_and_end_together():
    with pytest.raises(BadArguments):
        argv_for("add_time", {"date": "vandaag", "project": 1, "task": 2, "hours": 1, "notes": "x", "start": "09:00"})


def test_add_trip_maps_from_and_notes():
    args = {"date": "gisteren", "type": "Business", "from": "thuis", "to": "Zwolle", "km": 42.0, "project": 4420785, "notes": "klant"}
    assert argv_for("add_trip", args) == [
        "add-trip", "gisteren", "Business", "thuis", "Zwolle", "42.0", "4420785", "--notes", "klant",
    ]


def test_edit_and_delete():
    assert argv_for("edit_time", {"id": 7, "start": "08:00", "end": "16:00"}) == [
        "edit", "time", "7", "--start", "08:00", "--end", "16:00",
    ]
    assert argv_for("delete", {"kind": "trip", "id": 9}) == ["delete", "trip", "9"]


def test_extra_or_missing_arguments_are_refused():
    with pytest.raises(BadArguments):
        argv_for("day", {"date": "vandaag", "cmd": "auto"})
    with pytest.raises(BadArguments):
        argv_for("delete", {"kind": "time"})
    with pytest.raises(BadArguments):
        argv_for("book", {"date": "vandaag"})


def test_stdio_handshake_and_refused_call():
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "auto", "arguments": {}}},
    ]
    out = subprocess.run(
        [sys.executable, str(SERVER)],
        input="".join(json.dumps(m) + "\n" for m in msgs),
        capture_output=True, text=True, timeout=30, check=True,
    ).stdout.splitlines()
    replies = [json.loads(line) for line in out]
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert len(replies[1]["result"]["tools"]) == 7
    assert replies[2]["result"]["isError"] is True
