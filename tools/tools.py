import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import psutil
from openpyxl import Workbook

import config
from config import APPS
from core import db, settings
from data.retriever import search


def _safe_name(name, ext=""):
    safe = "".join(c for c in str(name) if c.isalnum() or c in " _-").strip() or "file"
    return config.BASE / f"{safe}{ext}"


def search_files(query: str):
    """Search the user's files and mail."""
    hits = search(query)
    return "\n\n".join(f"SOURCE: {p}\n{b[:600]}" for p, b in hits) or "not found"


def disk_space(drive: str = "C:\\"):
    """Free space on a drive."""
    u = shutil.disk_usage(drive)
    return f"{u.free / 1e9:.1f} GB free of {u.total / 1e9:.1f} GB"


def pc_health():
    """CPU, RAM and battery."""
    from tools.pc_health import snapshot

    d = snapshot()
    return (
        f"CPU {d['cpu_pct']}%, RAM {d['ram_pct']}%, "
        f"battery {d['battery_pct'] if d['battery_pct'] is not None else 'n/a'}%, "
        f"C: {d['disk_free_gb']} GB free"
    )


def diagnose_pc():
    """Collect real diagnostics and health problems."""
    from tools.pc_health import diagnose

    d = diagnose()
    top = ", ".join(f"{n} ({m}%)" for n, m in d["top_processes"])
    probs = "; ".join(p["message"] for p in d["problems"]) or "none"
    return f"CPU {d['cpu_pct']}%, RAM {d['ram_pct']}%, disk {d['disk_free_gb']} GB free. Top: {top}. Problems: {probs}"


def installed_apps():
    """List apps from the allowlist and Start Menu shortcuts."""
    found = set(APPS.keys())
    for root in (
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path("C:/ProgramData/Microsoft/Windows/Start Menu/Programs"),
    ):
        if root.exists():
            for p in root.rglob("*.lnk"):
                found.add(p.stem)
    return ", ".join(sorted(found)[:40])


def find_media(query: str = ""):
    """Search indexed audio files by title, artist or genre."""
    rows = db.run("SELECT path FROM chunks WHERE chunks MATCH ? LIMIT 10", (f'"{query}"',)) if query else []
    hits = [r[0] for r in rows if Path(r[0]).suffix.lower() in {".mp3", ".flac", ".wav", ".m4a", ".ogg"}]
    return "\n".join(hits) or "no matching media found"


def open_app(name: str):
    """Open an allowed app by name."""
    exe = APPS.get(name.lower())
    if not exe:
        return f"'{name}' is not in the allowed list."
    subprocess.Popen([exe])
    return f"Opened {name}."


def play_media(path: str):
    """Play a local media file with the default Windows app."""
    p = Path(path)
    if not p.exists():
        return "File not found."
    os.startfile(str(p))
    return f"Playing {p.name}."


def read_aloud(text: str):
    """Speak text using the local TTS engine."""
    import pyttsx3

    engine = pyttsx3.init()
    engine.say(text[:2000])
    engine.runAndWait()
    return "Done."


def set_alarm(minutes: float, message: str = "Alarm"):
    """Alarm after some minutes."""

    def ring():
        time.sleep(float(minutes) * 60)
        from tools.notify import toast

        toast("B.H.A.I. alarm", message)

    threading.Thread(target=ring, daemon=True).start()
    return f"Alarm set for {minutes} minutes from now."


def pause_observing(paused: bool = True):
    """Pause or resume background observation."""
    import learning.observer as observer

    observer.paused = bool(paused)
    db.log_event("consent", "observe", "off" if paused else "on")
    return "Observation paused." if paused else "Observation resumed."


def create_task(title: str, due: str = "", urgency: float = 0.5):
    """Add a task, optional due as YYYY-MM-DD HH:MM."""
    due_ts = None
    if due:
        from datetime import datetime

        due_ts = datetime.strptime(due, "%Y-%m-%d %H:%M").timestamp()
    from learning import task_engine

    task_engine.add_task(title, due_ts, urgency=float(urgency))
    return f"Added task: {title}"


def complete_task(task_id: int):
    """Mark a task done."""
    from learning import task_engine

    task_engine.complete(task_id)
    return f"Completed task {task_id}."


def snooze(title: str, minutes: float = 60):
    from learning import recommender

    return recommender.snooze(title, minutes)


def create_excel(filename: str, rows: list):
    """Create an Excel file from rows of cells."""
    path = _safe_name(filename, ".xlsx")
    if path.exists():
        return f"{path} already exists. Choose another name."
    wb = Workbook()
    for row in rows:
        cells = row if isinstance(row, list) else [row]
        wb.active.append([str(c).lstrip("=") for c in cells])
    wb.save(path)
    return f"Saved {path}"


def create_ppt(filename: str, title: str, points: list):
    """Create a PowerPoint deck from a title and bullet points."""
    from pptx import Presentation
    from pptx.util import Inches

    path = _safe_name(filename, ".pptx")
    if path.exists():
        return f"{path} already exists. Choose another name."
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title[:120]
    body = slide.placeholders[1].text_frame
    for i, point in enumerate(points or []):
        p = body.paragraphs[0] if i == 0 else body.add_paragraph()
        p.text = str(point)[:300]
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Notes"
    slide.placeholders[1].text_frame.text = "\n".join(str(p)[:300] for p in (points or []))[:2000]
    prs.save(path)
    return f"Saved {path}"


def summarize_mail(limit: int = 10):
    """Summarise recent mail with sources."""
    rows = db.run("SELECT sender,subject,body FROM mail ORDER BY date DESC LIMIT ?", (int(limit),))
    if not rows:
        return "No mail synced yet."
    lines = []
    for sender, subject, body in rows:
        snippet = " ".join((body or "").split())[:200]
        lines.append(f"SOURCE: {subject} ({sender})\n{snippet}")
    return "\n\n".join(lines)


def daily_digest():
    """Build today's mail and activity digest."""
    from data import digest

    return digest.summarize(use_model=False)


def get_profile():
    """What B.H.A.I. knows about the user."""
    from learning import profile_engine

    return str(profile_engine.progress())


def get_alerts():
    rows = db.run("SELECT type,title,priority,status FROM alerts ORDER BY id DESC LIMIT 20")
    return "\n".join(f"[{p}] {t}: {ti} ({s})" for t, ti, p, s in rows) or "No alerts yet."


def why_suggestion(title: str):
    from learning import recommender

    return str(recommender.why_suggestion(title))


def send_mail(to: str, subject: str, body: str):
    """Queue a mail to send — approval required before this is ever called."""
    from tools.notify import toast

    db.log_alert("mail", f"Queued mail to {to}: {subject}", "high", {"to": to})
    toast("B.H.A.I. mail", f"Queued for {to}: {subject}")
    return f"Queued mail to {to} (SMTP sending is not configured yet)."


def dial_contact(name: str, number: str = ""):
    """Send a dial command to the paired phone — approval required."""
    from tools.notify import toast

    db.log_alert("phone", f"Call {name} {number}".strip(), "high", {"name": name, "number": number})
    toast("B.H.A.I. phone", f"Call request for {name}")
    return f"Call request for {name} queued to the phone bridge."
