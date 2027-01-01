"""Receives alerts from the Android app. Run only on your own Wi-Fi:
set BHAI_PHONE_TOKEN=<long random text>
uvicorn tools.phone_bridge:app --host 0.0.0.0 --port 8765"""

import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from core import db
from tools.notify import toast

app = FastAPI()


class Event(BaseModel):
    kind: str
    title: str


@app.post("/phone")
def phone(e: Event, x_token: str = Header("")):
    expected = os.environ.get("BHAI_PHONE_TOKEN", "")
    if not expected or not secrets.compare_digest(x_token, expected):
        raise HTTPException(401)
    db.log_event("phone", e.kind, e.title[:200])
    toast("Phone: " + e.kind, e.title[:200])
    return {"ok": True}
