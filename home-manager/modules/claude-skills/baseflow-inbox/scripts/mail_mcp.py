"""The baseflow-inbox commands as MCP tools over stdio, for agents without a shell.

The agents read untrusted mail, so they get named operations instead of a
shell: mail through mail.py, incident reports through incident.mjs, a post
to #general, a few TEAM-only Jira calls and a calendar lookup. `--drafts`
adds the draft and contact tools, which only the interactive mail bot gets.
Plain `send` and `forward` are never exposed; forward rules go through
rule_forward.
"""

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from base64 import b64encode
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
TIMEOUT = 180
TZ = ZoneInfo("Europe/Amsterdam")
JIRA_PROJECT = "TEAM"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name) or default


UIDS = {"type": "array", "items": {"type": "integer"}, "minItems": 1}

TRIAGE = {
    "mail_folders": ("List all mail folders (labels).", {}, []),
    "mail_list": ("uid | date | from | subject per message in a folder (default INBOX).",
                  {"folder": {"type": "string"}}, []),
    "mail_show": ("Headers, attachment names and body text (first `limit` chars) of INBOX messages.",
                  {"limit": {"type": "integer"}, "uids": UIDS}, ["limit", "uids"]),
    "mail_move": ("Move INBOX messages to a folder; '[Gmail]/Trash' to trash.",
                  {"dest": {"type": "string"}, "uids": UIDS}, ["dest", "uids"]),
    "mail_answered": ("INBOX messages Thomas already replied to (optionally only these uids).",
                      {"uids": {"type": "array", "items": {"type": "integer"}}}, []),
    "mail_rules": ("The first standing rule that matches each message, or 'no rule'.",
                   {"uids": UIDS}, ["uids"]),
    "mail_rule_forward": ("Forward a message as its matching forward/forward_keep rule says.",
                          {"uid": {"type": "integer"}}, ["uid"]),
    "incident_list": ("Incident reports in the ISO folder, newest first.", {}, []),
    "incident_show": ("Plain text of an incident report.", {"id": {"type": "string"}}, ["id"]),
    "incident_create": ("New incident report from HTML; returns its id and link.",
                        {"name": {"type": "string"}, "html": {"type": "string"}}, ["name", "html"]),
    "incident_append": ("Append text at the end of an incident report.",
                        {"id": {"type": "string"}, "text": {"type": "string"}}, ["id", "text"]),
    "incident_replace": ("Replace text in an incident report.",
                         {"id": {"type": "string"}, "old": {"type": "string"}, "new": {"type": "string"}},
                         ["id", "old", "new"]),
    "kavi_list": ("The last rows of the KAVI register.", {}, []),
    "kavi_add": ("Add a KAVI register row; keys are the column names.",
                 {"entry": {"type": "object"}}, ["entry"]),
    "slack_general_post": ("Post a message to Slack #general as Thomas.",
                           {"text": {"type": "string"}}, ["text"]),
    "jira_search": ("Search Jira with JQL; key, status, assignee, created and summary per issue.",
                    {"jql": {"type": "string"}, "max": {"type": "integer"}}, ["jql"]),
    "jira_find_user": ("Jira users matching a name or email, with their account ids.",
                       {"query": {"type": "string"}}, ["query"]),
    "jira_create_story": ("New TEAM Story with priority Medium; description in markdown.",
                          {"summary": {"type": "string"}, "description": {"type": "string"},
                           "assignee_account_id": {"type": "string"}},
                          ["summary", "description", "assignee_account_id"]),
    "jira_comment": ("Add a markdown comment to a TEAM issue.",
                     {"key": {"type": "string"}, "text": {"type": "string"}}, ["key", "text"]),
    "calendar_search": ("Thomas's calendar events whose title contains `query`, with start time and "
                        "his response (ACCEPTED, TENTATIVE, DECLINED, NEEDS-ACTION, or organizer).",
                        {"query": {"type": "string"}, "days_back": {"type": "integer"},
                         "days_ahead": {"type": "integer"}}, ["query"]),
}

DRAFTS = {
    "mail_draft": ("Save a reply to an INBOX message in Drafts; all=true keeps To/Cc in the thread.",
                   {"uid": {"type": "integer"}, "body": {"type": "string"}, "all": {"type": "boolean"}},
                   ["uid", "body"]),
    "mail_compose": ("Save a new mail in Drafts.",
                     {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"},
                      "cc": {"type": "string"}}, ["to", "subject", "body"]),
    "mail_forward_draft": ("Save a forward of an INBOX message with its attachments in Drafts.",
                           {"uid": {"type": "integer"}, "to": {"type": "string"}, "cc": {"type": "string"},
                            "note": {"type": "string"}}, ["uid", "to"]),
    "mail_show_draft": ("Recipients, subject and text of a draft.", {"uid": {"type": "integer"}}, ["uid"]),
    "mail_send_draft": ("Send a draft exactly as saved, then remove it from Drafts.",
                        {"uid": {"type": "integer"}}, ["uid"]),
    "mail_discard_draft": ("Delete a draft.", {"uid": {"type": "integer"}}, ["uid"]),
    "mail_contacts": ("Addresses that go with a name in Thomas's mail.", {"name": {"type": "string"}}, ["name"]),
}


class BadArguments(Exception):
    pass


def check_args(spec: tuple, args: dict) -> dict:
    _, props, required = spec
    unknown = set(args) - set(props)
    if unknown:
        raise BadArguments(f"unknown arguments: {', '.join(sorted(unknown))}")
    missing = [k for k in required if args.get(k) in (None, "", [])]
    if missing:
        raise BadArguments(f"missing arguments: {', '.join(missing)}")
    return {k: v for k, v in args.items() if v is not None}


def mail_argv(name: str, a: dict) -> tuple[list[str], str | None]:
    """mail.py arguments and stdin for a mail tool."""
    uids = [str(int(u)) for u in a.get("uids", [])]
    match name:
        case "mail_folders":
            return ["folders"], None
        case "mail_list":
            return ["list"] + ([a["folder"]] if a.get("folder") else []), None
        case "mail_show":
            return ["show", str(int(a["limit"])), *uids], None
        case "mail_move":
            return ["move", a["dest"], *uids], None
        case "mail_answered":
            return ["answered", *uids], None
        case "mail_rules":
            return ["rules", *uids], None
        case "mail_rule_forward":
            return ["rule-forward", str(int(a["uid"]))], None
        case "mail_draft":
            return ["draft", str(int(a["uid"]))] + (["all"] if a.get("all") else []), a["body"]
        case "mail_compose":
            return ["compose", a["to"], a["subject"]] + ([a["cc"]] if a.get("cc") else []), a["body"]
        case "mail_forward_draft":
            return (["forward-draft", str(int(a["uid"])), a["to"]] + ([a["cc"]] if a.get("cc") else []),
                    a.get("note", ""))
        case "mail_show_draft" | "mail_send_draft" | "mail_discard_draft":
            return [name.removeprefix("mail_").replace("_", "-"), str(int(a["uid"]))], None
        case "mail_contacts":
            return ["contacts", a["name"]], None
    raise BadArguments(f"unknown tool {name}")


def incident_argv(name: str, a: dict) -> tuple[list[str], str | None]:
    match name:
        case "incident_list":
            return ["list"], None
        case "incident_show":
            return ["show", a["id"]], None
        case "incident_create":
            return ["create", a["name"]], a["html"]
        case "incident_append":
            return ["append", a["id"]], a["text"]
        case "incident_replace":
            return ["replace", a["id"], a["old"], a["new"]], None
        case "kavi_list":
            return ["kavi"], None
        case "kavi_add":
            return ["kavi", "add"], json.dumps(a["entry"])
    raise BadArguments(f"unknown tool {name}")


def markdown_to_wiki(text: str) -> str:
    """The markdown the skill writes, as Jira wiki markup for the v2 API."""
    out = []
    for line in text.splitlines():
        line = re.sub(r"\*\*(.+?)\*\*", r"*\1*", line)
        line = re.sub(r"`([^`]+)`", r"{{\1}}", line)
        line = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"[\1|\2]", line)
        line = re.sub(r"^(\s*)\d+\.\s+", lambda m: "#" * (len(m.group(1)) // 3 + 1) + " ", line)
        line = re.sub(r"^(\s*)[-*]\s+", lambda m: "*" * (len(m.group(1)) // 2 + 1) + " ", line)
        out.append(line)
    return "\n".join(out)


def run(argv: list[str], stdin: str | None, extra_env: dict | None = None) -> dict:
    try:
        proc = subprocess.run(argv, input=stdin or "", capture_output=True, text=True, timeout=TIMEOUT,
                              env={**os.environ, **(extra_env or {})})
    except subprocess.TimeoutExpired:
        return result("timed out", error=True)
    text = (proc.stdout + ("\n" + proc.stderr if proc.stderr else "")).strip() or "(no output)"
    return result(text, error=proc.returncode != 0)


def result(text: str, error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": error}


def jira(method: str, path: str, body: dict | None = None) -> dict:
    token = Path(env("JIRA_TOKEN_FILE")).read_text().strip()
    auth = b64encode(f"{env('JIRA_EMAIL')}:{token}".encode()).decode()
    req = urllib.request.Request(
        f"https://{env('JIRA_SITE')}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Basic {auth}", "Accept": "application/json", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise BadArguments(f"Jira {e.code}: {e.read().decode(errors='replace')[:500]}") from None
    return json.loads(raw) if raw else {}


def jira_tool(name: str, a: dict) -> str:
    if name == "jira_search":
        data = jira("POST", "/rest/api/3/search/jql", {
            "jql": a["jql"], "maxResults": max(1, min(int(a.get("max", 20)), 50)),
            "fields": ["summary", "status", "assignee", "created"]})
        lines = []
        for i in data.get("issues", []):
            f = i["fields"]
            who = (f.get("assignee") or {}).get("displayName", "unassigned")
            lines.append(f"{i['key']} | {f['status']['name']} | {who} | {f['created'][:10]} | {f['summary']}")
        return "\n".join(lines) or "no issues"
    if name == "jira_find_user":
        users = jira("GET", "/rest/api/3/user/search?query=" + urllib.parse.quote(a["query"]))
        return "\n".join(f"{u.get('displayName')} | {u['accountId']}" for u in users if u.get("active")) or "no users"
    if name == "jira_create_story":
        issue = jira("POST", "/rest/api/2/issue", {"fields": {
            "project": {"key": JIRA_PROJECT}, "issuetype": {"name": "Story"}, "priority": {"name": "Medium"},
            "summary": a["summary"], "description": markdown_to_wiki(a["description"]),
            "assignee": {"accountId": a["assignee_account_id"]}}})
        return f"{issue['key']} | https://{env('JIRA_SITE')}/browse/{issue['key']}"
    if name == "jira_comment":
        if not re.fullmatch(rf"{JIRA_PROJECT}-\d+", a["key"]):
            raise BadArguments(f"comments are only allowed on {JIRA_PROJECT} issues")
        jira("POST", f"/rest/api/2/issue/{a['key']}/comment", {"body": markdown_to_wiki(a["text"])})
        return f"commented on {a['key']}"
    raise BadArguments(f"unknown tool {name}")


def calendar_tool(a: dict) -> str:
    import icalendar
    import recurring_ical_events

    url = Path(env("GCAL_URL_FILE")).read_text().strip()
    with urllib.request.urlopen(url, timeout=30) as resp:
        cal = icalendar.Calendar.from_ical(resp.read())
    now = datetime.now(TZ)
    start = now - timedelta(days=int(a.get("days_back", 30)))
    end = now + timedelta(days=int(a.get("days_ahead", 90)))
    me = env("OWNER_EMAIL").lower()
    q = a["query"].lower()
    rows = []
    for ev in recurring_ical_events.of(cal).between(start, end):
        title = str(ev.get("SUMMARY", ""))
        if q not in title.lower():
            continue
        status = "own event, no invitation"
        if me and me in str(ev.get("ORGANIZER", "")).lower():
            status = "organizer"
        attendees = ev.get("ATTENDEE") or []
        for att in attendees if isinstance(attendees, list) else [attendees]:
            if str(att).lower().removeprefix("mailto:") == me:
                status = str(att.params.get("PARTSTAT", "NEEDS-ACTION"))
        dt = ev.get("DTSTART").dt
        when = dt.astimezone(TZ).strftime("%Y-%m-%d %H:%M") if isinstance(dt, datetime) else f"{dt} (all day)"
        rows.append((when, f"{when} | {title} | {status}"))
    return "\n".join(r for _, r in sorted(rows)) or "no events"


def call_tool(name: str, args: dict, tools: dict) -> dict:
    spec = tools.get(name)
    if spec is None:
        return result(f"unknown tool {name}", error=True)
    try:
        a = check_args(spec, args)
        if name.startswith("mail_"):
            argv, stdin = mail_argv(name, a)
            return run([env("MAIL_PYTHON", sys.executable), str(HERE / "mail.py"), *argv], stdin)
        if name.startswith(("incident_", "kavi_")):
            argv, stdin = incident_argv(name, a)
            return run([env("NODE", "node"), str(HERE / "incident.mjs"), *argv], stdin)
        if name == "slack_general_post":
            return run([env("NODE", "node"), env("MATRIX_JS"), "send", env("SLACK_GENERAL_ROOM")], a["text"],
                       {"MATRIX_TOKEN_FILE": env("MATRIX_WERK_TOKEN_FILE")})
        if name.startswith("jira_"):
            return result(jira_tool(name, a))
        if name == "calendar_search":
            return result(calendar_tool(a))
    except BadArguments as e:
        return result(str(e), error=True)
    except Exception as e:
        return result(f"{type(e).__name__}: {e}", error=True)
    return result(f"unknown tool {name}", error=True)


def tool_list(tools: dict) -> list[dict]:
    return [
        {
            "name": name,
            "description": desc,
            "inputSchema": {"type": "object", "properties": props, "required": req, "additionalProperties": False},
        }
        for name, (desc, props, req) in tools.items()
    ]


def handle(msg: dict, tools: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    if method == "initialize":
        res = {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
               "capabilities": {"tools": {}}, "serverInfo": {"name": "baseflow-mail", "version": "1"}}
    elif method == "ping":
        res = {}
    elif method == "tools/list":
        res = {"tools": tool_list(tools)}
    elif method == "tools/call":
        p = msg.get("params", {})
        res = call_tool(p.get("name", ""), p.get("arguments") or {}, tools)
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def main() -> None:
    tools = dict(TRIAGE) | (DRAFTS if "--drafts" in sys.argv[1:] else {})
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line), tools)
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
