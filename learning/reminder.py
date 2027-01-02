import time

from core import db
from learning import task_engine
from tools.notify import toast


def extract_task(mail_id, subject, body, sender=""):
    return task_engine.extract_task(mail_id, subject, body, sender)


def check_due(lead_hours=24):
    """Alert once when due soon, and once more if missed."""
    for tid, title, due, reminded in db.run(
        "SELECT id,title,due_ts,reminded FROM tasks WHERE status='open'"
    ):
        stage = 2 if time.time() > due else 1 if due - time.time() < lead_hours * 3600 else 0
        if stage > reminded:
            toast("Missed task" if stage == 2 else "Deadline soon", title)
            db.log_alert(
                "deadline",
                title,
                "high",
                {"task_id": tid, "stage": "missed" if stage == 2 else "soon"},
            )
            db.run("UPDATE tasks SET reminded=? WHERE id=?", (stage, tid))
