from __future__ import annotations

import json
from pathlib import Path

from app.collections import create_collection, list_collections
from app.config import settings
from app.ingest import ingest_document
from app.research.claims import extract_collection_claims
from app.research.conflicts import find_conflicts
from app.research.labeling import store_checked_claim
from app.search.engine import search_collection

ROOT = Path(__file__).resolve().parents[3]
CORPUS = ROOT / "sample-corpus" / "documents"
ANSWERS = ROOT / "sample-corpus" / "evaluation" / "known-answers.json"
COLLECTION_NAME = "Lake Meridian Water Study"


def load_answers() -> dict:
    return json.loads(ANSWERS.read_text(encoding="utf-8"))


def ensure_sample_collection() -> int:
    existing = [item for item in list_collections() if item["name"] == COLLECTION_NAME]
    if existing and existing[0].get("document_count"):
        return int(existing[0]["id"])
    collection = existing[0] if existing else create_collection(
        COLLECTION_NAME,
        "Fictional CC0 sample corpus with known lead figures and a filtration-date conflict.",
    )
    files = sorted(
        path
        for path in CORPUS.iterdir()
        if path.suffix.lower() in {".md", ".txt", ".pdf"}
    )
    for path in files:
        ingest_document(collection["id"], path.name, path)
    return int(collection["id"])


def run_evaluation() -> dict:
    answers = load_answers()
    collection_id = ensure_sample_collection()
    extract_collection_claims(collection_id)
    results = []

    for item in answers["queries"]:
        hits = search_collection(item["query"], collection_id, "hybrid", 8)["hits"]
        blob = " ".join(hit["text"] for hit in hits)
        missing = [needle for needle in item["must_include"] if needle not in blob]
        results.append(
            {
                "id": item["id"],
                "kind": "query",
                "passed": not missing,
                "detail": "found known passage" if not missing else f"missing {missing}",
            }
        )

    supported = store_checked_claim(collection_id, answers["supported_claim"]["text"])
    results.append(
        {
            "id": "supported-claim",
            "kind": "label",
            "passed": supported["label"] == answers["supported_claim"]["label"] and bool(supported["evidence"]),
            "detail": supported["label"],
        }
    )

    unsupported = store_checked_claim(collection_id, answers["unsupported_claim"]["text"])
    results.append(
        {
            "id": "unsupported-claim",
            "kind": "label",
            "passed": unsupported["label"] == "unsupported" and unsupported["text"] == answers["unsupported_claim"]["text"],
            "detail": unsupported["label"],
        }
    )

    conflicts = find_conflicts(collection_id)
    conflict_blob = " ".join(
        f"{item['claim_a']['text']} {item['claim_b']['text']}" for item in conflicts
    )
    for item in answers["conflicts"]:
        missing = [needle for needle in item["passages"] if needle not in conflict_blob]
        results.append(
            {
                "id": item["id"],
                "kind": "conflict",
                "passed": not missing,
                "detail": "both passages surfaced" if not missing else f"missing {missing}",
            }
        )

    passed = sum(1 for item in results if item["passed"])
    return {
        "collection_id": collection_id,
        "passed": passed,
        "total": len(results),
        "ok": passed == len(results),
        "results": results,
        "note": "Matched text is labeled source-supported. It is not treated as verified information.",
        "data_dir": str(settings.data_dir),
    }
