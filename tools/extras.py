import config
from tools.web_tools import enabled, web_search, youtube


def _new_path(name, ext):
    safe = "".join(c for c in str(name) if c.isalnum() or c in " _-").strip() or "file"
    return config.BASE / f"{safe}{ext}"


def create_word(filename: str, text: str):
    """Create a Word document."""
    from docx import Document

    path = _new_path(filename, ".docx")
    if path.exists():
        return "That file already exists."
    doc = Document()
    for line in (text or "").split("\n"):
        doc.add_paragraph(line)
    doc.save(path)
    return f"Saved {path}"


def read_image(path: str):
    """Read the text in a photo with Tesseract OCR."""
    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(path))[:2000] or "no text found"
