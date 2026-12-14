"""Clean up demo/test records in the local KARDON database.

Dry-run by default: prints what would be removed. `--apply` removes test
equipment and fields, orphaned observations, and keeps only the newest approved
and newest draft plan. A timestamped backup is written before any change.

Usage:
    python tools/agro_cleanup.py              # показать план
    python tools/agro_cleanup.py --apply      # выполнить
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / 'data' / 'results.db'
TEST_NAME = "name like 'Тест%' or name like 'Test%'"
RENAME_FIELDS = {'API поле': 'Южное поле'}


def plan(db: sqlite3.Connection) -> dict[str, list[tuple]]:
    equipment = db.execute(
        f'select equipment_id, name from agro_equipment where {TEST_NAME}'
    ).fetchall()
    fields = db.execute(
        f"select field_id, name from agro_fields where {TEST_NAME} or name = 'API поле'"
    ).fetchall()
    orphans = db.execute(
        'select id, field_id from agro_observations '
        'where field_id = "" or field_id not in (select field_id from agro_fields)'
    ).fetchall()
    plans = db.execute(
        'select plan_id, state, created_at from agro_plans order by created_at desc, plan_id desc'
    ).fetchall()
    keep: list[str] = []
    for wanted in ('APPROVED', 'DRAFT'):
        match = next((row for row in plans if row[1] == wanted), None)
        if match and match[0] not in keep:
            keep.append(match[0])
    drop_plans = [row for row in plans if row[0] not in keep]
    return {
        'equipment': equipment,
        'fields': fields,
        'observations': orphans,
        'plans': drop_plans,
        'keep_plans': keep,
    }


def apply(db: sqlite3.Connection, todo: dict[str, list[tuple]]) -> None:
    for equipment_id, _ in todo['equipment']:
        db.execute('delete from agro_measurements where equipment_id = ?', (equipment_id,))
        db.execute('delete from agro_service where equipment_id = ?', (equipment_id,))
        db.execute('delete from agro_equipment where equipment_id = ?', (equipment_id,))
    for field_id, _ in todo['fields']:
        db.execute('delete from agro_observations where field_id = ?', (field_id,))
        db.execute('delete from agro_fields where field_id = ?', (field_id,))
    for observation_id, _ in todo['observations']:
        db.execute('delete from agro_observations where id = ?', (observation_id,))
    for plan_id, _, _ in todo['plans']:
        db.execute('delete from agro_exchanges where plan_id = ?', (plan_id,))
        db.execute('delete from agro_plans where plan_id = ?', (plan_id,))
    for old, new in RENAME_FIELDS.items():
        db.execute('update agro_fields set name = ? where name = ?', (new, old))
    db.commit()


def main() -> int:
    parser = argparse.ArgumentParser(description='Очистка тестовых записей KARDON')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if not args.db.exists():
        raise SystemExit(f'Нет базы: {args.db}')

    db = sqlite3.connect(args.db)
    try:
        todo = plan(db)
        print('оборудование к удалению:', [row[1] for row in todo['equipment']])
        print('поля к удалению:', [row[1] for row in todo['fields']])
        print('наблюдения без поля:', len(todo['observations']))
        print('планы к удалению:', [row[0] for row in todo['plans']])
        print('планы останутся:', todo['keep_plans'])
        if not args.apply:
            print('\nрежим проверки: запустите с --apply')
            return 0
        if any(todo.values()):
            backup = args.db.with_name(f"{args.db.stem}-backup-{datetime.now(UTC):%Y%m%d-%H%M%S}.db")
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.db, backup)
            print('резервная копия:', backup)
        apply(db, todo)
        print('готово')
        return 0
    finally:
        db.close()


if __name__ == '__main__':
    raise SystemExit(main())
