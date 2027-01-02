"""First-run details, consent toggles and model tier selection."""

import psutil

from core import settings

DEFAULTS = {
    "name": "",
    "role": "",
    "goals": "",
    "interests": [],
    "active_hours": "09:00-18:00",
    "goal_weight": 0.5,  # 0 = habits only, 1 = goals only
    "watch_folders": [],
    "excluded_titles": [],
    "observe": False,
    "web_enabled": False,
    "mail_enabled": False,
    "phone_enabled": False,
    "onboarded": False,
}


def load():
    return {**DEFAULTS, **settings.load()}


def save(patch):
    clean = {**load(), **(patch or {})}
    if "goal_weight" in clean:
        try:
            clean["goal_weight"] = max(0.0, min(1.0, float(clean["goal_weight"])))
        except (ValueError, TypeError):
            clean["goal_weight"] = 0.5
    return settings.save(clean)


def complete(details, consent):
    """Called once when the user finishes onboarding and consent screens."""
    data = {**load(), **(details or {}), **(consent or {}), "onboarded": True}
    saved = save(data)
    from learning import profile_engine

    for word in saved.get("interests") or []:
        if len(str(word)) > 4 and str(word).isalpha():
            profile_engine.update("topic", str(word), 2)
    return saved


def detect_model_tier():
    """Pick a model tier from installed RAM and GPU, per report section 6.6."""
    ram_gb = psutil.virtual_memory().total / (1024 ** 3)
    gpu = detect_gpu()
    if ram_gb < 10:
        return {"tier": "low", "model": "qwen3.5:2b", "ram_gb": round(ram_gb, 1), "gpu": gpu}
    if gpu and ram_gb >= 24:
        return {"tier": "high", "model": "gemma4:12b", "ram_gb": round(ram_gb, 1), "gpu": gpu}
    return {"tier": "default", "model": "qwen3.5:4b", "ram_gb": round(ram_gb, 1), "gpu": gpu}


def detect_gpu():
    try:
        import subprocess

        out = subprocess.check_output(
            ["wmic", "path", "win32_VideoController", "get", "name"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=8,
        )
        names = [line.strip() for line in out.splitlines() if line.strip()]
        names = [n for n in names[1:] if n]
        return ", ".join(names) if names else None
    except Exception:
        return None
