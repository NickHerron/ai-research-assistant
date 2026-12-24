from pathlib import Path

from fastapi.testclient import TestClient


def _seed(client: TestClient, tmp_path: Path) -> int:
    collection_id = client.post("/api/collections", json={"name": "Search fixtures"}).json()["id"]
    files = {
        "city.md": "The 90th percentile lead concentration at customer taps was 4.2 parts per billion.",
        "lab.md": "The laboratory measured lead at 9.7 parts per billion at the North Intake.",
        "notes.md": "Turbidity was measured on finished water leaving the plant.",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        with path.open("rb") as handle:
            response = client.post(
                f"/api/collections/{collection_id}/documents",
                files={"file": (name, handle, "text/markdown")},
            )
        assert response.status_code == 200
    return collection_id


def test_lexical_search_returns_known_passage(client: TestClient, tmp_path: Path) -> None:
    collection_id = _seed(client, tmp_path)
    response = client.post(
        "/api/search",
        json={
            "query": "90th percentile lead concentration",
            "collection_id": collection_id,
            "mode": "lexical",
        },
    )
    assert response.status_code == 200
    hits = response.json()["hits"]
    assert hits
    assert "4.2 parts per billion" in hits[0]["text"]
    assert "<mark>" in hits[0]["highlighted"]


def test_embedding_search_returns_known_passage(client: TestClient, tmp_path: Path) -> None:
    collection_id = _seed(client, tmp_path)
    response = client.post(
        "/api/search",
        json={
            "query": "lead concentration at customer taps",
            "collection_id": collection_id,
            "mode": "embedding",
        },
    )
    assert response.status_code == 200
    texts = " ".join(hit["text"] for hit in response.json()["hits"])
    assert "4.2 parts per billion" in texts


def test_hybrid_search_highlights_query_terms(client: TestClient, tmp_path: Path) -> None:
    collection_id = _seed(client, tmp_path)
    response = client.post(
        "/api/search",
        json={"query": "North Intake", "collection_id": collection_id, "mode": "hybrid"},
    )
    hits = response.json()["hits"]
    assert any("North Intake" in hit["text"] for hit in hits)
    assert any("<mark>" in hit["highlighted"] for hit in hits)
