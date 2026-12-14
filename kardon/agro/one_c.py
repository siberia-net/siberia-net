"""Optional 1C OData adapter.

Dry-run is the default: the payload can be inspected without a connection.
A real request requires a config file, explicit confirmation and a configured
base URL. Credentials are never returned by the API.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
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
    username: str = ''
    password: str = ''
    timeout: float = 10.0

    @property
    def configured(self) -> bool:
        return bool(self.base_url.strip())

    def masked(self) -> dict[str, object]:
        return {
            'configured': self.configured,
            'base_url': self.base_url,
            'organization': self.organization,
            'warehouse': self.warehouse,
            'has_credentials': bool(self.username),
            'timeout': self.timeout,
        }


def load_config(path: Path | None = None) -> OneCConfig:
    target = path or CONFIG_PATH
    if not target.exists():
        return OneCConfig()
    try:
        raw = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return OneCConfig()
    return OneCConfig(
        base_url=str(raw.get('base_url', '')),
        organization=str(raw.get('organization', '')),
        warehouse=str(raw.get('warehouse', '')),
        username=str(raw.get('username', '')),
        password=str(raw.get('password', '')),
        timeout=float(raw.get('timeout', 10.0)),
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
            'approved_by': plan.approved_by,
        },
        'rows': [
            {
                'sector': row['sector_id'],
                'crop': row['crop'],
                'work': row['work'],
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


def send(
    payload: dict[str, Any],
    config: OneCConfig,
    *,
    dry_run: bool = True,
    confirm: bool = False,
) -> dict[str, Any]:
    if dry_run:
        return {'dry_run': True, 'ok': True, 'payload': payload}
    if not confirm:
        raise ValueError('Требуется явное подтверждение отправки')
    if not config.configured:
        raise ValueError('1С не настроена: нет base_url')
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
