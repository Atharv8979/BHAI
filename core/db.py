import json
import sqlite3
import time

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, source TEXT, key TEXT,
text TEXT, duration_s REAL, meta_json TEXT);
CREATE TABLE IF NOT EXISTS pref_scores(category TEXT, item TEXT, score REAL,
last_update REAL, PRIMARY KEY(category,item));
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT, source_ref TEXT UNIQUE,
due_ts REAL, status TEXT DEFAULT 'open', reminded INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS files_index(path TEXT PRIMARY KEY, modified REAL);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path, body);
CREATE TABLE IF NOT EXISTS mail(id TEXT PRIMARY KEY, sender TEXT, subject TEXT, date TEXT, body
TEXT);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, ts REAL, tool TEXT,
args_json TEXT, tier INTEGER, result TEXT);
"""


def connect():
    config.BASE.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=10)
    con.executescript(SCHEMA)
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
