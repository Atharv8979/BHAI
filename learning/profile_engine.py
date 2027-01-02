"""This is the self-training: scores that grow with use and fade with time."""

import json
import time
from collections import Counter
from datetime import datetime

from config import HALF_LIFE_DAYS
from core import db, settings


def decayed(score, last, now):
    return score * 0.5 ** ((now - last) / 86400 / HALF_LIFE_DAYS)


def update(category, item, signal, rate=1.0):
    now = time.time()
    old = db.run(
        "SELECT score,last_update FROM pref_scores WHERE category=? AND item=?",
        (category, item),
    )
    score = decayed(*old[0], now) if old else 0
    db.run(
        "INSERT OR REPLACE INTO pref_scores VALUES(?,?,?,?)",
        (category, item, score + rate * signal, now),
    )


def top(category, n=5):
    now = time.time()
    rows = db.run(
        "SELECT item,score,last_update FROM pref_scores WHERE category=?", (category,)
    )
    return sorted(((i, decayed(s, t, now)) for i, s, t in rows), key=lambda x: -x[1])[:n]


def remove(category, item):
    db.run("DELETE FROM pref_scores WHERE category=? AND item=?", (category, item))


def record_routine(app, ts=None):
    dt = datetime.fromtimestamp(ts or time.time())
    db.run(
        "INSERT INTO routines(hour,weekday,app,count) VALUES(?,?,?,1)"
        " ON CONFLICT(hour,weekday,app) DO UPDATE SET count=count+1",
        (dt.hour, dt.weekday(), app or "unknown"),
    )


def routine_at(hour=None, weekday=None, n=3):
    dt = datetime.now()
    hour = dt.hour if hour is None else hour
    weekday = dt.weekday() if weekday is None else weekday
    rows = db.run(
        "SELECT app,count FROM routines WHERE hour=? AND weekday=? ORDER BY count DESC",
        (hour, weekday),
    )
    return rows[:n]


def record_sender(sender, replied=False, reply_minutes=0):
    if not sender:
        return
    row = db.run(
        "SELECT mails_in,replies,avg_reply_min,importance FROM sender_stats WHERE sender=?",
        (sender,),
    )
    if row:
        mails, replies, avg, imp = row[0]
        mails += 1
        replies += 1 if replied else 0
        avg = ((avg * (replies - 1)) + reply_minutes) / replies if replied else avg
        db.run(
            "UPDATE sender_stats SET mails_in=?,replies=?,avg_reply_min=?,importance=?"
            " WHERE sender=?",
            (mails, replies, avg, min(1.0, mails / 20 + replies * 0.15), sender),
        )
    else:
        db.run(
            "INSERT INTO sender_stats(sender,mails_in,replies,avg_reply_min,importance)"
            " VALUES(?,?,?,?,?)",
            (sender, 1, 1 if replied else 0, reply_minutes if replied else 0, 0.2),
        )


def important_senders(n=5):
    return db.run(
        "SELECT sender,importance FROM sender_stats ORDER BY importance DESC LIMIT ?", (n,)
    )


def learn():
    """Process only the events that have not been learned yet."""
    row = db.run("SELECT score FROM pref_scores WHERE category='_cursor' AND item='last'")
    last = int(row[0][0]) if row else 0
    events = db.run(
        "SELECT id,ts,source,key,text,duration_s,meta_json FROM events WHERE id>? ORDER BY id",
        (last,),
    )
    for eid, ts, source, key, text, dur, meta in events:
        if source == "window":
            signal = min((dur or 0) / 600, 1.0)  # 10 minutes or more counts as 1
            update("app", key, signal)
            record_routine(key, ts)
            for word in (text or "").lower().split():
                if len(word) > 4 and word.isalpha():
                    update("topic", word, signal)
        elif source == "file":
            update("file_type", (meta and json.loads(meta or "{}").get("ext")) or "unknown", 0.3)
            for word in (key or "").lower().split():
                if len(word) > 4 and word.isalpha():
                    update("topic", word, 0.3)
        elif source == "media":
            # skips count negative, completed plays positive (report 7.3)
            meta_d = json.loads(meta or "{}")
            signal = -1 if meta_d.get("skipped") else 1
            update("artist", key, signal)
            if meta_d.get("language"):
                update("language", meta_d["language"], signal)
        elif source == "mail":
            record_sender(key)
            for word in (text or "").lower().split():
                if len(word) > 4 and word.isalpha():
                    update("topic", word, 0.3)
        elif source in ("like", "dismiss"):
            signal = 1 if source == "like" else -1
            for word in (text or "").lower().split():
                if len(word) > 4 and word.isalpha():
                    update("topic", word, signal)
        last = eid
    db.run(
        "INSERT OR REPLACE INTO pref_scores VALUES('_cursor','last',?,?)",
        (last, time.time()),
    )


def next_app(current, hour=None):
    """Markov chain: which app usually follows the current one, with hour context."""
    apps = [r[0] for r in db.run("SELECT key FROM events WHERE source='window' ORDER BY id")]
    follow = Counter(b for a, b in zip(apps, apps[1:]) if a == current and b != current)
    ranked = [a for a, _ in follow.most_common(3)]
    if hour is not None and not ranked:
        ranked = [a for a, _ in routine_at(hour)]
    return ranked


def progress():
    """Learning progress for the UI (report 7.5)."""
    days = db.run("SELECT COUNT(DISTINCT CAST(ts/86400 AS INT)) FROM events")[0][0]
    if days <= 3:
        stage = "quiet observation — very few suggestions yet"
    elif days < 14:
        stage = "routines and important senders are becoming useful"
    elif days < 30:
        stage = "stable preferences, tuning suggestion timing"
    else:
        stage = "mature profile — old habits fade as new ones take over"
    return {
        "days_observed": days,
        "stage": stage,
        "apps": top("app", 5),
        "interests": top("topic", 10),
        "senders": important_senders(5),
        "goal_weight": settings.get("goal_weight", 0.5),
    }


def summary():
    apps = ", ".join(i for i, _ in top("app"))
    topics = ", ".join(i for i, _ in top("topic"))
    senders = ", ".join(s for s, _ in important_senders(3))
    goal = settings.get("goals", "")
    return (
        f"frequent apps: {apps or 'unknown'}; interests: {topics or 'unknown'};"
        f" important senders: {senders or 'unknown'}; goals: {goal or 'not set'}"
    )
