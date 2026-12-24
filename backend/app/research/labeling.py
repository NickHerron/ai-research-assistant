from __future__ import annotations

import re

from app.chunking import split_sentences
from app.db import get_conn, row_to_dict
from app.timeutil import utc_now

TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
SUPPORT_THRESHOLD = 0.72
STOPWORDS = {
    "the", "a", "an", "as", "at", "of", "in", "on", "to", "for", "and", "or",
    "was", "were", "is", "are", "be", "by", "with", "from", "that", "this",
}

LABEL_SOURCE = "source-supported"
LABEL_MODEL = "model interpretation"
LABEL_UNSUPPORTED = "unsupported"


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def tokens(text: str) -> set[str]:
    return set(TOKEN.findall(text.lower()))


def numbers(text: str) -> set[str]:
    return set(NUMBER.findall(text))


def content_overlap(claim: str, passage: str) -> float:
    claim_tokens = tokens(claim) - STOPWORDS
    passage_tokens = tokens(passage) - STOPWORDS
    if not claim_tokens or not passage_tokens:
        return 0.0
    claim_numbers = numbers(claim)
    if claim_numbers and not (claim_numbers & numbers(passage)):
        return 0.0
    shared = claim_tokens & passage_tokens
    return len(shared) / len(passage_tokens)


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


def refine_passage_span(document_id: int, claim_text: str, fallback_start, fallback_end, fallback_passage: str) -> tuple:
    with get_conn() as conn:
        pages = conn.execute(
            """
            SELECT page_number, text, char_start, char_end
            FROM document_pages WHERE document_id = ? ORDER BY page_number
            """,
            (document_id,),
        ).fetchall()
    full_text = ""
    for index, page in enumerate(pages):
        if index:
            full_text += "\n\n"
        full_text += page["text"]
    needle = claim_text.strip()
    found = full_text.find(needle)
    if found >= 0:
        page_number = None
        for page in pages:
            if page["char_start"] <= found < page["char_end"]:
                page_number = page["page_number"]
                break
        return found, found + len(needle), needle, page_number
    best = None
    best_score = 0.0
    for start, end, sentence in split_sentences(full_text):
        score = max(support_score(claim_text, sentence), content_overlap(claim_text, sentence))
        if score > best_score:
            best_score = score
            best = (start, end, sentence)
    if best and best_score >= 0.45:
        page_number = None
        for page in pages:
            if page["char_start"] <= best[0] < page["char_end"]:
                page_number = page["page_number"]
                break
        return best[0], best[1], best[2], page_number
    return fallback_start, fallback_end, fallback_passage, None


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
            passage = payload.pop("text")
            start, end, refined, page_number = refine_passage_span(
                payload["document_id"], claim_text, payload["char_start"], payload["char_end"], passage
            )
            payload["char_start"] = start
            payload["char_end"] = end
            payload["passage"] = refined
            if page_number is not None:
                payload["page_number"] = page_number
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
            passage = payload.pop("text")
            start, end, refined, page_number = refine_passage_span(
                payload["document_id"], claim_text, payload["char_start"], payload["char_end"], passage
            )
            payload["char_start"] = start
            payload["char_end"] = end
            payload["passage"] = refined
            if page_number is not None:
                payload["page_number"] = page_number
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
    cleaned = claim_text.strip()
    if origin == "user-check":
        from app.research.claims import list_claims

        for existing in list_claims(collection_id):
            if existing["origin"] == "user-check" and existing["text"] == cleaned:
                return existing
    judged = label_claim_text(collection_id, cleaned, origin)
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
    from app.research.claims import get_claim

    claim = get_claim(claim_id)
    if claim is None:
        raise RuntimeError("Stored claim could not be reloaded.")
    return claim
