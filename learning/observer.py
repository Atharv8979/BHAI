import time

from config import EXCLUDE_TITLES, OBSERVE
from core import db


def active_window():
    import psutil
    import win32gui
    import win32process

    hwnd = win32gui.GetForegroundWindow()
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    return psutil.Process(pid).name(), win32gui.GetWindowText(hwnd)


def allowed(title):
    return not any(word in title.lower() for word in EXCLUDE_TITLES)


def save(app, title, seconds):
    if allowed(title) and seconds >= 3:
        db.log_event("window", app, title, seconds)


def watch(interval=5):
    if not OBSERVE:
        print("Observation is off. Set OBSERVE = True in config.py to consent.")
        return
    last, start = None, time.time()
    while True:
        try:
            now = active_window()
        except Exception:
            now = None
        if now != last:
            if last:
                save(*last, time.time() - start)
            last, start = now, time.time()
        time.sleep(interval)


if __name__ == "__main__":
    watch()
