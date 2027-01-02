import random
import time
from datetime import datetime

from config import DAILY_CAP, FEEDS, QUIET_HOURS, WEB_ENABLED
from core import db, settings
from learning import profile_engine
from learning.profile_engine import top, update

WEIGHTS = {"interest": 1.0, "urgency": 2.0, "recency": 0.3, "novelty": 0.2}


def candidates():
    items = [
        {
            "title": t,
            "kind": "task",
            "urgency": 1.0 if d - time.time() < 86400 else 0.3,
            "priority": "high" if d - time.time() < 86400 else "low",
            "why": {"source": "open task"},
        }
        for t, d in db.run("SELECT title,due_ts FROM tasks WHERE status='open'")
    ]
    # urgent mail that deserves a card on its own
    for subject, urgency in db.run(
        "SELECT subject,urgency FROM mail WHERE urgency>=0.6 ORDER BY urgency DESC LIMIT 10"
    ):
        u = float(urgency or 0.6)
        items.append(
            {
                "title": f"Urgent mail: {subject}",
                "kind": "mail",
                "urgency": u,
                "priority": "high" if u >= 0.75 else "low",
                "why": {"source": "mail"},
            }
        )
    # local music picked from artist/language taste
    for artist, score in profile_engine.top("artist", 5):
        if score > 0:
            items.append(
                {
                    "title": f"Play something by {artist}",
                    "kind": "media",
                    "urgency": 0,
                    "priority": "low",
                    "why": {"source": "library", "artist_score": round(score, 2)},
                }
            )
    # unshown pc / phone health problems
    for title, priority in db.run(
        "SELECT title,priority FROM alerts WHERE status='new'"
        " AND type IN ('pc_health','phone_health') ORDER BY id DESC LIMIT 5"
    ):
        items.append(
            {
                "title": title,
                "kind": "health",
                "urgency": 0.4,
                "priority": priority,
                "why": {"source": "health monitor"},
            }
        )
    web_on = WEB_ENABLED or settings.get("web_enabled", False)
    if web_on:
        import feedparser

        for url in FEEDS:
            try:
                for e in feedparser.parse(url).entries[:20]:
                    items.append(
                        {
                            "title": e.title,
                            "kind": "article",
                            "urgency": 0,
                            "priority": "low",
                            "why": {"source": url},
                        }
                    )
            except Exception:
                continue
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
    goal_words = set((settings.get("goals") or "").lower().split())
    goal_match = sum(1 for w in words if w in goal_words)
    goal_weight = settings.get("goal_weight", 0.5)
    return (
        WEIGHTS["interest"] * min(interest, 3) / 3
        + WEIGHTS["urgency"] * item["urgency"]
        + WEIGHTS["recency"] * goal_match * goal_weight
        + WEIGHTS["novelty"] * sample(item)
    )


def explain(item, interests=None):
    """'Why this suggestion?' — show the signals behind it (report 7.7)."""
    interests = interests or dict(top("topic", 50))
    words = item["title"].lower().split()
    matched = {w: round(interests[w], 2) for w in words if w in interests}
    return {
        "title": item["title"],
        "kind": item["kind"],
        "urgency": round(item["urgency"], 2),
        "matched_interests": matched,
        "bandit": round(sample(item), 2),
        "reason": item.get("why", {}),
    }


def ranked(n=3):
    interests = dict(top("topic", 50))
    dismissed = {
        r[0]
        for r in db.run("SELECT text FROM events WHERE source IN ('dismiss','snooze')")
    }
    items = [c for c in candidates() if c["title"] not in dismissed]
    return sorted(items, key=lambda c: -score(c, interests))[:n]


def fullscreen_active():
    """Don't interrupt games or full-screen video with low-priority cards."""
    try:
        import win32api
        import win32gui

        hwnd = win32gui.GetForegroundWindow()
        if win32gui.GetClassName(hwnd) in {"Progman", "WorkerW"}:
            return False
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        return (
            right - left >= win32api.GetSystemMetrics(0)
            and bottom - top >= win32api.GetSystemMetrics(1)
        )
    except Exception:
        return False


def may_notify(priority, hour, sent_today, fullscreen=None):
    if priority == "high":
        return True
    busy = fullscreen_active() if fullscreen is None else fullscreen
    if busy:
        return False
    start, end = QUIET_HOURS
    return not (hour >= start or hour < end) and sent_today < DAILY_CAP


def feedback(kind, title, liked):
    db.log_event("like" if liked else "dismiss", kind, title)
    for w in title.lower().split():
        if len(w) > 4 and w.isalpha():
            update("topic", w, 1 if liked else -1)


def snooze(title, minutes=60):
    db.log_event("snooze", "suggestion", title, meta={"minutes": minutes})
    return f"Snoozed '{title}' for {minutes} minutes."


def notify_best():
    """Runs on a timer: show one suggestion, respecting quiet hours and the daily cap."""
    from tools.notify import toast

    now = datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    sent = db.run(
        "SELECT COUNT(*) FROM events WHERE source='shown' AND ts>?", (midnight,)
    )[0][0]
    best = ranked(1)
    if best and may_notify(best[0].get("priority", "low"), now.hour, sent):
        item = best[0]
        toast("B.H.A.I. suggests", item["title"])
        db.log_alert("suggestion", item["title"], item.get("priority", "low"), explain(item))
        if item["kind"] == "health":
            db.run(
                "UPDATE alerts SET status='shown' WHERE status='new' AND title=?",
                (item["title"],),
            )
        db.log_event("shown", item["kind"], item["title"])


def suggestions():
    """Suggest tasks and articles."""
    return (
        "\n".join(f"{c['kind']}: {c['title']}" for c in ranked()) or "No suggestions yet."
    )


def why_suggestion(title):
    for c in candidates():
        if c["title"] == title:
            return explain(c)
    return {"title": title, "reason": "not in current candidates"}
