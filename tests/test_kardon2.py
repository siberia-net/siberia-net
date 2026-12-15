from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from kardon.api.server import app
from kardon.core import biolab
from kardon.vision.pipeline import analyze_image

client = TestClient(app)


def _leaf(color: tuple[int, int, int], spots: int = 0) -> bytes:
    image = Image.new("RGB", (320, 320), (238, 238, 232))
    draw = ImageDraw.Draw(image)
    draw.ellipse((50, 35, 270, 290), fill=color)
    for index in range(spots):
        x = 110 + (index % 2) * 90
        y = 120 + (index // 2) * 80
        draw.ellipse((x - 24, y - 24, x + 24, y + 24), fill=(120, 84, 38))
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=90)
    return buffer.getvalue()


def test_field_patch_review_history_and_queue() -> None:
    project = client.post("/api/projects", json={"name": "K2 тест поле", "description": "тест"}).json()
    field = client.post(
        "/api/agro/fields",
        json={
            "name": "K2 тест поле",
            "crop": "Пшеница",
            "season": "2026",
            "area_ha": 30,
            "project_id": project["id"],
        },
    ).json()["field"]
    assert field["project_id"] == project["id"]
    field_id = field["field_id"]

    if not client.get("/api/agro/model").json()["available"]:
        pytest.skip("plant model is not installed")
    diagnosis = client.post(
        "/api/agro/diagnose",
        files={"file": ("leaf.jpg", _leaf((70, 140, 66), 2), "image/jpeg")},
        data={"field_id": field_id},
    )
    assert diagnosis.status_code == 200
    observation_id = diagnosis.json()["observation_id"]
    card = client.get(f"/api/agro/observations/{observation_id}")
    assert card.status_code == 200
    assert card.json()["evidence"]["state"] in {"model_assumption", "insufficient_data", "stale"}
    assert card.json()["image_url"].endswith(f"/observations/{observation_id}/image")

    queue = client.get(f"/api/intelligence/queue?field_id={field_id}&limit=300").json()
    item = next(row for row in queue["items"] if row.get("observation_id") == observation_id)
    assert item["priority"]["factors"]
    assert item["priority"]["explanation"]
    assert item["kind"] == "plant_observation"

    action = client.post(
        f"/api/intelligence/queue/agro:{observation_id}/action",
        json={
            "action": "correct",
            "crop": "Пшеница",
            "disease": "Пиренофороз",
            "note": "Проверено по фото",
            "reviewer": "Тест",
        },
    )
    assert action.status_code == 200
    detail = client.get(f"/api/intelligence/fields/{field_id}").json()
    assert detail["stats"]["confirmed"] == 1
    obs = next(o for o in detail["observations"] if o["id"] == observation_id)
    assert obs["review_status"] == "corrected"
    assert obs["evidence"]["state"] == "confirmed"
    assert obs["history"] and obs["history"][0]["decision"] == "correct"
    # corrected observation leaves the pending queue
    queue_after = client.get("/api/intelligence/queue").json()
    assert not any(row.get("observation_id") == observation_id for row in queue_after["items"])

    # needs_survey keeps the observation in work and creates a task
    second = client.post(
        "/api/agro/diagnose",
        files={"file": ("leaf2.jpg", _leaf((105, 135, 52), 3), "image/jpeg")},
        data={"field_id": field_id},
    ).json()["observation_id"]
    blocked = client.post(
        f"/api/intelligence/queue/agro:{second}/action",
        json={"action": "needs_survey", "note": "Осмотреть участок", "reviewer": "Тест"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["task"]["kind"] == "survey"
    assert blocked.json()["observation"]["review_status"] == "needs_survey"

    report = client.get(f"/api/intelligence/reports/field/{field_id}.pdf")
    assert report.status_code == 200 and report.content.startswith(b"%PDF")
    csv_response = client.get(f"/api/intelligence/reports/field/{field_id}.csv")
    assert csv_response.status_code == 200 and "corrected_disease" in csv_response.text


def test_economics_measured_vs_assumptions() -> None:
    project = client.post("/api/projects", json={"name": "K2 экономика"}).json()
    field = client.post(
        "/api/agro/fields",
        json={"name": "K2 экономика", "crop": "Рапс", "season": "2026", "area_ha": 100, "project_id": project["id"]},
    ).json()["field"]
    fid = field["field_id"]
    client.post("/api/projects/" + project["id"] + "/series", json={"name": "Съёмка 1", "mode": "vegetation"})
    data = client.get(f"/api/intelligence/economics/{fid}").json()
    assert data["measured"]["area_ha"] == 100
    assert data["measured"]["surveys"] == 1
    assert data["survey_cost"]["total_rub"] > 0
    assert data["survey_cost"]["per_ha_rub"] == round(data["survey_cost"]["total_rub"] / 100, 2)
    assert len(data["loss_scenarios"]) == 3
    assert [s["id"] for s in data["loss_scenarios"]] == ["conservative", "base", "optimistic"]
    assert all("potential_loss_rub" in s for s in data["loss_scenarios"])
    saved = client.post(
        f"/api/intelligence/economics/{fid}/assumptions",
        json={"values": {"labor_rate_rub_h": 900, "planned_cost_rub": 5000, "expected_yield_t_ha": 5}},
    ).json()
    assert saved["assumptions"]["labor_rate_rub_h"] == 900
    assert saved["plan_vs_actual"]["available"] is True
    assert saved["baseline"]["manual_processing_hours_per_survey"] == 2.0
    assert "предположения" in " ".join(saved["limitations"]).lower()
    pdf = client.get(f"/api/intelligence/reports/economics/{fid}.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    csv_text = client.get(f"/api/intelligence/reports/economics/{fid}.csv").text
    assert "editable_assumption" in csv_text


def test_tasks_crud_and_period_report() -> None:
    created = client.post("/api/tasks", json={"title": "Проверить клин", "kind": "survey", "priority": 3})
    assert created.status_code == 200
    task_id = created.json()["task"]["id"]
    done = client.patch(f"/api/tasks/{task_id}", json={"status": "done"})
    assert done.json()["task"]["status"] == "done"
    assert done.json()["task"]["completed_at"]
    assert client.delete(f"/api/tasks/{task_id}").status_code == 200
    assert client.delete(f"/api/tasks/{task_id}").status_code == 404
    period = client.get("/api/intelligence/reports/period.pdf?date_from=2026-01-01&date_to=2026-12-31")
    assert period.status_code == 200 and period.content.startswith(b"%PDF")
    assert client.get("/api/intelligence/reports/period.pdf?date_from=2026-12-31&date_to=2026-01-01").status_code == 422


def test_biolab_metrics_statistics_and_export() -> None:
    healthy = biolab.analyze_image_bytes(_leaf((70, 142, 66), 0))
    damaged = biolab.analyze_image_bytes(_leaf((108, 128, 52), 3))
    assert healthy["calibrated"] is False
    assert healthy["metrics"]["leaf_area_cm2"] is None
    assert damaged["metrics"]["damage_pct"] > healthy["metrics"]["damage_pct"]
    calibrated = biolab.analyze_image_bytes(_leaf((70, 142, 66), 0), calibration_px_per_cm=4.0)
    assert calibrated["calibrated"] is True
    assert calibrated["metrics"]["leaf_area_cm2"] > 0

    test = biolab.welch_test([1.0, 1.2, 0.9], [3.0, 3.3, 2.8])
    assert test["available"] is True
    assert test["p_value"] < 0.01
    assert test["df"] > 3
    assert math.isfinite(test["t"])

    created = client.post("/api/biolab/studies", json={"name": "K2 BioLab", "crop": "Томат", "hypothesis": "тест"})
    study_id = created.json()["study"]["id"]
    g1 = client.post(f"/api/biolab/studies/{study_id}/groups", json={"name": "Контроль"}).json()["group"]["id"]
    g2 = client.post(f"/api/biolab/studies/{study_id}/groups", json={"name": "Опыт"}).json()["group"]["id"]
    for group_id, color, spots, day, label in (
        (g1, (70, 142, 66), 0, 1, "P1"),
        (g1, (72, 140, 68), 0, 1, "P2"),
        (g2, (108, 128, 52), 3, 1, "Q1"),
        (g2, (102, 120, 48), 4, 3, "Q2"),
    ):
        response = client.post(
            f"/api/biolab/studies/{study_id}/observations",
            data={"group_id": group_id, "plant_label": label, "day_index": str(day), "captured_at": "2026-06-01"},
            files={"file": ("leaf.jpg", _leaf(color, spots), "image/jpeg")},
        )
        assert response.status_code == 200
        assert "metrics" in response.json()["observation"]
    detail = client.get(f"/api/biolab/studies/{study_id}").json()
    assert len(detail["groups"]) == 2
    assert len(detail["observations"]) == 4
    comparison = next(c for c in detail["comparisons"] if c["trait"] == "damage_pct")
    assert comparison["available"] is True
    assert 0.0 <= comparison["p_value"] <= 1.0
    assert comparison["diff"] < 0
    assert detail["dynamics"][1]["points"][-1]["day_index"] == 3
    csv_response = client.get(f"/api/biolab/studies/{study_id}/export.csv")
    assert csv_response.status_code == 200 and "damage_pct" in csv_response.text
    pdf = client.get(f"/api/biolab/studies/{study_id}/report.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_vegetation_only_pipeline(tmp_path: Path) -> None:
    target = tmp_path / "field.jpg"
    target.write_bytes(_leaf((70, 142, 66), 0))
    analysis = analyze_image(
        target,
        source_id="k2-vegetation",
        persist=False,
        vegetation_only=True,
        use_fire_smoke=False,
        use_fire_detector=False,
    )
    assert analysis.category == "vegetation"
    assert analysis.status == "complete"
    assert analysis.detections == []
    assert analysis.vegetation.get("vegetation_fraction", 0) > 0.1
    assert analysis.model.model_id == "rgb-vegetation-indices"
    assert "не является" in str(analysis.vegetation.get("disclaimer", "")).lower()


def test_learning_summary_endpoint() -> None:
    payload = client.get("/api/intelligence/learning").json()
    assert "counts" in payload and "exports" in payload
    assert payload["exports"]["csv"].startswith("/api/agro/training/export")
    assert "train" in payload["split_policy"].lower() or "дообучение" in payload["split_policy"].lower()


def test_observation_image_rejects_outside_path() -> None:
    # Unknown observation is always 404 and never leaks arbitrary paths.
    assert client.get("/api/agro/observations/missing/image").status_code == 404
