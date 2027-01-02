import json
import sqlite3
import time

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, source TEXT, key TEXT,
text TEXT, duration_s REAL, meta_json TEXT);
CREATE TABLE IF NOT EXISTS pref_scores(category TEXT, item TEXT, score REAL,
last_update REAL, PRIMARY KEY(category,item));
CREATE TABLE IF NOT EXISTS routines(hour INTEGER, weekday INTEGER, app TEXT, count REAL,
PRIMARY KEY(hour,weekday,app));
CREATE TABLE IF NOT EXISTS sender_stats(sender TEXT PRIMARY KEY, mails_in INTEGER DEFAULT 0,
replies INTEGER DEFAULT 0, avg_reply_min REAL DEFAULT 0, importance REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT, source_ref TEXT UNIQUE,
due_ts REAL, urgency REAL DEFAULT 0, status TEXT DEFAULT 'open', reminded INTEGER DEFAULT 0,
created_ts REAL);
CREATE TABLE IF NOT EXISTS files_index(path TEXT PRIMARY KEY, modified REAL, name TEXT,
ext TEXT, size INTEGER, modified_ts REAL, indexed_ts REAL);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path, body);
CREATE TABLE IF NOT EXISTS mail(id TEXT PRIMARY KEY, sender TEXT, subject TEXT, date TEXT,
body TEXT, account TEXT, folder TEXT, body_ref TEXT, urgency REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY, ts REAL, type TEXT, title TEXT,
priority TEXT, status TEXT DEFAULT 'new', why_json TEXT);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, ts REAL, tool TEXT,
args_json TEXT, tier INTEGER, result TEXT, decision TEXT DEFAULT 'allow');
"""

# Columns added after the first starter DB existed. Safe to run on old files.
MIGRATIONS = (
    ("tasks", "urgency", "REAL DEFAULT 0"),
    ("tasks", "created_ts", "REAL"),
    ("files_index", "name", "TEXT"),
    ("files_index", "ext", "TEXT"),
    ("files_index", "size", "INTEGER"),
    ("files_index", "modified_ts", "REAL"),
    ("files_index", "indexed_ts", "REAL"),
    ("mail", "account", "TEXT"),
    ("mail", "folder", "TEXT"),
    ("mail", "body_ref", "TEXT"),
    ("mail", "urgency", "REAL DEFAULT 0"),
    ("audit_log", "decision", "TEXT DEFAULT 'allow'"),
)


def connect():
    config.BASE.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=10)
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(audit_log)")}
    if "decision" not in cols:
        con.execute("ALTER TABLE audit_log ADD COLUMN decision TEXT DEFAULT 'allow'")
    for table, column, definition in MIGRATIONS:
        existing = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if column not in existing:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    con.commit()
    return con


def run(sql, args=()):
    con = connect()
    try:
        with con:
            return con.execute(sql, args).fetchall()
    finally:
        con.close()


def log_event(source, key, text="", duration=0, meta=None):
    run(
        "INSERT INTO events(ts,source,key,text,duration_s,meta_json) VALUES(?,?,?,?,?,?)",
        (time.time(), source, key, text, duration, json.dumps(meta or {})),
    )


def log_alert(alert_type, title, priority="low", why=None):
    run(
        "INSERT INTO alerts(ts,type,title,priority,status,why_json) VALUES(?,?,?,?,?,?)",
        (time.time(), alert_type, title, priority, "new", json.dumps(why or {})),
    )
