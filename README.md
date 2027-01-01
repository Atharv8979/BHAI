# B.H.A.I. (Bharat Helper AI)

Starter implementation based on **Team No. 56, Project Exhibition-II (DSN2099), VIT Bhopal** build guide (`BHAI_Build_Guide.pdf`).

## What this is

A local-first personal assistant for Windows that can:
- Chat via a local web UI (FastAPI)
- Search/index your files (ChromaDB + FTS5)
- Run tools behind a plain-code safety gate (tiers 1-4)
- Learn local usage preferences (decaying scores) and suggest tasks/articles
- Optionally sync Gmail (IMAP, app password) and extract tasks
- Optional voice wake-word flow and Android notification bridge (starter code)

> Starter status: core logic is scaffolded from the guide. Real-model/Windows/voice/mail/Android/installer flows still need testing on a Windows machine with dependencies installed.

## Project structure

- `core/` — DB, vault/login, safety gate, agent loop
- `data/` — file indexing, retrieval, mail sync
- `learning/` — observer, profile engine, recommender, reminders
- `tools/` — tool implementations, notify, troubleshoot, phone bridge
- `voice/` — wake-word + STT voice loop (starter)
- `static/` — web UI
- `android/` — notification listener starter
- `installer/` — PyInstaller/Inno Setup scripts
- `tests/` — core tests from the guide

## Setup (Windows, per guide)

1. Install **Python 3.11 (64-bit)** and add to PATH.
2. Install **Git**, **VS Code**, and **Ollama**.
3. Pull models:
   ```powershell
   ollama pull qwen3.5:4b
   ollama pull nomic-embed-text
   ```
4. Create venv and install deps:
   ```powershell
   py -3.11 -m venv .venv
   .venv\Scripts\activate
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. (Optional) Install Tesseract OCR for image text reading.

## Run

```powershell
python main.py
# open http://127.0.0.1:8000
```

On first login, enter a password (min 8 chars) to create the local vault.

## Tests

```powershell
pytest -q
```

## Safety model

The safety gate is enforced in plain code (`core/safety.py`):
- **Tier 1**: read-only/safe actions (runs immediately)
- **Tier 2**: allowed low-risk actions
- **Tier 3**: requires explicit user approval in UI
- **Tier 4 / unknown**: blocked

## Configuration

Edit `config.py`:
- `WATCH_FOLDERS` — folders to index
- `APPS` — allowlisted apps for `open_app`
- `OBSERVE` — set `True` only with user consent (window observation)
- `WEB_ENABLED` — enables web search/youtube tools
- `CHAT_MODEL` / `EMBED_MODEL` — Ollama model names

Personal data is stored outside the repo at `~/BHAI_data/` (DB, vault, Chroma index).

## Optional integrations

### Gmail task extraction
Set env vars before running (use a Google app password):
```powershell
$env:BHAI_MAIL_USER="you@gmail.com"
$env:BHAI_MAIL_PASS="your-app-password"
python main.py
```

### Android phone bridge
```powershell
$env:BHAI_PHONE_TOKEN="a-long-random-text"
uvicorn tools.phone_bridge:app --host 0.0.0.0 --port 8765
```
Use only on trusted Wi-Fi (HTTP starter; no TLS yet).

## Next work (from guide Part 9)

- Onboarding + consent/settings UI (persist to settings.json)
- “Delete all data” action
- Google Drive / photos / audio / PowerPoint support
- Phone call/health features
- Daily digest
- Better installer/tray/autostart/model bootstrap
