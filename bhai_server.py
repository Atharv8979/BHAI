import secrets
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core import agent, db, safety, vault, settings
from learning import profile_engine, recommender

app = FastAPI()
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
TOKEN = secrets.token_hex(16)
history = []


class Login(BaseModel):
    password: str


class Chat(BaseModel):
    text: str


class Approval(BaseModel):
    id: str
    ok: bool


def check(token):
    if not secrets.compare_digest(token, TOKEN):
        raise HTTPException(401, "Please log in")


@app.get("/", response_class=HTMLResponse)
def home():
    return (Path(__file__).parent / "static" / "index.html").read_text(encoding="utf-8")


@app.post("/login")
def login(d: Login):
    if not vault.exists():
        if len(d.password) < 8:
            raise HTTPException(400, "Use at least 8 characters")
        vault.create(d.password)
    try:
        vault.Vault(d.password)
    except Exception:
        raise HTTPException(401, "Wrong password")
    return {"token": TOKEN}


@app.post("/chat")
def chat(d: Chat, x_token: str = Header("")):
    check(x_token)
    return {"reply": agent.ask(d.text, history)}


class Feedback(BaseModel):
    kind: str
    title: str
    liked: bool


@app.post("/feedback")
def feedback(d: Feedback, x_token: str = Header("")):
    check(x_token)
    recommender.feedback(d.kind, d.title, d.liked)
    return {"ok": True}


@app.get("/suggestions")
def get_suggestions(x_token: str = Header("")):
    check(x_token)
    return {"items": recommender.ranked()}


@app.get("/profile")
def profile(x_token: str = Header("")):
    """What B.H.A.I. knows about me."""
    check(x_token)
    return {"apps": profile_engine.top("app", 10), "interests": profile_engine.top("topic", 20)}


@app.post("/forget")
def forget(x_token: str = Header("")):
    check(x_token)
    for table in ("events", "pref_scores"):
        db.run(f"DELETE FROM {table}")
    history.clear()
    return {"ok": True}


@app.post("/approve")
def approve(d: Approval, x_token: str = Header("")):
    check(x_token)
    return {"reply": str(safety.decide(d.id, d.ok))}


# ── Onboarding & consent ──────────────────────────────────────────

class Onboard(BaseModel):
    name: str
    goals: str
    interests: list[str]
    watch_folders: list[str]


class Consent(BaseModel):
    observe: bool
    web_enabled: bool


@app.post("/onboard")
def onboard(d: Onboard, x_token: str = Header("")):
    check(x_token)
    settings.update(
        {
            "name": d.name,
            "goals": d.goals,
            "interests": d.interests,
            "watch_folders": d.watch_folders,
        }
    )
    # seed interests into profile engine
    for word in (d.interests or []):
        if len(word) > 4 and word.isalpha():
            profile_engine.update("topic", word, 2)
    return {"ok": True}


@app.post("/consent")
def consent(d: Consent, x_token: str = Header("")):
    check(x_token)
    settings.update({"observe": d.observe, "web_enabled": d.web_enabled})
    return {"ok": True}


# ── Delete all data ──────────────────────────────────────────────

@app.post("/reset")
def reset(x_token: str = Header("")):
    check(x_token)
    # delete DB + vault + chroma + settings
    for table in ("events", "pref_scores", "tasks", "mail", "audit_log"):
        db.run(f"DELETE FROM {table}")
    import shutil, pathlib
    data_dir = pathlib.Path.home() / "BHAI_data"
    if data_dir.exists():
        shutil.rmtree(data_dir)
    # reset in-memory
    for table in ("events", "pref_scores"):
        db.run(f"DELETE FROM {table}")
    history.clear()
    settings.save(
        {
            "name": "",
            "goals": "",
            "interests": [],
            "watch_folders": [],
            "observe": False,
            "web_enabled": False,
            "onboarded": False,
        }
    )
    return {"ok": True}
