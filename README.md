# AI Research Assistant

Local research workspace for importing documents, inspecting extracted text, and later tying conclusions to source passages.

Milestone 1 covers collections, upload, parsing, and text inspection. Later milestones add search, claims, evidence labels, and summaries.

## Run

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
.venv/bin/python scripts/build_sample_corpus.py
.venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
cd frontend && npm run dev
```

Open http://127.0.0.1:5173. No paid API key is required.
