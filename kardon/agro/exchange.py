"""File exchange with 1C: validation, preview, schema and dedup hash.

The packet is a draft exchange format, not a certified 1C integration. Only an
approved plan is exported, and every export attempt is journaled.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from .contracts import MissionPlan, Sector

SCHEMA_VERSION = '1.0'
MAX_ROWS = 500


@dataclass
class ExchangePacket:
    plan_id: str
    sha256: str
    rows: list[dict[str, object]]
    liters: float
    scouts: int
    issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.issues

    def summary(self) -> dict[str, object]:
        return {
            'plan_id': self.plan_id,
            'valid': self.valid,
            'issues': self.issues,
            'warnings': self.warnings,
            'rows': len(self.rows),
            'liters': round(self.liters, 2),
            'scouts': self.scouts,
            'sha256': self.sha256,
            'schema_version': SCHEMA_VERSION,
        }


def _priority(risk: float) -> int:
    if risk >= 0.7:
        return 1
    if risk >= 0.4:
        return 2
    return 3


def _hash(plan: MissionPlan, rows: list[dict[str, object]]) -> str:
    payload = {
        'plan_id': plan.plan_id,
        'approved_by': plan.approved_by,
        'rows': [
            (
                row['sector_id'],
                row['drone_id'],
                row['risk'],
                row['volume_l'],
            )
            for row in rows
        ],
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def build_packet(
    plan: MissionPlan,
    sectors: dict[str, Sector],
    field_id: str = '',
) -> ExchangePacket:
    issues: list[str] = []
    warnings: list[str] = []
    if plan.state != 'APPROVED':
        issues.append('план не утверждён оператором')
    if not plan.approved_by.strip():
        issues.append('не указан утвердивший специалист')
    treat = plan.treat_tasks
    if not treat:
        issues.append('в плане нет задач обработки')
    if len(treat) > MAX_ROWS:
        issues.append(f'слишком много строк: {len(treat)} > {MAX_ROWS}')

    rows: list[dict[str, object]] = []
    liters = 0.0
    for index, task in enumerate(treat, start=1):
        sector = sectors.get(task.sector_id)
        crop = sector.crop if sector else ''
        if not crop:
            warnings.append(f'{task.sector_id}: нет культуры')
        if task.volume_l <= 0:
            issues.append(f'{task.sector_id}: нулевой объём')
        liters += task.volume_l
        rows.append(
            {
                'line': index,
                'sector_id': task.sector_id,
                'crop': crop,
                'work': task.kind,
                'drone_id': task.drone_id,
                'priority': _priority(task.risk),
                'risk': round(task.risk, 4),
                'volume_l': round(task.volume_l, 3),
                'unit': 'л',
                'reason': task.reason,
            }
        )
    if plan.scout_tasks:
        warnings.append(
            f'{len(plan.scout_tasks)} задач разведки не входят в расход жидкости'
        )
    return ExchangePacket(
        plan_id=plan.plan_id,
        sha256=_hash(plan, rows),
        rows=rows,
        liters=round(liters, 3),
        scouts=len(plan.scout_tasks),
        issues=issues,
        warnings=warnings,
    )


def to_csv(packet: ExchangePacket) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=';', lineterminator='\n')
    writer.writerow(
        ['line', 'sector', 'crop', 'work', 'drone', 'priority', 'risk', 'volume_l', 'unit', 'reason']
    )
    for row in packet.rows:
        writer.writerow(
            [
                row['line'], row['sector_id'], row['crop'], row['work'],
                row['drone_id'], row['priority'], f"{row['risk']:.4f}",
                f"{row['volume_l']:.3f}", row['unit'], row['reason'],
            ]
        )
    return buffer.getvalue()


def to_json(packet: ExchangePacket) -> str:
    return json.dumps(
        {
            'schema_version': SCHEMA_VERSION,
            'generated_at': datetime.now(UTC).isoformat(timespec='seconds'),
            'plan_id': packet.plan_id,
            'approved': True,
            'rows': packet.rows,
            'totals': {'rows': len(packet.rows), 'liters': packet.liters, 'scouts': packet.scouts},
        },
        ensure_ascii=False,
        indent=2,
    ) + '\n'


def to_xml(packet: ExchangePacket, plan: MissionPlan, field_id: str = '') -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<AgroExchange SchemaVersion="{SCHEMA_VERSION}" '
            f'PlanId="{escape(packet.plan_id)}" FieldId="{escape(field_id)}" '
            f'ApprovedBy="{escape(plan.approved_by)}" '
            f'GeneratedAt="{datetime.now(UTC).isoformat(timespec="seconds")}">'
        ),
        '  <Document Type="WorkOrder" Unit="л"/>',
        '  <Rows>',
    ]
    for row in packet.rows:
        lines.append(
            '    <Row'
            f' Line="{row["line"]}"'
            f' Sector="{escape(str(row["sector_id"]))}"'
            f' Crop="{escape(str(row["crop"]))}"'
            f' Work="{escape(str(row["work"]))}"'
            f' Drone="{escape(str(row["drone_id"]))}"'
            f' Priority="{row["priority"]}"'
            f' Risk="{row["risk"]:.4f}"'
            f' VolumeL="{row["volume_l"]:.3f}"'
            f' Unit="{row["unit"]}"'
            f' Reason="{escape(str(row["reason"]))}"/>'
        )
    lines.extend(
        [
            '  </Rows>',
            f'  <Totals Rows="{len(packet.rows)}" VolumeL="{packet.liters:.3f}" Scouts="{packet.scouts}"/>',
            '</AgroExchange>',
            '',
        ]
    )
    return '\n'.join(lines)


def render(packet: ExchangePacket, plan: MissionPlan, fmt: str, field_id: str = '') -> str:
    if fmt == 'csv':
        return to_csv(packet)
    if fmt == 'json':
        return to_json(packet)
    if fmt == 'xml':
        return to_xml(packet, plan, field_id)
    raise ValueError(f'unsupported format: {fmt}')
