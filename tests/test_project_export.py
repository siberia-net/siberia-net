from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from kardon.api.server import app

client = TestClient(app)


def _leaf() -> bytes:
    image = Image.new("RGB", (320, 320), (238, 238, 232))
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 35, 270, 290), fill=(70, 140, 66))
    for index in range(3):
        x = 110 + (index % 2) * 90
        y = 120 + (index // 2) * 80
        draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill=(120, 84, 38))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def test_project_export_import_roundtrip() -> None:
    project = client.post("/api/projects", json={"name": "Экспорт-тест", "description": "архив"}).json()
    project_id = project["id"]
    field = client.post(
        "/api/agro/fields",
        json={"name": "Поле архива", "crop": "Пшеница", "season": "2026", "area_ha": 10, "project_id": project_id},
    ).json()["field"]
    field_id = field["field_id"]
    task = client.post(
        "/api/tasks",
        json={"title": "Проверить край поля", "field_id": field_id, "project_id": project_id, "kind": "survey"},
    ).json()["task"]
    observation_id = ""
    model = client.get("/api/agro/model").json()
    if model.get("available"):
        diagnosis = client.post(
            "/api/agro/diagnose",
            files={"file": ("leaf.jpg", _leaf(), "image/jpeg")},
            data={"field_id": field_id},
        )
        assert diagnosis.status_code == 200
        observation_id = diagnosis.json()["observation_id"]

    exported = client.get(f"/api/intelligence/projects/{project_id}/export.zip")
    assert exported.status_code == 200
    assert exported.headers["content-type"] == "application/zip"
    payload = exported.content
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        data = json.loads(archive.read("data.json"))
        assert manifest["schema"] == "kardon.project-export/1"
        assert manifest["project_id"] == project_id
        assert data["tables"]["projects"][0]["id"] == project_id
        assert any(row["field_id"] == field_id for row in data["tables"]["agro_fields"])
        assert any(row["id"] == task["id"] for row in data["tables"]["field_tasks"])
        if observation_id:
            assert manifest["counts"]["agro_observations"] == 1
            assert manifest["files"] and all(entry["sha256"] for entry in manifest["files"])
            for entry in manifest["files"]:
                assert entry["member"] in archive.namelist()

    # Re-importing the same archive never duplicates or overwrites existing data.
    again = client.post(
        "/api/intelligence/projects/import",
        files={"file": ("project.zip", payload, "application/zip")},
    )
    assert again.status_code == 200
    result = again.json()
    assert result["ok"] is True
    assert result["inserted"].get("projects", 0) == 0
    assert result["inserted"].get("agro_fields", 0) == 0
    assert result["skipped"].get("projects") == 1
    assert result["errors"] == []

    # A renamed copy imports as new rows while files are reused by checksum.
    import uuid

    suffix = uuid.uuid4().hex[:8]
    new_project = f"PRJ-imported-{suffix}"
    new_field = f"field-imported-{suffix}"
    new_task = f"task-imported-{suffix}"
    new_obs = f"obs-imported-{suffix}"
    replacements = {project_id: new_project, field_id: new_field, task["id"]: new_task}
    if observation_id:
        replacements[observation_id] = new_obs

    def replace_ids(value):
        if isinstance(value, str):
            return replacements.get(value, value)
        if isinstance(value, list):
            return [replace_ids(item) for item in value]
        if isinstance(value, dict):
            return {key: replace_ids(item) for key, item in value.items()}
        return value

    data = replace_ids(data)
    manifest["project_id"] = new_project
    copy_payload = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(payload)) as source, zipfile.ZipFile(copy_payload, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for name in source.namelist():
            if name == "manifest.json":
                target.writestr(name, json.dumps(manifest, ensure_ascii=False))
            elif name == "data.json":
                target.writestr(name, json.dumps(data, ensure_ascii=False))
            else:
                target.writestr(name, source.read(name))
    imported = client.post(
        "/api/intelligence/projects/import",
        files={"file": ("copy.zip", copy_payload.getvalue(), "application/zip")},
    )
    assert imported.status_code == 200
    result = imported.json()
    assert result["inserted"]["projects"] == 1
    assert result["inserted"]["agro_fields"] == 1
    assert result["inserted"]["field_tasks"] == 1
    if observation_id:
        assert result["inserted"]["agro_observations"] == 1
        assert result["files_restored"] + result["files_skipped"] >= 1
    assert client.get(f"/api/projects/{new_project}").status_code == 200
    detail = client.get(f"/api/intelligence/fields/{new_field}")
    assert detail.status_code == 200
    if observation_id:
        assert detail.json()["stats"]["observations_total"] == 1


def test_project_import_rejects_tampered_archive() -> None:
    project = client.post("/api/projects", json={"name": "Повреждённый архив"}).json()
    exported = client.get(f"/api/intelligence/projects/{project['id']}/export.zip")
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        data = json.loads(archive.read("data.json"))
    tampered = io.BytesIO()
    with zipfile.ZipFile(tampered, "w") as archive:
        archive.writestr("manifest.json", json.dumps({**manifest, "schema": "other/1"}))
        archive.writestr("data.json", json.dumps(data))
    bad = client.post(
        "/api/intelligence/projects/import",
        files={"file": ("bad.zip", tampered.getvalue(), "application/zip")},
    )
    assert bad.status_code == 422
    not_zip = client.post(
        "/api/intelligence/projects/import",
        files={"file": ("bad.zip", b"not a zip", "application/zip")},
    )
    assert not_zip.status_code == 422


def test_project_export_unknown_project_is_404() -> None:
    assert client.get("/api/intelligence/projects/PRJ-missing/export.zip").status_code == 404
