# Architecture

## Boundaries

- `backend/app/parsers` reads uploaded files and returns page text.
- `backend/app/chunking.py` stores character offsets back to the extracted document text.
- `backend/app/search` owns lexical retrieval, embeddings, highlighting, and hybrid ranking.
- `backend/app/research` owns claims, labels, conflicts, summaries, sources, and evaluation.
- `frontend/src` is the research desk. It does not decide labels.

## Data

SQLite stores collections, documents, pages, chunks, claims, evidence, conflicts, summaries, and sources. Chunk embeddings are stored as float32 blobs. Lexical search uses FTS5.

Offsets are measured against the extracted full text, not the original PDF bytes. Page numbers come from the parser.

## Labels

| Label | Meaning |
| --- | --- |
| source-supported | A stored passage matches the claim closely enough to show as support. |
| model interpretation | A local generator wrote the sentence, and related passages exist, but the sentence is not a close source match. |
| unsupported | No supporting passage was found. The original wording stays visible. |

Matched text is not verified information.

## Default generation path

Extractive summaries copy sentences from retrieved passages and label each sentence. Optional local generation is behind `LOCAL_GENERATION_ENABLED` and still returns labeled items with an evidence list.
