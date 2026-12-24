from __future__ import annotations

import re

from app.db import get_conn, row_to_dict
from app.timeutil import utc_now

TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
SUPPORT_THRESHOLD = 0.72

LABEL_SOURCE = "source-supported"
LABEL_MODEL = "model interpretation"
LABEL_UNSUPPORTED = "unsupported"


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def tokens(text: str) -> set[str]:
    return set(TOKEN.findall(text.lower()))


def numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text))


def support_score(claim: str, passage: str) -> float:
    claim_norm = normalize(claim)
    passage_norm = normalize(passage)
    if claim_norm and claim_norm in passage_norm:
        return 1.0
    claim_tokens = tokens(claim)
    if not claim_tokens:
        return 0.0
    overlap = len(claim_tokens & tokens(passage)) / len(claim_tokens)
    claim_numbers = numbers(claim)
    if claim_numbers and not claim_numbers <= numbers(passage):
        return overlap * 0.35
    return overlap


def find_support(collection_id: int, claim_text: str, limit: int = 4) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.id AS chunk_id, c.document_id, c.text, c.char_start, c.char_end, c.page_number,
                   d.title AS document_title, d.filename
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.collection_id = ?
            """,
            (collection_id,),
        ).fetchall()
    scored = []
    for row in rows:
        score = support_score(claim_text, row["text"])
        if score >= SUPPORT_THRESHOLD:
            payload = row_to_dict(row) or {}
            payload["score"] = round(score, 4)
            payload["passage"] = payload.pop("text")
            scored.append(payload)
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:limit]


def related_passages(collection_id: int, claim_text: str, limit: int = 3) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.id AS chunk_id, c.document_id, c.text, c.char_start, c.char_end, c.page_number,
                   d.title AS document_title, d.filename
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE c.collection_id = ?
            """,
            (collection_id,),
        ).fetchall()
    scored = []
    claim_tokens = tokens(claim_text)
    if not claim_tokens:
        return []
    for row in rows:
        overlap = len(claim_tokens & tokens(row["text"])) / len(claim_tokens)
        if overlap >= 0.35:
            payload = row_to_dict(row) or {}
            payload["score"] = round(overlap, 4)
            payload["passage"] = payload.pop("text")
            scored.append(payload)
    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:limit]


def label_claim_text(collection_id: int, claim_text: str, origin: str) -> dict:
    evidence = find_support(collection_id, claim_text)
    if evidence:
        label = LABEL_SOURCE
    elif origin == "local-generation":
        related = related_passages(collection_id, claim_text)
        if related:
            return {
                "text": claim_text,
                "label": LABEL_MODEL,
                "origin": origin,
                "evidence": related,
            }
        label = LABEL_UNSUPPORTED
    else:
        label = LABEL_UNSUPPORTED
    return {"text": claim_text, "label": label, "origin": origin, "evidence": evidence}


def store_checked_claim(collection_id: int, claim_text: str, origin: str = "user-check") -> dict:
    judged = label_claim_text(collection_id, claim_text.strip(), origin)
    best = judged["evidence"][0] if judged["evidence"] else None
    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO claims (
                collection_id, document_id, chunk_id, text, label, origin,
                char_start, char_end, page_number, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                collection_id,
                best["document_id"] if best else None,
                best["chunk_id"] if best else None,
                judged["text"],
                judged["label"],
                origin,
                best["char_start"] if best else None,
                best["char_end"] if best else None,
                best["page_number"] if best else None,
                utc_now(),
            ),
        )
        claim_id = int(cursor.lastrowid)
        for item in judged["evidence"]:
            conn.execute(
                """
                INSERT INTO claim_evidence (
                    claim_id, document_id, chunk_id, passage, char_start, char_end,
                    page_number, score, relation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    claim_id,
                    item["document_id"],
                    item["chunk_id"],
                    item["passage"],
                    item["char_start"],
                    item["char_end"],
                    item["page_number"],
                    item["score"],
                    "supporting-passage",
                ),
            )
    from app.research.claims import list_claims

    return next(claim for claim in list_claims(collection_id) if claim["id"] == claim_id)
