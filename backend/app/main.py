from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.collections import (
    create_collection,
    delete_collection,
    delete_document,
    get_collection,
    get_document,
    get_document_text,
    list_collections,
    list_documents,
    update_collection,
)
from app.config import settings
from app.db import init_db
from app.ingest import ingest_document
from app.parsers import ParseError
from app.research.claims import extract_collection_claims, list_claims
from app.research.conflicts import find_conflicts, list_conflicts
from app.research.labeling import store_checked_claim
from app.research.evaluation import run_evaluation
from app.research.generation import GenerationUnavailable, build_summary, generation_available
from app.research.sources import list_sources, sync_sources_from_documents, upsert_source
from app.research.summaries import get_summary
from app.schemas import (
    ClaimCheckRequest,
    CollectionCreate,
    CollectionUpdate,
    SearchRequest,
    SourceCreate,
    SummaryRequest,
)
from app.search.embeddings import embed_missing_chunks, embedding_status
from app.search.engine import search_collection


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(
    title="AI Research Assistant",
    description="Local research workspace with inspectable evidence labels.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "paid_llm_required": False,
        "local_generation_enabled": settings.local_generation_enabled,
        "embedding_backend": settings.embedding_backend,
        "embedding_ready": embedding_status()["ready"],
        "embedding_status": embedding_status(),
        "generation_available": generation_available(),
    }


@app.post("/api/search")
def api_search(payload: SearchRequest) -> dict:
    if payload.collection_id is not None and get_collection(payload.collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    if payload.mode not in {"lexical", "embedding", "hybrid"}:
        raise HTTPException(status_code=400, detail="mode must be lexical, embedding, or hybrid.")
    embed_missing_chunks(payload.collection_id)
    return search_collection(payload.query, payload.collection_id, payload.mode, payload.limit)


@app.get("/api/collections")
def api_list_collections() -> list[dict]:
    return list_collections()


@app.post("/api/collections")
def api_create_collection(payload: CollectionCreate) -> dict:
    return create_collection(payload.name, payload.description)


@app.get("/api/collections/{collection_id}")
def api_get_collection(collection_id: int) -> dict:
    collection = get_collection(collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    collection["documents"] = list_documents(collection_id)
    return collection


@app.patch("/api/collections/{collection_id}")
def api_update_collection(collection_id: int, payload: CollectionUpdate) -> dict:
    collection = update_collection(collection_id, payload.name, payload.description)
    if collection is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return collection


@app.delete("/api/collections/{collection_id}")
def api_delete_collection(collection_id: int) -> dict:
    if not delete_collection(collection_id):
        raise HTTPException(status_code=404, detail="Collection not found.")
    return {"deleted": True}


@app.get("/api/collections/{collection_id}/documents")
def api_list_documents(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return list_documents(collection_id)


@app.post("/api/collections/{collection_id}/documents")
async def api_upload_document(collection_id: int, file: UploadFile = File(...)) -> dict:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    filename = file.filename or "upload.bin"
    suffix = Path(filename).suffix
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            temp_path = Path(handle.name)
            size = 0
            while True:
                block = await file.read(65536)
                if not block:
                    break
                size += len(block)
                if size > settings.max_upload_bytes:
                    temp_path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=400,
                        detail=f"File exceeds the {settings.max_upload_bytes} byte upload limit.",
                    )
                handle.write(block)
        return ingest_document(collection_id, filename, temp_path)
    except ParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if "temp_path" in locals():
            temp_path.unlink(missing_ok=True)


@app.get("/api/documents/{document_id}")
def api_get_document(document_id: int) -> dict:
    document = get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


@app.get("/api/documents/{document_id}/text")
def api_get_document_text(document_id: int) -> dict:
    payload = get_document_text(document_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return payload


@app.delete("/api/documents/{document_id}")
def api_delete_document(document_id: int) -> dict:
    if not delete_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"deleted": True}


@app.get("/api/collections/{collection_id}/claims")
def api_list_claims(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return list_claims(collection_id)


@app.post("/api/collections/{collection_id}/claims/extract")
def api_extract_claims(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return extract_collection_claims(collection_id)


@app.post("/api/claims/check")
def api_check_claim(payload: ClaimCheckRequest) -> dict:
    if get_collection(payload.collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return store_checked_claim(payload.collection_id, payload.text)


@app.get("/api/collections/{collection_id}/conflicts")
def api_list_conflicts(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return list_conflicts(collection_id)


@app.post("/api/collections/{collection_id}/conflicts/find")
def api_find_conflicts(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return find_conflicts(collection_id)


@app.post("/api/summaries")
def api_create_summary(payload: SummaryRequest) -> dict:
    if get_collection(payload.collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    if payload.mode not in {"extractive", "local-generation"}:
        raise HTTPException(status_code=400, detail="mode must be extractive or local-generation.")
    try:
        return build_summary(payload.collection_id, payload.query, payload.mode)
    except GenerationUnavailable as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/summaries/{summary_id}")
def api_get_summary(summary_id: int) -> dict:
    summary = get_summary(summary_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="Summary not found.")
    return summary


@app.get("/api/collections/{collection_id}/sources")
def api_list_sources(collection_id: int) -> list[dict]:
    if get_collection(collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return sync_sources_from_documents(collection_id)


@app.post("/api/sources")
def api_create_source(payload: SourceCreate) -> dict:
    if get_collection(payload.collection_id) is None:
        raise HTTPException(status_code=404, detail="Collection not found.")
    return upsert_source(payload.model_dump())


@app.post("/api/evaluation/run")
def api_run_evaluation() -> dict:
    return run_evaluation()
