from __future__ import annotations

import storage
from fastapi.testclient import TestClient

from web.server import app


def test_health_and_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True
    archive = client.get("/api/archive")
    assert archive.status_code == 200
    assert archive.json()["items"] == []


def test_demo_analysis_and_files(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post("/api/analyze/demo")
    assert response.status_code == 200
    payload = response.json()
    assert payload["analysis_id"].startswith("SBN-")
    assert payload["image_url"]
    assert payload["json_url"]
    assert client.get(payload["image_url"]).status_code == 200
    assert client.get(payload["json_url"]).status_code == 200

    archive = client.get("/api/archive").json()
    assert len(archive["items"]) == 1
    assert archive["items"][0]["analysis_id"] == payload["analysis_id"]

    # the same demo asset is reused rather than creating a second record
    again = client.post("/api/analyze/demo")
    assert again.status_code == 200
    assert again.json()["analysis_id"] == payload["analysis_id"]
    assert len(client.get("/api/archive").json()["items"]) == 1


def test_upload_rejects_unknown_format(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post(
        "/api/analyze",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400
