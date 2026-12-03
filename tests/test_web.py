from __future__ import annotations

import storage
from fastapi.testclient import TestClient

import web.server as server
from lab.objects import ObjectsModelUnavailable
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


def test_objects_demo_is_archived_and_exported(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post("/api/analyze/objects/demo")
    assert response.status_code == 200
    payload = response.json()
    assert payload["category"] == "objects"
    assert payload["status"] == "complete"
    assert payload["model"]["task"] == "detection"
    assert payload["model"]["model_id"] == "hustvl/yolos-tiny"
    assert payload["detections"], "demo frame must contain real detector boxes"
    assert {d["class_name"] for d in payload["detections"]} <= {
        "person", "car", "truck", "bus", "motorcycle", "bicycle",
    }
    assert all(0 <= d["confidence"] <= 1 for d in payload["detections"])
    assert client.get(payload["image_url"]).status_code == 200

    exported = client.get(payload["json_url"])
    assert exported.status_code == 200
    assert exported.json()["detections"] == payload["detections"]
    assert client.get(payload["pdf_url"]).content.startswith(b"%PDF")

    filtered = client.get("/api/archive?category=objects").json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["analysis_id"] == payload["analysis_id"]

    again = client.post("/api/analyze/objects/demo")
    assert again.json()["analysis_id"] == payload["analysis_id"]


def test_objects_model_unavailable_returns_503(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    monkeypatch.setattr(server, "OBJECTS_MODEL_FILE", tmp_path / "missing.onnx")
    client = TestClient(app)
    demo = client.post("/api/analyze/objects/demo")
    assert demo.status_code == 503
    assert "недоступен" in demo.json()["detail"]

    def missing(*args, **kwargs):
        raise ObjectsModelUnavailable("weights missing")

    monkeypatch.setattr(server, "analyze_objects", missing)
    client = TestClient(app)
    response = client.post(
        "/api/analyze/objects",
        files={"file": ("frame.jpg", b"whatever", "image/jpeg")},
    )
    assert response.status_code == 503
    assert "недоступен" in response.json()["detail"]


def test_objects_upload_rejects_corrupt_image(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post(
        "/api/analyze/objects",
        files={"file": ("broken.jpg", b"not an image", "image/jpeg")},
    )
    assert response.status_code == 422
    assert "изображение" in response.json()["detail"]


def test_upload_rejects_unknown_format(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post(
        "/api/analyze",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400
