from app.db import get_conn, row_to_dict
from app.timeutil import utc_now


def list_collections() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*,
                   COUNT(DISTINCT d.id) AS document_count,
                   COALESCE(SUM(d.char_count), 0) AS char_count
            FROM collections c
            LEFT JOIN documents d ON d.collection_id = c.id
            GROUP BY c.id
            ORDER BY c.created_at DESC, c.id DESC
            """
        ).fetchall()
        return [row_to_dict(row) or {} for row in rows]


def get_collection(collection_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM collections WHERE id = ?", (collection_id,)).fetchone()
        return row_to_dict(row)


def create_collection(name: str, description: str = "") -> dict:
    with get_conn() as conn:
        cursor = conn.execute(
            "INSERT INTO collections (name, description, created_at) VALUES (?, ?, ?)",
            (name.strip(), description.strip(), utc_now()),
        )
        row = conn.execute(
            "SELECT * FROM collections WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
        return row_to_dict(row) or {}


def update_collection(collection_id: int, name: str | None, description: str | None) -> dict | None:
    current = get_collection(collection_id)
    if current is None:
        return None
    next_name = current["name"] if name is None else name.strip()
    next_description = current["description"] if description is None else description.strip()
    with get_conn() as conn:
        conn.execute(
            "UPDATE collections SET name = ?, description = ? WHERE id = ?",
            (next_name, next_description, collection_id),
        )
    return get_collection(collection_id)


def delete_collection(collection_id: int) -> bool:
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM collections WHERE id = ?", (collection_id,))
        return cursor.rowcount > 0


def list_documents(collection_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, collection_id, filename, media_type, title, sha256, page_count,
                   char_count, parse_status, parse_warning, has_text_layer, created_at
            FROM documents
            WHERE collection_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (collection_id,),
        ).fetchall()
        return [row_to_dict(row) or {} for row in rows]


def get_document(document_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, collection_id, filename, media_type, title, sha256, page_count,
                   char_count, parse_status, parse_warning, has_text_layer, created_at
            FROM documents WHERE id = ?
            """,
            (document_id,),
        ).fetchone()
        return row_to_dict(row)


def get_document_text(document_id: int) -> dict | None:
    document = get_document(document_id)
    if document is None:
        return None
    with get_conn() as conn:
        pages = conn.execute(
            """
            SELECT page_number, text, char_start, char_end
            FROM document_pages
            WHERE document_id = ?
            ORDER BY page_number
            """,
            (document_id,),
        ).fetchall()
        chunks = conn.execute(
            """
            SELECT id, page_number, chunk_index, text, char_start, char_end
            FROM chunks
            WHERE document_id = ?
            ORDER BY chunk_index
            """,
            (document_id,),
        ).fetchall()
    full_text = ""
    page_payload = []
    for page in pages:
        if page_payload:
            full_text += "\n\n"
        full_text += page["text"]
        page_payload.append(row_to_dict(page))
    return {
        "document": document,
        "full_text": full_text,
        "pages": page_payload,
        "chunks": [row_to_dict(chunk) for chunk in chunks],
    }


def delete_document(document_id: int) -> bool:
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        return cursor.rowcount > 0
