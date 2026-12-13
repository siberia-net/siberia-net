"""Night queue: analytical API and static UI smoke check."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from web.server import app


def main() -> int:
    client = TestClient(app)
    checks: list[dict[str, object]] = []

    def check(name: str, condition: bool, detail: str = '') -> None:
        checks.append({'name': name, 'ok': bool(condition), 'detail': detail})

    index = ROOT / 'web' / 'static' / 'index.html'
    check('static_index', index.exists() and index.stat().st_size > 0, str(index))

    health = client.get('/api/health')
    check('health', health.status_code == 200, health.status_code)

    field = client.get('/api/agro/field')
    body = field.json() if field.status_code == 200 else {}
    sectors = len(body.get('field', {}).get('sectors', []))
    check('agro_field', field.status_code == 200 and sectors == 100, f'sectors={sectors}')

    names = {row.get('name') for row in body.get('comparison', [])}
    check('agro_comparison', {'input', 'cv', 'ml', 'aco'} <= names, ','.join(sorted(names)))

    model = client.get('/api/agro/model')
    check('agro_model', model.status_code == 200, model.status_code)

    fields = client.get('/api/agro/fields')
    check('agro_fields', fields.status_code == 200, fields.status_code)

    plans = client.get('/api/agro/plans?limit=5')
    check('agro_plans', plans.status_code == 200, plans.status_code)

    history = client.get('/api/agro/history?limit=5')
    check('agro_history', history.status_code == 200, history.status_code)

    payload = {
        'checked_at': date.today().isoformat(),
        'ok': all(item['ok'] for item in checks),
        'checks': checks,
    }
    target = ROOT / 'logs' / 'night'
    target.mkdir(parents=True, exist_ok=True)
    path = target / f'ui-{date.today().isoformat()}.json'
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(payload, ensure_ascii=False))
    return 0 if payload['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
