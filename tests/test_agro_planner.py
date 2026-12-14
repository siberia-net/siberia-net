from __future__ import annotations

import json

import pytest

from kardon.agro.contracts import (
    CVFinding,
    DronePassport,
    Sector,
    TreatmentRule,
    approve,
    reject,
    request_review,
)
from kardon.agro.demo import average_comparison, make_demo_field
from kardon.agro.export import (
    PlanNotApproved,
    to_csv,
    to_exchange_xml,
    to_json,
    to_mission_json,
)
from kardon.agro.pheromone import entropy, evaporate, reinforce
from kardon.agro.planner import compare_strategies, plan_field


def _sector(
    sector_id: str = 'F001',
    *,
    lat: float = 57.1,
    lon: float = 83.6,
    wind_ms: float = 3.0,
    moisture: float = 0.5,
    history: float = 0.5,
    area_ha: float = 2.0,
) -> Sector:
    return Sector(
        sector_id=sector_id,
        lat=lat,
        lon=lon,
        crop='пшеница',
        area_ha=area_ha,
        wind_ms=wind_ms,
        moisture=moisture,
        rainfall_mm=5.0,
        history=history,
    )


def _finding(
    sector_id: str = 'F001',
    *,
    confidence: float = 0.8,
    severity: float = 0.8,
    issue_type: str = 'leaf_spot',
) -> CVFinding:
    return CVFinding(
        sector_id=sector_id,
        lat=57.1,
        lon=83.6,
        issue_type=issue_type,
        confidence=confidence,
        severity=severity,
    )


def _rule(
    issue_type: str = 'leaf_spot',
    *,
    max_wind_ms: float = 6.0,
    dosage: float = 1.5,
) -> TreatmentRule:
    return TreatmentRule(
        issue_type=issue_type,
        treatment_name='Фунгицид',
        dosage_l_per_ha=dosage,
        max_wind_ms=max_wind_ms,
        source_doc='mock://regulations/test',
    )


def _drone(
    drone_id: str = 'W-01',
    *,
    role: str = 'worker',
    status: str = 'OK',
    tank_l: float = 10.0,
    battery_pct: float = 90.0,
    max_wind_ms: float = 8.0,
    is_anomaly: bool = False,
) -> DronePassport:
    return DronePassport(
        drone_id=drone_id,
        status=status,
        role=role,
        tank_l=tank_l,
        tank_capacity_l=tank_l,
        battery_pct=battery_pct,
        max_wind_ms=max_wind_ms,
        home_lat=57.1,
        home_lon=83.6,
        is_anomaly=is_anomaly,
        anomaly_score=0.9 if is_anomaly else 0.0,
    )


def test_contract_validation() -> None:
    with pytest.raises(ValueError):
        _finding(confidence=1.2)
    with pytest.raises(ValueError):
        _sector(area_ha=0.0)
    with pytest.raises(ValueError):
        DronePassport(
            drone_id='X',
            status='OK',
            role='worker',
            tank_l=6.0,
            tank_capacity_l=5.0,
            battery_pct=50.0,
            max_wind_ms=8.0,
            home_lat=57.1,
            home_lon=83.6,
        )
    with pytest.raises(ValueError):
        _rule(dosage=0.0)


def test_entropy_and_pheromone() -> None:
    assert entropy(0.0) == 0.0
    assert entropy(1.0) == 0.0
    assert entropy(0.5) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        entropy(1.5)

    field = {'a': 0.8, 'b': 0.04}
    decayed = evaporate(field, 0.25)
    assert decayed['a'] < field['a']
    assert decayed['b'] >= 0.02
    grown = reinforce(field, {'a': 0.1})
    assert grown['a'] > decayed['a']


def test_wind_filter_skips_sector() -> None:
    sector = _sector(wind_ms=7.5)
    plan = plan_field(
        [sector],
        {'F001': (_finding(),)},
        {'leaf_spot': _rule(max_wind_ms=6.0)},
        [_drone()],
    )
    assert plan.treat_tasks == ()
    assert plan.skipped['F001'] == 'wind'


def test_critical_and_anomaly_boards_are_excluded() -> None:
    sector = _sector()
    fleet = [
        _drone('W-OK'),
        _drone('W-CRIT', status='CRITICAL'),
        _drone('W-ANOM', is_anomaly=True),
    ]
    plan = plan_field(
        [sector],
        {'F001': (_finding(),)},
        {'leaf_spot': _rule()},
        fleet,
    )
    assert [task.drone_id for task in plan.treat_tasks] == ['W-OK']
    assert plan.drained_l['W-CRIT'] == 0.0
    assert plan.drained_l['W-ANOM'] == 0.0


def test_tank_limit_is_respected() -> None:
    sectors = [_sector(f'F{i:03d}', area_ha=2.0) for i in range(1, 6)]
    findings = {s.sector_id: (_finding(s.sector_id),) for s in sectors}
    fleet = [_drone('W-01', tank_l=7.0)]
    plan = plan_field(
        sectors, findings, {'leaf_spot': _rule(dosage=1.5)}, fleet
    )
    spent = sum(task.volume_l for task in plan.treat_tasks)
    assert spent <= 7.0 + 1e-9
    assert plan.drained_l['W-01'] == pytest.approx(spent, abs=1e-3)


def test_scouts_go_where_model_is_unsure() -> None:
    unsure = _sector('F001', moisture=0.5)
    sure = _sector('F002', moisture=0.95, history=1.0)
    findings = {
        'F001': (_finding('F001', confidence=0.5, severity=0.5),),
        'F002': (_finding('F002', confidence=0.99, severity=0.99),),
    }
    plan = plan_field(
        [unsure, sure],
        findings,
        {'leaf_spot': _rule(dosage=1.0)},
        [_drone('S-01', role='scout', tank_l=1.0)],
        scout_limit=1,
    )
    assert [task.sector_id for task in plan.scout_tasks] == ['F001']


def test_duplicate_sectors_are_rejected() -> None:
    with pytest.raises(ValueError):
        plan_field(
            [_sector('F001'), _sector('F001')],
            {'F001': (_finding(),)},
            {'leaf_spot': _rule()},
            [_drone()],
        )


def test_plan_needs_human_approval_before_export() -> None:
    sector = _sector()
    draft = plan_field(
        [sector],
        {'F001': (_finding(),)},
        {'leaf_spot': _rule()},
        [_drone()],
    )
    assert draft.state == 'DRAFT'
    with pytest.raises(PlanNotApproved):
        to_csv(draft)

    reviewed = request_review(draft)
    approved = approve(reviewed, 'агроном')
    assert approved.state == 'APPROVED'
    assert approved.approved_by == 'агроном'

    csv = to_csv(approved)
    assert 'plan-0042' in csv
    payload = json.loads(to_json(approved))
    assert payload['approved_by'] == 'агроном'
    assert '<AgroPlan' in to_exchange_xml(approved)


def test_reject_keeps_reason() -> None:
    sector = _sector()
    plan = plan_field(
        [sector],
        {'F001': (_finding(),)},
        {'leaf_spot': _rule()},
        [_drone()],
    )
    rejected = reject(request_review(plan), 'слишком сильный ветер')
    assert rejected.state == 'REJECTED'
    assert 'rejected' in rejected.skipped['_plan']


def test_plan_is_deterministic_for_seed() -> None:
    field = make_demo_field(seed=11)
    first = plan_field(
        field.sectors, field.findings, field.rules, field.fleet, seed=11
    )
    second = plan_field(
        field.sectors, field.findings, field.rules, field.fleet, seed=11
    )
    assert first.tasks == second.tasks


def test_mission_export_has_waypoints() -> None:
    field = make_demo_field(seed=3)
    plan = approve(
        request_review(
            plan_field(
                field.sectors, field.findings, field.rules, field.fleet, seed=3
            )
        ),
        'оператор',
    )
    mission = json.loads(
        to_mission_json(plan, {s.sector_id: s for s in field.sectors})
    )
    assert mission['type'] == 'mission-plan-draft'
    assert mission['boards']
    first_board = next(iter(mission['boards'].values()))
    assert {'lat', 'lon', 'sector_id'} <= set(first_board[0])


def test_ml_plan_beats_plain_order_on_average() -> None:
    rows = {row.name: row for row in average_comparison(seed=7, fields=10)}
    baseline = rows['input'].positive
    assert rows['ml'].positive > baseline
    assert rows['aco'].positive > baseline
    assert rows['aco'].positive >= rows['cv'].positive


def test_comparison_uses_same_filters() -> None:
    field = make_demo_field(seed=5)
    rows = compare_strategies(
        field.sectors,
        field.findings,
        field.rules,
        field.fleet,
        field.truth,
        seed=5,
    )
    assert [row.name for row in rows] == ['input', 'cv', 'ml', 'aco']
    for row in rows:
        assert row.liters <= 50.0
