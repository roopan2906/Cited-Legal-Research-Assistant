"""Tests for the Day 3 document library (upload, detail, section tree, search)."""

import pytest
from fastapi.testclient import TestClient

from backend.app.library import UploadError, _sanitize_filename
from backend.app.main import app
from backend.app.database import get_db


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---- Unit-level: filename sanitisation ----

def test_sanitize_filename_strips_path_and_unsafe_chars():
    assert _sanitize_filename("../../etc/passwd") == "passwd"
    assert _sanitize_filename("My Act 2000.pdf") == "My Act 2000.pdf"
    with pytest.raises(UploadError):
        _sanitize_filename("")


# ---- Document listing & detail ----

def test_document_listing(client):
    resp = client.get("/api/documents")
    assert resp.status_code == 200
    docs = resp.json()
    assert len(docs) >= 2
    assert all("section_count" in d for d in docs)


def test_document_detail_section_tree(client):
    docs = client.get("/api/documents").json()
    doc_id = docs[0]["id"]
    resp = client.get(f"/api/documents/{doc_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["section_count"] == len(data["sections"])
    assert len(data["sections"]) >= 1
    for sec in data["sections"]:
        assert "section_number" in sec
        assert "citation_label" in sec


def test_document_detail_not_found(client):
    assert client.get("/api/documents/999999").status_code == 404


# ---- Individual section retrieval ----

def test_section_detail_returns_full_text(client):
    doc = client.get("/api/documents").json()[0]
    detail = client.get(f"/api/documents/{doc['id']}").json()
    section_id = detail["sections"][0]["id"]
    resp = client.get(f"/api/sections/{section_id}")
    assert resp.status_code == 200
    sec = resp.json()
    assert sec["id"] == section_id
    assert sec["body"]
    assert sec["document_title"]


def test_section_not_found(client):
    assert client.get("/api/sections/999999").status_code == 404


# ---- Document search ----

def test_document_search_finds_matches(client):
    resp = client.get("/api/documents/search?q=compensation")
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) >= 1
    assert "document" in results[0]
    assert "matched_sections" in results[0]


def test_document_search_empty_query_returns_empty(client):
    resp = client.get("/api/documents/search?q=")
    assert resp.status_code == 200
    assert resp.json() == []


# ---- Upload ----

def test_upload_valid_document(client, tmp_path):
    content = (
        "SYNTHETIC TEST DATA\n"
        "1. Short title.\n"
        "This is a synthetic uploaded act for testing.\n\n"
        "99. Uploaded section.\n"
        "A synthetic provision added via the upload endpoint.\n"
    ).encode("utf-8")
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("UPLOAD_synthetic_act.txt", content, "text/plain")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["document_id"] is not None
    assert data["ingestion"]["sections_ingested"] >= 1


def test_upload_invalid_extension_rejected(client):
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("bad.exe", b"binary", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_upload_empty_file_rejected(client):
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert resp.status_code == 400


def test_upload_oversized_file_rejected(client, monkeypatch):
    # Build a payload larger than the cap without allocating 25 MB in the test.
    from backend.app import library

    monkeypatch.setattr(library, "MAX_UPLOAD_SIZE_BYTES", 10)
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("big.txt", b"x" * 11, "text/plain")},
    )
    assert resp.status_code == 400
    assert "too large" in resp.json()["detail"].lower()


# ---- Ingestion error handling ----

def test_unsupported_format_raises_upload_error():
    from pathlib import Path

    from backend.app.library import _validate_and_save_upload

    # .xyz is not an allowed extension -> UploadError.
    with pytest.raises(UploadError):
        _validate_and_save_upload(b"data", "doc.xyz", Path("/tmp"))
