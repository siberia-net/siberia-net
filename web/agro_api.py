"""Agro planning API. Offline analytics only, no flight control.

The demo field is synthetic and clearly labelled as such. Plans stay in memory
for the session; a human must approve a plan before any export.
"""

from __future__ import annotations

import threading
from dataclasses import asdict, replace
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.agro.contracts import (
    DronePassport,
    MissionPlan,
    Sector,
    approve,
    request_review,
)
from app.agro.demo import make_demo_field
from app.agro.export import PlanNotApproved, to_csv, to_exchange_xml, to_json
from app.agro.planner import compare_strategies, plan_field

router = APIRouter(prefix='/api/agro', tags=['agro'])

_lock = threading.Lock()
_field = make_demo_field(seed=7)
_plans: dict[str, MissionPlan] = {}
_plan_seq = 0


class PlanRequest(BaseModel):
    budget_l: float | None = Field(default=None, ge=1, le=500)
    wind_ms: float | None = Field(default=None, ge=0, le=30)
    seed: int = Field(default=7, ge=0, le=10_000)


class ApproveRequest(BaseModel):
    operator: str = Field(min_length=2, max_length=120)


def _fleet_for_budget(
    fleet: tuple[DronePassport, ...], budget_l: float | None
) -> tuple[DronePassport, ...]:
    available = sum(drone.tank_l for drone in fleet if drone.can_treat)
    if budget_l is None or budget_l >= available:
        return fleet
    ratio = budget_l / available
    adjusted: list[DronePassport] = []
    for drone in fleet:
        if not drone.can_treat:
            adjusted.append(drone)
            continue
        tank = max(0.5, round(drone.tank_l * ratio, 2))
        adjusted.append(
            replace(
                drone,
                tank_l=tank,
                tank_capacity_l=max(drone.tank_capacity_l, tank),
            )
        )
    return tuple(adjusted)


def _sectors_for_wind(
    sectors: tuple[Sector, ...], wind_ms: float | None
) -> tuple[Sector, ...]:
    if wind_ms is None:
        return sectors
    return tuple(replace(sector, wind_ms=wind_ms) for sector in sectors)


def _field_payload(
    sectors: tuple[Sector, ...], fleet: tuple[DronePassport, ...]
) -> dict[str, object]:
    return {
        'id': 'demo-field',
        'title': 'Демо-поле · 100 секторов',
        'synthetic': True,
        'area_ha': round(sum(sector.area_ha for sector in sectors), 2),
        'candidates': len(_field.findings),
        'problem_sectors': len(_field.truth),
        'sectors': [
            {
                'sector_id': sector.sector_id,
                'lat': sector.lat,
                'lon': sector.lon,
                'crop': sector.crop,
                'area_ha': sector.area_ha,
                'wind_ms': sector.wind_ms,
                'moisture': sector.moisture,
                'history': sector.history,
            }
            for sector in sectors
        ],
        'fleet': [
            {
                **asdict(drone),
                'available': drone.available,
                'can_scout': drone.can_scout,
                'can_treat': drone.can_treat,
            }
            for drone in fleet
        ],
    }


def _plan_payload(plan: MissionPlan) -> dict[str, object]:
    treat = plan.treat_tasks
    return {
        'plan_id': plan.plan_id,
        'state': plan.state,
        'approved_by': plan.approved_by,
        'model': 'heuristic-v1',
        'seed': plan.seed,
        'tasks': [asdict(task) for task in plan.tasks],
        'scout_count': len(plan.scout_tasks),
        'treat_count': len(treat),
        'liters': round(sum(task.volume_l for task in treat), 2),
        'skipped': plan.skipped,
        'drained_l': plan.drained_l,
        'pheromone': plan.pheromone,
    }


def _comparison_payload(
    sectors: tuple[Sector, ...],
    fleet: tuple[DronePassport, ...],
    seed: int,
) -> list[dict[str, object]]:
    rows = compare_strategies(
        sectors, _field.findings, _field.rules, fleet, _field.truth, seed=seed
    )
    return [
        {
            'name': row.name,
            'selected': row.selected,
            'positive': row.positive,
            'liters': row.liters,
            'expected': row.expected,
        }
        for row in rows
    ]


@router.get('/field')
def field_overview() -> dict[str, object]:
    with _lock:
        fleet = _fleet_for_budget(_field.fleet, None)
        return {
            'field': _field_payload(_field.sectors, fleet),
            'comparison': _comparison_payload(_field.sectors, fleet, 7),
        }


@router.post('/plan')
def build_plan(body: PlanRequest) -> dict[str, object]:
    global _plan_seq
    with _lock:
        sectors = _sectors_for_wind(_field.sectors, body.wind_ms)
        fleet = _fleet_for_budget(_field.fleet, body.budget_l)
        draft = plan_field(
            sectors,
            _field.findings,
            _field.rules,
            fleet,
            seed=body.seed,
        )
        _plan_seq += 1
        draft = replace(draft, plan_id=f'plan-{_plan_seq:04d}')
        _plans[draft.plan_id] = draft
        return {
            'field': _field_payload(sectors, fleet),
            'plan': _plan_payload(draft),
            'comparison': _comparison_payload(sectors, fleet, body.seed),
        }


@router.post('/plans/{plan_id}/approve')
def approve_plan(plan_id: str, body: ApproveRequest) -> dict[str, object]:
    with _lock:
        plan = _plans.get(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        if plan.state == 'APPROVED':
            return {'plan': _plan_payload(plan)}
        if plan.state == 'DRAFT':
            plan = request_review(plan)
        try:
            plan = approve(plan, body.operator.strip())
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        _plans[plan_id] = plan
        return {'plan': _plan_payload(plan)}


@router.get('/plans/{plan_id}/export')
def export_plan(
    plan_id: str,
    format: Literal['csv', 'json', 'xml'] = 'csv',
) -> Response:
    with _lock:
        plan = _plans.get(plan_id)
        if plan is None:
            raise HTTPException(status_code=404, detail='план не найден')
        try:
            content = {
                'csv': lambda: to_csv(plan),
                'json': lambda: to_json(plan),
                'xml': lambda: to_exchange_xml(plan),
            }[format]()
        except PlanNotApproved as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
    media = {
        'csv': 'text/csv; charset=utf-8',
        'json': 'application/json; charset=utf-8',
        'xml': 'application/xml; charset=utf-8',
    }[format]
    return Response(
        content=content,
        media_type=media,
        headers={
            'Content-Disposition': (
                f'attachment; filename="{plan.plan_id}.{format}"'
            )
        },
    )
