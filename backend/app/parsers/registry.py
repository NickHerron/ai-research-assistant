from pathlib import Path

from app.parsers.base import ParseError, ParsedDocument
from app.parsers.pdf import parse_pdf
from app.parsers.text import parse_docx, parse_html, parse_plain

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".html": "text/html",
    ".htm": "text/html",
}


def validate_upload(filename: str, size: int, max_bytes: int) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise ParseError(f"Unsupported file type '{suffix or filename}'. Allowed: {allowed}.")
    if size <= 0:
        raise ParseError("The uploaded file is empty.")
    if size > max_bytes:
        raise ParseError(f"File exceeds the {max_bytes} byte upload limit.")
    return suffix


def parse_file(path: Path, filename: str) -> ParsedDocument:
    suffix = Path(filename).suffix.lower()
    title = Path(filename).stem.replace("_", " ").replace("-", " ").strip() or filename
    if suffix == ".pdf":
        return parse_pdf(path, title)
    if suffix in {".txt"}:
        return parse_plain(path, title, "text/plain")
    if suffix in {".md", ".markdown"}:
        return parse_plain(path, title, "text/markdown")
    if suffix == ".docx":
        return parse_docx(path, title)
    if suffix in {".html", ".htm"}:
        return parse_html(path, title)
    raise ParseError(f"Unsupported file type '{suffix}'.")
