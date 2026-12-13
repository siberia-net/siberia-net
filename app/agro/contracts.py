"""Typed records shared by the agro planner.

The module is pure: no file system, no network, no flight control. A drone is
described by a passport (state), not by a command channel.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import inf, isfinite
from typing import Literal

Status = Literal['OK', 'WARN', 'CRITICAL']
Role = Literal['scout', 'worker', 'universal']
PlanState = Literal['DRAFT', 'REVIEW', 'APPROVED', 'REJECTED']
TaskKind = Literal['scout', 'treat']


def _range(value: float, lower: float = 0, upper: float = inf) -> None:
    if not isfinite(value) or not lower <= value <= upper:
        raise ValueError(f'{value} outside [{lower}, {upper}]')


def _require(*values: str) -> None:
    if any(not value.strip() for value in values):
        raise ValueError('Empty identifier or description')


@dataclass(frozen=True)
class Sector:
    """A part of the field with its own microclimate and history."""

    sector_id: str
    lat: float
    lon: float
    crop: str
    area_ha: float
    wind_ms: float
    moisture: float
    rainfall_mm: float
    history: float

    def __post_init__(self) -> None:
        _require(self.sector_id, self.crop)
        _range(self.lat, -90, 90)
        _range(self.lon, -180, 180)
        _range(self.area_ha)
        if self.area_ha == 0:
            raise ValueError('Empty sector')
        _range(self.wind_ms)
        _range(self.moisture, 0, 1)
        _range(self.rainfall_mm)
        _range(self.history, 0, 1)


@dataclass(frozen=True)
class CVFinding:
    """What the vision module reports for one frame of a sector."""

    sector_id: str
    lat: float
    lon: float
    issue_type: str
    confidence: float
    severity: float

    def __post_init__(self) -> None:
        _require(self.sector_id, self.issue_type)
        _range(self.lat, -90, 90)
        _range(self.lon, -180, 180)
        _range(self.confidence, 0, 1)
        _range(self.severity, 0, 1)


@dataclass(frozen=True)
class TreatmentRule:
    """A regulation excerpt: what to apply and under which conditions."""

    issue_type: str
    treatment_name: str
    dosage_l_per_ha: float
    max_wind_ms: float
    source_doc: str

    def __post_init__(self) -> None:
        _require(self.issue_type, self.treatment_name, self.source_doc)
        _range(self.dosage_l_per_ha)
        if self.dosage_l_per_ha == 0:
            raise ValueError('Expected a positive dosage')
        _range(self.max_wind_ms)


@dataclass(frozen=True)
class DronePassport:
    """Technical passport of a board: state, not a control interface."""

    drone_id: str
    status: Status
    role: Role
    tank_l: float
    tank_capacity_l: float
    battery_pct: float
    max_wind_ms: float
    home_lat: float
    home_lon: float
    is_anomaly: bool = False
    anomaly_score: float = 0.0

    def __post_init__(self) -> None:
        _require(self.drone_id)
        if self.status not in ('OK', 'WARN', 'CRITICAL'):
            raise ValueError('Invalid status')
        if self.role not in ('scout', 'worker', 'universal'):
            raise ValueError('Invalid role')
        _range(self.tank_l)
        _range(self.tank_capacity_l)
        if self.tank_l > self.tank_capacity_l:
            raise ValueError('Tank above capacity')
        _range(self.battery_pct, 0, 100)
        _range(self.max_wind_ms)
        _range(self.anomaly_score, 0, 1)
        _range(self.home_lat, -90, 90)
        _range(self.home_lon, -180, 180)

    @property
    def available(self) -> bool:
        return (
            self.status != 'CRITICAL'
            and not self.is_anomaly
            and self.battery_pct >= 20
            and self.tank_l > 0
        )

    @property
    def can_scout(self) -> bool:
        return self.available and self.role in ('scout', 'universal')

    @property
    def can_treat(self) -> bool:
        return self.available and self.role in ('worker', 'universal')


@dataclass(frozen=True)
class SectorRisk:
    """Risk estimate prepared for the planner."""

    sector_id: str
    risk: float
    uncertainty: float
    priority: int
    treatment: TreatmentRule
    volume_l: float

    def __post_init__(self) -> None:
        _require(self.sector_id)
        _range(self.risk, 0, 1)
        _range(self.uncertainty, 0, 1)
        if self.priority not in (1, 2, 3):
            raise ValueError('Priority must be 1, 2 or 3')
        _range(self.volume_l)


@dataclass(frozen=True)
class MissionTask:
    """One line of the plan. It is a proposal until the plan is approved."""

    task_id: str
    sector_id: str
    drone_id: str
    kind: TaskKind
    risk: float
    volume_l: float
    reason: str

    def __post_init__(self) -> None:
        _require(self.task_id, self.sector_id, self.drone_id, self.reason)
        if self.kind not in ('scout', 'treat'):
            raise ValueError('Invalid task kind')
        _range(self.risk, 0, 1)
        _range(self.volume_l)


@dataclass(frozen=True)
class MissionPlan:
    """Offline plan. Nothing executes before ``approve`` is called."""

    plan_id: str
    state: PlanState
    tasks: tuple[MissionTask, ...]
    skipped: dict[str, str]
    drained_l: dict[str, float]
    pheromone: dict[str, float]
    seed: int
    approved_by: str = ''

    def __post_init__(self) -> None:
        _require(self.plan_id)
        if self.state not in ('DRAFT', 'REVIEW', 'APPROVED', 'REJECTED'):
            raise ValueError('Invalid plan state')

    @property
    def scout_tasks(self) -> tuple[MissionTask, ...]:
        return tuple(task for task in self.tasks if task.kind == 'scout')

    @property
    def treat_tasks(self) -> tuple[MissionTask, ...]:
        return tuple(task for task in self.tasks if task.kind == 'treat')


def request_review(plan: MissionPlan) -> MissionPlan:
    """Move a draft to the operator's review queue."""

    if plan.state != 'DRAFT':
        raise ValueError(f'Expected DRAFT, got {plan.state}')
    return replace(plan, state='REVIEW')


def approve(plan: MissionPlan, operator: str) -> MissionPlan:
    """A human confirms the plan. Only then may it be exported or executed."""

    _require(operator)
    if plan.state != 'REVIEW':
        raise ValueError(f'Expected REVIEW, got {plan.state}')
    return replace(plan, state='APPROVED', approved_by=operator)


def reject(plan: MissionPlan, reason: str) -> MissionPlan:
    """A human declines the plan; the reason is kept for the audit trail."""

    _require(reason)
    if plan.state not in ('DRAFT', 'REVIEW'):
        raise ValueError(f'Cannot reject {plan.state} plan')
    skipped = dict(plan.skipped)
    skipped['_plan'] = f'rejected: {reason}'
    return replace(plan, state='REJECTED', skipped=skipped)
