from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache

import numpy as np

from app.config import settings
from app.db import get_conn

TOKEN = re.compile(r"[a-z0-9]+")


class HashEmbedder:
    """Deterministic local fallback used when MiniLM is unavailable."""

    name = "hash"
    dim = 384

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in TOKEN.findall(text.lower()):
                digest = hashlib.sha256(token.encode("utf-8")).digest()
                index = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vectors[row, index] += sign
            norm = float(np.linalg.norm(vectors[row]))
            if norm:
                vectors[row] /= norm
        return vectors


class MiniLMEmbedder:
    name = "minilm"

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        model_dir = settings.embedding_model_dir / "all-MiniLM-L6-v2"
        source = str(model_dir) if model_dir.exists() else settings.embedding_model
        self.model = SentenceTransformer(source)

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)


@lru_cache(maxsize=4)
def _load_embedder(backend: str):
    if backend == "hash":
        return HashEmbedder()
    if backend in {"auto", "minilm"}:
        try:
            return MiniLMEmbedder()
        except Exception:
            if backend == "minilm":
                raise
            return HashEmbedder()
    return HashEmbedder()


def get_embedder():
    return _load_embedder(settings.embedding_backend.lower())


def embedding_status() -> dict:
    embedder = get_embedder()
    return {
        "backend": embedder.name,
        "model": settings.embedding_model if embedder.name == "minilm" else "hashing-fallback",
        "ready": True,
    }


def vector_to_blob(vector: np.ndarray) -> bytes:
    return np.asarray(vector, dtype=np.float32).tobytes()


def blob_to_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if not denom:
        return 0.0
    return float(np.dot(a, b) / denom)


def embed_missing_chunks(collection_id: int | None = None) -> int:
    embedder = get_embedder()
    with get_conn() as conn:
        if collection_id is None:
            rows = conn.execute(
                "SELECT id, text FROM chunks WHERE embedding IS NULL"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, text FROM chunks WHERE embedding IS NULL AND collection_id = ?",
                (collection_id,),
            ).fetchall()
        if not rows:
            return 0
        vectors = embedder.encode([row["text"] for row in rows])
        for row, vector in zip(rows, vectors, strict=True):
            conn.execute(
                "UPDATE chunks SET embedding = ? WHERE id = ?",
                (vector_to_blob(vector), row["id"]),
            )
        return len(rows)


def encode_query(query: str) -> np.ndarray:
    return get_embedder().encode([query])[0]


def l2_normalize(vector: np.ndarray) -> np.ndarray:
    norm = math.sqrt(float(np.dot(vector, vector)))
    if not norm:
        return vector
    return vector / norm
