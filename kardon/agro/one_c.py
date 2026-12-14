"""Optional 1C OData adapter.

Dry-run is the default: the payload can be inspected without a connection.
A real request requires a config file, explicit confirmation and a configured
base URL. Credentials are never returned by the API.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .contracts import MissionPlan
from .exchange import ExchangePacket

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / 'data' / 'agro' / 'one_c.json'


@dataclass(frozen=True)
class OneCConfig:
    base_url: str = ''
    organization: str = ''
    warehouse: str = ''
    responsible: str = ''
    username: str = ''
    password: str = ''
    timeout: float = 10.0
    mapping: dict[str, str] = field(default_factory=dict)

    @property
    def configured(self) -> bool:
        return bool(self.base_url.strip())

    def masked(self) -> dict[str, object]:
        return {
            'configured': self.configured,
            'base_url': self.base_url,
            'organization': self.organization,
            'warehouse': self.warehouse,
            'responsible': self.responsible,
            'has_credentials': bool(self.username),
            'timeout': self.timeout,
            'mapping': dict(self.mapping),
        }


def load_config(path: Path | None = None) -> OneCConfig:
    target = path or CONFIG_PATH
    if not target.exists():
        return OneCConfig()
    try:
        raw = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return OneCConfig()
    mapping = raw.get('mapping') or {}
    return OneCConfig(
        base_url=str(raw.get('base_url', '')),
        organization=str(raw.get('organization', '')),
        warehouse=str(raw.get('warehouse', '')),
        responsible=str(raw.get('responsible', '')),
        username=str(raw.get('username', '')),
        password=str(raw.get('password', '')),
        timeout=float(raw.get('timeout', 10.0)),
        mapping={
            str(key): str(value)
            for key, value in mapping.items()
            if str(key).strip() and str(value).strip()
        }
        if isinstance(mapping, dict)
        else {},
    )


def build_payload(
    plan: MissionPlan,
    packet: ExchangePacket,
    config: OneCConfig,
) -> dict[str, Any]:
    return {
        'schema_version': '1.0',
        'document': {
            'type': 'ЗаданиеНаОбработку',
            'number': plan.plan_id,
            'date': date.today().isoformat(),
            'organization': config.organization,
            'warehouse': config.warehouse,
            'responsible': config.responsible,
            'approved_by': plan.approved_by,
        },
        'rows': [
            {
                'sector': row['sector_id'],
                'crop': row['crop'],
                'work': config.mapping.get(str(row['work']), row['work']),
                'drone': row['drone_id'],
                'priority': row['priority'],
                'risk': row['risk'],
                'volume_l': row['volume_l'],
                'unit': row['unit'],
                'reason': row['reason'],
            }
            for row in packet.rows
        ],
        'totals': {
            'rows': len(packet.rows),
            'liters': packet.liters,
            'scouts': packet.scouts,
        },
    }


def validate_payload(payload: dict[str, Any]) -> list[str]:
    """Проверить обязательные поля перед отправкой в 1С."""
    issues: list[str] = []
    document = payload.get('document') or {}
    for key, label in (
        ('organization', 'организация'),
        ('warehouse', 'склад'),
        ('approved_by', 'утвердивший'),
    ):
        if not str(document.get(key) or '').strip():
            issues.append(f'не заполнено: {label}')
    rows = payload.get('rows') or []
    if not rows:
        issues.append('в плане нет строк для выгрузки')
    for index, row in enumerate(rows, start=1):
        if not str(row.get('sector') or '').strip():
            issues.append(f'строка {index}: нет сектора')
        if not str(row.get('work') or '').strip():
            issues.append(f'строка {index}: нет вида работ')
        try:
            volume = float(row.get('volume_l') or 0)
        except (TypeError, ValueError):
            issues.append(f'строка {index}: объём не число')
            continue
        if volume < 0:
            issues.append(f'строка {index}: отрицательный объём')
    return issues


def send(
    payload: dict[str, Any],
    config: OneCConfig,
    *,
    dry_run: bool = True,
    confirm: bool = False,
) -> dict[str, Any]:
    issues = validate_payload(payload)
    if dry_run:
        return {'dry_run': True, 'ok': True, 'payload': payload, 'issues': issues}
    if not confirm:
        raise ValueError('Требуется явное подтверждение отправки')
    if not config.configured:
        raise ValueError('1С не настроена: нет base_url')
    if issues:
        raise ValueError('Проверьте поля: ' + '; '.join(issues))
    try:
        import httpx
    except ImportError as error:
        raise ValueError('httpx не установлен') from error
    url = config.base_url.rstrip('/') + '/odata/standard.odata/Document_ЗаданиеНаОбработку'
    auth = (config.username, config.password) if config.username else None
    try:
        response = httpx.post(
            url,
            json=payload,
            auth=auth,
            timeout=config.timeout,
        )
    except Exception as error:  # noqa: BLE001 - network errors are reported as text
        return {'dry_run': False, 'ok': False, 'error': str(error)}
    return {
        'dry_run': False,
        'ok': response.is_success,
        'status_code': response.status_code,
        'body': response.text[:500],
    }
