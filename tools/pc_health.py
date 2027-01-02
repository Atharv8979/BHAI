"""PC health monitoring and diagnostics (report section 8.2 / tools/pc_health.py)."""

import shutil

import psutil

from core import db
from tools.notify import toast

DISK_WARN_GB = 10
RAM_WARN_PCT = 90
CPU_WARN_PCT = 90
BATTERY_WARN_PCT = 20


def snapshot(drive="C:\\"):
    try:
        u = shutil.disk_usage(drive)
        disk_gb = u.free / 1e9
    except Exception:
        disk_gb = None
    ram = psutil.virtual_memory()
    batt = psutil.sensors_battery()
    return {
        "disk_free_gb": round(disk_gb, 1) if disk_gb is not None else None,
        "ram_pct": ram.percent,
        "cpu_pct": psutil.cpu_percent(1),
        "battery_pct": batt.percent if batt else None,
    }


def problems(data=None):
    data = data or snapshot()
    out = []
    if data.get("disk_free_gb") is not None and data["disk_free_gb"] < DISK_WARN_GB:
        out.append({"type": "disk", "priority": "medium", "message": f"Low disk space: {data['disk_free_gb']} GB free"})
    if data.get("ram_pct", 0) >= RAM_WARN_PCT:
        out.append({"type": "ram", "priority": "medium", "message": f"High RAM use: {data['ram_pct']}%"})
    if data.get("cpu_pct", 0) >= CPU_WARN_PCT:
        out.append({"type": "cpu", "priority": "low", "message": f"High CPU use: {data['cpu_pct']}%"})
    if data.get("battery_pct") is not None and data["battery_pct"] <= BATTERY_WARN_PCT:
        out.append({"type": "battery", "priority": "medium", "message": f"Low battery: {data['battery_pct']}%"})
    return out


def check():
    """Called on a schedule; alerts only when a problem appears, not every run."""
    data = snapshot()
    found = problems(data)
    existing = {
        r[0] for r in db.run("SELECT title FROM alerts WHERE status='new'")
    }
    for p in found:
        if p["message"] not in existing:
            db.log_alert("pc_health", p["message"], p["priority"], p)
            toast("B.H.A.I. PC health", p["message"])
    return {"snapshot": data, "problems": found}


def diagnose():
    """Collect diagnostics for the agent to explain (tier 1)."""
    data = snapshot()
    procs = sorted(
        (
            (p.info["name"], round(p.info["memory_percent"] or 0, 1))
            for p in psutil.process_iter(["name", "memory_percent"])
        ),
        key=lambda x: -x[1],
    )[:5]
    return {
        **data,
        "top_processes": procs,
        "problems": problems(data),
    }
