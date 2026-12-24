from app.db import get_conn, row_to_dict


def list_sources(collection_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.*, d.filename
            FROM sources s
            LEFT JOIN documents d ON d.id = s.document_id
            WHERE s.collection_id = ?
            ORDER BY s.citation_key
            """,
            (collection_id,),
        ).fetchall()
        return [row_to_dict(row) or {} for row in rows]


def upsert_source(payload: dict) -> dict:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO sources (
                collection_id, document_id, citation_key, authors, year, title, publisher, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(collection_id, citation_key) DO UPDATE SET
                document_id = excluded.document_id,
                authors = excluded.authors,
                year = excluded.year,
                title = excluded.title,
                publisher = excluded.publisher,
                notes = excluded.notes
            """,
            (
                payload["collection_id"],
                payload.get("document_id"),
                payload["citation_key"],
                payload.get("authors", ""),
                payload.get("year", ""),
                payload["title"],
                payload.get("publisher", ""),
                payload.get("notes", ""),
            ),
        )
        row = conn.execute(
            "SELECT * FROM sources WHERE collection_id = ? AND citation_key = ?",
            (payload["collection_id"], payload["citation_key"]),
        ).fetchone()
        return row_to_dict(row) or {}


def sync_sources_from_documents(collection_id: int) -> list[dict]:
    with get_conn() as conn:
        documents = conn.execute(
            "SELECT id, title, filename FROM documents WHERE collection_id = ?",
            (collection_id,),
        ).fetchall()
    for document in documents:
        key = document["filename"].rsplit(".", 1)[0]
        upsert_source(
            {
                "collection_id": collection_id,
                "document_id": document["id"],
                "citation_key": key,
                "authors": "Sample corpus",
                "year": "2024",
                "title": document["title"],
                "publisher": "AI Research Assistant sample corpus (CC0)",
                "notes": "Fictional demonstration source. Not an official filing.",
            }
        )
    return list_sources(collection_id)
