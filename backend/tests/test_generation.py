from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings


def _ready(client: TestClient, tmp_path: Path) -> int:
    collection_id = client.post("/api/collections", json={"name": "Generation"}).json()["id"]
    path = tmp_path / "city.md"
    path.write_text(
        "The 90th percentile lead concentration at customer taps was 4.2 parts per billion.",
        encoding="utf-8",
    )
    with path.open("rb") as handle:
        client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("city.md", handle, "text/markdown")},
        )
    return collection_id


def test_generation_disabled_by_default(client: TestClient, tmp_path: Path) -> None:
    collection_id = _ready(client, tmp_path)
    health = client.get("/api/health").json()
    assert health["local_generation_enabled"] is False
    response = client.post(
        "/api/summaries",
        json={
            "collection_id": collection_id,
            "query": "lead concentration",
            "mode": "local-generation",
        },
    )
    assert response.status_code == 409
    assert "disabled" in response.json()["detail"]


def test_enabled_generation_keeps_labels_and_evidence(
    client: TestClient, tmp_path: Path, monkeypatch
) -> None:
    collection_id = _ready(client, tmp_path)
    monkeypatch.setattr(settings, "local_generation_enabled", True)

    def fake_generate(_prompt: str) -> str:
        return (
            "The 90th percentile lead concentration at customer taps was 4.2 parts per billion. "
            "The utility probably fluoridates every reservoir in the county."
        )

    monkeypatch.setattr("app.research.generation._ollama_generate", fake_generate)
    summary = client.post(
        "/api/summaries",
        json={
            "collection_id": collection_id,
            "query": "lead concentration",
            "mode": "local-generation",
        },
    ).json()
    assert summary["mode"] == "local-generation"
    assert summary["items"]
    assert summary["evidence_pack"]
    labels = {item["label"] for item in summary["items"]}
    assert "source-supported" in labels
    assert "unsupported" in labels
    for item in summary["items"]:
        assert "evidence" in item
        if item["label"] == "source-supported":
            assert item["evidence"]
        if item["label"] == "unsupported":
            assert "fluoridates" in item["text"]
