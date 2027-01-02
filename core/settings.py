import json

from config import BASE

SETTINGS_PATH = BASE / "settings.json"

DEFAULTS = {
    "name": "",
    "role": "",
    "goals": "",
    "interests": [],
    "active_hours": "09:00-18:00",
    "goal_weight": 0.5,
    "watch_folders": [],
    "excluded_titles": [],
    "observe": False,
    "web_enabled": False,
    "mail_enabled": False,
    "phone_enabled": False,
    "onboarded": False,
}


def _normalize(data):
    out = DEFAULTS.copy()
    if isinstance(data, dict):
        # keep any extra keys (e.g. from onboarding extensions) instead of dropping them
        out.update(data)
    out["name"] = str(out.get("name") or "")
    out["role"] = str(out.get("role") or "")
    out["goals"] = str(out.get("goals") or "")
    interests = out.get("interests") or []
    if isinstance(interests, str):
        interests = [interests]
    flat = []
    for item in interests:
        flat.extend(str(item).replace(",", "\n").splitlines())
    out["interests"] = [x.strip() for x in flat if x.strip()]
    folders = out.get("watch_folders") or []
    if isinstance(folders, str):
        folders = [w.strip() for w in folders.splitlines() if w.strip()]
    out["watch_folders"] = [str(x).strip() for x in folders if str(x).strip()]
    excl = out.get("excluded_titles") or []
    if isinstance(excl, str):
        excl = [w.strip() for w in excl.splitlines() if w.strip()]
    out["excluded_titles"] = [str(x).strip() for x in excl if str(x).strip()]
    for key in ("observe", "web_enabled", "mail_enabled", "phone_enabled", "onboarded"):
        out[key] = bool(out.get(key))
    try:
        out["goal_weight"] = max(0.0, min(1.0, float(out.get("goal_weight", 0.5))))
    except (ValueError, TypeError):
        out["goal_weight"] = 0.5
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
