from __future__ import annotations

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from kardon.api.server import app

client = TestClient(app)


@pytest.fixture
def crop_demo():
    seeded = client.post("/api/platform/demo/seed", json={"scenario": "crop", "force": True})
    assert seeded.status_code == 200, seeded.text
    eid = seeded.json()["enterprise_id"]
    yield eid
    client.post("/api/platform/demo/remove")


def test_scenarios_search_context_handover_and_economics(crop_demo):
    eid = crop_demo
    scenarios = client.get("/api/platform/demo/scenarios").json()["items"]
    assert {item["id"] for item in scenarios} >= {"mixed", "crop", "livestock", "poultry", "land", "education"}
    ov = client.get("/api/platform/overview", params={"enterprise_id": eid}).json()
    assert ov["enterprise"]["profile"] == "crop"
    assert len(ov["fields"]) == 1 and len(ov["equipment"]) == 1 and len(ov["departments"]) == 1
    # profile is returned in boot
    boot = client.get("/api/platform/boot").json()
    assert "sections" in boot["profiles"]["crop"]
    # global search leads to the original memory entry
    found = client.get("/api/platform/search", params={"enterprise_id": eid, "query": "переувлажнение"}).json()
    assert any(hit["type"] == "memory" and hit["item"] for hit in found["items"])
    field_id = ov["fields"][0]["id"]
    field = client.get(f"/api/platform/fields/{field_id}").json()
    assert field["timeline"] and any(ev["kind"] == "memory" for ev in field["timeline"])
    ctx = client.get(f"/api/platform/knowledge/context/field/{field_id}").json()
    assert ctx["total"] >= 3 and ctx["counts"].get("memory", 0) >= 3
    pack = client.get("/api/platform/knowledge/handover", params={"enterprise_id": eid}).json()
    assert pack["important_history"] and pack["note"]
    pdf = client.get("/api/platform/knowledge/handover.pdf", params={"enterprise_id": eid})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    # author/date filters
    filtered = client.get("/api/platform/memory", params={"enterprise_id": eid, "kind": "observation", "author": "специалист"}).json()
    assert filtered["total"] >= 1
    assert client.get("/api/platform/knowledge/duplicates", params={"enterprise_id": eid}).status_code == 200
    # land scenario with economic comparison
    land = client.post("/api/platform/demo/seed", json={"scenario": "land", "force": True}).json()
    leid = land["enterprise_id"]
    compare = client.get("/api/platform/land/economics", params={"enterprise_id": leid}).json()
    assert compare["count"] == 2 and all(item["investment_per_ha_rub"] > 0 for item in compare["items"])
    parcel = compare["items"][0]
    parsed = client.get(f"/api/platform/land/economics/{parcel['parcel_id']}").json()
    assert "yield_plus20" in parsed["sensitivity"] and parsed["warnings"]


def test_batch_import_adapters_and_jobs(crop_demo):
    eid = crop_demo
    files = [
        ("files", ("a.txt", b"Observed soil moisture after rain.", "text/plain")),
        ("files", ("b.txt", b"Observed soil moisture after rain.", "text/plain")),
    ]
    preview = client.post("/api/platform/import/batch/preview", data={"enterprise_id": eid, "mode": "documents", "ocr": "false"}, files=files)
    assert preview.status_code == 200 and preview.json()["new"] == 1 and preview.json()["duplicates"] == 1
    confirm = client.post("/api/platform/import/batch/confirm", data={"enterprise_id": eid, "mode": "documents", "ocr": "false"}, files=files)
    assert confirm.status_code == 200 and confirm.json()["created"] == 1
    job_id = confirm.json()["job_id"]
    jobs = client.get("/api/platform/import/jobs", params={"enterprise_id": eid}).json()["items"]
    assert any(item["id"] == job_id for item in jobs)
    cancelled = client.post(f"/api/platform/import/jobs/{job_id}/cancel", json={"enterprise_id": eid})
    assert cancelled.status_code == 200 and cancelled.json()["deleted"] == 1
    adapters = client.get("/api/platform/adapters").json()
    assert {"equipment-register", "production-log", "expense-report"} <= {item["id"] for item in adapters["items"]}
    csv_data = b"external_id;name;category\nAD-1;Test cultivator;ground_machinery\n"
    pv = client.post("/api/platform/adapters/equipment-register/preview", data={"enterprise_id": eid}, files={"file": ("eq.csv", csv_data, "text/csv")})
    assert pv.status_code == 200 and pv.json()["adapter"]["id"] == "equipment-register"
    applied = client.post("/api/platform/adapters/equipment-register/apply", data={"enterprise_id": eid}, files={"file": ("eq.csv", csv_data, "text/csv")})
    assert applied.status_code == 200 and applied.json()["result"]["created"] == 1


def test_users_backup_verify_restore_and_export_bundle(crop_demo):
    eid = crop_demo
    created = client.post("/api/platform/users", json={"enterprise_id": eid, "username": "owner", "password": "secret123", "role": "owner", "display_name": "Owner"})
    assert created.status_code == 200
    login = client.post("/api/platform/auth/login", json={"enterprise_id": eid, "username": "owner", "password": "secret123"})
    assert login.status_code == 200 and login.json()["token"]
    assert client.post("/api/platform/auth/mode", json={"enabled": True}).json()["enabled"] is True
    assert client.get("/api/platform/users", params={"enterprise_id": eid}).status_code == 401
    assert client.get("/api/platform/users", params={"enterprise_id": eid}, headers={"Authorization": f"Bearer {login.json()['token']}"}).status_code == 200
    assert client.post("/api/platform/auth/mode", json={"enabled": False}).json()["enabled"] is False
    backup = client.post("/api/platform/box/backup", json={"enterprise_id": eid, "note": "test"})
    assert backup.status_code == 200 and backup.json()["bytes"] > 0
    verified = client.post("/api/platform/box/backups/verify", json={"name": backup.json()["name"]}).json()
    assert verified["ok"] is True and verified["checked_files"] >= 1
    restored = client.post("/api/platform/box/backups/restore", json={"name": backup.json()["name"], "source_enterprise_id": eid, "new_name": "Restored Test"})
    assert restored.status_code == 200
    rid = restored.json()["enterprise_id"]
    assert rid != eid and restored.json()["total"] > 0
    restored_ov = client.get("/api/platform/overview", params={"enterprise_id": rid}).json()
    assert restored_ov["enterprise"]["name"] == "Restored Test" and len(restored_ov["fields"]) == 1
    bundle = client.get("/api/platform/export/bundle", params={"enterprise_id": eid})
    assert bundle.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
        assert {"manifest.json", "open-farm.json", "README.txt"} <= set(archive.namelist())
        assert "kardon.farm-archive/1.0" in archive.read("manifest.json").decode("utf-8")
    assert client.post("/api/platform/box/schedule", json={"enabled": False, "interval_hours": 24, "keep": 5}).json()["ok"]
    box = client.get("/api/platform/box/status").json()
    assert box["readiness"] and box["last_backup"]
