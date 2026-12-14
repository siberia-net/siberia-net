"""Export of an approved plan. No export happens for a draft.

Formats: CSV and XML for accounting systems, JSON for integrations, and a
mission plan for the board's own autopilot. The mission file is a plan, not a
control channel.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from xml.sax.saxutils import escape

from .contracts import MissionPlan, Sector


class PlanNotApproved(RuntimeError):
    """Raised when code tries to export a plan a human has not confirmed."""


def _require_approved(plan: MissionPlan) -> None:
    if plan.state != 'APPROVED':
        raise PlanNotApproved(
            f'plan {plan.plan_id} is {plan.state}; operator approval required'
        )


def _priority(task_risk: float) -> int:
    if task_risk >= 0.7:
        return 1
    if task_risk >= 0.4:
        return 2
    return 3


def to_csv(plan: MissionPlan) -> str:
    """Semicolon-separated file for Excel and 1C exchange."""

    _require_approved(plan)
    lines = [
        'plan_id;task_id;sector;kind;drone;priority;risk;volume_l;reason',
    ]
    for task in plan.tasks:
        lines.append(
            ';'.join(
                [
                    plan.plan_id,
                    task.task_id,
                    task.sector_id,
                    task.kind,
                    task.drone_id,
                    str(_priority(task.risk)),
                    f'{task.risk:.4f}',
                    f'{task.volume_l:.3f}',
                    task.reason.replace(';', ','),
                ]
            )
        )
    return '\n'.join(lines) + '\n'


def to_json(plan: MissionPlan) -> str:
    """Machine-readable plan with the audit fields."""

    _require_approved(plan)
    payload = {
        'plan_id': plan.plan_id,
        'state': plan.state,
        'approved_by': plan.approved_by,
        'seed': plan.seed,
        'tasks': [
            {
                'task_id': task.task_id,
                'sector_id': task.sector_id,
                'drone_id': task.drone_id,
                'kind': task.kind,
                'risk': task.risk,
                'volume_l': task.volume_l,
                'reason': task.reason,
            }
            for task in plan.tasks
        ],
        'skipped': plan.skipped,
        'drained_l': plan.drained_l,
        'pheromone': plan.pheromone,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + '\n'


def to_exchange_xml(plan: MissionPlan) -> str:
    """Minimal XML envelope for a file-based accounting exchange."""

    _require_approved(plan)
    rows = []
    for task in plan.tasks:
        rows.append(
            '  <Task>'
            f'<Id>{escape(task.task_id)}</Id>'
            f'<Sector>{escape(task.sector_id)}</Sector>'
            f'<Kind>{escape(task.kind)}</Kind>'
            f'<Drone>{escape(task.drone_id)}</Drone>'
            f'<Priority>{_priority(task.risk)}</Priority>'
            f'<Risk>{task.risk:.4f}</Risk>'
            f'<VolumeL>{task.volume_l:.3f}</VolumeL>'
            f'<Reason>{escape(task.reason)}</Reason>'
            '</Task>'
        )
    body = '\n'.join(rows)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<AgroPlan Id="{escape(plan.plan_id)}" State="{plan.state}" '
        f'ApprovedBy="{escape(plan.approved_by)}">\n'
        f'{body}\n'
        '</AgroPlan>\n'
    )


def to_mission_json(
    plan: MissionPlan,
    sectors: Mapping[str, Sector],
) -> str:
    """Draft waypoints grouped by board for its own autopilot."""

    _require_approved(plan)
    boards: dict[str, list[dict[str, object]]] = {}
    for task in plan.tasks:
        sector = sectors.get(task.sector_id)
        if sector is None:
            raise ValueError(f'Unknown sector {task.sector_id}')
        boards.setdefault(task.drone_id, []).append(
            {
                'task_id': task.task_id,
                'kind': task.kind,
                'sector_id': task.sector_id,
                'lat': sector.lat,
                'lon': sector.lon,
                'volume_l': task.volume_l,
            }
        )
    payload = {
        'type': 'mission-plan-draft',
        'note': 'approved plan; execution and flight safety belong to the operator',
        'plan_id': plan.plan_id,
        'boards': boards,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + '\n'


def write_exports(
    plan: MissionPlan,
    directory: str | Path,
    sectors: Mapping[str, Sector] | None = None,
) -> dict[str, Path]:
    """Write the approved plan to a directory and return the file paths."""

    _require_approved(plan)
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    files = {
        'csv': target / f'{plan.plan_id}.csv',
        'json': target / f'{plan.plan_id}.json',
        'xml': target / f'{plan.plan_id}.xml',
    }
    files['csv'].write_text(to_csv(plan), encoding='utf-8')
    files['json'].write_text(to_json(plan), encoding='utf-8')
    files['xml'].write_text(to_exchange_xml(plan), encoding='utf-8')
    if sectors is not None:
        mission = target / f'{plan.plan_id}-mission.json'
        mission.write_text(to_mission_json(plan, sectors), encoding='utf-8')
        files['mission'] = mission
    return files
