from __future__ import annotations

import httpx

from app.chunking import split_sentences
from app.config import settings
from app.db import get_conn
from app.research.labeling import store_checked_claim
from app.research.summaries import build_extractive_summary
from app.search.engine import search_collection
from app.timeutil import utc_now


class GenerationUnavailable(RuntimeError):
    pass


def generation_available() -> bool:
    if not settings.local_generation_enabled:
        return False
    try:
        response = httpx.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.5)
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def _ollama_generate(prompt: str) -> str:
    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/generate",
            json={"model": settings.ollama_model, "prompt": prompt, "stream": False},
            timeout=60.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise GenerationUnavailable(f"Local generation runtime is unavailable: {exc}") from exc
    payload = response.json()
    text = (payload.get("response") or "").strip()
    if not text:
        raise GenerationUnavailable("Local generation returned no text.")
    return text


def build_generated_summary(collection_id: int, query: str) -> dict:
    if not settings.local_generation_enabled:
        raise GenerationUnavailable("Local generation is disabled. Use the extractive summary path.")
    retrieved = search_collection(query, collection_id, "hybrid", 6)
    evidence_pack = "\n\n".join(
        f"[{hit['filename']} p.{hit['page_number']}] {hit['text']}" for hit in retrieved["hits"]
    )
    prompt = (
        "Write short research notes using only the passages below. "
        "Do not add facts that are absent from the passages. "
        "If the passages do not answer the question, say that the sources do not support an answer.\n\n"
        f"Question: {query}\n\nPassages:\n{evidence_pack}"
    )
    generated = _ollama_generate(prompt)
    sentences = [sentence for _, _, sentence in split_sentences(generated)] or [generated]

    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT INTO summaries (collection_id, query, mode, created_at) VALUES (?, ?, ?, ?)",
            (collection_id, query, "local-generation", utc_now()),
        )
        summary_id = int(cursor.lastrowid)

    items = []
    for position, sentence in enumerate(sentences):
        claim = store_checked_claim(collection_id, sentence, origin="local-generation")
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
    return {
        "id": summary_id,
        "query": query,
        "mode": "local-generation",
        "items": items,
        "evidence_pack": retrieved["hits"],
    }


def build_summary(collection_id: int, query: str, mode: str) -> dict:
    if mode == "local-generation":
        return build_generated_summary(collection_id, query)
    return build_extractive_summary(collection_id, query)
