# AI Research Assistant

A local research workspace for importing documents, searching them, and inspecting the evidence behind every conclusion.

The engineering thesis is evidence labeling. A retrieved passage can support a claim. It does not make that claim verified information. Every generated conclusion is labeled **source-supported**, **model interpretation**, or **unsupported**. Source-supported claims show the passages that support them. Unsupported claims stay visible as unsupported and are not rewritten into confident prose.

The default demo path uses extractive summaries and claim tables built from retrieved passages. No paid language-model API is required.

## Why this exists

Research tools often hide the difference between a sentence copied from a source, a model's paraphrase, and a statement with no source at all. This application keeps that difference visible. A researcher can open a conclusion, read the supporting passage, and see the document, page, and character span when extraction allows.

## Features

- Import PDF, Markdown, plain text, DOCX, and HTML documents.
- Extract text and inspect it by page, with character offsets.
- Keep documents in named research collections.
- Search with lexical SQLite FTS, local embeddings, or a hybrid of both.
- Highlight query terms in retrieved passages.
- Extract claims and store document, page, and character spans.
- Label claims as source-supported, model interpretation, or unsupported.
- Surface conflicting figures and dates, with both passages visible.
- Build extractive summaries from retrieved sentences.
- Organize sources and references for a collection.
- Open an evidence drawer for any conclusion.
- Run a fixed-corpus evaluation with known answers and known conflicts.
- Optionally call a local Ollama runtime behind `LOCAL_GENERATION_ENABLED`. Generation is never required.

## Stack

- Backend: Python, FastAPI, SQLite, PyMuPDF, python-docx
- Search: SQLite FTS5 plus local embeddings
- Embeddings: `sentence-transformers/all-MiniLM-L6-v2` when the model is present; hashing embeddings otherwise
- Frontend: TypeScript, React, Vite
- Storage: local SQLite database and uploaded files under `data/`

## Install

Python 3.12 and Node.js 22 are enough for a local run.

```bash
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
cp .env.example .env
```

The first MiniLM download needs network access once:

```bash
.venv/bin/python scripts/fetch_model.py
```

After that, search can run offline. If the model is not present, the application falls back to hashing embeddings and still imports, searches, cites, and labels claims.

## Run

Build the sample PDFs and load the sample collection:

```bash
.venv/bin/python scripts/build_sample_corpus.py
.venv/bin/python scripts/seed.py
```

Start the API:

```bash
.venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Start the web app in a second terminal:

```bash
cd frontend && npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

Suggested demo path:

1. Open the **Lake Meridian Water Study** collection.
2. Inspect `city-annual-report-2024.pdf` and the scanned field sheet.
3. Search for `90th percentile lead concentration`.
4. Extract claims, then check `Lake Meridian water is certified organic and approved for unrestricted swimming.`
5. Open Conflicts and confirm the lead figures and filtration dates disagree.
6. Build an extractive summary and open the evidence drawer.
7. Run Evaluation.

## Sample corpus

The documents in `sample-corpus/` are original fictional notes released under CC0. They describe a made-up municipal water study. They are not real laboratory results.

Known facts in the corpus:

- The city report states a 90th percentile lead concentration of 4.2 parts per billion.
- The independent lab memo reports 9.7 parts per billion at the North Intake.
- One note says the filtration upgrade was completed in March 2024. The maintenance log says it was not placed in service until November 2024.
- `scanned-field-sheet.pdf` is an image-only PDF with no text layer.

## Tests

```bash
cd backend && ../.venv/bin/pytest tests -q
.venv/bin/python scripts/run_evaluation.py
```

The tests cover parsing, upload rejection, search, claim spans, source-supported and unsupported labels, conflicts, extractive summaries, the generation flag, and the fixed-corpus evaluation.

## Architecture

```text
Upload -> parser -> documents / pages / chunks / offsets
                      |
                      +--> SQLite FTS lexical index
                      +--> local embedding index
Query -> hybrid retrieve -> evidence pack
                              |
                              +--> claim linker
                              +--> conflict finder
                              +--> extractive summary
                              +--> optional local generator
UI shows the conclusion, its label, and clickable source passages.
```

Domain logic lives in `backend/app`. The React app talks to the FastAPI routes under `/api`. See [docs/architecture.md](docs/architecture.md) and [docs/limitations.md](docs/limitations.md).

## Configuration

`.env.example` lists the settings the application reads. There is no paid API key. Local generation stays off unless `LOCAL_GENERATION_ENABLED=true` and a local Ollama-compatible runtime is available.

## Screenshots

These screenshots are from the running local application with the sample corpus loaded.

![Collection desk](screenshots/01-collection-desk.png)

![Text inspection](screenshots/02-text-inspection.png)

![Search highlights](screenshots/03-search-highlights.png)

![Claim table](screenshots/04-claims-table.png)

![Unsupported claim](screenshots/05-unsupported-claim.png)

![Conflicts](screenshots/06-conflicts.png)

![Summary and evidence drawer](screenshots/07-summary-evidence.png)

![Fixed-corpus evaluation](screenshots/08-evaluation.png)

![Narrow collection desk](screenshots/09-narrow-desk.png)

![Narrow claim cards](screenshots/10-narrow-claims.png)

## Limitations

- Scanned PDFs without a text layer are stored and flagged. Local OCR is not included.
- Source-supported means a passage matched the claim. It does not mean the passage is true.
- Conflict detection looks for disagreeing figures and dates on a small set of topics. It is not a general fact checker.
- Hashing embeddings are a fallback, not a substitute for MiniLM quality.
- The application is a single-user local demo. It has no multi-user authentication.
- Optional local generation depends on a user-installed runtime and can still produce unsupported sentences. Those sentences stay labeled unsupported.

## License

Application code is MIT. Sample corpus documents are CC0. See `LICENSE` and `sample-corpus/LICENSE.md`.
