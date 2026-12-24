.PHONY: install install-backend install-frontend seed fetch-model dev-api dev-web test test-backend test-frontend eval

install: install-backend install-frontend

install-backend:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r backend/requirements.txt

install-frontend:
	cd frontend && npm install

fetch-model:
	.venv/bin/python scripts/fetch_model.py

seed:
	.venv/bin/python scripts/build_sample_corpus.py
	.venv/bin/python scripts/seed.py

dev-api:
	.venv/bin/uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

dev-web:
	cd frontend && npm run dev

test: test-backend

test-backend:
	cd backend && ../.venv/bin/pytest tests -q

eval:
	.venv/bin/python scripts/run_evaluation.py
