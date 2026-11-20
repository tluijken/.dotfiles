import email
import email.header
import email.policy
import html
import imaplib
import os
import re
import smtplib
import sys
import time
import tomllib
from email.message import EmailMessage
from email.utils import formatdate, getaddresses, make_msgid, parseaddr

CONFIG_DIR = os.path.expanduser("~/.config/baseflow-mail")
SECRET = os.path.expanduser("~/.config/sops-nix/secrets/baseflow-mail")
# The deployed skill, so rules apply exactly as the agent reads them.
RULES_FILE = os.path.expanduser("~/.claude/skills/baseflow-inbox/SKILL.md")
DRAFTS = "[Gmail]/Drafts"
SENT = "[Gmail]/Sent Mail"


def config(name, mode="r"):
    with open(os.path.join(CONFIG_DIR, name), mode) as f:
        return f.read()


FROM = config("account").strip()
USER = parseaddr(FROM)[1]


def password():
    with open(SECRET) as f:
        return f.read().strip()


def connect(folder="INBOX", readonly=True):
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(USER, password())
    m.select(f'"{folder}"', readonly=readonly)
    return m


def dec(value):
    if not value:
        return ""
    return str(email.header.make_header(email.header.decode_header(str(value)))).replace("\r", "").replace("\n", " ")


def fetch(m, uid):
    return email.message_from_bytes(m.uid("fetch", uid, "(BODY.PEEK[])")[1][0][1], policy=email.policy.default)


def text_of(msg):
    plain = rich = None
    for part in msg.walk():
        if part.get_filename():
            continue
        ct = part.get_content_type()
        charset = part.get_content_charset() or "utf-8"
        if ct == "text/plain" and plain is None:
            plain = part.get_payload(decode=True).decode(charset, "replace")
        elif ct == "text/html" and rich is None:
            rich = part.get_payload(decode=True).decode(charset, "replace")
    text = plain
    if not text and rich:
        stripped = re.sub(r"(?is)<(style|script).*?</\1>", "", rich)
        text = html.unescape(re.sub(r"<[^>]+>", " ", stripped))
    text = re.sub(r"https?://\S{60,}", "[url]", text or "")
    text = re.sub(r"[ \t ‌͏]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n", text)


def text_to_html(text):
    paragraphs = re.split(r"\n\s*\n", text.strip())
    return "\n".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in paragraphs if p.strip())


def quote_of(orig):
    """The original as (plain, html) quote blocks below the signature, Outlook style."""
    header = [
        ("From", dec(orig["From"])),
        ("Sent", dec(orig["Date"])),
        ("To", dec(orig["To"])),
        ("Cc", dec(orig["Cc"])),
        ("Subject", dec(orig["Subject"])),
    ]
    header = [(k, v) for k, v in header if v]
    plain_body = text_of(orig)
    plain = "\n".join(f"{k}: {v}" for k, v in header) + "\n\n" + "\n".join("> " + line for line in plain_body.splitlines())

    rich_part = orig.get_body(preferencelist=("html",))
    if rich_part is not None:
        rich = rich_part.get_content()
        body = re.search(r"(?is)<body[^>]*>(.*)</body>", rich)
        rich = body.group(1) if body else rich
        rich = re.sub(r"(?is)<(style|script|head).*?</\1>", "", rich)
        # Inline images of the original are not carried over; drop them so the
        # quote shows no broken-image boxes.
        rich = re.sub(r"(?is)<img[^>]+src=[\"']?cid:[^>]*>", "", rich)
    else:
        rich = text_to_html(plain_body)
    head = "<br>".join(f"<b>{html.escape(k)}:</b> {html.escape(v)}" for k, v in header)
    rich_quote = (
        '<hr style="border: none; border-top: 1px solid #ccc;">'
        f'<div style="font-family: sans-serif, Arial;">{head}</div><br>'
        f'<blockquote style="margin: 0 0 0 0.8ex; border-left: 1px solid #ccc; padding-left: 1ex;">{rich}</blockquote>'
    )
    return plain, rich_quote


def build(text, quote=None):
    """Plain text plus HTML with the Thunderbird signature and its logo as an inline part."""
    plain = f"{text.strip()}\n\n{config('signature.txt').strip()}\n".lstrip()
    rich = f'<div style="font-family: sans-serif, Arial;">{text_to_html(text)}</div>\n{config("signature.html")}'
    if quote:
        plain += "\n" + quote[0] + "\n"
        rich += quote[1]
    msg = EmailMessage()
    msg.set_content(plain)
    msg.add_alternative(f"<html><body>{rich}</body></html>", subtype="html")
    msg.get_payload()[1].add_related(config("logo-dark.png", "rb"), "image", "png", cid="<baseflow-logo>", filename="baseflow.png", disposition="inline")
    return msg


def address_headers(msg, to, cc=None, subject=""):
    msg["From"] = FROM
    msg["To"] = to
    if cc:
        msg["Cc"] = cc
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=USER.split("@")[1])


def save_draft(msg):
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(USER, password())
    typ, data = m.append(f'"{DRAFTS}"', r"(\Draft)", imaplib.Time2Internaldate(time.time()), msg.as_bytes(policy=email.policy.SMTP))
    if typ != "OK":
        sys.exit(f"saving draft failed: {data}")


def smtp_send(msg):
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(USER, password())
        s.send_message(msg)


def cmd_folders():
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(USER, password())
    for line in m.list()[1]:
        print(line.decode())


def cmd_list(folder="INBOX"):
    m = connect(folder)
    uids = m.uid("search", None, "ALL")[1][0].split()
    print(f"{len(uids)} messages in {folder}")
    for i in range(0, len(uids), 200):
        chunk = b",".join(uids[i : i + 200])
        resp = m.uid("fetch", chunk, "(UID BODY.PEEK[HEADER.FIELDS (FROM TO CC SUBJECT DATE)])")[1]
        for item in resp:
            if not isinstance(item, tuple):
                continue
            uid = re.search(rb"UID (\d+)", item[0]).group(1).decode()
            h = email.message_from_bytes(item[1])
            print(f"{uid} | {h['Date']} | {dec(h['From'])} | {dec(h['Subject'])}")


def cmd_show(limit, *uids):
    m = connect()
    for uid in uids:
        msg = email.message_from_bytes(m.uid("fetch", uid, "(BODY.PEEK[])")[1][0][1])
        atts = [p.get_filename() for p in msg.walk() if p.get_filename()]
        print(f"===== {uid} | {dec(msg['From'])} | {dec(msg['Subject'])} | to={dec(msg['To'])} cc={dec(msg['Cc'])} | atts={atts}")
        print(text_of(msg)[: int(limit)])


def cmd_move(dest, *uids):
    m = connect(readonly=False)
    print(dest, m.uid("MOVE", ",".join(uids), f'"{dest}"'))


def cmd_forward(uid, to, dest=None, note=None):
    m = connect(readonly=False)
    orig = fetch(m, uid)
    if note is None:
        note = "" if sys.stdin.isatty() else sys.stdin.read()
    fwd = build(note, quote_of(orig))
    address_headers(fwd, to, subject="Fwd: " + dec(orig["Subject"]))
    attached = 0
    for part in orig.iter_attachments():
        if not part.get_filename():
            continue
        maintype, subtype = part.get_content_type().split("/", 1)
        fwd.add_attachment(part.get_payload(decode=True), maintype=maintype, subtype=subtype, filename=part.get_filename())
        attached += 1
    smtp_send(fwd)
    print(f"forwarded {dec(orig['Subject'])!r} with {attached} attachment(s) to {to}")
    if dest:
        print(dest, m.uid("MOVE", uid, f'"{dest}"'))


def cmd_send(to, subject, cc=None):
    msg = build(sys.stdin.read())
    address_headers(msg, to, cc, subject)
    smtp_send(msg)
    print(f"sent {subject!r} to {to}" + (f" (cc {cc})" if cc else ""))


def reply_headers(orig, mode):
    to = str(orig["Reply-To"] or orig["From"])
    cc = None
    if mode == "all":
        own = {USER.lower(), *(a.lower() for _, a in getaddresses([to]))}
        others = [(n, a) for n, a in getaddresses([str(orig["To"] or ""), str(orig["Cc"] or "")]) if a.lower() not in own]
        cc = ", ".join(f"{n} <{a}>" if n else a for n, a in others) or None
    subject = dec(orig["Subject"])
    if not re.match(r"(?i)^(re|aw|antw):", subject):
        subject = "Re: " + subject
    return to, cc, subject


def cmd_draft(uid, mode="sender"):
    orig = fetch(connect(), uid)
    to, cc, subject = reply_headers(orig, mode)
    msg = build(sys.stdin.read(), quote_of(orig))
    address_headers(msg, to, cc, subject)
    if orig["Message-ID"]:
        msg["In-Reply-To"] = orig["Message-ID"]
        msg["References"] = f"{orig['References'] or ''} {orig['Message-ID']}".strip()
    save_draft(msg)
    print(f"draft {subject!r} to {dec(to)}" + (f" (cc {dec(cc)})" if cc else "") + f" saved in {DRAFTS}")


def cmd_compose(to, subject, cc=None):
    msg = build(sys.stdin.read())
    address_headers(msg, to, cc, subject)
    save_draft(msg)
    print(f"draft {subject!r} to {to}" + (f" (cc {cc})" if cc else "") + f" saved in {DRAFTS}")


FORWARD_SUBJECT = re.compile(r"(?i)^\s*(fwd?|fw|doorst|wg)\s*:")


def thread_headers(m, uids, fields):
    """uid -> (thread id, internal date, header message) for uids in the selected folder."""
    out = {}
    if not uids:
        return out
    resp = m.uid("fetch", ",".join(uids), f"(X-GM-THRID INTERNALDATE BODY.PEEK[HEADER.FIELDS ({fields})])")[1]
    for item in resp:
        if not isinstance(item, tuple):
            continue
        line = item[0].decode()
        uid = re.search(r"UID (\d+)", line).group(1)
        thread = re.search(r"X-GM-THRID (\d+)", line).group(1)
        stamp = time.mktime(imaplib.Internaldate2tuple(item[0]))
        out[uid] = (thread, stamp, email.message_from_bytes(item[1]))
    return out


def addresses(*values):
    return {a.lower() for _, a in getaddresses([str(v) for v in values if v]) if a}


def cmd_answered(*uids):
    """INBOX mails Thomas replied to: a later mail of his in the same Gmail thread,
    addressed to the original sender. Forwards of the thread (Fwd:/FW:) do not count."""
    m = connect()
    if not uids:
        uids = [u.decode() for u in m.uid("search", None, "ALL")[1][0].split()]
    inbox = thread_headers(m, uids, "FROM REPLY-TO")
    m.select(f'"{SENT}"', readonly=True)
    replies = {}
    for thread in {t for t, _, _ in inbox.values()}:
        sent = [u.decode() for u in m.uid("search", None, "X-GM-THRID", thread)[1][0].split()]
        replies[thread] = [
            (stamp, addresses(h["To"], h["Cc"]))
            for _, stamp, h in thread_headers(m, sent, "TO CC SUBJECT").values()
            if not FORWARD_SUBJECT.match(dec(h["Subject"]))
        ]
    for uid in uids:
        if uid not in inbox:
            continue
        thread, received, h = inbox[uid]
        senders = addresses(h["From"], h["Reply-To"])
        answers = [stamp for stamp, rcpt in replies.get(thread, []) if stamp > received and rcpt & senders]
        if answers:
            print(f"{uid} | answered {time.strftime('%Y-%m-%d %H:%M', time.localtime(max(answers)))}")


def load_rules():
    with open(RULES_FILE) as f:
        block = re.search(r"```toml rules\n(.*?)```", f.read(), re.S)
    return tomllib.loads(block.group(1)).get("rule", []) if block else []


def rule_matches(rule, msg):
    terms = lambda v: [v.lower()] if isinstance(v, str) else [t.lower() for t in v]
    sender = parseaddr(str(msg["From"] or ""))[1].lower()
    subject = dec(msg["Subject"]).lower()
    if "from" in rule:
        return sender in terms(rule["from"])
    if "from_domain" in rule:
        domain = sender.rpartition("@")[2]
        return any(domain == t or domain.endswith("." + t) for t in terms(rule["from_domain"]))
    if "subject" in rule:
        return any(t in subject for t in terms(rule["subject"]))
    if "subject_or_attachment" in rule:
        names = " ".join((p.get_filename() or "") for p in msg.walk()).lower()
        return any(t in subject or t in names for t in terms(rule["subject_or_attachment"]))
    if "to_or_cc" in rule:
        recipients = f"{dec(msg['To'])} {dec(msg['Cc'])}".lower()
        return any(t in recipients for t in terms(rule["to_or_cc"]))
    return False


def matching_rule(msg):
    return next((r for r in load_rules() if not r.get("off") and rule_matches(r, msg)), None)


def cmd_rules(*uids):
    m = connect()
    for uid in uids:
        rule = matching_rule(fetch(m, uid))
        print(f"{uid} | " + (" ".join(f"{k}={v}" for k, v in rule.items()) if rule else "no rule"))


def cmd_rule_forward(uid):
    """Forward UID only as its first matching standing rule says; the target never comes from the caller."""
    rule = matching_rule(fetch(connect(), uid))
    if not rule or rule.get("action") not in ("forward", "forward_keep"):
        sys.exit(f"{uid}: no forward rule matches")
    cmd_forward(uid, rule["to"], rule.get("folder") if rule["action"] == "forward" else None, note="")


COMMANDS = {
    "folders": cmd_folders,
    "rules": cmd_rules,
    "rule-forward": cmd_rule_forward,
    "list": cmd_list,
    "show": cmd_show,
    "move": cmd_move,
    "answered": cmd_answered,
    "forward": cmd_forward,
    "send": cmd_send,
    "draft": cmd_draft,
    "compose": cmd_compose,
}

USAGE = (
    "usage: mail.py folders | list [FOLDER] | show LIMIT UID... | move DEST UID... | answered [UID...]\n"
    "       | rules UID... | rule-forward UID\n"
    "       | forward UID TO [DEST] [< note] | send TO SUBJECT [CC] < body\n"
    "       | draft UID [all] < body | compose TO SUBJECT [CC] < body"
)

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        sys.exit(USAGE)
    COMMANDS[sys.argv[1]](*sys.argv[2:])
