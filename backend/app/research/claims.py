from __future__ import annotations

import re

from app.chunking import split_sentences
from app.db import get_conn, row_to_dict
from app.timeutil import utc_now

CLAIM_HINT = re.compile(
    r"\b(\d|percent|ppb|ntu|march|november|october|completed|delayed|measured|reported|supplied|issued)\b",
    re.IGNORECASE,
)


def _clean_claim_sentence(full_text: str, start: int, end: int, sentence: str) -> tuple[int, int, str]:
    if "\n" not in sentence:
        return start, end, sentence
    trailing = sentence.rsplit("\n", 1)[-1].strip()
    if not trailing:
        return start, end, sentence
    new_start = full_text.find(trailing, start)
    if new_start < 0:
        return start, end, sentence
    return new_start, new_start + len(trailing), trailing


def _looks_like_claim(sentence: str) -> bool:
    if len(sentence) < 28:
        return False
    if sentence.endswith("?"):
        return False
    lowered = sentence.lower()
    if sentence.startswith("#") or lowered.startswith("##"):
        return False
    if "fictional sample" in lowered or "official utility filing" in lowered:
        return False
    if "software demonstration" in lowered:
        return False
    return bool(CLAIM_HINT.search(sentence))


def _chunk_for_offset(chunks: list[dict], offset: int) -> dict | None:
    for chunk in chunks:
        if chunk["char_start"] <= offset < chunk["char_end"]:
            return chunk
    return chunks[-1] if chunks else None


def _page_for_offset(pages: list[dict], offset: int) -> int | None:
    for page in pages:
        if page["char_start"] <= offset < page["char_end"]:
            return page["page_number"]
    return pages[-1]["page_number"] if pages else None


def get_claim(claim_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT cl.*, d.title AS document_title, d.filename
            FROM claims cl
            LEFT JOIN documents d ON d.id = cl.document_id
            WHERE cl.id = ?
            """,
            (claim_id,),
        ).fetchone()
        if row is None:
            return None
        claim = row_to_dict(row) or {}
        evidence = conn.execute(
            """
            SELECT e.*, d.title AS document_title, d.filename
            FROM claim_evidence e
            JOIN documents d ON d.id = e.document_id
            WHERE e.claim_id = ?
            ORDER BY e.score DESC, e.id
            """,
            (claim_id,),
        ).fetchall()
        claim["evidence"] = [row_to_dict(item) for item in evidence]
        return claim


def list_claims(collection_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT cl.*, d.title AS document_title, d.filename
            FROM claims cl
            LEFT JOIN documents d ON d.id = cl.document_id
            WHERE cl.collection_id = ?
            ORDER BY cl.id
            """,
            (collection_id,),
        ).fetchall()
        claims = []
        seen: set[tuple] = set()
        for row in rows:
            claim = row_to_dict(row) or {}
            key = (claim["origin"], claim["document_id"], claim["text"])
            if key in seen:
                continue
            seen.add(key)
            evidence = conn.execute(
                """
                SELECT e.*, d.title AS document_title, d.filename
                FROM claim_evidence e
                JOIN documents d ON d.id = e.document_id
                WHERE e.claim_id = ?
                ORDER BY e.score DESC, e.id
                """,
                (claim["id"],),
            ).fetchall()
            claim["evidence"] = [row_to_dict(item) for item in evidence]
            claims.append(claim)
        return claims


def extract_collection_claims(collection_id: int) -> list[dict]:
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM claims WHERE collection_id = ? AND origin = 'extracted'",
            (collection_id,),
        )
        documents = conn.execute(
            "SELECT id, title FROM documents WHERE collection_id = ? AND has_text_layer = 1",
            (collection_id,),
        ).fetchall()
        for document in documents:
            pages = [
                row_to_dict(row) or {}
                for row in conn.execute(
                    """
                    SELECT page_number, text, char_start, char_end
                    FROM document_pages WHERE document_id = ? ORDER BY page_number
                    """,
                    (document["id"],),
                ).fetchall()
            ]
            chunks = [
                row_to_dict(row) or {}
                for row in conn.execute(
                    "SELECT id, text, char_start, char_end, page_number FROM chunks WHERE document_id = ?",
                    (document["id"],),
                ).fetchall()
            ]
            full_text = ""
            for index, page in enumerate(pages):
                if index:
                    full_text += "\n\n"
                full_text += page["text"]
            seen_sentences: set[str] = set()
            for start, end, sentence in split_sentences(full_text):
                start, end, sentence = _clean_claim_sentence(full_text, start, end, sentence)
                if not _looks_like_claim(sentence):
                    continue
                key = sentence.lower()
                if key in seen_sentences:
                    continue
                seen_sentences.add(key)
                chunk = _chunk_for_offset(chunks, start)
                page_number = _page_for_offset(pages, start)
                cursor = conn.execute(
                    """
                    INSERT INTO claims (
                        collection_id, document_id, chunk_id, text, label, origin,
                        char_start, char_end, page_number, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        collection_id,
                        document["id"],
                        chunk["id"] if chunk else None,
                        sentence,
                        "source-supported",
                        "extracted",
                        start,
                        end,
                        page_number,
                        utc_now(),
                    ),
                )
                claim_id = int(cursor.lastrowid)
                conn.execute(
                    """
                    INSERT INTO claim_evidence (
                        claim_id, document_id, chunk_id, passage, char_start, char_end,
                        page_number, score, relation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        claim_id,
                        document["id"],
                        chunk["id"] if chunk else None,
                        sentence,
                        start,
                        end,
                        page_number,
                        1.0,
                        "source-span",
                    ),
                )
    return list_claims(collection_id)
