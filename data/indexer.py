from pathlib import Path

import ollama
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from config import CHROMA_PATH, EMBED_MODEL, WATCH_FOLDERS
from core import db, settings

try:
    import chromadb

    col = chromadb.PersistentClient(path=CHROMA_PATH).get_or_create_collection("docs")
except Exception as exc:  # e.g. gRPC DLL blocked on a managed Windows PC
    print("vector index unavailable, falling back to keyword search:", exc)
    col = None

TYPES = {".txt", ".md", ".py", ".pdf", ".docx", ".xlsx", ".pptx", ".jpg", ".jpeg", ".png"}
AUDIO = {".mp3", ".flac", ".wav", ".m4a", ".ogg"}
SKIP_DIRS = {"~$", ".git", "__pycache__", ".venv", "node_modules"}


def read(path):
    """Return indexable text for one file. Photos use OCR, audio reads tags."""
    path = Path(path)
    s = path.suffix.lower()
    if s == ".pdf":
        return "\n".join(p.extract_text() or "" for p in PdfReader(path).pages)
    if s == ".docx":
        return "\n".join(p.text for p in Document(path).paragraphs)
    if s == ".xlsx":
        wb = load_workbook(path, read_only=True, data_only=True)
        return "\n".join(
            " ".join(str(c) for c in row if c is not None)
            for ws in wb
            for row in ws.iter_rows(values_only=True)
        )
    if s == ".pptx":
        from pptx import Presentation

        prs = Presentation(path)
        out = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    out.append(shape.text_frame.text)
        return "\n".join(out)
    if s in {".jpg", ".jpeg", ".png"}:
        import pytesseract
        from PIL import Image

        return pytesseract.image_to_string(Image.open(path)) or ""
    if s in AUDIO:
        try:
            from mutagen import File as MutagenFile

            audio = MutagenFile(path, easy=True)
            if not audio:
                return ""
            tags = []
            for key in ("title", "artist", "album", "genre", "language"):
                val = audio.get(key)
                if val:
                    tags.append(f"{key}: {','.join(val) if isinstance(val, list) else val}")
            return "\n".join(tags)
        except Exception:
            return ""
    return path.read_text(errors="ignore")


def chunks(text, size=1000, overlap=150):
    step = max(1, size - overlap)
    return [text[i : i + size] for i in range(0, len(text), step)] or [""]


def _save_meta(path, mtime, indexed=False):
    st = path.stat()
    db.run(
        "INSERT OR REPLACE INTO files_index(path,modified,name,ext,size,modified_ts,indexed_ts)"
        " VALUES(?,?,?,?,?,?,?)",
        (
            str(path),
            mtime,
            path.name,
            path.suffix.lower(),
            st.st_size,
            mtime,
            mtime if indexed else None,
        ),
    )


def index_names_only():
    """Fast first pass: file names and metadata, before reading contents."""
    count = 0
    for path in _iter_files():
        try:
            mtime = path.stat().st_mtime
            old = db.run("SELECT modified FROM files_index WHERE path=?", (str(path),))
            if not old or old[0][0] != mtime:
                _save_meta(path, mtime, indexed=False)
                count += 1
        except Exception:
            continue
    return count


def index_file(path, names_only=False):
    path = Path(path)
    s = path.suffix.lower()
    if path.name.startswith("~$") or any(part in SKIP_DIRS for part in path.parts):
        return False
    if s not in TYPES and s not in AUDIO:
        return False
    mtime = path.stat().st_mtime
    old = db.run("SELECT modified,indexed_ts FROM files_index WHERE path=?", (str(path),))
    if old and old[0][0] == mtime and old[0][1]:
        return False
    if names_only:
        _save_meta(path, mtime, indexed=False)
        return True

    try:
        content = read(path)
    except Exception as e:
        print("read failed", path, e)
        _save_meta(path, mtime, indexed=False)
        return False

    parts = chunks(f"{path.name}\n{content}")
    if col is not None:
        try:
            vectors = ollama.embed(
                model=EMBED_MODEL, input=["search_document: " + p for p in parts]
            )["embeddings"]
            col.delete(where={"path": str(path)})
            col.add(
                ids=[f"{path}#{i}" for i in range(len(parts))],
                documents=parts,
                embeddings=vectors,
                metadatas=[{"path": str(path)}] * len(parts),
            )
        except Exception as e:
            print("vector index failed", path, e)
    db.run("DELETE FROM chunks WHERE path=?", (str(path),))
    for p in parts:
        db.run("INSERT INTO chunks VALUES(?,?)", (str(path), p))
    _save_meta(path, mtime, indexed=True)
    return True


def _iter_files():
    folders = list(WATCH_FOLDERS) + [
        Path(f) for f in settings.get("watch_folders", []) if f
    ]
    for folder in folders:
        folder = Path(folder)
        if not folder.exists():
            continue
        for p in folder.rglob("*"):
            try:
                if p.is_file() and p.stat().st_size < 20_000_000:
                    yield p
            except Exception:
                continue


def index_all(names_only=False):
    count = 0
    for p in _iter_files():
        try:
            count += index_file(p, names_only=names_only)
        except Exception as e:
            print("skipped", p, e)
    return count


if __name__ == "__main__":
    print("indexed", index_all(), "files")
