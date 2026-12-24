from dataclasses import dataclass, field


class ParseError(ValueError):
    """Raised when a document cannot be parsed."""


@dataclass
class ParsedPage:
    page_number: int
    text: str


@dataclass
class ParsedDocument:
    title: str
    pages: list[ParsedPage]
    full_text: str
    has_text_layer: bool
    warning: str | None = None
    media_type: str = "text/plain"
    extra: dict = field(default_factory=dict)


def assemble_pages(pages: list[ParsedPage]) -> tuple[str, list[tuple[int, int, int, str]]]:
    """Join page texts and return (full_text, [(page, start, end, text), ...])."""
    parts: list[str] = []
    spans: list[tuple[int, int, int, str]] = []
    cursor = 0
    for index, page in enumerate(pages):
        text = page.text.replace("\r\n", "\n").replace("\r", "\n")
        if index:
            parts.append("\n\n")
            cursor += 2
        start = cursor
        parts.append(text)
        cursor += len(text)
        spans.append((page.page_number, start, cursor, text))
    return "".join(parts), spans
