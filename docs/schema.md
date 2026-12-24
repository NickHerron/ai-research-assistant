# Schema

Times are stored as UTC ISO-8601 strings.

| Table | Role |
| --- | --- |
| collections | Named research collections |
| documents | Uploaded files and parse status |
| document_pages | Extracted page text and offsets |
| chunks | Search passages with offsets and optional embeddings |
| chunks_fts | Lexical index over chunk text |
| claims | Extracted, checked, or generated conclusions with labels |
| claim_evidence | Passages linked to a claim |
| conflicts | Pairs of disagreeing claims |
| summaries / summary_items | Extractive or generated briefs |
| sources | Citation records for a collection |

Upload limit: 15 MiB. Allowed types: `.pdf`, `.txt`, `.md`, `.markdown`, `.docx`, `.html`, `.htm`.
