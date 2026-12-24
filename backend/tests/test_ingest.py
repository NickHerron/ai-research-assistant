from pathlib import Path

from fastapi.testclient import TestClient


def _collection(client: TestClient) -> int:
    response = client.post("/api/collections", json={"name": "Lab notes", "description": "Parser fixtures"})
    assert response.status_code == 200
    return response.json()["id"]


def test_health_does_not_require_paid_key(client: TestClient) -> None:
    payload = client.get("/api/health").json()
    assert payload["status"] == "ok"
    assert payload["paid_llm_required"] is False


def test_upload_text_pdf_and_inspect(client: TestClient, text_pdf: Path) -> None:
    collection_id = _collection(client)
    with text_pdf.open("rb") as handle:
        response = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("sample.pdf", handle, "application/pdf")},
        )
    assert response.status_code == 200
    document = response.json()
    assert document["parse_status"] == "parsed"
    assert document["has_text_layer"] == 1
    text = client.get(f"/api/documents/{document['id']}/text").json()
    assert "4.2 parts per billion" in text["full_text"]
    assert text["pages"][0]["page_number"] == 1


def test_scanned_pdf_reports_missing_text_layer(client: TestClient, scanned_pdf: Path) -> None:
    collection_id = _collection(client)
    with scanned_pdf.open("rb") as handle:
        response = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("scanned.pdf", handle, "application/pdf")},
        )
    assert response.status_code == 200
    document = response.json()
    assert document["parse_status"] == "no_text_layer"
    assert document["has_text_layer"] == 0
    assert "no extractable text layer" in document["parse_warning"]


def test_rejects_unsupported_type(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection(client)
    path = tmp_path / "notes.exe"
    path.write_bytes(b"not a document")
    with path.open("rb") as handle:
        response = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("notes.exe", handle, "application/octet-stream")},
        )
    assert response.status_code == 400
    assert "Unsupported file type" in response.json()["detail"]


def test_rejects_empty_upload(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection(client)
    path = tmp_path / "empty.txt"
    path.write_bytes(b"")
    with path.open("rb") as handle:
        response = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("empty.txt", handle, "text/plain")},
        )
    assert response.status_code == 400


def test_markdown_upload(client: TestClient, tmp_path: Path) -> None:
    collection_id = _collection(client)
    path = tmp_path / "memo.md"
    path.write_text("Average finished-water turbidity was 0.18 NTU.", encoding="utf-8")
    with path.open("rb") as handle:
        response = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("memo.md", handle, "text/markdown")},
        )
    assert response.status_code == 200
    text = client.get(f"/api/documents/{response.json()['id']}/text").json()
    assert "0.18 NTU" in text["full_text"]
    assert text["chunks"]
