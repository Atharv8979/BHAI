"""Keep test data out of the real ~/BHAI_data folder."""

import shutil
import tempfile
from pathlib import Path

import config

TEST_BASE = Path(tempfile.gettempdir()) / "bhai_test_data"
if TEST_BASE.exists():
    shutil.rmtree(TEST_BASE, ignore_errors=True)
TEST_BASE.mkdir(parents=True, exist_ok=True)
config.BASE = TEST_BASE
config.DB_PATH = TEST_BASE / "bhai.db"
config.CHROMA_PATH = str(TEST_BASE / "chroma")

# modules that capture paths at import time
from core import settings, vault  # noqa: E402

settings.SETTINGS_PATH = TEST_BASE / "settings.json"
vault.FILE = TEST_BASE / "vault.json"
