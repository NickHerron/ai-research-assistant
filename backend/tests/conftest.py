from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    data_dir = tmp_path / "data"
    upload_dir = data_dir / "uploads"
    db_path = data_dir / "research.db"
    data_dir.mkdir()
    upload_dir.mkdir()
    monkeypatch.setattr(settings, "data_dir", data_dir)
    monkeypatch.setattr(settings, "upload_dir", upload_dir)
    monkeypatch.setattr(settings, "database_path", db_path)
    monkeypatch.setattr(settings, "embedding_backend", "hash")
    monkeypatch.setattr(settings, "local_generation_enabled", False)
    init_db(db_path)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def text_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "sample.pdf"
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "The 90th percentile lead concentration was 4.2 parts per billion.")
    document.save(path)
    document.close()
    return path


@pytest.fixture()
def scanned_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "scanned.pdf"
    source = pymupdf.open()
    page = source.new_page()
    page.insert_text((72, 72), "Handwritten field sheet")
    pixmap = page.get_pixmap()
    source.close()
    scanned = pymupdf.open()
    image_page = scanned.new_page(width=pixmap.width, height=pixmap.height)
    image_page.insert_image(image_page.rect, pixmap=pixmap)
    scanned.save(path)
    scanned.close()
    return path
