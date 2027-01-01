from pathlib import Path

import chromadb
import ollama
from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from config import CHROMA_PATH, EMBED_MODEL, WATCH_FOLDERS
from core import db

col = chromadb.PersistentClient(path=CHROMA_PATH).get_or_create_collection("docs")
TYPES = {".txt", ".md", ".py", ".pdf", ".docx", ".xlsx"}


def read(path):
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
    return path.read_text(errors="ignore")


def chunks(text, size=1000, overlap=150):
    step = max(1, size - overlap)
    return [text[i : i + size] for i in range(0, len(text), step)] or [""]


def index_file(path):
    path = Path(path)
    if path.suffix.lower() not in TYPES or path.name.startswith("~$"):
        return False
    mtime = path.stat().st_mtime
    old = db.run("SELECT modified FROM files_index WHERE path=?", (str(path),))
    if old and old[0][0] == mtime:
        return False
    parts = chunks(f"{path.name}\n{read(path)}")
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
    db.run("DELETE FROM chunks WHERE path=?", (str(path),))
    for p in parts:
        db.run("INSERT INTO chunks VALUES(?,?)", (str(path), p))
    db.run("INSERT OR REPLACE INTO files_index VALUES(?,?)", (str(path), mtime))
    return True


def index_all():
    count = 0
    for folder in WATCH_FOLDERS:
        folder = Path(folder)
        if not folder.exists():
            continue
        for p in folder.rglob("*"):
            try:
                if p.is_file() and p.stat().st_size < 20_000_000:
                    count += index_file(p)
            except Exception as e:
                print("skipped", p, e)
    return count


if __name__ == "__main__":
    print("indexed", index_all(), "files")
