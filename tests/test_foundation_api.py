from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient

from kardon.api.server import app

client = TestClient(app)


def _enterprise(name: str, profile: str = "crop") -> str:
    res = client.post("/api/platform/enterprises", json={"name": name, "profile": profile})
    assert res.status_code == 200, res.text
    return res.json()["id"]


def test_adapter_validation_normalization_and_export():
    eid = _enterprise("Foundation adapter farm")
    aid = "foundation-test-" + uuid.uuid4().hex[:6]
    spec = {
        "id": aid,
        "title": "Тестовый журнал",
        "entity": "production",
        "mapping": {"title": "Показатель", "record_date": "Дата", "quantity": "Значение", "unit": "Ед", "external_id": "Код"},
        "required_fields": ["title"],
        "unit_map": {"unit": ["т", "кг"]},
    }
    assert client.post("/api/platform/adapters/register", json=spec).status_code == 200
    bad = "Код;Показатель;Дата;Значение;Ед\nF-1;Уборка;2026-07-01;10;тонн\n".encode("utf-8")
    pv = client.post(f"/api/platform/adapters/{aid}/preview", data={"enterprise_id": eid}, files={"file": ("report.csv", bad, "text/csv")})
    assert pv.status_code == 200, pv.text
    payload = pv.json()
    assert payload["adapter"]["schema_version"] == "1.0" and payload["validation"]["error_count"] >= 1
    blocked = client.post(f"/api/platform/adapters/{aid}/apply", data={"enterprise_id": eid}, files={"file": ("report.csv", bad, "text/csv")})
    assert blocked.status_code == 422 and "Проверка адаптера" in blocked.json()["detail"]
    good = "Код;Показатель;Дата;Значение;Ед\nF-2;Уборка  пшеницы;2026-07-02;12;т\n".encode("utf-8")
    applied = client.post(f"/api/platform/adapters/{aid}/apply", data={"enterprise_id": eid}, files={"file": ("report.csv", good, "text/csv")})
    assert applied.status_code == 200, applied.text
    assert applied.json()["result"]["created"] == 1
    assert applied.json()["validation"]["normalized_preview"][0]["normalized_name"] == "уборка пшеницы"
    exported = client.get("/api/platform/adapters/export", params={"enterprise_id": eid, "entity": "production"})
    assert exported.status_code == 200
    data = json.loads(exported.text)
    assert data["schema"] == "kardon.normalized/1.0" and data["rows_total"] == 1
    assert data["rows"][0]["normalized_title"] == "уборка пшеницы" and data["rows"][0]["title"].startswith("Уборка")
    assert client.delete(f"/api/platform/adapters/{aid}").status_code == 200


def test_enterprise_passport_json_and_pdf():
    eid = _enterprise("Passport Test Farm", "mixed")
    client.post("/api/platform/departments", params={"enterprise_id": eid}, json={"name": "Полеводство", "kind": "crop"})
    client.post("/api/platform/fields", params={"enterprise_id": eid}, json={"name": "Поле 1", "crop": "Пшеница", "area_ha": 20})
    client.post("/api/platform/memory", json={"enterprise_id": eid, "title": "Наблюдение", "body": "Поле осмотрено", "kind": "observation", "author": "Агроном"})
    res = client.get("/api/platform/enterprise/passport", params={"enterprise_id": eid})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["schema"] == "kardon.enterprise-passport/1.0"
    assert data["enterprise"]["name"] == "Passport Test Farm"
    assert data["land"]["fields_count"] == 1 and data["land"]["fields_area_ha"] == 20
    assert data["knowledge"]["memory_total"] >= 1
    assert data["knowledge"]["recent"][0]["title"] == "Наблюдение"
    pdf = client.get("/api/platform/reports/enterprise-passport.pdf", params={"enterprise_id": eid})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_entity_resolution_suggests_and_user_confirms():
    eid = _enterprise("Entity Resolution Farm")
    a = client.post("/api/platform/fields", params={"enterprise_id": eid}, json={"name": "Поле №3", "crop": "Овёс", "area_ha": 10}).json()
    b = client.post("/api/platform/fields", params={"enterprise_id": eid}, json={"name": "Поле 3", "crop": "Овёс", "area_ha": 10}).json()
    res = client.get("/api/platform/knowledge/entity-links", params={"enterprise_id": eid}).json()
    pair = next((item for item in res["items"] if {item["source"]["id"], item["target"]["id"]} == {a["id"], b["id"]}), None)
    assert pair and pair["requires_confirmation"] and not pair["already_confirmed"]
    confirmed = client.post("/api/platform/knowledge/entity-links/confirm", json={"enterprise_id": eid, "source_type": "field", "source_id": a["id"], "target_type": "field", "target_id": b["id"], "note": "Одно поле в старом и новом реестре", "actor": "Агроном"})
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "confirmed"
    again = client.get("/api/platform/knowledge/entity-links", params={"enterprise_id": eid}).json()
    assert len(again["confirmed"]) == 1
    # original names are preserved and no automatic merge happened
    fields = client.get("/api/platform/fields", params={"enterprise_id": eid}).json()["items"]
    assert {f["name"] for f in fields} == {"Поле №3", "Поле 3"}


def test_decision_memory_provenance_context_and_outcome():
    eid = _enterprise("Decision Memory Farm")
    created = client.post("/api/platform/memory", json={
        "enterprise_id": eid, "title": "Решение по дренажу", "body": "Провести обследование дренажа после переувлажнения.", "kind": "decision", "category": "field", "author": "Главный агроном", "observed_at": "2026-04-10",
        "context": {"problem": "Переувлажнение после дождей", "materials": ["акт обследования", "схема дренажа"]},
        "outcome": {"status": "planned", "note": ""},
    })
    assert created.status_code == 200, created.text
    mid = created.json()["id"]
    detail = client.get(f"/api/platform/memory/{mid}").json()
    assert detail["context"]["problem"] == "Переувлажнение после дождей" and detail["context"]["materials"]
    assert detail["outcome"]["status"] == "planned"
    updated = client.patch(f"/api/platform/memory/{mid}", json={"outcome": {"status": "verified", "note": "Дренаж проверен осенью"}, "actor": "Инженер"})
    assert updated.status_code == 200 and updated.json()["outcome"]["status"] == "verified"
    fresh = client.get(f"/api/platform/memory/{mid}").json()
    assert fresh["outcome"]["note"] == "Дренаж проверен осенью" and len(fresh["history"]) >= 2


def test_knowledge_insights_reference_real_records():
    eid = _enterprise("Insights Farm")
    equipment = client.post("/api/platform/equipment", params={"enterprise_id": eid}, json={"name": "Трактор МТЗ", "category": "tractor"}).json()
    for title in ("Перегрев гидравлики", "Повторный перегрев гидравлики"):
        created = client.post(f"/api/platform/equipment/{equipment['id']}/incidents", json={"title": title, "date": "2026-09-01"})
        assert created.status_code == 200, created.text
    parcel = client.post("/api/platform/parcels", params={"enterprise_id": eid}, json={"name": "Заливной луг", "area_ha": 12, "purpose": "Пастбище", "status": "candidate", "missing": ["Агрохимическое обследование", "Оценка дренажа"]}).json()
    fact = client.post("/api/platform/memory", json={"enterprise_id": eid, "title": "Дренаж поля 3", "body": "Дренажная система отсутствует, вода стоит после дождей.", "kind": "confirmed_fact", "category": "field", "tags": ["дренаж", "поле3"], "author": "Агроном"})
    guess = client.post("/api/platform/memory", json={"enterprise_id": eid, "title": "Дренаж поля 3", "body": "Возможно, дренажная система отсутствует и вода стоит после дождей.", "kind": "assumption", "category": "field", "tags": ["дренаж", "поле3"], "author": "Стажёр"})
    assert fact.status_code == 200 and guess.status_code == 200
    res = client.get("/api/platform/knowledge/insights", params={"enterprise_id": eid})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["schema"] == "kardon.knowledge-insights/1.0"
    recurring = [item for item in data["items"] if item["kind"] == "recurring" and equipment["id"] in str(item["evidence"])]
    assert recurring and recurring[0]["requires_review"] and recurring[0]["route"]["section"] == "equipment"
    missing = [item for item in data["items"] if item["kind"] == "missing_information" and parcel["id"] in str(item["evidence"])]
    assert missing and missing[0]["route"]["section"] == "land"
    contradiction = [item for item in data["items"] if item["kind"] == "contradiction" and "Дренаж поля 3" in item["title"]]
    assert contradiction and len(contradiction[0]["evidence"]) == 2
    assert all(item["evidence"] for item in data["items"])
