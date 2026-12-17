from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kardon.api.server import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def demo_enterprise():
    seeded = client.post("/api/platform/demo/seed", json={"force": True})
    assert seeded.status_code == 200, seeded.text
    eid = seeded.json()["enterprise_id"]
    yield eid
    client.post("/api/platform/demo/reset")


def test_demo_farm_overview_memory_land_and_reports(demo_enterprise):
    eid = demo_enterprise
    ov = client.get("/api/platform/overview", params={"enterprise_id": eid})
    assert ov.status_code == 200
    data = ov.json()
    assert data["enterprise"]["is_demo"] == 1
    assert len(data["departments"]) == 4 and len(data["fields"]) == 4 and len(data["parcels"]) == 5
    assert len(data["equipment"]) == 7
    states = data["equipment_state_counts"]
    assert states.get("operational", 0) >= 3 and states.get("attention") == 1 and states.get("retired") == 1 and states.get("insufficient_data") == 1
    assert data["expenses"]["total"] > 0 and data["documents_count"] >= 4
    # memory FTS without Ollama
    found = client.get("/api/platform/memory", params={"enterprise_id": eid, "query": "переувлажнение"}).json()
    assert found["total"] >= 1 and any("переувлажнение" in item["title"].lower() or "переувлажнение" in item["body"].lower() for item in found["items"])
    # old agronomist memory is linked to North field card
    field_id = next(item["id"] for item in data["fields"] if "Северный" in item["name"])
    field = client.get(f"/api/platform/fields/{field_id}").json()
    assert any("2022" in entry["body"] for entry in field["memory"])
    assert field["documents"] and field["parcels"] if "parcels" in field else True
    # candidate land assessment editable and PDF
    candidate = next(item for item in data["parcels"] if item["status"] == "candidate")
    parcel = client.get(f"/api/platform/parcels/{candidate['id']}").json()
    assert parcel["missing"] and parcel["assets"] and parcel["total_cost"] > 0
    upd = client.patch(f"/api/platform/parcels/{candidate['id']}", json={"cost_assumptions": {"Обследование": 10000, "Расчистка": 20000}})
    assert upd.status_code == 200 and upd.json()["total_cost"] == 30000
    for url in (
        f"/api/platform/reports/enterprise.pdf?enterprise_id={eid}",
        f"/api/platform/reports/field/{field_id}.pdf",
        f"/api/platform/reports/parcel/{candidate['id']}.pdf",
        "/api/platform/reports/equipment/eqp-drone.pdf",
    ):
        pdf = client.get(url)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF", url
    assert "kardon.open-farm/1.0" in client.get("/api/platform/export", params={"enterprise_id": eid}).text
    assert client.get("/api/platform/export", params={"enterprise_id": eid, "format": "geojson"}).status_code == 200


def test_equipment_health_safety_demo_and_isolation(demo_enterprise):
    eid = demo_enterprise
    before = client.get("/api/platform/overview", params={"enterprise_id": eid}).json()["equipment_state_counts"]
    assert before["operational"] >= 3
    assert client.post("/api/platform/safety/demo/start", json={"equipment_id": "eqp-drone"}).json()["state"] == "running"
    fault = client.post("/api/platform/safety/demo/fault", json={"equipment_id": "eqp-drone"})
    assert fault.status_code == 200
    payload = fault.json()
    assert payload["health"]["state"] == "check" and payload["operation"]["state"] == "awaiting_confirmation"
    assert client.post("/api/platform/safety/demo/confirm-resume", json={"equipment_id": "eqp-drone", "confirm": False, "confirmed_by": ""}).status_code == 403
    resumed = client.post("/api/platform/safety/demo/confirm-resume", json={"equipment_id": "eqp-drone", "confirm": True, "confirmed_by": "Учебный инженер", "conclusion": "Проверено"})
    assert resumed.status_code == 200
    assert resumed.json()["health"]["state"] == "operational" and resumed.json()["operation"]["state"] == "running"
    reset = client.post("/api/platform/safety/demo/reset", json={"equipment_id": "eqp-drone"})
    assert reset.status_code == 200 and reset.json()["health"]["state"] == "operational"
    # main real enterprise is untouched by demo data
    boot = client.get("/api/platform/boot").json()
    real_id = next(item["id"] for item in boot["enterprises"] if not item["is_demo"])
    real = client.get("/api/platform/overview", params={"enterprise_id": real_id}).json()
    assert real["enterprise"]["is_demo"] == 0
    assert not any(item.get("name") == "АгроДрон-1 · учебный опрыскиватель" for item in real["equipment"])


@pytest.mark.requires_models
def test_plant_diagnosis_evidence_review_and_memory_creation(demo_enterprise):
    eid = demo_enterprise
    asset = ROOT / "platform_demo" / "plants" / "plant_field_tomato_early_blight.jpg"
    assert asset.is_file()
    diag = client.post(
        "/api/platform/plants/diagnose",
        data={"enterprise_id": eid, "observed_at": "2026-06-18", "author": "Тест"},
        files={"file": ("leaf.jpg", asset.read_bytes(), "image/jpeg")},
    )
    assert diag.status_code == 200, diag.text
    obs = diag.json()
    assert obs["payload"]["crop"] == "Томат" and obs["payload"]["confidence"] > 0.5
    assert obs["payload"]["specialist_review_required"] is True
    review = client.post(f"/api/platform/observations/{obs['id']}/review", json={"action": "correct", "crop": "Томат", "disease": "проверено", "reviewer": "Тест"})
    assert review.status_code == 200 and review.json()["review_status"] == "corrected"
    created = client.post("/api/platform/memory", json={"enterprise_id": eid, "title": "Проверка памяти", "body": "Наблюдение после дождя", "kind": "observation", "category": "field", "author": "Агроном", "tags": ["дождь"], "linked": [{"entity_type": "equipment", "entity_id": "eqp-drone"}]})
    assert created.status_code == 200
    mid = created.json()["id"]
    detail = client.get(f"/api/platform/memory/{mid}").json()
    assert detail["history"] and detail["links"]
    assert client.post(f"/api/platform/memory/{mid}/archive").status_code == 200
    assert client.get(f"/api/platform/memory/{mid}").json()["status"] == "archived"
    assert client.post(f"/api/platform/memory/{mid}/restore").status_code == 200


def test_parcel_materials_real_upload_link_view_and_unlink():
    eid = client.post("/api/platform/enterprises", json={"name": "Участок с PLY", "profile": "crop"}).json()["id"]
    parcel = client.post(f"/api/platform/parcels?enterprise_id={eid}", json={"name": "Поле с моделью", "crop": "Томат", "area_ha": 1}).json()
    pid = parcel["id"]
    empty = client.get(f"/api/platform/parcels/{pid}/materials")
    assert empty.status_code == 200 and empty.json()["items"] == [] and empty.json()["total_assets"] == 0
    assert client.post(f"/api/platform/parcels/{pid}/materials", data={"name": "Плохой файл"}, files={"file": ("x.txt", b"bad", "text/plain")}).status_code == 400
    asset = (ROOT / "platform_demo" / "terrain" / "field_surface_educational.ply").read_bytes()
    uploaded = client.post(
        f"/api/platform/parcels/{pid}/materials",
        data={"name": "Реальное облако точек", "source": "тестовый PLY"},
        files={"file": ("field-surface.ply", asset, "application/octet-stream")},
    )
    assert uploaded.status_code == 200, uploaded.text
    model = uploaded.json()
    assert model["format"] == "ply" and model["points"] == 37400 and model["is_demo"] is False
    assert model["source"] == "тестовый PLY" and len(model["sha256"]) == 64
    linked = client.get(f"/api/platform/parcels/{pid}/materials").json()
    assert linked["total_assets"] == 1 and len(linked["items"]) == 1
    assert linked["items"][0]["id"] == model["id"] and model["sha256"] == linked["items"][0]["sha256"]
    parcel_after = client.get(f"/api/platform/parcels/{pid}").json()
    assert parcel_after["assets"] == [f"terrain:{model['id']}"]
    raw_file = client.get(f"/api/terrain/models/{model['id']}/file")
    assert raw_file.status_code == 200 and raw_file.content == asset
    unlinked = client.delete(f"/api/platform/parcels/{pid}/materials/{model['id']}")
    assert unlinked.status_code == 200 and unlinked.json()["removed"] == model["id"]
    assert client.get(f"/api/platform/parcels/{pid}/materials").json()["items"] == []
    assert client.get(f"/api/platform/parcels/{pid}").json()["assets"] == []
    assert client.get(f"/api/terrain/models/{model['id']}/file").status_code == 200
    assert client.delete(f"/api/terrain/models/{model['id']}").status_code == 200
    doc_upload = client.post(
        "/api/platform/documents/upload",
        data={"enterprise_id": eid, "title": "Протокол участка", "source": "пользовательский TXT", "entity_type": "parcel", "entity_id": pid},
        files={"file": ("parcel-report.txt", "pH 5.4 — учебное измерение".encode("utf-8"), "text/plain")},
    )
    assert doc_upload.status_code == 200, doc_upload.text
    doc = doc_upload.json()
    assert doc["title"] == "Протокол участка" and "pH 5.4" in doc["ocr_text"]
    linked_docs = client.get(f"/api/platform/parcels/{pid}/materials").json()
    assert [item["id"] for item in linked_docs["documents"]] == [doc["id"]]
    assert any(item["id"] == doc["id"] for item in client.get(f"/api/platform/parcels/{pid}").json()["documents"])
    doc_file = client.get(f"/api/platform/documents/{doc['id']}/file")
    assert doc_file.status_code == 200 and "pH 5.4" in doc_file.text


def test_parcel_evidence_protocol_missing_corrected_and_pdf():
    from io import BytesIO

    from pypdf import PdfReader

    eid = client.post("/api/platform/enterprises", json={"name": "Участок с протоколом", "profile": "crop"}).json()["id"]
    parcel = client.post(f"/api/platform/parcels?enterprise_id={eid}", json={"name": "Поле №1", "crop": "Пшеница", "area_ha": 2.5}).json()
    pid = parcel["id"]
    empty = client.get(f"/api/platform/parcels/{pid}").json()
    assert empty["soil"] == {} and empty["climate"] == {}

    doc = client.post(
        "/api/platform/documents/upload",
        data={"enterprise_id": eid, "title": "Учебный лабораторный протокол № 1", "source": "учебный TXT", "entity_type": "parcel", "entity_id": pid},
        files={"file": ("protocol.txt", "Учебный протокол № 1\npH KCl 5.4\nФосфор P 45 мг/кг\nАзот N не определялся\n".encode("utf-8"), "text/plain")},
    )
    assert doc.status_code == 200 and "pH KCl 5.4" in doc.json()["ocr_text"]

    soil = {
        "ph_kcl": 5.4,
        "p_mg_kg": 45,
        "organic_pct": 3.1,
        "source": "Учебный лабораторный протокол № 1",
        "method": "ГОСТ 26483-85 (учебный)",
        "measured_at": "2026-06-15",
        "note": "Азот N в протоколе не определялся",
    }
    climate = {
        "avg_temp_c": 18.2,
        "precipitation_mm_year": 420,
        "source": "Учебная метеостанция",
        "measured_at": "2020–2024",
    }
    saved = client.patch(f"/api/platform/parcels/{pid}", json={"soil": soil, "climate": climate})
    assert saved.status_code == 200
    body = saved.json()
    assert body["soil"]["ph_kcl"] == 5.4 and "n_mg_kg" not in body["soil"]
    assert body["soil"].get("confirmed") is not True
    assert any(item["id"] == doc.json()["id"] for item in client.get(f"/api/platform/parcels/{pid}").json()["documents"])

    pdf = client.get(f"/api/platform/reports/parcel/{pid}.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    text = " ".join("\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf.content)).pages).split())
    assert "pH KCl: 5.4" in text and "Фосфор P: 45 мг/кг" in text, text
    assert "предварительно" in text and "не указано: Влажность, Азот N" in text
    assert "Азот N: 0" not in text and "Азот N: норма" not in text.lower()
    assert "почва: Азот N — не указано" in text

    corrected = {**body["soil"], "p_mg_kg": 52, "confirmed": True}
    patched = client.patch(f"/api/platform/parcels/{pid}", json={"soil": corrected})
    assert patched.status_code == 200 and patched.json()["soil"]["p_mg_kg"] == 52
    pdf2 = client.get(f"/api/platform/reports/parcel/{pid}.pdf")
    text2 = " ".join("\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(pdf2.content)).pages).split())
    assert "pH KCl: 5.4" in text2 and "Фосфор P: 52 мг/кг" in text2 and "Фосфор P: 45 мг/кг" not in text2
    assert "подтверждено" in text2 and "не указано: Влажность, Азот N" in text2
    assert "Все заявленные сведения заполнены" not in text2


@pytest.mark.requires_models
def test_plant_batch_partial_errors_duplicate_and_field_reports():
    eid = client.post("/api/platform/enterprises", json={"name": "Пакетная диагностика", "profile": "crop"}).json()["id"]
    field = client.post("/api/platform/fields", params={"enterprise_id": eid}, json={"name": "Поле снимков", "crop": "Томат", "area_ha": 2.5}).json()
    asset = (ROOT / "platform_demo" / "plants" / "plant_field_tomato_early_blight.jpg").read_bytes()
    files = [
        ("files", ("leaf.jpg", asset, "image/jpeg")),
        ("files", ("broken.jpg", b"not-an-image", "image/jpeg")),
        ("files", ("empty.jpg", b"", "image/jpeg")),
    ]
    batch = client.post(
        "/api/platform/plants/diagnose-batch",
        data={"enterprise_id": eid, "field_id": field["id"], "observed_at": "2026-06-18", "author": "Тест"},
        files=files,
    )
    assert batch.status_code == 200, batch.text
    data = batch.json()
    assert data["total"] == 3 and data["created"] == 1 and data["errors"] == 2 and data["duplicates"] == 0
    ok_item = next(item for item in data["items"] if item["ok"])
    obs = ok_item["observation"]
    assert ok_item["duplicate"] is False and obs["field_id"] == field["id"]
    assert obs["payload"]["model"] and len(obs["payload"]["image_sha256"]) == 64
    assert obs["image_url"].endswith(f"/observations/{obs['id']}/image")

    other = client.post("/api/platform/enterprises", json={"name": "Другое хозяйство", "profile": "crop"}).json()
    invalid = client.post(
        "/api/platform/plants/diagnose-batch",
        data={"enterprise_id": other["id"], "field_id": field["id"]},
        files=files[:1],
    )
    assert invalid.status_code == 422 and "Поле не принадлежит" in invalid.text

    repeated = client.post(
        "/api/platform/plants/diagnose-batch",
        data={"enterprise_id": eid, "field_id": field["id"], "observed_at": "2026-06-18", "author": "Тест"},
        files=[("files", ("leaf-again.jpeg", asset, "image/jpeg"))],
    )
    assert repeated.status_code == 200, repeated.text
    again = repeated.json()
    assert again["created"] == 0 and again["duplicates"] == 1 and again["errors"] == 0
    assert again["items"][0]["observation"]["id"] == obs["id"]

    review = client.post(
        f"/api/platform/observations/{obs['id']}/review",
        json={"action": "correct", "crop": "Томат", "disease": "Проверено специалистом", "reviewer": "Тест"},
    )
    assert review.status_code == 200 and review.json()["review_status"] == "corrected"
    detail = client.get(f"/api/platform/fields/{field['id']}").json()
    saved = next(item for item in detail["observations"] if item["id"] == obs["id"])
    assert saved["review_status"] == "corrected" and saved["source"] == "diagnose"
    assert saved["payload"]["review"]["corrected"]["disease"] == "Проверено специалистом"
    memory_id = review.json()["memory_id"]
    memory = client.get(f"/api/platform/memory?enterprise_id={eid}").json()["items"]
    linked_memory = [item for item in memory if item["id"] == memory_id]
    assert len(linked_memory) == 1 and "Проверено специалистом" in linked_memory[0]["title"]
    assert linked_memory[0]["kind"] == "confirmed_fact"
    field_memory = client.get(f"/api/platform/fields/{field['id']}").json()["memory"]
    assert any(item["id"] == memory_id for item in field_memory)

    pdf = client.get(f"/api/platform/reports/field/{field['id']}.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    csv_data = client.get(f"/api/platform/reports/field/{field['id']}.csv")
    assert csv_data.status_code == 200 and "text/csv" in csv_data.headers["content-type"]
    text = csv_data.content.decode("utf-8-sig")
    assert obs["id"] in text and "corrected" in text and "Проверено специалистом" in text and obs["payload"]["model"] in text
    repeated_review = client.post(
        f"/api/platform/observations/{obs['id']}/review",
        json={"action": "confirm", "reviewer": "Тест"},
    )
    assert repeated_review.status_code == 200 and repeated_review.json()["memory_id"] == memory_id
    assert len(client.get(f"/api/platform/memory?enterprise_id={eid}").json()["items"]) == len(memory)


def test_plant_diagnosis_without_model_returns_503(tmp_path, monkeypatch):
    from kardon.agro import models as agro_models

    monkeypatch.setattr(agro_models, "MODELS_ROOT", tmp_path / "no-models")
    created = client.post("/api/platform/enterprises", json={"name": "Без модели", "region": "Тест", "profile": "crop"})
    assert created.status_code == 200, created.text
    eid = created.json()["id"]
    image = (ROOT / "platform_demo" / "plants" / "plant_field_tomato_early_blight.jpg").read_bytes()

    single = client.post(
        "/api/platform/plants/diagnose",
        data={"enterprise_id": eid},
        files=[("file", ("leaf.jpg", image, "image/jpeg"))],
    )
    batch = client.post(
        "/api/platform/plants/diagnose-batch",
        data={"enterprise_id": eid},
        files=[("files", ("leaf.jpg", image, "image/jpeg"))],
    )
    assert single.status_code == 503
    assert batch.status_code == 503
    assert "модел" in single.json()["detail"].lower()
    assert "модел" in batch.json()["detail"].lower()
    assert client.get("/api/platform/plants/model").status_code == 200


def test_csv_import_mapping_1c_stand_and_box_status(demo_enterprise):
    eid = demo_enterprise
    csv_data = "external_id;name;category;manufacturer;inventory_no\nCSV-1;Учебный культиватор;ground_machinery;Завод;INV-CSV-1\nCSV-2;Учебный датчик;stationary_sensor;Завод;INV-CSV-2\n"
    preview = client.post("/api/platform/import/table/preview", data={"enterprise_id": eid, "entity": "equipment"}, files={"file": ("equipment.csv", csv_data.encode(), "text/csv")})
    assert preview.status_code == 200 and preview.json()["total_rows"] == 2
    mapping = json.dumps(preview.json()["suggested_mapping"], ensure_ascii=False)
    confirm = client.post("/api/platform/import/table/confirm", data={"enterprise_id": eid, "entity": "equipment", "mapping": mapping}, files={"file": ("equipment.csv", csv_data.encode(), "text/csv")})
    assert confirm.status_code == 200 and confirm.json()["created"] == 2
    repeated = client.post("/api/platform/import/table/confirm", data={"enterprise_id": eid, "entity": "equipment", "mapping": mapping}, files={"file": ("equipment.csv", csv_data.encode(), "text/csv")})
    assert repeated.json()["created"] == 0 and repeated.json()["skipped"] == 2
    assert client.post("/api/platform/integrations/1c/stand/seed", json={"enterprise_id": eid}).status_code == 200
    for entity, minimum in (("equipment", 1), ("production_records", 1), ("expenses", 1), ("maintenance", 1), ("documents", 1)):
        pv = client.post("/api/platform/integrations/1c/import/preview", json={"enterprise_id": eid, "entity": entity})
        assert pv.status_code == 200, pv.text
        assert pv.json()["new"] >= minimum
        cf = client.post("/api/platform/integrations/1c/import/confirm", json={"enterprise_id": eid, "preview_id": pv.json()["preview_id"]})
        assert cf.status_code == 200 and cf.json()["created"] >= minimum
    again = client.post("/api/platform/integrations/1c/import/preview", json={"enterprise_id": eid, "entity": "equipment"})
    assert again.json()["new"] == 0 and again.json()["duplicates"] >= 1
    preview_exp = client.get("/api/platform/integrations/1c/export", params={"enterprise_id": eid, "entity": "equipment", "format": "xml", "confirm": "false"})
    assert preview_exp.status_code == 200 and preview_exp.json()["preview"] is True and "<KARDONExchange" in preview_exp.json()["content"]
    confirm_exp = client.get("/api/platform/integrations/1c/export", params={"enterprise_id": eid, "entity": "equipment", "format": "xml", "confirm": "true"})
    assert confirm_exp.status_code == 200 and confirm_exp.json()["ok"] is True and confirm_exp.json()["mode"] == "stand"
    if Path(ROOT / "models" / "agro" / "plantdoc-efficientnet-b0-clean" / "model.onnx").is_file():
        box = client.get("/api/platform/box/status")
        assert box.status_code == 200
        data = box.json()
        from kardon.version import __version__
        assert data["version"] == __version__ and data["services"] and data["concept_note"]
        backup = client.post("/api/platform/box/backup")
        assert backup.status_code == 200 and backup.json()["bytes"] > 0
    pg = client.get("/api/platform/integrations/postgres")
    assert pg.status_code == 200 and pg.json()["mode"] == "sqlite"
    offline = client.post("/api/platform/integrations/postgres/test", json={"host": "127.0.0.1", "port": 9, "dbname": "missing", "user": "missing", "password": "x"})
    assert offline.status_code == 200 and offline.json()["ok"] is False and "PostgreSQL" in offline.json()["error"]


def test_shared_terrain_search_is_visible_only_in_work_enterprise():
    from tests.test_terrain import _ply_bytes
    eid = client.post("/api/platform/enterprises", json={"name": "Рабочее поле", "profile": "mixed"}).json()["id"]
    uploaded = client.post(
        "/api/terrain/models",
        files={"file": ("slope.ply", _ply_bytes(), "application/octet-stream")},
        data={"name": "Радарный склон 3D", "source": "тест"},
    )
    assert uploaded.status_code == 200, uploaded.text
    found = client.get("/api/platform/search", params={"enterprise_id": eid, "query": "радарный склон"}).json()["items"]
    hit = next((item for item in found if item["type"] == "terrain" and item["id"] == uploaded.json()["id"]), None)
    assert hit and hit["section"] == "land" and hit["tab"] == "terrain" and hit["item"] == uploaded.json()["id"]
    demo = client.post("/api/platform/demo/seed", json={"scenario": "crop", "force": True}).json()["enterprise_id"]
    demo_found = client.get("/api/platform/search", params={"enterprise_id": demo, "query": "радарный склон"}).json()["items"]
    assert not any(item["type"] == "terrain" for item in demo_found)
    assert client.delete(f"/api/terrain/models/{uploaded.json()['id']}").status_code == 200
