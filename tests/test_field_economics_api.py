from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kardon.api.server import app

client = TestClient(app)


@pytest.fixture
def demo_fields():
    seeded = client.post("/api/platform/demo/seed", json={"force": True})
    assert seeded.status_code == 200, seeded.text
    eid = seeded.json()["enterprise_id"]
    overview = client.get("/api/platform/overview", params={"enterprise_id": eid}).json()
    garden = next(item for item in overview["fields"] if "Огородный" in item["name"])
    north = next(item for item in overview["fields"] if "Северный" in item["name"])
    yield eid, garden["id"], north["id"]
    client.post("/api/platform/demo/reset")


@pytest.mark.requires_models
def test_field_economics_platform_field_positive_negative_and_incomplete(demo_fields):
    _eid, garden_id, north_id = demo_fields
    data = client.get(f"/api/intelligence/economics/{garden_id}")
    assert data.status_code == 200, data.text
    econ = data.json()
    assert econ["measured"]["surveys"] == 1
    assert econ["measured"]["observations_total"] == 2
    assert econ["per_survey"]["before_hours"] == 4.5
    assert econ["per_survey"]["after_hours"] == 2.8
    assert econ["per_survey"]["before_cost_rub"] == 3500.0
    assert econ["per_survey"]["after_cost_rub"] == 2480.0
    assert econ["efficiency"]["known_savings"] is True
    assert econ["efficiency"]["saved_rub"] == 1020.0
    assert econ["survey_cost"]["total_rub"] == 2480.0
    assert econ["baseline"]["total_rub"] == 3500.0

    north = client.get(f"/api/intelligence/economics/{north_id}").json()
    assert north["measured"]["surveys"] == 0
    assert north["measured"]["observations_total"] == 0
    assert north["per_survey"]["before_cost_rub"] == 3500.0
    assert north["efficiency"]["known_savings"] is False
    assert north["plan_vs_actual"]["available"] is False

    negative = client.post(
        f"/api/intelligence/economics/{garden_id}/assumptions",
        json={"values": {"kardon_cost_rub_per_field": 5000, "planned_cost_rub": 2000}},
    )
    assert negative.status_code == 200, negative.text
    neg = negative.json()
    assert neg["survey_cost"]["total_rub"] == 7480.0
    assert neg["efficiency"]["saved_rub"] == -3980.0
    assert neg["efficiency"]["known_savings"] is False
    assert neg["plan_vs_actual"]["available"] is True
    assert round(neg["plan_vs_actual"]["delta_rub"], 2) == 5480.0

    pdf = client.get(f"/api/intelligence/reports/economics/{garden_id}.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    csv_text = client.get(f"/api/intelligence/reports/economics/{garden_id}.csv").text
    assert "per_survey;before_cost_rub;3500.0;rub" in csv_text
    assert "per_survey;after_cost_rub;2480.0;rub" in csv_text
    assert "editable_assumption" in csv_text
    assert client.post("/api/intelligence/economics/unknown-field/assumptions", json={"values": {"labor_rate_rub_h": 900}}).status_code == 404

    slower = client.post(
        f"/api/intelligence/economics/{garden_id}/assumptions",
        json={"values": {"manual_processing_hours_per_survey": 1, "kardon_processing_hours_per_survey": 2,
                         "labor_rate_rub_h": 600, "kardon_cost_rub_per_field": 5000}},
    ).json()
    assert slower["efficiency"]["saved_hours"] == -1
    assert slower["efficiency"]["saved_rub"] == -5600
    assert slower["baseline"]["total_rub"] - slower["survey_cost"]["total_rub"] == -5600
