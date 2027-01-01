import secrets
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from core import agent, db, safety, vault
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
