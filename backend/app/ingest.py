from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from app.chunking import chunk_text
from app.config import settings
from app.db import get_conn, row_to_dict
from app.parsers import ParseError, parse_file, validate_upload
from app.parsers.base import assemble_pages
from app.search.embeddings import embed_missing_chunks
from app.timeutil import utc_now


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def ingest_document(collection_id: int, filename: str, source_path: Path) -> dict:
    size = source_path.stat().st_size
    validate_upload(filename, size, settings.max_upload_bytes)

    with get_conn() as conn:
        collection = conn.execute(
            "SELECT id FROM collections WHERE id = ?", (collection_id,)
        ).fetchone()
        if collection is None:
            raise ParseError("Collection not found.")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    digest = _sha256(source_path)
    stored_name = f"{digest[:16]}_{Path(filename).name}"
    stored_path = settings.upload_dir / stored_name
    if source_path.resolve() != stored_path.resolve():
        shutil.copy2(source_path, stored_path)

    parsed = parse_file(stored_path, filename)
    full_text, page_spans_raw = assemble_pages(parsed.pages)
    page_spans = [(page, start, end) for page, start, end, _ in page_spans_raw]
    chunks = chunk_text(full_text, page_spans) if parsed.has_text_layer else []
    status = "parsed" if parsed.has_text_layer else "no_text_layer"

    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO documents (
                collection_id, filename, stored_path, media_type, title, sha256,
                page_count, char_count, parse_status, parse_warning, has_text_layer, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                collection_id,
                Path(filename).name,
                str(stored_path),
                parsed.media_type,
                parsed.title,
                digest,
                len(parsed.pages),
                len(full_text),
                status,
                parsed.warning,
                1 if parsed.has_text_layer else 0,
                utc_now(),
            ),
        )
        document_id = int(cursor.lastrowid)
        for page, start, end, text in page_spans_raw:
            conn.execute(
                """
                INSERT INTO document_pages (document_id, page_number, text, char_start, char_end)
                VALUES (?, ?, ?, ?, ?)
                """,
                (document_id, page, text, start, end),
            )
        for chunk in chunks:
            conn.execute(
                """
                INSERT INTO chunks (
                    document_id, collection_id, page_number, chunk_index, text, char_start, char_end
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    collection_id,
                    chunk.page_number,
                    chunk.chunk_index,
                    chunk.text,
                    chunk.char_start,
                    chunk.char_end,
                ),
            )
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
        payload = row_to_dict(row) or {}
    if chunks:
        embed_missing_chunks(collection_id)
    return payload
