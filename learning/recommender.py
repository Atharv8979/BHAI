import random
import time
from datetime import datetime

from config import DAILY_CAP, FEEDS, QUIET_HOURS, WEB_ENABLED
from core import db
from learning.profile_engine import top, update


def candidates():
    items = [
        {
            "title": t,
            "kind": "task",
            "urgency": 1.0 if d - time.time() < 86400 else 0.3,
        }
        for t, d in db.run("SELECT title,due_ts FROM tasks WHERE status='open'")
    ]
    if WEB_ENABLED:
        import feedparser

        for url in FEEDS:
            items += [
                {"title": e.title, "kind": "article", "urgency": 0}
                for e in feedparser.parse(url).entries[:20]
            ]
    return items


def sample(item):
    """Thompson sampling: mostly the liked kind, sometimes something new."""
    n = lambda c: db.run(
        "SELECT COUNT(*) FROM events WHERE source=? AND key=?", (c, item["kind"])
    )[0][0]
    return random.betavariate(1 + n("like"), 1 + n("dismiss"))


def score(item, interests):
    words = item["title"].lower().split()
    interest = sum(interests.get(w, 0) for w in words)
    return 2 * item["urgency"] + min(interest, 3) / 3 + sample(item)


def ranked(n=3):
    interests = dict(top("topic", 50))
    return sorted(candidates(), key=lambda c: -score(c, interests))[:n]


def may_notify(priority, hour, sent_today):
    if priority == "high":
        return True
    start, end = QUIET_HOURS
    return not (hour >= start or hour < end) and sent_today < DAILY_CAP


def feedback(kind, title, liked):
    db.log_event("like" if liked else "dismiss", kind, title)
    for w in title.lower().split():
        if len(w) > 4 and w.isalpha():
            update("topic", w, 1 if liked else -1)


def notify_best():
    """Runs on a timer: show one suggestion, respecting quiet hours and the daily cap."""
    from tools.notify import toast

    now = datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    sent = db.run(
        "SELECT COUNT(*) FROM events WHERE source='shown' AND ts>?", (midnight,)
    )[0][0]
    best = ranked(1)
    if best and may_notify("low", now.hour, sent):
        toast("B.H.A.I. suggests", best[0]["title"])
        db.log_event("shown", best[0]["kind"], best[0]["title"])


def suggestions():
    """Suggest tasks and articles."""
    return (
        "\n".join(f"{c['kind']}: {c['title']}" for c in ranked()) or "No suggestions yet."
    )
