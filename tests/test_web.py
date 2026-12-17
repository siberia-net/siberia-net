from __future__ import annotations

from pathlib import Path

from kardon.core import jobs, storage
from fastapi.testclient import TestClient

import kardon.api.server as server
from kardon.lab.objects import ObjectsModelUnavailable
from kardon.api.server import app


def test_health_and_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True
    archive = client.get("/api/archive")
    assert archive.status_code == 200
    assert archive.json()["items"] == []


def test_archive_hides_records_without_image_files(tmp_path, monkeypatch):
    from tests.test_schema import make

    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    storage.save(make(analysis_id="SBN-MISSING"), db_path=tmp_path / "results.db")
    client = TestClient(app)
    payload = client.get("/api/archive").json()
    assert payload["items"] == []
    assert payload["total"] == 0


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
    monkeypatch.setattr(server, "OBJECTS_MODEL_FILE", tmp_path / "missing.onnx")
    client = TestClient(app)
    response = client.post("/api/analyze/objects/demo")
    assert response.status_code == 200
    payload = response.json()
    assert payload["category"] == "objects"
    assert payload["status"] == "complete"
    assert payload["model"]["task"] == "detection"
    assert payload["model"]["model_id"] == "hustvl/yolos-tiny"
    assert payload["model"]["runtime"] == "prepared-replay"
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


def test_objects_model_unavailable_degrades_to_fire_analysis(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    monkeypatch.setattr(server, "OBJECTS_MODEL_FILE", tmp_path / "missing.onnx")
    client = TestClient(app)
    def missing(*args, **kwargs):
        raise ObjectsModelUnavailable("weights missing")

    monkeypatch.setattr(server, "analyze_objects", missing)
    image = (server.STATIC / "media" / "objects-street.webp").read_bytes()
    response = client.post(
        "/api/analyze/objects",
        files={"file": ("frame.webp", image, "image/webp")},
    )
    assert response.status_code == 200
    assert response.json()["degraded"] == "objects_model_unavailable"
    assert response.json()["analysis_id"].startswith("SBN-")


def test_objects_upload_rejects_corrupt_image(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post(
        "/api/analyze/objects",
        files={"file": ("broken.jpg", b"not an image", "image/jpeg")},
    )
    assert response.status_code == 422
    assert "изображение" in response.json()["detail"]


def test_demo_project_is_ready_and_reviewed(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    first = client.get("/api/demo-project")
    assert first.status_code == 200
    project = first.json()
    assert project["name"].startswith("Демонстрационный осмотр")
    assert len(project["series"]) == 2
    assert project["stats"]["ready"] == 2
    assert project["stats"]["waiting"] == 0
    findings = 0
    for series in project["series"]:
        item = series["items"][0]
        assert item["status"] == "ready"
        assert item["reviews"]["0"]["decision"] == "confirm"
        findings += len(client.get(f"/api/analysis/{item['analysis_id']}").json()["detections"])
    assert findings > 0
    again = client.get("/api/demo-project").json()
    assert again["id"] == project["id"]
    assert len(again["series"]) == 2


def test_filters_undo_demo_copy_and_template_report(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    demo = client.get("/api/demo-project").json()
    demo_ids = {
        item["analysis_id"]
        for series in demo["series"]
        for item in series["items"]
    }

    copied = client.post("/api/demo-project/copy", json={"key": "tab-a"})
    assert copied.status_code == 200
    project = copied.json()
    assert project["is_copy"] is True
    assert project["id"] != demo["id"]
    copy_ids = {
        item["analysis_id"]
        for series in project["series"]
        for item in series["items"]
    }
    assert copy_ids and copy_ids.isdisjoint(demo_ids)
    assert project["stats"]["ready"] == 2

    same = client.post("/api/demo-project/copy", json={"key": "tab-a"})
    assert same.json()["id"] == project["id"]

    analysis_id = next(iter(copy_ids))
    review = client.delete(f"/api/analysis/{analysis_id}/reviews/0")
    assert review.status_code == 200
    assert review.json()["restored"] is None
    assert "0" not in client.get(f"/api/analysis/{analysis_id}/reviews").json()["items"]
    assert client.delete(f"/api/analysis/{analysis_id}/reviews/0").status_code == 404
    # исходный общий пример не затронут
    shared = client.get("/api/demo-project").json()
    shared_id = next(
        item["analysis_id"] for series in shared["series"] for item in series["items"]
    )
    assert "0" in client.get(f"/api/analysis/{shared_id}/reviews").json()["items"]

    saved = client.post(
        f"/api/projects/{project['id']}/filters",
        json={"name": "Только люди", "payload": {"class": "person", "status": "pending"}},
    )
    assert saved.status_code == 200
    filters = client.get(f"/api/projects/{project['id']}/filters").json()["items"]
    assert filters[0]["payload"]["class"] == "person"
    assert client.delete(f"/api/filters/{filters[0]['id']}").json()["deleted"] is True

    templates = client.get("/api/report-templates").json()["items"]
    assert {entry["id"] for entry in templates} >= {
        "template-object-inspection", "template-two-visits",
    }
    ordered = sorted(copy_ids, reverse=True)
    report = client.post(
        "/api/reports",
        json={
            "analysis_ids": ordered,
            "title": "Проверка шаблона",
            "template_id": "template-object-inspection",
            "frame_order": ordered,
        },
    )
    assert report.status_code == 200
    assert report.json()["frames"] == 2


def test_workspace_project_batch_review_and_report(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    monkeypatch.setattr(server, "OBJECTS_MODEL_FILE", tmp_path / "missing.onnx")

    def recorded_inference(path, source_id, persist=True, **kwargs):
        return server._analyze_demo_objects(Path(path), source_id, "objects-street.webp")

    # Batch processing goes through kardon.core.jobs, not through the single-frame
    # helper on the server module. Patch the seam actually used by the queue.
    monkeypatch.setattr(jobs, "analyze_objects", recorded_inference)
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Осмотр", "description": "Демо"})
    assert project.status_code == 200
    project_id = project.json()["id"]

    series = client.post(
        f"/api/projects/{project_id}/series",
        json={"name": "Май", "captured_at": "2026-05-12"},
    )
    assert series.status_code == 200
    series_id = series.json()["id"]

    image = (server.STATIC / "media" / "objects-street.webp").read_bytes()
    batch = client.post(
        f"/api/series/{series_id}/batch",
        files=[("files", ("street.webp", image, "image/webp"))],
    )
    assert batch.status_code == 200
    items = batch.json()["series"]["items"]
    assert len(items) == 1

    detail = client.get(f"/api/series/{series_id}").json()
    entry = detail["items"][0]
    assert entry["status"] == "ready", entry.get("error") or entry
    assert entry["summary"]["analysis_id"].startswith("SBN-")
    analysis_id = entry["analysis_id"]
    analysis = client.get(f"/api/analysis/{analysis_id}").json()
    assert analysis["category"] == "objects"
    assert analysis["detections"]

    review = client.put(
        f"/api/analysis/{analysis_id}/reviews",
        json={"index": 0, "decision": "confirm", "note": "проверено"},
    )
    assert review.status_code == 200
    assert client.get(f"/api/analysis/{analysis_id}").json()["reviews"]["0"]["decision"] == "confirm"
    exported = client.get(f"/api/analysis/{analysis_id}/json").json()
    assert exported["reviews"]["0"]["note"] == "проверено"

    queue = client.get("/api/queue").json()["items"]
    assert queue[0]["series_name"] == "Май"
    assert queue[0]["project_name"] == "Осмотр"

    report = client.post(
        "/api/reports",
        json={"analysis_ids": [analysis_id], "title": "Майский осмотр", "project_id": project_id},
    )
    assert report.status_code == 200
    payload = report.json()
    assert payload["frames"] == 1
    assert client.get(payload["pdf_url"]).content.startswith(b"%PDF")
    assert client.get(payload["csv_url"]).content.startswith(b"\xef\xbb\xbf")
    assert client.get(payload["zip_url"]).content.startswith(b"PK")
    manifest = client.get(payload["json_url"]).json()
    assert manifest["frames"][0]["reviews"]["0"]["decision"] == "confirm"


def test_upload_rejects_unknown_format(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DEFAULT_DB", tmp_path / "results.db")
    client = TestClient(app)
    response = client.post(
        "/api/analyze",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 400

def test_spa_shell_is_not_cached() -> None:
    client = TestClient(app)
    response = client.get("/agro")
    assert response.status_code == 200
    assert response.headers.get("cache-control") == "no-cache"
