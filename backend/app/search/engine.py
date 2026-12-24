from __future__ import annotations

import html
import re

from app.db import get_conn, row_to_dict
from app.search.embeddings import blob_to_vector, cosine, embed_missing_chunks, encode_query

TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.\-]*")


def highlight_passage(text: str, query: str) -> str:
    escaped = html.escape(text)
    terms = [term for term in TOKEN.findall(query) if len(term) > 1]
    if not terms:
        return escaped
    pattern = re.compile("|".join(re.escape(html.escape(term)) for term in terms), re.IGNORECASE)
    return pattern.sub(lambda match: f"<mark>{match.group(0)}</mark>", escaped)


def _chunk_payload(row, score: float, path: str, query: str) -> dict:
    payload = row_to_dict(row) or {}
    return {
        "chunk_id": payload["id"],
        "document_id": payload["document_id"],
        "document_title": payload["document_title"],
        "filename": payload["filename"],
        "page_number": payload["page_number"],
        "char_start": payload["char_start"],
        "char_end": payload["char_end"],
        "text": payload["text"],
        "highlighted": highlight_passage(payload["text"], query),
        "score": round(float(score), 4),
        "path": path,
    }


def _base_query(collection_id: int | None) -> tuple[str, list]:
    sql = """
        SELECT c.*, d.title AS document_title, d.filename
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
    """
    params: list = []
    if collection_id is not None:
        sql += " WHERE c.collection_id = ?"
        params.append(collection_id)
    return sql, params


def lexical_search(query: str, collection_id: int | None, limit: int) -> list[dict]:
    match = " ".join(TOKEN.findall(query))
    if not match:
        return []
    sql = """
        SELECT c.*, d.title AS document_title, d.filename,
               bm25(chunks_fts) AS rank
        FROM chunks_fts
        JOIN chunks c ON c.id = chunks_fts.rowid
        JOIN documents d ON d.id = c.document_id
        WHERE chunks_fts MATCH ?
    """
    params: list = [match]
    if collection_id is not None:
        sql += " AND c.collection_id = ?"
        params.append(collection_id)
    sql += " ORDER BY rank LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        try:
            rows = conn.execute(sql, params).fetchall()
        except Exception:
            return []
    hits = []
    for row in rows:
        score = 1.0 / (1.0 + abs(float(row["rank"])))
        hits.append(_chunk_payload(row, score, "lexical", query))
    return hits


def embedding_search(query: str, collection_id: int | None, limit: int) -> list[dict]:
    embed_missing_chunks(collection_id)
    query_vector = encode_query(query)
    sql, params = _base_query(collection_id)
    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
    scored = []
    for row in rows:
        if row["embedding"] is None:
            continue
        score = cosine(query_vector, blob_to_vector(row["embedding"]))
        scored.append((score, row))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [_chunk_payload(row, score, "embedding", query) for score, row in scored[:limit]]


def hybrid_search(query: str, collection_id: int | None, limit: int) -> list[dict]:
    lexical = lexical_search(query, collection_id, limit * 2)
    embedding = embedding_search(query, collection_id, limit * 2)
    fused: dict[int, dict] = {}
    for rank, hit in enumerate(lexical, start=1):
        fused[hit["chunk_id"]] = {**hit, "score": 1.0 / (60 + rank), "path": "hybrid"}
    for rank, hit in enumerate(embedding, start=1):
        current = fused.get(hit["chunk_id"])
        addition = 1.0 / (60 + rank)
        if current:
            current["score"] = round(current["score"] + addition, 4)
        else:
            fused[hit["chunk_id"]] = {**hit, "score": addition, "path": "hybrid"}
    ranked = sorted(fused.values(), key=lambda item: item["score"], reverse=True)
    return ranked[:limit]


def search_collection(query: str, collection_id: int | None, mode: str, limit: int) -> dict:
    cleaned = query.strip()
    if mode == "lexical":
        hits = lexical_search(cleaned, collection_id, limit)
    elif mode == "embedding":
        hits = embedding_search(cleaned, collection_id, limit)
    else:
        hits = hybrid_search(cleaned, collection_id, limit)
        mode = "hybrid"
    return {"query": cleaned, "mode": mode, "hits": hits}
