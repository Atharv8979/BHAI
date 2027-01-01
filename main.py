import os
import threading

import uvicorn
from apscheduler.schedulers.background import BackgroundScheduler

from bhai_server import app
from data import indexer, mail_sync
from learning import observer, profile_engine, recommender, reminder

jobs = BackgroundScheduler()
jobs.add_job(profile_engine.learn, "interval", minutes=10)
jobs.add_job(reminder.check_due, "interval", minutes=5)
jobs.add_job(indexer.index_all, "interval", minutes=30)
jobs.add_job(recommender.notify_best, "interval", hours=2)
# Mail is optional: set BHAI_MAIL_USER and BHAI_MAIL_PASS (an app password) to enable it.
if os.environ.get("BHAI_MAIL_USER"):
    jobs.add_job(
        mail_sync.sync,
        "interval",
        minutes=15,
        args=[os.environ["BHAI_MAIL_USER"], os.environ["BHAI_MAIL_PASS"]],
    )

if __name__ == "__main__":
    threading.Thread(target=observer.watch, daemon=True).start()
    threading.Thread(target=indexer.index_all, daemon=True).start()
    jobs.start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
