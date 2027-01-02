"""Receives events from the Android companion and sends call commands back.
Run only on your own Wi-Fi:
set BHAI_PHONE_TOKEN=<long random text>
uvicorn tools.phone_bridge:app --host 0.0.0.0 --port 8765
"""

import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from core import db
from tools.notify import toast

app = FastAPI()
CALL_QUEUE = []


class Event(BaseModel):
    kind: str
    title: str
    battery: int | None = None
    storage_gb: float | None = None


class CallCommand(BaseModel):
    name: str
    number: str = ""


def _check(x_token):
    expected = os.environ.get("BHAI_PHONE_TOKEN", "")
    if not expected or not secrets.compare_digest(x_token, expected):
        raise HTTPException(401)


@app.post("/phone")
def phone(e: Event, x_token: str = Header("")):
    _check(x_token)
    priority = "high" if e.kind in {"missed_call", "urgent_message"} else "medium"
    db.log_event("phone", e.kind, e.title[:200])
    toast("Phone: " + e.kind, e.title[:200])
    if e.battery is not None and e.battery <= 20:
        db.log_alert("phone_health", f"Phone battery {e.battery}%", "medium", {"battery": e.battery})
    if e.storage_gb is not None and e.storage_gb < 5:
        db.log_alert("phone_health", f"Phone storage {e.storage_gb} GB free", "medium", {"storage_gb": e.storage_gb})
    return {"ok": True}


@app.post("/call")
def send_call(c: CallCommand, x_token: str = Header("")):
    """PC queues an approved dial command for the phone to pick up."""
    _check(x_token)
    CALL_QUEUE.append({"name": c.name, "number": c.number})
    return {"ok": True, "queued": len(CALL_QUEUE)}


@app.get("/call")
def next_call(x_token: str = Header("")):
    _check(x_token)
    if not CALL_QUEUE:
        return {"command": None}
    return {"command": CALL_QUEUE.pop(0)}
