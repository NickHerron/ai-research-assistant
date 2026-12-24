from html.parser import HTMLParser
from pathlib import Path

from docx import Document

from app.parsers.base import ParseError, ParsedDocument, ParsedPage, assemble_pages


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ParseError("Could not decode text file.")


def parse_plain(path: Path, title: str, media_type: str) -> ParsedDocument:
    text = _read_text(path).replace("\r\n", "\n").replace("\r", "\n").strip()
    pages = [ParsedPage(page_number=1, text=text)]
    full_text, _ = assemble_pages(pages)
    warning = None if text else "The file contained no readable text."
    return ParsedDocument(
        title=title,
        pages=pages,
        full_text=full_text,
        has_text_layer=bool(text),
        warning=warning,
        media_type=media_type,
    )


def parse_docx(path: Path, title: str) -> ParsedDocument:
    try:
        document = Document(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ParseError(f"Could not open DOCX: {exc}") from exc
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    text = "\n\n".join(paragraphs)
    pages = [ParsedPage(page_number=1, text=text)]
    full_text, _ = assemble_pages(pages)
    warning = None if text else "The DOCX file contained no readable paragraphs."
    return ParsedDocument(
        title=title,
        pages=pages,
        full_text=full_text,
        has_text_layer=bool(text),
        warning=warning,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in {"script", "style"}:
            self._skip += 1
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
        if tag in {"p", "div", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def parse_html(path: Path, title: str) -> ParsedDocument:
    parser = _HTMLTextExtractor()
    parser.feed(_read_text(path))
    text = "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
    pages = [ParsedPage(page_number=1, text=text)]
    full_text, _ = assemble_pages(pages)
    warning = None if text else "The HTML file contained no readable text."
    return ParsedDocument(
        title=title,
        pages=pages,
        full_text=full_text,
        has_text_layer=bool(text),
        warning=warning,
        media_type="text/html",
    )
