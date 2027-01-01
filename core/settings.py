import json
from pathlib import Path

from config import BASE

SETTINGS_PATH = BASE / "settings.json"

DEFAULTS = {
    "name": "",
    "goals": "",
    "interests": [],
    "watch_folders": [],
    "observe": False,
    "web_enabled": False,
    "onboarded": False,
}


def _normalize(data):
    out = DEFAULTS.copy()
    if isinstance(data, dict):
        out.update({k: data.get(k, v) for k, v in DEFAULTS.items()})
    # normalize types
    out["name"] = str(out.get("name") or "")
    out["goals"] = str(out.get("goals") or "")
    interests = out.get("interests") or []
    if isinstance(interests, str):
        interests = [w.strip() for w in interests.split(",") if w.strip()]
    out["interests"] = [str(x).strip() for x in interests if str(x).strip()]
    folders = out.get("watch_folders") or []
    if isinstance(folders, str):
        folders = [w.strip() for w in folders.splitlines() if w.strip()]
    out["watch_folders"] = [str(x).strip() for x in folders if str(x).strip()]
    out["observe"] = bool(out.get("observe"))
    out["web_enabled"] = bool(out.get("web_enabled"))
    out["onboarded"] = bool(out.get("onboarded"))
    return out


def load():
    if not SETTINGS_PATH.exists():
        return DEFAULTS.copy()
    try:
        return _normalize(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
    except Exception:
        return DEFAULTS.copy()


def save(data):
    BASE.mkdir(parents=True, exist_ok=True)
    clean = _normalize(data)
    SETTINGS_PATH.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return clean


def update(patch):
    data = load()
    if isinstance(patch, dict):
        data.update(patch)
    return save(data)


def get(key, default=None):
    return load().get(key, default)
