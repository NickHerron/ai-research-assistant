"""Load the sample corpus into a local collection."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.collections import create_collection, list_collections  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.ingest import ingest_document  # noqa: E402

CORPUS = ROOT / "sample-corpus" / "documents"
COLLECTION_NAME = "Lake Meridian Water Study"


def main() -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    existing = [item for item in list_collections() if item["name"] == COLLECTION_NAME]
    if existing and existing[0].get("document_count"):
        print(f"Collection already seeded: {COLLECTION_NAME}")
        return
    collection = existing[0] if existing else create_collection(
        COLLECTION_NAME,
        "Fictional CC0 sample corpus with known lead figures and a filtration-date conflict.",
    )
    preferred = [
        "city-annual-report-2024.pdf",
        "independent-lab-memo.pdf",
        "council-briefing.md",
        "contractor-operations-note.txt",
        "utility-maintenance-log.md",
        "sampling-methods-note.md",
        "scanned-field-sheet.pdf",
    ]
    files = [CORPUS / name for name in preferred if (CORPUS / name).exists()]
    if not files:
        files = sorted(
            path for path in CORPUS.iterdir() if path.suffix.lower() in {".md", ".txt", ".pdf"}
        )
    for path in files:
        ingest_document(collection["id"], path.name, path)
        print(f"Imported {path.name}")
    print(f"Seeded collection {collection['id']}: {COLLECTION_NAME}")


if __name__ == "__main__":
    main()
