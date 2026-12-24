from pathlib import Path

from fastapi.testclient import TestClient


def _collection_with_sources(client: TestClient, tmp_path: Path) -> int:
    collection_id = client.post("/api/collections", json={"name": "Labels"}).json()["id"]
    files = {
        "city.md": (
            "The 90th percentile lead concentration at customer taps was 4.2 parts per billion.\n\n"
            "The filtration upgrade was completed in March 2024."
        ),
        "lab.md": "The laboratory measured lead at 9.7 parts per billion at the North Intake on 14 October 2024.",
        "log.md": "The filtration upgrade was delayed and was not placed in service until November 2024.",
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
    client.post(f"/api/collections/{collection_id}/claims/extract")
    return collection_id


def test_copied_claim_is_source_supported(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection_with_sources(client, tmp_path)
    claim = client.post(
        "/api/claims/check",
        json={
            "collection_id": collection_id,
            "text": "The 90th percentile lead concentration at customer taps was 4.2 parts per billion.",
        },
    ).json()
    assert claim["label"] == "source-supported"
    assert claim["evidence"]
    assert "4.2 parts per billion" in claim["evidence"][0]["passage"]
    assert claim["evidence"][0]["filename"] == "city.md"
    assert claim["char_end"] - claim["char_start"] == len(claim["text"])


def test_absent_claim_stays_unsupported(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection_with_sources(client, tmp_path)
    text = "Lake Meridian water is certified organic and approved for unrestricted swimming."
    claim = client.post(
        "/api/claims/check",
        json={"collection_id": collection_id, "text": text},
    ).json()
    assert claim["label"] == "unsupported"
    assert claim["text"] == text
    assert claim["evidence"] == []


def test_conflict_fixture_surfaces_both_passages(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection_with_sources(client, tmp_path)
    conflicts = client.post(f"/api/collections/{collection_id}/conflicts/find").json()
    assert conflicts
    blob = " ".join(
        f"{item['claim_a']['text']} {item['claim_b']['text']} {item['topic']}" for item in conflicts
    )
    assert "4.2" in blob and "9.7" in blob
    assert "March" in blob and "November" in blob
    for item in conflicts:
        assert item["claim_a"]["evidence"]
        assert item["claim_b"]["evidence"]
