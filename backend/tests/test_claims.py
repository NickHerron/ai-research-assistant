from pathlib import Path

from fastapi.testclient import TestClient


def test_extracted_claims_store_source_spans(client: TestClient, tmp_path: Path) -> None:
    collection_id = client.post("/api/collections", json={"name": "Claims"}).json()["id"]
    path = tmp_path / "city.md"
    path.write_text(
        "The 90th percentile lead concentration at customer taps was 4.2 parts per billion.\n\n"
        "The utility collected samples at 12 monitoring sites during 2024.",
        encoding="utf-8",
    )
    with path.open("rb") as handle:
        document = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("city.md", handle, "text/markdown")},
        ).json()

    claims = client.post(f"/api/collections/{collection_id}/claims/extract").json()
    assert claims
    lead = next(claim for claim in claims if "4.2 parts per billion" in claim["text"])
    assert lead["document_id"] == document["id"]
    assert lead["char_start"] is not None
    assert lead["char_end"] > lead["char_start"]
    assert lead["page_number"] == 1
    assert lead["evidence"]
    assert lead["evidence"][0]["char_start"] == lead["char_start"]
    text = client.get(f"/api/documents/{document['id']}/text").json()["full_text"]
    assert text[lead["char_start"] : lead["char_end"]] == lead["text"]
    assert lead["char_end"] - lead["char_start"] == len(lead["text"])


def test_pdf_claim_span_excludes_heading(client: TestClient, text_pdf: Path) -> None:
    collection_id = client.post("/api/collections", json={"name": "PDF claims"}).json()["id"]
    with text_pdf.open("rb") as handle:
        document = client.post(
            f"/api/collections/{collection_id}/documents",
            files={"file": ("sample.pdf", handle, "application/pdf")},
        ).json()
    claims = client.post(f"/api/collections/{collection_id}/claims/extract").json()
    lead = next(claim for claim in claims if "4.2 parts per billion" in claim["text"])
    text = client.get(f"/api/documents/{document['id']}/text").json()["full_text"]
    assert text[lead["char_start"] : lead["char_end"]] == lead["text"]
    assert not lead["text"].startswith("#")
