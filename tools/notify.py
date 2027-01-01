def toast(title, msg):
    try:
        from winotify import Notification

        Notification(app_id="BHAI", title=title, msg=msg).show()
    except Exception:
        print(f"[{title}] {msg}")
