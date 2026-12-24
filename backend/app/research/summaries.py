from __future__ import annotations

from app.chunking import split_sentences
from app.db import get_conn, row_to_dict
from app.research.labeling import LABEL_UNSUPPORTED, store_checked_claim, tokens
from app.search.engine import search_collection
from app.timeutil import utc_now


def _rank_sentences(query: str, hits: list[dict]) -> list[dict]:
    query_tokens = tokens(query)
    ranked = []
    seen: set[str] = set()
    for hit in hits:
        for start, end, sentence in split_sentences(hit["text"]):
            key = sentence.lower()
            if key in seen or sentence.startswith("#") or "fictional sample" in key:
                continue
            seen.add(key)
            overlap = len(query_tokens & tokens(sentence)) / max(len(query_tokens), 1)
            ranked.append(
                {
                    "text": sentence,
                    "score": overlap + float(hit["score"]),
                    "hit": hit,
                    "local_start": start,
                    "local_end": end,
                }
            )
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked


def build_extractive_summary(collection_id: int, query: str, limit: int = 6) -> dict:
    retrieved = search_collection(query, collection_id, "hybrid", 8)
    ranked = _rank_sentences(query, retrieved["hits"])
    query_tokens = tokens(query)
    selected = [
        item for item in ranked if query_tokens & tokens(item["text"])
    ][:limit]

    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT INTO summaries (collection_id, query, mode, created_at) VALUES (?, ?, ?, ?)",
            (collection_id, query, "extractive", utc_now()),
        )
        summary_id = int(cursor.lastrowid)

    items = []
    if not selected:
        claim = store_checked_claim(
            collection_id,
            f"No supporting passage was retrieved for: {query}",
            origin="extractive-summary",
        )
        # Keep the unsupported statement visible as unsupported. Do not rewrite it.
        claim_text = f"No supporting passage was retrieved for: {query}"
        with get_conn() as conn:
            conn.execute(
                "UPDATE claims SET text = ?, label = ? WHERE id = ?",
                (claim_text, LABEL_UNSUPPORTED, claim["id"]),
            )
            conn.execute(
                """
                INSERT INTO summary_items (summary_id, position, text, label, claim_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (summary_id, 0, claim_text, LABEL_UNSUPPORTED, claim["id"]),
            )
        items.append(
            {
                "position": 0,
                "text": claim_text,
                "label": LABEL_UNSUPPORTED,
                "claim_id": claim["id"],
                "evidence": [],
            }
        )
    else:
        for position, item in enumerate(selected):
            claim = store_checked_claim(collection_id, item["text"], origin="extractive-summary")
            with get_conn() as conn:
                conn.execute(
                    """
                    INSERT INTO summary_items (summary_id, position, text, label, claim_id)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (summary_id, position, claim["text"], claim["label"], claim["id"]),
                )
            items.append(
                {
                    "position": position,
                    "text": claim["text"],
                    "label": claim["label"],
                    "claim_id": claim["id"],
                    "evidence": claim["evidence"],
                }
            )

    return {"id": summary_id, "query": query, "mode": "extractive", "items": items}


def get_summary(summary_id: int) -> dict | None:
    with get_conn() as conn:
        summary = conn.execute("SELECT * FROM summaries WHERE id = ?", (summary_id,)).fetchone()
        if summary is None:
            return None
        rows = conn.execute(
            "SELECT * FROM summary_items WHERE summary_id = ? ORDER BY position",
            (summary_id,),
        ).fetchall()
    from app.research.claims import list_claims

    claims = {claim["id"]: claim for claim in list_claims(summary["collection_id"])}
    items = []
    for row in rows:
        claim = claims.get(row["claim_id"])
        items.append(
            {
                "position": row["position"],
                "text": row["text"],
                "label": row["label"],
                "claim_id": row["claim_id"],
                "evidence": claim["evidence"] if claim else [],
            }
        )
    payload = row_to_dict(summary) or {}
    payload["items"] = items
    return payload
