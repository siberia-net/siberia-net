"""Offline planner: from findings to a human-approved work plan.

The planner answers one question: given a fleet passport and a tank budget,
which sectors should be visited first? It never issues flight commands.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

from .contracts import (
    CVFinding,
    DronePassport,
    MissionPlan,
    MissionTask,
    Sector,
    SectorRisk,
    TreatmentRule,
)
from .pheromone import entropy, initial_field, reinforce, scout_targets, weights
from .risk import BaselineRisk, HeuristicRisk, RiskModel, priority_for

EARTH_RADIUS_KM = 6371.0
TANK_EPSILON = 1e-9


@dataclass(frozen=True)
class StrategyResult:
    """One row of the honest comparison table."""

    name: str
    selected: int
    positive: int
    liters: float
    expected: float = 0.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance; good enough for ordering, not for navigation."""

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(a))


def _unique(ids: Sequence[str], label: str) -> None:
    seen: set[str] = set()
    for value in ids:
        if not value:
            raise ValueError(f'Empty {label}')
        if value in seen:
            raise ValueError(f'Duplicate {label}: {value}')
        seen.add(value)


def prepare_risks(
    sectors: Sequence[Sector],
    findings: Mapping[str, Sequence[CVFinding]],
    rules: Mapping[str, TreatmentRule],
    model: RiskModel,
) -> tuple[list[SectorRisk], dict[str, str]]:
    """Turn findings into scored candidates and explicit skip reasons."""

    _unique([sector.sector_id for sector in sectors], 'sector')

    risks: list[SectorRisk] = []
    skipped: dict[str, str] = {}
    for sector in sectors:
        sector_findings = findings.get(sector.sector_id, ())
        if not sector_findings:
            skipped[sector.sector_id] = 'no_finding'
            continue
        if len(sector_findings) > 1:
            skipped[sector.sector_id] = 'review_multiple_findings'
            continue
        finding = sector_findings[0]
        rule = rules.get(finding.issue_type)
        if rule is None:
            skipped[sector.sector_id] = 'no_rule'
            continue
        if sector.wind_ms > rule.max_wind_ms:
            skipped[sector.sector_id] = 'wind'
            continue
        risk = min(1.0, max(0.0, model.predict(sector, finding)))
        risks.append(
            SectorRisk(
                sector_id=sector.sector_id,
                risk=risk,
                uncertainty=entropy(risk),
                priority=priority_for(risk),
                treatment=rule,
                volume_l=round(sector.area_ha * rule.dosage_l_per_ha, 3),
            )
        )
    return risks, skipped


def _nearest(drone: DronePassport, sector: Sector) -> float:
    return haversine_km(drone.home_lat, drone.home_lon, sector.lat, sector.lon)


def _assign(
    order: Sequence[SectorRisk],
    workers: Sequence[DronePassport],
    sectors: Mapping[str, Sector],
    skipped: dict[str, str],
) -> tuple[list[MissionTask], dict[str, float]]:
    """Greedy assignment to the nearest board with enough liquid and wind room."""

    if not workers:
        for item in order:
            skipped.setdefault(item.sector_id, 'no_worker')
        return [], {}

    remaining = {drone.drone_id: drone.tank_l for drone in workers}
    tasks: list[MissionTask] = []
    for index, item in enumerate(order, start=1):
        sector = sectors[item.sector_id]
        fits = [
            drone
            for drone in workers
            if remaining[drone.drone_id] + TANK_EPSILON >= item.volume_l
            and sector.wind_ms <= drone.max_wind_ms
        ]
        if not fits:
            wind_ok = any(sector.wind_ms <= d.max_wind_ms for d in workers)
            skipped.setdefault(item.sector_id, 'tank' if wind_ok else 'drone_wind')
            continue
        fits.sort(key=lambda drone: (_nearest(drone, sector), drone.drone_id))
        chosen = fits[0]
        remaining[chosen.drone_id] = round(
            remaining[chosen.drone_id] - item.volume_l, 3
        )
        tasks.append(
            MissionTask(
                task_id=f'T-{index:03d}',
                sector_id=item.sector_id,
                drone_id=chosen.drone_id,
                kind='treat',
                risk=round(item.risk, 4),
                volume_l=item.volume_l,
                reason=f'priority {item.priority}, risk {item.risk:.2f}',
            )
        )
    return tasks, remaining


def _scout_tasks(
    target_ids: Sequence[str],
    risks: Mapping[str, SectorRisk],
    scouts: Sequence[DronePassport],
    sectors: Mapping[str, Sector],
) -> list[MissionTask]:
    """Assign uncertainty-reduction flights; they do not consume liquid."""

    tasks: list[MissionTask] = []
    load: dict[str, int] = {}
    for index, sector_id in enumerate(target_ids, start=1):
        sector = sectors[sector_id]
        fits = [drone for drone in scouts if sector.wind_ms <= drone.max_wind_ms]
        if not fits:
            continue
        fits.sort(
            key=lambda drone: (
                load.get(drone.drone_id, 0),
                _nearest(drone, sector),
                drone.drone_id,
            )
        )
        chosen = fits[0]
        load[chosen.drone_id] = load.get(chosen.drone_id, 0) + 1
        tasks.append(
            MissionTask(
                task_id=f'S-{index:03d}',
                sector_id=sector_id,
                drone_id=chosen.drone_id,
                kind='scout',
                risk=round(risks[sector_id].risk, 4),
                volume_l=0.0,
                reason='uncertainty, extra imagery',
            )
        )
    return tasks


def _field_center(sectors: Sequence[Sector]) -> tuple[float, float]:
    return (
        sum(s.lat for s in sectors) / len(sectors),
        sum(s.lon for s in sectors) / len(sectors),
    )


def _sample_order(
    items: Sequence[SectorRisk],
    field: Mapping[str, float],
    eta: Mapping[str, float],
    rng: random.Random,
    alpha: float,
    beta: float,
) -> list[SectorRisk]:
    """One ant walk: pick tasks by trail strength and distance."""

    pool = list(items)
    order: list[SectorRisk] = []
    while pool:
        ids = [item.sector_id for item in pool]
        probabilities = weights(ids, field, eta, alpha, beta)
        picked = rng.choices(pool, weights=probabilities, k=1)[0]
        order.append(picked)
        pool.remove(picked)
    return order


def plan_field(
    sectors: Sequence[Sector],
    findings: Mapping[str, Sequence[CVFinding]],
    rules: Mapping[str, TreatmentRule],
    fleet: Sequence[DronePassport],
    *,
    model: RiskModel | None = None,
    seed: int = 42,
    alpha: float = 4.0,
    beta: float = 0.6,
    ants: int = 12,
    iterations: int = 5,
    scout_limit: int = 12,
) -> MissionPlan:
    """Build a draft plan. It must be reviewed and approved by a human."""

    if not sectors:
        raise ValueError('Empty field')
    _unique([drone.drone_id for drone in fleet], 'drone')
    if ants < 1 or iterations < 1:
        raise ValueError('ants and iterations must be positive')

    model = model or HeuristicRisk()
    sectors_by_id = {sector.sector_id: sector for sector in sectors}
    risks, skipped = prepare_risks(sectors, findings, rules, model)
    risk_by_id = {item.sector_id: item for item in risks}

    scouts = [drone for drone in fleet if drone.can_scout]
    workers = [drone for drone in fleet if drone.can_treat]

    target_ids = scout_targets(
        {item.sector_id: item.uncertainty for item in risks},
        limit=scout_limit,
    )
    scout_plan = _scout_tasks(target_ids, risk_by_id, scouts, sectors_by_id)

    treatment: list[MissionTask] = []
    remaining = {drone.drone_id: drone.tank_l for drone in workers}
    field: dict[str, float] = {}
    if risks and workers:
        center_lat, center_lon = _field_center(sectors)
        eta = {
            item.sector_id: 1.0
            / (
                1.0
                + haversine_km(
                    center_lat,
                    center_lon,
                    sectors_by_id[item.sector_id].lat,
                    sectors_by_id[item.sector_id].lon,
                )
            )
            for item in risks
        }
        field = initial_field({item.sector_id: item.risk for item in risks})
        rng = random.Random(seed)
        best_order: list[SectorRisk] = []
        best_tasks: list[MissionTask] = []
        best_score = -1.0
        for _ in range(iterations):
            for _ in range(ants):
                order = _sample_order(risks, field, eta, rng, alpha, beta)
                trial_skipped: dict[str, str] = {}
                trial, _ = _assign(order, workers, sectors_by_id, trial_skipped)
                score = sum(task.risk**2 for task in trial)
                if score > best_score + 1e-12:
                    best_score = score
                    best_order = order
                    best_tasks = trial
            if not best_order:
                break
            gains = {task.sector_id: 0.1 * task.risk**2 for task in best_tasks}
            field = reinforce(field, gains)
        treatment, remaining = _assign(best_order, workers, sectors_by_id, skipped)
    elif risks:
        for item in risks:
            skipped.setdefault(item.sector_id, 'no_worker')

    if target_ids and not scouts:
        skipped.setdefault('_scout', 'no_scout')

    tasks = tuple(scout_plan + treatment)
    drained = {
        drone.drone_id: (
            round(drone.tank_l - remaining[drone.drone_id], 3)
            if drone.drone_id in remaining
            else 0.0
        )
        for drone in fleet
    }
    return MissionPlan(
        plan_id=f'plan-{seed:04d}',
        state='DRAFT',
        tasks=tasks,
        skipped=skipped,
        drained_l=drained,
        pheromone={key: round(value, 4) for key, value in field.items()},
        seed=seed,
    )


def _count(
    tasks: Sequence[MissionTask],
    truth: set[str],
) -> tuple[int, int, float, float]:
    positive = sum(1 for task in tasks if task.sector_id in truth)
    liters = round(sum(task.volume_l for task in tasks), 3)
    expected = round(sum(task.risk for task in tasks), 3)
    return len(tasks), positive, liters, expected


def compare_strategies(
    sectors: Sequence[Sector],
    findings: Mapping[str, Sequence[CVFinding]],
    rules: Mapping[str, TreatmentRule],
    fleet: Sequence[DronePassport],
    truth: set[str],
    *,
    seed: int = 42,
) -> list[StrategyResult]:
    """Same filters and same tanks for every strategy. Labels are only counted."""

    sectors_by_id = {sector.sector_id: sector for sector in sectors}
    baseline = BaselineRisk()
    heuristic = HeuristicRisk()
    cv_risks, _ = prepare_risks(sectors, findings, rules, baseline)
    ml_risks, _ = prepare_risks(sectors, findings, rules, heuristic)
    by_id = {item.sector_id: item for item in ml_risks}
    workers = [drone for drone in fleet if drone.can_treat]

    input_order = [by_id[s.sector_id] for s in sectors if s.sector_id in by_id]
    cv_order = sorted(cv_risks, key=lambda item: (-item.risk, item.sector_id))
    ml_order = sorted(ml_risks, key=lambda item: (-item.risk, item.sector_id))

    rows: list[StrategyResult] = []
    for name, order in (
        ('input', input_order),
        ('cv', cv_order),
        ('ml', ml_order),
    ):
        skipped: dict[str, str] = {}
        tasks, _ = _assign(order, workers, sectors_by_id, skipped)
        selected, positive, liters, expected = _count(tasks, truth)
        rows.append(StrategyResult(name, selected, positive, liters, expected))

    aco = plan_field(
        sectors, findings, rules, fleet, model=heuristic, seed=seed
    )
    selected, positive, liters, expected = _count(aco.treat_tasks, truth)
    rows.append(StrategyResult('aco', selected, positive, liters, expected))
    return rows
