from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kardon.agro import store as agro_store
from kardon.api.server import app
from kardon.core import demo_experience as demo
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def _models_ready() -> bool:
    return (ROOT / "models" / "yolos_tiny.onnx").exists() and (ROOT / "models" / "agro" / "plantdoc-efficientnet-b0-clean" / "model.onnx").exists()


def test_demo_pack_manifest_and_hashes() -> None:
    data = demo.manifest()
    assert data["schema"] == demo.PACK_SCHEMA
    assert data["version"] == "2.0.1"
    assert len(data["scenarios"]) >= 13
    assert len(data["materials"]) >= 70
    assert {item["id"] for item in data["presentations"]} == {"quick", "full", "science"}
    problems = demo.verify_pack(data)
    assert problems == []
    for material in data["materials"]:
        assert material["license"]
        assert material["sha256"]
        assert material["source"]
        assert (demo.pack_root() / material["path"]).is_file()
    # No full datasets or heavy weights inside the demo pack.
    total = sum(item["bytes"] for item in data["materials"])
    assert 5_000_000 < total < 60_000_000


@pytest.mark.requires_models
def test_demo_isolation_lifecycle_and_real_inference() -> None:
    if not _models_ready():
        pytest.skip("local model pack is not installed")
    media_before = sorted(p.name for p in Path(demo.main_data_dir()).glob("uploads/*"))
    fields_before = [str(item["field_id"]) for item in agro_store.list_fields()]
    projects_before = [str(item["id"]) for item in workspace.list_projects()]

    status = client.get("/api/demo/status").json()
    assert "pack" in status and "visible" in status
    catalog = client.get("/api/demo/catalog").json()
    assert catalog["scenarios"] and catalog["materials"]
    material = client.get("/api/demo/materials/plant_field_tomato_early_blight")
    assert material.status_code == 200 and material.content[:2] == b"\xff\xd8"

    # Visibility is a main-profile setting and does not delete demo data.
    hidden = client.post("/api/demo/visibility", json={"visible": False}).json()
    assert hidden["visible"] is False
    shown = client.post("/api/demo/visibility", json={"visible": True}).json()
    assert shown["visible"] is True

    prepared = client.post("/api/demo/prepare?wait=true").json()
    assert prepared["prepared"] is True, prepared.get("error")
    assert prepared["phase"] == "ready"
    summary = prepared["summary"]
    counts = summary["counts"]
    assert counts["fields"] == 4
    assert counts["biolab_observations"] == 18
    assert counts["documents"] == 8
    assert len(summary["observations"]) == 9
    assert summary["biolab"]["study_id"]

    # Real demo data lives in an isolated profile, never in the main database.
    assert [str(item["field_id"]) for item in agro_store.list_fields()] == fields_before
    assert [str(item["id"]) for item in workspace.list_projects()] == projects_before
    profile = demo.demo_data_dir()
    assert demo.demo_results_db().is_file()
    assert profile.resolve() != Path(demo.main_data_dir()).resolve()

    # Proxy returns real worker data with rewritten media URLs.
    overview = client.get("/api/demo/backend/api/intelligence/overview")
    assert overview.status_code == 200
    overview_data = overview.json()
    assert overview_data["organization"]["name"] == "Учебное хозяйство KARDON"
    assert overview_data["counts"]["fields"] == 4
    field_id = summary["fields"][0]["field_id"]
    detail = client.get(f"/api/demo/backend/api/intelligence/fields/{field_id}")
    assert detail.status_code == 200
    timeline = detail.json()["timeline"]
    assert len(timeline["series"]) >= 2
    study = client.get(f"/api/demo/backend/api/biolab/studies/{summary['biolab']['study_id']}")
    assert study.status_code == 200
    study_data = study.json()
    assert len(study_data["observations"]) == 18
    assert any(item.get("available") for item in study_data["comparisons"])
    docs = client.get("/api/demo/backend/api/documents").json()["documents"]
    assert len(docs) == 8
    assert any("пшениц" in (doc.get("snippet") or "").lower() for doc in client.get("/api/demo/backend/api/search/hybrid?q=пшеница").json()["results"])

    # Real installed detector runs through the proxy on a packaged photo.
    photo = client.get("/api/demo/materials/objects_porlamar_street").content
    live = client.post(
        "/api/demo/backend/api/analyze/objects",
        files={"file": ("porlamar_street.webp", photo, "image/webp")},
    )
    assert live.status_code == 200, live.text
    payload = live.json()
    assert payload["model"]["model_id"] == "hustvl/yolos-tiny"
    assert len(payload["detections"]) >= 5
    assert payload["image_url"].startswith("/api/demo/backend/api/analysis/")
    image = client.get(payload["image_url"])
    assert image.status_code == 200

    # Reports use the existing engine; PDF is a real document.
    economics = client.get(f"/api/demo/backend/api/intelligence/reports/economics/{field_id}.pdf")
    assert economics.status_code == 200 and economics.content[:4] == b"%PDF"

    # Delete removes only demo data; main profile stays intact.
    deleted = client.post("/api/demo/delete").json()
    assert deleted["prepared"] is False
    assert deleted["profile_exists"] is False
    assert not demo.profile_root().exists()
    assert [str(item["field_id"]) for item in agro_store.list_fields()] == fields_before
    assert [str(item["id"]) for item in workspace.list_projects()] == projects_before
    media_after = sorted(p.name for p in Path(demo.main_data_dir()).glob("uploads/*"))
    assert media_after == media_before
