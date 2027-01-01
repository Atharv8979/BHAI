import shutil
import subprocess
import threading
import time

import psutil
from openpyxl import Workbook

from config import APPS, BASE
from data.retriever import search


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
    b = psutil.sensors_battery()
    return (
        f"CPU {psutil.cpu_percent(1)}%, RAM {psutil.virtual_memory().percent}%, "
        f"battery {b.percent if b else 'n/a'}%"
    )


def open_app(name: str):
    """Open an allowed app by name."""
    exe = APPS.get(name.lower())
    if not exe:
        return f"'{name}' is not in the allowed list."
    subprocess.Popen([exe])
    return f"Opened {name}."


def set_alarm(minutes: float, message: str = "Alarm"):
    """Alarm after some minutes."""

    def ring():
        time.sleep(float(minutes) * 60)
        from tools.notify import toast

        toast("B.H.A.I. alarm", message)

    threading.Thread(target=ring, daemon=True).start()
    return f"Alarm set for {minutes} minutes from now."


def create_excel(filename: str, rows: list):
    """Create an Excel file from rows of cells."""
    safe = "".join(c for c in filename if c.isalnum() or c in " _-") or "sheet"
    path = BASE / f"{safe}.xlsx"
    if path.exists():
        return f"{path} already exists. Choose another name."
    wb = Workbook()
    for row in rows:
        cells = row if isinstance(row, list) else [row]
        wb.active.append([str(c).lstrip("=") for c in cells])
    wb.save(path)
    return f"Saved {path}"
