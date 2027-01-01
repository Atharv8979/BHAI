import email
import imaplib
from email.header import decode_header, make_header

from core import db
from learning.reminder import extract_task


def body_of(msg):
    for part in msg.walk():
        if part.get_content_type() == "text/plain":
            raw = part.get_payload(decode=True) or b""
            try:
                return raw.decode(part.get_content_charset() or "utf-8", "ignore")
            except LookupError:
                return raw.decode("utf-8", "ignore")
    return ""


def sync(user, app_password, host="imap.gmail.com", limit=30):
    box = imaplib.IMAP4_SSL(host)
    box.login(user, app_password)
    box.select("INBOX", readonly=True)  # never changes your mailbox
    ids = box.search(None, "ALL")[1][0].split()[-limit:]
    for i in ids:
        msg = email.message_from_bytes(box.fetch(i, "(BODY.PEEK[])")[1][0][1])
        mid = msg.get("Message-ID") or f"{msg.get('Date')}{msg.get('Subject')}"
        if db.run("SELECT 1 FROM mail WHERE id=?", (mid,)):
            continue
        subject = str(make_header(decode_header(msg.get("Subject", ""))))
        body = body_of(msg)
        db.run(
            "INSERT INTO mail VALUES(?,?,?,?,?)",
            (mid, msg.get("From", ""), subject, msg.get("Date", ""), body),
        )
        db.run("INSERT INTO chunks VALUES(?,?)", ("mail: " + subject, body[:3000]))
        extract_task(mid, subject, body)
    box.logout()
