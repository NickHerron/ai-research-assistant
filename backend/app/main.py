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
from app.schemas import CollectionCreate, CollectionUpdate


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
    }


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
