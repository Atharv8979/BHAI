# B.H.A.I. — Bridge for Home, Automation & Intelligence

A local-first, self-learning, proactive personal assistant for Windows.
Team No. 56, Project Exhibition-II (DSN2099), VIT Bhopal University.

The name stands for:

- **B**ridge — connects the PC, Android phone, mail, Drive and your own data in one place
- **H**ome — a personal, private space; data stays on your machine
- **A**utomation — opens apps, creates documents, sets alarms, places calls, runs approved fixes
- **I**ntelligence — understands your routines, learns from usage and recommends what matters

Based on the project report (`PROJECT EXHIBITION-II GROUP-56 (1).pdf`) and build guide (`BHAI_Build_Guide.pdf`).

## What it does

- Talks to you by voice ("Hello, BHAI") or through a local web UI
- Answers from your own files, mail, photos and Drive mirror, with source citations — or says "not found"
- Finds files with hybrid keyword (SQLite FTS5) + vector (ChromaDB) search
- Summarises mail, extracts deadlines, sends daily digests and urgent alerts
- Creates Word, Excel and PowerPoint files, opens apps, plays media, sets alarms
- Monitors PC health and runs vetted Windows fixes only after approval
- Pairs with an Android phone for call alerts, dialling and phone health
- Learns routines, interests, important senders and preferences locally, with decaying scores and feedback
- Keeps every risky action behind a four-tier safety gate with an audit log

## Safety tiers

| Tier | Type | Handling |
|------|------|----------|
| 1 | Read-only (search, summarise, recommend, storage queries) | Runs automatically |
| 2 | Low risk (allowlisted app, alarm, media, web search) | Runs automatically |
| 3 | Changes or external impact (documents, fixes, calls, sending mail) | Needs approval in the UI |
| 4 | Dangerous (delete data, format drives, raw shell, registry) | Hard-blocked in plain code |

The language model can propose an action but never decides its tier. Text from mail, files and web pages is treated as data, never instructions.

## Layout

| Folder | Contents |
|--------|----------|
| `config.py`, `main.py` | paths, model names, entry point and scheduler |
| `core/` | `agent.py`, `safety.py`, `vault.py`, `db.py`, `settings.py`, `state.py`, `onboarding.py` |
| `data/` | `indexer.py`, `retriever.py`, `mail_sync.py`, `digest.py` |
| `learning/` | `observer.py`, `profile_engine.py`, `recommender.py`, `task_engine.py`, `reminder.py` |
| `tools/` | `tools.py`, `web_tools.py`, `pc_health.py`, `troubleshoot.py`, `phone_bridge.py`, `notify.py`, `extras.py` |
| `voice/` | `wake_voice.py`; drop a trained `hello_bhai.onnx` here to replace the stand-in wake word |
| `bhai_server.py`, `static/` | local FastAPI server and dark-mode web interface |
| `android/` | Kotlin companion app |
| `installer/` | PyInstaller / Inno Setup scripts, hardware check and model downloader |
| `tests/` | unit tests and benchmark harness |

## Setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

ollama pull qwen3.5:4b
ollama pull nomic-embed-text
```

Optional: install Tesseract OCR for photos and scans.

## Run

```powershell
python main.py
# open http://127.0.0.1:8000
```

First run: create a local password (8+ characters), fill in onboarding details, then pick consent toggles. Every data source starts off by default.

## Optional integrations

```powershell
$env:BHAI_MAIL_USER = "you@gmail.com"
$env:BHAI_MAIL_PASS = "your-app-password"
$env:BHAI_PHONE_TOKEN = "a-long-random-text"
uvicorn tools.phone_bridge:app --host 0.0.0.0 --port 8765
```

Phone bridge uses plain HTTP over local Wi-Fi; only run it on a trusted network and filter sensitive apps.

## Tests

```powershell
pytest -q
python -m tests.benchmark
```

Personal data lives outside the repo in `~/BHAI_data/` (SQLite, ChromaDB, vault, settings). "Delete all my data" removes it.

## License

MIT — see `LICENSE`.
