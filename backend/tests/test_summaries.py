from pathlib import Path

from fastapi.testclient import TestClient


def _ready(client: TestClient, tmp_path: Path) -> int:
    collection_id = client.post("/api/collections", json={"name": "Summaries"}).json()["id"]
    path = tmp_path / "city.md"
    path.write_text(
        "The 90th percentile lead concentration at customer taps was 4.2 parts per billion. "
        "The utility collected samples at 12 monitoring sites during 2024.",
        encoding="utf-8",
    )
    with path.open("rb") as handle:
        client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("city.md", handle, "text/markdown")},
        )
    return collection_id


def test_extractive_summary_labels_and_cites_passages(client: TestClient, tmp_path: Path) -> None:
    collection_id = _ready(client, tmp_path)
    summary = client.post(
        "/api/summaries",
        json={
            "collection_id": collection_id,
            "query": "90th percentile lead concentration",
            "mode": "extractive",
        },
    ).json()
    assert summary["mode"] == "extractive"
    assert summary["items"]
    supported = [item for item in summary["items"] if item["label"] == "source-supported"]
    assert supported
    assert any("4.2 parts per billion" in item["text"] for item in supported)
    assert supported[0]["evidence"]
    assert supported[0]["evidence"][0]["passage"]


def test_summary_without_support_stays_unsupported(client: TestClient, tmp_path: Path) -> None:
    collection_id = _ready(client, tmp_path)
    summary = client.post(
        "/api/summaries",
        json={
            "collection_id": collection_id,
            "query": "certified organic swimming approval",
            "mode": "extractive",
        },
    ).json()
    assert summary["items"]
    assert all(item["label"] == "unsupported" for item in summary["items"])
    assert "certified organic swimming approval" in summary["items"][0]["text"]
