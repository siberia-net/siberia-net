"""Offline contract, priority, capacity and model integration checks."""

from dataclasses import replace
from decimal import Decimal
from math import inf, nan

import pytest

from .contracts import (
    CVFinding,
    DroneTelemetryCheck,
    Sample,
    Sector,
    SectorRiskScore,
    TreatmentRule,
)
from .cv_module import MockFrame, detect
from .dispatcher_bridge import build_tasks
from .docs_embeddings import lookup
from .ml_risk_and_anomaly import Models, fields, samples, train

FIELD = Sector("a", 0, 0, "wheat", 1.5, 4, 0.6, 12, 0.3)
FRAME = MockFrame("spots", 1, 0.9)
DEVICE = Sample("a", "OK", 3, 45, 0.25, 10)


def test_contracts_and_lookup() -> None:
    assert detect(FRAME, FIELD) == [CVFinding("a", 0, 0, "spots", 1, 0.9)]
    assert lookup("spots", FIELD) == TreatmentRule(
        "spots", "DEMO-A", 2, 4, "mock://wheat/1"
    )
    dry = lookup("spots", replace(FIELD, moisture=0.3))
    assert dry and dry.treatment_name == "DEMO-B"
    assert lookup("spots", replace(FIELD, crop="rice")) is None
    assert lookup("unknown", FIELD) is None


def test_invalid_inputs() -> None:
    with pytest.raises(ValueError):
        detect(replace(FRAME, confidence=nan), FIELD)
    with pytest.raises(ValueError):
        replace(FIELD, area_ha=0)
    with pytest.raises(ValueError):
        replace(FIELD, wind_ms=-1)
    with pytest.raises(ValueError):
        replace(DEVICE, tank_l=inf)
    with pytest.raises(ValueError):
        CVFinding("a", 91, 0, "spots", 1, 0)
    with pytest.raises(ValueError):
        TreatmentRule("spots", "demo", -1, 2, "mock")
    with pytest.raises(ValueError):
        SectorRiskScore("a", 1.1, 1, None)
    with pytest.raises(ValueError):
        DroneTelemetryCheck("d", "OK", False, nan)


def test_boundaries_and_abstention() -> None:
    plan = build_tasks(
        [
            (FIELD, FRAME),
            (replace(FIELD, sector_id="b", wind_ms=4.001), FRAME),
            (replace(FIELD, sector_id="c"), None),
            (replace(FIELD, sector_id="d", crop="rice"), FRAME),
        ],
        [DEVICE],
    )
    assert plan.tasks[0].volume_l == Decimal(3)
    assert plan.tasks[0].score.priority == 1
    assert plan.remaining_l == {"a": 0}
    assert plan.skipped == {"b": "wind", "c": "no_finding", "d": "no_rule"}
    assert build_tasks([(FIELD, FRAME)], [replace(DEVICE, tank_l=2.999)]).skipped == {
        "a": "tank"
    }


def test_filter_and_capacity() -> None:
    from research.swarm.fleet_health import DronePassport

    broken = DronePassport(drone_id="b", battery=10)
    fleet = [
        replace(DEVICE, drone_id=broken.drone_id, status=broken.status),
        replace(DEVICE, drone_id="c", temperature=90),
    ]
    blocked = build_tasks([(FIELD, FRAME)], fleet)
    assert blocked.skipped == {"a": "no_eligible_device"}
    assert blocked.checks["c"].is_anomaly
    assert not blocked.checks["b"].is_anomaly
    fleet.extend([replace(DEVICE, status="WARN"), replace(DEVICE, drone_id="d")])
    plan = build_tasks(
        [(replace(FIELD, sector_id=str(i)), FRAME) for i in range(3)], fleet
    )
    assert [t.drone_id for t in plan.tasks] == ["a", "d"]
    assert plan.skipped == {"2": "tank"}
    assert plan.remaining_l == {"a": 0, "d": 0}


def test_repeated_ids_are_not_extra_capacity() -> None:
    with pytest.raises(ValueError, match="Duplicate device"):
        build_tasks([], [DEVICE, DEVICE])
    with pytest.raises(ValueError, match="Duplicate sector"):
        build_tasks([(FIELD, FRAME)] * 2, [DEVICE])


def test_simulated_orders_use_the_same_budget() -> None:
    observations = [
        (FIELD, replace(FRAME, severity=0.2)),
        (replace(FIELD, sector_id="b"), FRAME),
    ]
    normal = build_tasks(observations, [DEVICE], prioritize=False)
    ranked = build_tasks(observations, [DEVICE])
    assert normal.tasks[0].score.sector_id == "a"
    assert ranked.tasks[0].score.sector_id == "b"
    assert normal.remaining_l == ranked.remaining_l == {"a": 0}
    assert ranked.skipped == {"a": "tank"}


def test_reproducibility_and_groups() -> None:
    assert list(fields(range(2))) == list(fields(range(2)))
    assert list(samples(range(2), True)) == list(samples(range(2), True))
    assert all(not label for _, label in samples(range(60), False))
    assert {s.drone_id for s, _ in samples(range(60), False)}.isdisjoint(
        s.drone_id for s, _ in samples(range(60, 80), True)
    )


def test_trained_pipeline() -> None:
    pytest.importorskip("catboost")
    pytest.importorskip("sklearn")
    models: Models = train()
    assert not models.check(DEVICE).is_anomaly
    outlier = replace(DEVICE, drone_id="b", temperature=95, vibration=1.2, current=30)
    assert models.check(outlier).is_anomaly
    low = replace(FIELD, moisture=0.51, rainfall_mm=0, history=0)
    high = replace(FIELD, sector_id="high", moisture=0.98, rainfall_mm=30, history=1)
    rows = [(low, replace(FRAME, severity=0.05)), (high, FRAME)]
    normal = build_tasks(rows, [outlier, DEVICE], models, prioritize=False)
    ranked = build_tasks(rows, [outlier, DEVICE], models)
    assert normal.tasks[0].score.sector_id == "a"
    assert ranked.tasks[0].score.sector_id == "high"
    assert ranked.tasks[0].drone_id == DEVICE.drone_id
    assert ranked.tasks[0].score.risk_score > normal.tasks[0].score.risk_score
    assert ranked.tasks[0].score.recommended_treatment == lookup("spots", high)
