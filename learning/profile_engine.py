"""This is the self-training: scores that grow with use and fade with time."""

import time
from collections import Counter

from config import HALF_LIFE_DAYS
from core import db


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


def learn():
    """Process only the events that have not been learned yet."""
    row = db.run("SELECT score FROM pref_scores WHERE category='_cursor' AND item='last'")
    last = int(row[0][0]) if row else 0
    for eid, app, title, dur in db.run(
        "SELECT id,key,text,duration_s FROM events WHERE id>? AND source='window'",
        (last,),
    ):
        signal = min((dur or 0) / 600, 1.0)  # 10 minutes or more counts as 1
        update("app", app, signal)
        for word in (title or "").lower().split():
            if len(word) > 4 and word.isalpha():
                update("topic", word, signal)
        last = eid
    db.run(
        "INSERT OR REPLACE INTO pref_scores VALUES('_cursor','last',?,?)",
        (last, time.time()),
    )


def next_app(current):
    """Markov chain: which app usually follows the current one?"""
    apps = [r[0] for r in db.run("SELECT key FROM events WHERE source='window' ORDER BY id")]
    follow = Counter(b for a, b in zip(apps, apps[1:]) if a == current and b != current)
    return [a for a, _ in follow.most_common(3)]


def summary():
    apps = ", ".join(i for i, _ in top("app"))
    topics = ", ".join(i for i, _ in top("topic"))
    return f"frequent apps: {apps or 'unknown'}; interests: {topics or 'unknown'}"
