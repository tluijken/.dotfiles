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

CONFIG_DIR = os.environ.get("BASEFLOW_MAIL_CONFIG_DIR") or os.path.expanduser("~/.config/baseflow-mail")
SECRET = os.environ.get("BASEFLOW_MAIL_SECRET") or os.path.expanduser("~/.config/sops-nix/secrets/baseflow-mail")
# The deployed skill, so rules apply exactly as the agent reads them.
RULES_FILE = os.environ.get("BASEFLOW_MAIL_RULES") or os.path.expanduser("~/.claude/skills/baseflow-inbox/SKILL.md")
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


def internal(*recipients):
    """True when every recipient is a colleague on Thomas's own domain."""
    addrs = [a.lower() for _, a in getaddresses([str(r) for r in recipients if r]) if a]
    domain = "@" + USER.split("@")[1].lower()
    return bool(addrs) and all(a.endswith(domain) for a in addrs)


def build(text, quote=None, recipients=()):
    """Plain text plus HTML. External mail gets the Thunderbird signature with its logo
    as an inline part; mail to colleagues only carries the short closing in the text."""
    short = internal(*recipients)
    if short:
        name = (parseaddr(FROM)[0].split() or [""])[0]
        lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
        if name and not (lines and lines[-1] == name):
            text = f"{text.strip()}\n\nGroetjes,\n{name}"
    signature_txt = "" if short else config("signature.txt").strip()
    plain = f"{text.strip()}\n\n{signature_txt}".strip() + "\n"
    rich = f'<div style="font-family: sans-serif, Arial;">{text_to_html(text)}</div>\n'
    if not short:
        rich += config("signature.html")
    if quote:
        plain += "\n" + quote[0] + "\n"
        rich += quote[1]
    msg = EmailMessage()
    msg.set_content(plain)
    msg.add_alternative(f"<html><body>{rich}</body></html>", subtype="html")
    if not short:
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
    uid = re.search(rb"APPENDUID \d+ (\d+)", data[0] or b"")
    return uid.group(1).decode() if uid else "?"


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


def build_forward(orig, to, cc=None, note=""):
    fwd = build(note, quote_of(orig), (to, cc))
    address_headers(fwd, to, cc, subject="Fwd: " + dec(orig["Subject"]))
    attached = []
    for part in orig.iter_attachments():
        if not part.get_filename():
            continue
        # Logos and images embedded in the sender's signature, not real attachments.
        if part.get_content_disposition() == "inline" and part["Content-ID"]:
            continue
        maintype, subtype = part.get_content_type().split("/", 1)
        fwd.add_attachment(part.get_payload(decode=True), maintype=maintype, subtype=subtype, filename=part.get_filename())
        attached.append(part.get_filename())
    return fwd, attached


def cmd_forward(uid, to, dest=None, note=None):
    m = connect(readonly=False)
    orig = fetch(m, uid)
    if note is None:
        note = "" if sys.stdin.isatty() else sys.stdin.read()
    fwd, attached = build_forward(orig, to, note=note)
    smtp_send(fwd)
    print(f"forwarded {dec(orig['Subject'])!r} with {len(attached)} attachment(s) to {to}")
    if dest:
        print(dest, m.uid("MOVE", uid, f'"{dest}"'))


def cmd_forward_draft(uid, to, cc=None):
    orig = fetch(connect(), uid)
    note = "" if sys.stdin.isatty() else sys.stdin.read()
    fwd, attached = build_forward(orig, to, cc, note)
    draft = save_draft(fwd)
    print(f"draft {draft} {fwd['Subject']!r} to {to}" + (f" (cc {cc})" if cc else "")
          + f" with attachments {attached} saved in {DRAFTS}")


def cmd_contacts(name):
    """Addresses that go with a name in Thomas's mail of the last two years, most frequent first."""
    m = connect("[Gmail]/All Mail")
    query = f'"from:{name} OR to:{name} OR cc:{name} newer_than:2y"'
    uids = m.uid("search", None, "X-GM-RAW", query)[1][0].split()[-300:]
    counts = {}
    needle = name.lower()
    for i in range(0, len(uids), 100):
        resp = m.uid("fetch", b",".join(uids[i : i + 100]), "(BODY.PEEK[HEADER.FIELDS (FROM TO CC)])")[1]
        for item in resp:
            if not isinstance(item, tuple):
                continue
            h = email.message_from_bytes(item[1])
            for n, a in getaddresses([dec(h["From"]), dec(h["To"]), dec(h["Cc"])]):
                if a and (needle in n.lower() or needle in a.lower()) and a.lower() != USER.lower():
                    key = a.lower()
                    best = counts.get(key, (0, n))
                    counts[key] = (best[0] + 1, best[1] or n)
    for addr, (count, n) in sorted(counts.items(), key=lambda kv: -kv[1][0])[:10]:
        print(f"{count:4} | {n} <{addr}>")
    if not counts:
        print(f"no address found for {name!r}")


def cmd_send(to, subject, cc=None):
    msg = build(sys.stdin.read(), recipients=(to, cc))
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
    msg = build(sys.stdin.read(), quote_of(orig), (to, cc))
    address_headers(msg, to, cc, subject)
    if orig["Message-ID"]:
        msg["In-Reply-To"] = orig["Message-ID"]
        msg["References"] = f"{orig['References'] or ''} {orig['Message-ID']}".strip()
    uid = save_draft(msg)
    print(f"draft {uid} {subject!r} to {dec(to)}" + (f" (cc {dec(cc)})" if cc else "") + f" saved in {DRAFTS}")


def cmd_compose(to, subject, cc=None):
    msg = build(sys.stdin.read(), recipients=(to, cc))
    address_headers(msg, to, cc, subject)
    uid = save_draft(msg)
    print(f"draft {uid} {subject!r} to {to}" + (f" (cc {cc})" if cc else "") + f" saved in {DRAFTS}")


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


def cmd_show_draft(uid):
    m = connect(DRAFTS)
    msg = fetch(m, uid)
    print(f"===== draft {uid} | to={dec(msg['To'])} cc={dec(msg['Cc'])} | {dec(msg['Subject'])}")
    body = msg.get_body(preferencelist=("plain",))
    print(body.get_content() if body else "")


def cmd_send_draft(uid):
    """Send draft UID exactly as saved, then drop it from Drafts; Gmail files the sent copy."""
    m = connect(DRAFTS, readonly=False)
    msg = fetch(m, uid)
    if not msg["To"]:
        sys.exit(f"draft {uid} has no recipient")
    del msg["Date"]
    msg["Date"] = formatdate(localtime=True)
    smtp_send(msg)
    m.uid("STORE", uid, "+FLAGS", r"(\Deleted)")
    m.expunge()
    print(f"sent draft {uid} {dec(msg['Subject'])!r} to {dec(msg['To'])}" + (f" (cc {dec(msg['Cc'])})" if msg["Cc"] else ""))


def cmd_discard_draft(uid):
    m = connect(DRAFTS, readonly=False)
    subject = dec(fetch(m, uid)["Subject"])
    m.uid("STORE", uid, "+FLAGS", r"(\Deleted)")
    m.expunge()
    print(f"discarded draft {uid} {subject!r}")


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
    "show-draft": cmd_show_draft,
    "send-draft": cmd_send_draft,
    "forward-draft": cmd_forward_draft,
    "contacts": cmd_contacts,
    "discard-draft": cmd_discard_draft,
    "compose": cmd_compose,
}

USAGE = (
    "usage: mail.py folders | list [FOLDER] | show LIMIT UID... | move DEST UID... | answered [UID...]\n"
    "       | rules UID... | rule-forward UID\n"
    "       | forward UID TO [DEST] [< note] | send TO SUBJECT [CC] < body\n"
    "       | draft UID [all] < body | compose TO SUBJECT [CC] < body | show-draft UID | send-draft UID | discard-draft UID\n"
    "       | forward-draft UID TO [CC] [< note] | contacts NAME"
)

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        sys.exit(USAGE)
    COMMANDS[sys.argv[1]](*sys.argv[2:])
