import webbrowser
from urllib.parse import quote_plus

from config import BASE, WEB_ENABLED


def _new_path(name, ext):
    safe = "".join(c for c in name if c.isalnum() or c in " _-") or "file"
    return BASE / f"{safe}{ext}"


def web_search(query: str):
    """Open a Google search in the browser."""
    if not WEB_ENABLED:
        return "Web tools are switched off."
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
    return "Opened search."


def youtube(query: str):
    """Open a YouTube search for songs or videos."""
    if not WEB_ENABLED:
        return "Web tools are switched off."
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(query))
    return "Opened YouTube."


def create_word(filename: str, text: str):
    """Create a Word document."""
    from docx import Document

    path = _new_path(filename, ".docx")
    if path.exists():
        return "That file already exists."
    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)
    doc.save(path)
    return f"Saved {path}"


def read_image(path: str):
    """Read the text in a photo with Tesseract OCR."""
    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(path))[:2000] or "no text found"
