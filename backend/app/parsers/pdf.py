from pathlib import Path

import pymupdf

from app.parsers.base import ParseError, ParsedDocument, ParsedPage, assemble_pages


def parse_pdf(path: Path, title: str) -> ParsedDocument:
    try:
        document = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001 - parser boundary
        raise ParseError(f"Could not open PDF: {exc}") from exc

    try:
        pages: list[ParsedPage] = []
        extracted_chars = 0
        for index, page in enumerate(document, start=1):
            text = page.get_text("text") or ""
            extracted_chars += len(text.strip())
            pages.append(ParsedPage(page_number=index, text=text.strip()))
        if not pages:
            raise ParseError("PDF contains no pages.")
        full_text, _ = assemble_pages(pages)
        has_text = extracted_chars > 0
        warning = None
        if not has_text:
            warning = (
                "This PDF has no extractable text layer. Scanned pages need local OCR, "
                "which is not included. The file was stored, but it cannot be searched "
                "or cited until a text layer is available."
            )
        return ParsedDocument(
            title=title,
            pages=pages,
            full_text=full_text,
            has_text_layer=has_text,
            warning=warning,
            media_type="application/pdf",
        )
    finally:
        document.close()
