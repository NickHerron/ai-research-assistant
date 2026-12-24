from __future__ import annotations

import re
from dataclasses import dataclass

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])")


@dataclass
class TextChunk:
    chunk_index: int
    text: str
    char_start: int
    char_end: int
    page_number: int | None


def page_for_offset(page_spans: list[tuple[int, int, int]], offset: int) -> int | None:
    for page_number, start, end in page_spans:
        if start <= offset < end or (offset == end and end == page_spans[-1][2]):
            return page_number
    return page_spans[-1][0] if page_spans else None


def split_sentences(text: str) -> list[tuple[int, int, str]]:
    spans: list[tuple[int, int, str]] = []
    if not text.strip():
        return spans
    cursor = 0
    for block in re.split(r"\n{2,}", text):
        block_start = text.find(block, cursor)
        if block_start < 0:
            block_start = cursor
        pieces = SENTENCE_SPLIT.split(block)
        local = 0
        for piece in pieces:
            piece_start = block.find(piece, local)
            if piece_start < 0:
                piece_start = local
            abs_start = block_start + piece_start
            abs_end = abs_start + len(piece)
            stripped = piece.strip()
            if stripped:
                lead = len(piece) - len(piece.lstrip())
                trail = len(piece) - len(piece.rstrip())
                spans.append((abs_start + lead, abs_end - trail, stripped))
            local = piece_start + len(piece)
        cursor = block_start + len(block)
    return spans


def chunk_text(
    full_text: str,
    page_spans: list[tuple[int, int, int]],
    target_chars: int = 700,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    sentences = split_sentences(full_text)
    if not sentences:
        if full_text.strip():
            return [
                TextChunk(
                    chunk_index=0,
                    text=full_text.strip(),
                    char_start=0,
                    char_end=len(full_text),
                    page_number=page_for_offset(page_spans, 0),
                )
            ]
        return []

    chunks: list[TextChunk] = []
    current: list[tuple[int, int, str]] = []
    current_len = 0

    def emit() -> None:
        if not current:
            return
        start = current[0][0]
        end = current[-1][1]
        text = full_text[start:end].strip()
        if not text:
            return
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                text=text,
                char_start=start,
                char_end=end,
                page_number=page_for_offset(page_spans, start),
            )
        )

    for sentence in sentences:
        sentence_len = sentence[1] - sentence[0]
        if current and current_len + sentence_len > target_chars:
            emit()
            if overlap_chars and current:
                kept: list[tuple[int, int, str]] = []
                kept_len = 0
                for item in reversed(current):
                    kept.append(item)
                    kept_len += item[1] - item[0]
                    if kept_len >= overlap_chars:
                        break
                current = list(reversed(kept))
                current_len = sum(item[1] - item[0] for item in current)
            else:
                current = []
                current_len = 0
        current.append(sentence)
        current_len += sentence_len
    emit()
    return chunks
