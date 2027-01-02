import os
import threading

import uvicorn
from apscheduler.schedulers.background import BackgroundScheduler

from bhai_server import app
from core import onboarding, settings
from data import digest, indexer, mail_sync
from learning import observer, profile_engine, recommender, reminder
from tools import pc_health

jobs = BackgroundScheduler()
jobs.add_job(profile_engine.learn, "interval", minutes=10)
jobs.add_job(reminder.check_due, "interval", minutes=5)
jobs.add_job(indexer.index_all, "interval", minutes=30)
jobs.add_job(recommender.notify_best, "interval", hours=2)
jobs.add_job(pc_health.check, "interval", minutes=15)
jobs.add_job(digest.summarize, "cron", hour=8, minute=0, args=[24, False])
jobs.add_job(digest.summarize, "cron", hour=19, minute=0, args=[12, False])
# Mail is optional: set BHAI_MAIL_USER and BHAI_MAIL_PASS (an app password) to enable it.
if os.environ.get("BHAI_MAIL_USER"):
    jobs.add_job(
        mail_sync.sync,
        "interval",
        minutes=15,
        args=[os.environ["BHAI_MAIL_USER"], os.environ.get("BHAI_MAIL_PASS", "")],
    )

if __name__ == "__main__":
    settings.BASE.mkdir(parents=True, exist_ok=True)
    # names first, then content while idle (report 9.3)
    threading.Thread(target=indexer.index_names_only, daemon=True).start()
    threading.Thread(target=observer.watch, daemon=True).start()
    threading.Thread(target=observer.watch_files, daemon=True).start()
    jobs.start()
    print("model tier:", onboarding.detect_model_tier())
    uvicorn.run(app, host="127.0.0.1", port=8000)
