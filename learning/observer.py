import ctypes
import time

from config import EXCLUDE_TITLES, OBSERVE
from core import db, settings

paused = False


def active_window():
    import psutil
    import win32gui
    import win32process

    hwnd = win32gui.GetForegroundWindow()
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    return psutil.Process(pid).name(), win32gui.GetWindowText(hwnd)


def excluded():
    return list(dict.fromkeys(EXCLUDE_TITLES + settings.get("excluded_titles", [])))


def allowed(title):
    return not any(word in str(title).lower() for word in excluded())


def idle_seconds():
    try:
        import win32api

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_ulong)]

        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(info)
        win32api.GetLastInputInfo(ctypes.byref(info))
        return (win32api.GetTickCount() - info.dwTime) / 1000
    except Exception:
        return 0


def save(app, title, seconds):
    if allowed(title) and seconds >= 3:
        db.log_event("window", app, title, seconds)


def enabled():
    return bool(settings.get("observe", OBSERVE)) and not paused


def watch(interval=5, idle_limit=300):
    if not enabled():
        print("Observation is off. Turn it on in Settings (consent required).")
        return
    last, start = None, time.time()
    idle_logged = False
    while True:
        if paused or not settings.get("observe", OBSERVE):
            time.sleep(interval)
            continue
        try:
            now = active_window()
        except Exception:
            now = None
        if now != last:
            if last:
                save(*last, time.time() - start)
            last, start = now, time.time()
        secs = idle_seconds()
        if secs > idle_limit and not idle_logged:
            db.log_event("idle", "idle", "", round(secs))
            idle_logged = True
        elif secs < 30:
            idle_logged = False
        time.sleep(interval)


def watch_files(interval=2):
    """Optional file event logger for chosen folders (off unless observing)."""
    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer as WDObserver
    except Exception:
        return

    class Handler(FileSystemEventHandler):
        def on_modified(self, event):
            if not event.is_directory and enabled():
                p = event.src_path
                if allowed(p):
                    db.log_event(
                        "file", p, "", meta={"ext": p.rsplit(".", 1)[-1].lower()}
                    )

    obs = WDObserver()
    for folder in settings.get("watch_folders", []):
        try:
            obs.schedule(Handler(), folder, recursive=True)
        except Exception:
            continue
    if obs.emitters:
        obs.start()
        while True:
            time.sleep(interval)


if __name__ == "__main__":
    watch()
