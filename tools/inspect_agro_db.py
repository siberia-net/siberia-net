"""Inspect local agro data for demo hygiene (read-only)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

path = Path(sys.argv[1] if len(sys.argv) > 1 else 'data/agro/kardon.db')
db = sqlite3.connect(path)
db.row_factory = sqlite3.Row
print('tables:', [row[0] for row in db.execute("select name from sqlite_master where type='table'")])
for table, key in (
    ('agro_fields', 'field_id'),
    ('agro_equipment', 'equipment_id'),
    ('agro_plans', 'plan_id'),
    ('agro_observations', 'observation_id'),
    ('agro_service', 'id'),
    ('agro_measurements', 'id'),
    ('agro_exchanges', 'id'),
):
    try:
        rows = db.execute(f'select * from {table}').fetchall()
    except sqlite3.Error as error:
        print(table, 'ERR', error)
        continue
    print(f'\n{table}: {len(rows)} rows')
    for row in rows[:15]:
        data = dict(row)
        keys = list(data)[:6]
        print('  ', {k: data[k] for k in keys})
