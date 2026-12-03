import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mail_mcp
from mail_mcp import DRAFTS, TRIAGE, BadArguments, check_args, mail_argv, markdown_to_wiki

SERVER = Path(mail_mcp.__file__)


def names(tools):
    return set(tools)


def test_no_free_send_or_forward():
    for name in names(TRIAGE) | names(DRAFTS):
        assert name not in ("mail_send", "mail_forward")


def test_triage_has_no_draft_tools():
    assert not names(TRIAGE) & names(DRAFTS)
    assert "mail_send_draft" in DRAFTS


def test_mail_argv():
    assert mail_argv("mail_show", {"limit": 4000, "uids": [12, 13]}) == (["show", "4000", "12", "13"], None)
    assert mail_argv("mail_move", {"dest": "[Gmail]/Trash", "uids": [5]}) == (["move", "[Gmail]/Trash", "5"], None)
    assert mail_argv("mail_list", {}) == (["list"], None)
    assert mail_argv("mail_draft", {"uid": 7, "body": "Hoi", "all": True}) == (["draft", "7", "all"], "Hoi")
    assert mail_argv("mail_compose", {"to": "a@b.nl", "subject": "S", "body": "B"}) == (["compose", "a@b.nl", "S"], "B")
    assert mail_argv("mail_send_draft", {"uid": 3}) == (["send-draft", "3"], None)


def test_check_args_rejects_unknown_and_missing():
    with pytest.raises(BadArguments):
        check_args(TRIAGE["mail_move"], {"dest": "x", "uids": [1], "extra": 1})
    with pytest.raises(BadArguments):
        check_args(TRIAGE["mail_move"], {"dest": "x"})


def test_markdown_to_wiki():
    md = "**Titel**\n\n1. Eerste\n2. Tweede\n- punt\n`code` en [link](https://x.nl)"
    assert markdown_to_wiki(md) == "*Titel*\n\n# Eerste\n# Tweede\n* punt\n{{code}} en [link|https://x.nl]"


def test_jira_comment_only_on_team():
    res = mail_mcp.call_tool("jira_comment", {"key": "AS-12", "text": "x"}, TRIAGE)
    assert res["isError"] and "only allowed" in res["content"][0]["text"]


def handshake(*flags):
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "mail_send", "arguments": {}}},
    ]
    out = subprocess.run([sys.executable, str(SERVER), *flags], input="".join(json.dumps(m) + "\n" for m in msgs),
                         capture_output=True, text=True, timeout=30, check=True).stdout.splitlines()
    return [json.loads(line) for line in out]


def test_stdio_without_drafts():
    replies = handshake()
    tools = {t["name"] for t in replies[1]["result"]["tools"]}
    assert tools == names(TRIAGE)
    assert replies[2]["result"]["isError"]


def test_stdio_with_drafts():
    tools = {t["name"] for t in handshake("--drafts")[1]["result"]["tools"]}
    assert tools == names(TRIAGE) | names(DRAFTS)
