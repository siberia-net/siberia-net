from __future__ import annotations

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from kardon.api import studio_api
from kardon.api.server import app
from kardon.core import workspace

client = TestClient(app)


def _png(color=(60, 120, 70)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (320, 240), color).save(buffer, format="PNG")
    return buffer.getvalue()


def test_imagery_upload_bounds_and_delete(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KARDON_DATA_DIR", str(tmp_path / "data"))
    project = workspace.create_project("Снимки поля")

    empty = client.get(f"/api/projects/{project['id']}/imagery")
    assert empty.status_code == 200
    assert empty.json() == {"items": []}

    uploaded = client.post(
        "/api/imagery",
        data={
            "project_id": project["id"],
            "name": "Снимок 12 июня",
            "south": "55.70",
            "west": "37.50",
            "north": "55.80",
            "east": "37.70",
        },
        files={"file": ("field.png", _png(), "image/png")},
    )
    assert uploaded.status_code == 200, uploaded.text
    item = uploaded.json()
    assert item["width"] == 320 and item["height"] == 240
    assert item["bounds"] == [55.70, 37.50, 55.80, 37.70]
    assert item["url"] == f"/api/imagery/{item['id']}/file"
    assert len(item["sha256"]) == 64

    listed = client.get(f"/api/projects/{project['id']}/imagery").json()["items"]
    assert [entry["id"] for entry in listed] == [item["id"]]

    file_response = client.get(item["url"])
    assert file_response.status_code == 200
    assert file_response.headers["content-type"].startswith("image/png")

    unbound = client.post(
        "/api/imagery",
        data={"project_id": project["id"]},
        files={"file": ("later.png", _png((10, 20, 30)), "image/png")},
    )
    assert unbound.status_code == 200
    second = unbound.json()
    assert second["bounds"] is None

    patched = client.patch(f"/api/imagery/{second['id']}", json={"bounds": [55.1, 37.1, 55.2, 37.2], "name": "Привязан"})
    assert patched.status_code == 200
    assert patched.json()["bounds"] == [55.1, 37.1, 55.2, 37.2]
    assert patched.json()["name"] == "Привязан"
    cleared = client.patch(f"/api/imagery/{second['id']}", json={"bounds": None})
    assert cleared.json()["bounds"] is None

    assert client.delete(f"/api/imagery/{item['id']}").json() == {"ok": True}
    assert client.get(item["url"]).status_code == 404
    assert len(client.get(f"/api/projects/{project['id']}/imagery").json()["items"]) == 1


def test_imagery_rejects_bad_input(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KARDON_DATA_DIR", str(tmp_path / "data"))
    project = workspace.create_project("Проверка")

    bad_bounds = client.post(
        "/api/imagery",
        data={"project_id": project["id"], "south": "55.9", "west": "37.1", "north": "55.1", "east": "37.2"},
        files={"file": ("a.png", _png(), "image/png")},
    )
    assert bad_bounds.status_code == 400
    partial = client.post(
        "/api/imagery",
        data={"project_id": project["id"], "south": "55.1"},
        files={"file": ("a.png", _png(), "image/png")},
    )
    assert partial.status_code == 400
    bad_ext = client.post(
        "/api/imagery",
        data={"project_id": project["id"]},
        files={"file": ("a.exe", b"MZ", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    mismatch = client.post(
        "/api/imagery",
        data={"project_id": project["id"]},
        files={"file": ("fake.jpg", _png(), "image/jpeg")},
    )
    assert mismatch.status_code == 400
    broken = client.post(
        "/api/imagery",
        data={"project_id": project["id"]},
        files={"file": ("broken.png", b"not-a-png", "image/png")},
    )
    assert broken.status_code == 400
    missing_project = client.post(
        "/api/imagery",
        data={"project_id": "PRJ-нет"},
        files={"file": ("a.png", _png(), "image/png")},
    )
    assert missing_project.status_code in {400, 404}
    assert studio_api.imagery.list_images(project["id"]) == []


def test_parcel_imagery_and_demo_isolation(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("KARDON_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("KARDON_RESULTS_DB", raising=False)
    created = client.post("/api/platform/enterprises", json={"name": "Полевой участок", "profile": "crop"})
    assert created.status_code == 200, created.text
    eid = created.json()["id"]
    parcel = client.post("/api/platform/parcels", params={"enterprise_id": eid}, json={"name": "Северный клин", "area_ha": 12, "status": "candidate"}).json()
    empty = client.get(f"/api/platform/parcels/{parcel['id']}/imagery")
    assert empty.status_code == 200 and empty.json() == {"items": []}
    uploaded = client.post(
        f"/api/platform/parcels/{parcel['id']}/imagery",
        data={"name": "Аэрофотоснимок", "source": "дрон", "south": "55.70", "west": "37.50", "north": "55.80", "east": "37.70"},
        files={"file": ("field.png", _png(), "image/png")},
    )
    assert uploaded.status_code == 200, uploaded.text
    record = uploaded.json()
    assert record["parcel_id"] == parcel["id"] and record["enterprise_id"] == eid
    assert record["project_id"] == "" and record["bounds"] == [55.7, 37.5, 55.8, 37.7]
    listed = client.get(f"/api/platform/parcels/{parcel['id']}/imagery").json()["items"]
    assert [item["id"] for item in listed] == [record["id"]]

    bad = client.post(
        f"/api/platform/parcels/{parcel['id']}/imagery",
        data={"south": "55.70"},
        files={"file": ("field.png", _png(), "image/png")},
    )
    assert bad.status_code == 422

    demo = client.post("/api/platform/demo/seed", json={"scenario": "mixed", "force": True}).json()
    demo_parcel = client.get("/api/platform/parcels", params={"enterprise_id": demo["enterprise_id"]}).json()["items"][0]
    denied = client.post(
        f"/api/platform/parcels/{demo_parcel['id']}/imagery",
        data={"name": "Нельзя"},
        files={"file": ("field.png", _png(), "image/png")},
    )
    assert denied.status_code == 422, denied.text
    assert client.get(f"/api/platform/parcels/{demo_parcel['id']}/imagery").json() == {"items": []}
    assert client.delete(f"/api/imagery/{record['id']}").status_code == 200
