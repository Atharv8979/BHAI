from pathlib import Path

BASE = Path.home() / "BHAI_data"  # personal data, outside the code folder
BASE.mkdir(exist_ok=True)
DB_PATH = BASE / "bhai.db"
CHROMA_PATH = str(BASE / "chroma")
CHAT_MODEL = "qwen3.5:4b"
EMBED_MODEL = "nomic-embed-text"
WATCH_FOLDERS = [Path.home() / "Documents"]
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe"}
EXCLUDE_TITLES = [
    "bank",
    "password",
    "incognito",
    "inprivate",
    "private browsing",
    "health",
    "upi",
    "netbanking",
]
HALF_LIFE_DAYS = 14
QUIET_HOURS = (23, 7)  # no low-priority alerts between these
DAILY_CAP = 5
FEEDS = ["https://hnrss.org/frontpage"]  # used only if WEB_ENABLED
WEB_ENABLED = False
OBSERVE = False  # consent: the user must switch this on
