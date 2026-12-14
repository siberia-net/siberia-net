"""Inspect agro plans/observations (read-only)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

db = sqlite3.connect(Path('data/results.db'))
db.row_factory = sqlite3.Row
print('plans:')
for row in db.execute('select plan_id, created_at, state, approved_by from agro_plans order by plan_id'):
    print(' ', dict(row))
print('\nobservations per field:')
for row in db.execute(
    'select field_id, count(*) as n, max(created_at) as last from agro_observations group by field_id'
):
    print(' ', dict(row))
print('\nservice per equipment:')
for row in db.execute('select equipment_id, count(*) as n from agro_service group by equipment_id'):
    print(' ', dict(row))
print('\nexchanges:', [dict(r) for r in db.execute('select id, plan_id, format, created_at from agro_exchanges')])
print('\nmeasurements:', [dict(r) for r in db.execute('select id, equipment_id, metric, value from agro_measurements limit 10')])
