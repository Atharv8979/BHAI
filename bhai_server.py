import secrets
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core import agent, db, onboarding, safety, settings, state, vault
from data import digest
from learning import observer, profile_engine, recommender, reminder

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


class Feedback(BaseModel):
    kind: str
    title: str
    liked: bool


class Snooze(BaseModel):
    title: str
    minutes: float = 60


class ProfileEdit(BaseModel):
    category: str
    item: str
    score: float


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


@app.post("/feedback")
def feedback(d: Feedback, x_token: str = Header("")):
    check(x_token)
    recommender.feedback(d.kind, d.title, d.liked)
    return {"ok": True}


@app.post("/snooze")
def snooze(d: Snooze, x_token: str = Header("")):
    check(x_token)
    return {"reply": recommender.snooze(d.title, d.minutes)}


@app.get("/suggestions")
def get_suggestions(x_token: str = Header("")):
    check(x_token)
    return {"items": recommender.ranked()}


@app.get("/why")
def why(title: str, x_token: str = Header("")):
    check(x_token)
    return recommender.why_suggestion(title)


@app.get("/profile")
def profile(x_token: str = Header("")):
    """What B.H.A.I. knows about me."""
    check(x_token)
    return {
        "apps": profile_engine.top("app", 10),
        "interests": profile_engine.top("topic", 20),
        "senders": profile_engine.important_senders(10),
        "progress": profile_engine.progress(),
    }


@app.post("/profile/edit")
def profile_edit(d: ProfileEdit, x_token: str = Header("")):
    check(x_token)
    profile_engine.update(d.category, d.item, 0, rate=0)
    profile_engine.update(d.category, d.item, float(d.score), rate=1)
    return {"ok": True}


@app.post("/profile/delete")
def profile_delete(d: ProfileEdit, x_token: str = Header("")):
    check(x_token)
    profile_engine.remove(d.category, d.item)
    return {"ok": True}


@app.get("/alerts")
def alerts(x_token: str = Header("")):
    check(x_token)
    return {
        "items": db.run(
            "SELECT id,ts,type,title,priority,status,why_json FROM alerts ORDER BY id DESC LIMIT 30"
        )
    }


@app.get("/digest")
def get_digest(x_token: str = Header("")):
    check(x_token)
    return {"text": digest.summarize(use_model=False)}


@app.get("/state")
def get_state(x_token: str = Header("")):
    check(x_token)
    return state.machine.snapshot()


@app.post("/forget")
def forget(x_token: str = Header("")):
    check(x_token)
    for table in ("events", "pref_scores", "routines", "sender_stats"):
        db.run(f"DELETE FROM {table}")
    history.clear()
    return {"ok": True}


@app.post("/approve")
def approve(d: Approval, x_token: str = Header("")):
    check(x_token)
    return {"reply": str(safety.decide(d.id, d.ok))}


# ── Onboarding & consent ──────────────────────────────────────────

class Onboard(BaseModel):
    name: str = ""
    role: str = ""
    goals: str = ""
    interests: list[str] = []
    watch_folders: list[str] = []
    active_hours: str = "09:00-18:00"
    goal_weight: float = 0.5


class Consent(BaseModel):
    observe: bool = False
    web_enabled: bool = False
    mail_enabled: bool = False
    phone_enabled: bool = False
    excluded_titles: list[str] = []


@app.get("/settings")
def get_settings(x_token: str = Header("")):
    check(x_token)
    return onboarding.load()


@app.post("/settings")
def save_settings(d: Consent, x_token: str = Header("")):
    check(x_token)
    return onboarding.save(d.model_dump())


@app.post("/onboard")
def onboard(d: Onboard, x_token: str = Header("")):
    check(x_token)
    return onboarding.complete(d.model_dump(), {})


@app.post("/consent")
def consent(d: Consent, x_token: str = Header("")):
    check(x_token)
    onboarding.save(d.model_dump())
    settings.save({"onboarded": True})
    if not d.observe:
        observer.paused = True
    return {"ok": True}


@app.post("/pause")
def pause(paused: bool = True, x_token: str = Header("")):
    check(x_token)
    observer.paused = bool(paused)
    return {"paused": observer.paused}


@app.post("/reset")
def reset(x_token: str = Header("")):
    """Delete all my data — vault, indexes, profile and settings."""
    check(x_token)
    import shutil

    data_dir = Path.home() / "BHAI_data"
    if data_dir.exists():
        shutil.rmtree(data_dir)
    history.clear()
    observer.paused = True
    settings.save({"onboarded": False})
    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
