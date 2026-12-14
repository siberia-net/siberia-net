from __future__ import annotations

import sqlite3
from pathlib import Path

from kardon.agro.store import (
    connect,
    list_equipment,
    list_fields,
    list_plans,
    save_equipment,
    save_field,
    save_plan,
)
from tools.agro_cleanup import apply, plan


def test_cleanup_removes_test_records(tmp_path: Path) -> None:
    db_path = tmp_path / 'agro.db'
    connect(db_path).close()
    save_field(name='Тест поле', crop='пшеница', season='2026', area_ha=10, db_path=db_path)
    save_field(name='Северное поле', crop='пшеница', season='2026', area_ha=80, db_path=db_path)
    save_equipment(name='Тестовый насос', kind='насос', db_path=db_path)
    save_equipment(name='Насосная станция', kind='насос', db_path=db_path)

    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    try:
        todo = plan(db)
        assert [row[1] for row in todo['equipment']] == ['Тестовый насос']
        assert [row[1] for row in todo['fields']] == ['Тест поле']
        apply(db, todo)
    finally:
        db.close()

    assert [item['name'] for item in list_fields(db_path)] == ['Северное поле']
    assert [item['name'] for item in list_equipment(db_path)] == ['Насосная станция']


def test_cleanup_keeps_approved_and_latest_plan(tmp_path: Path) -> None:
    db_path = tmp_path / 'agro.db'
    connect(db_path).close()
    save_plan('p1', 'APPROVED', 'агроном', {}, db_path=db_path)
    save_plan('p2', 'DRAFT', '', {}, db_path=db_path)
    save_plan('p3', 'DRAFT', '', {}, db_path=db_path)

    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    try:
        todo = plan(db)
        assert set(todo['keep_plans']) == {'p1', 'p3'}
        apply(db, todo)
    finally:
        db.close()

    remaining = {item['plan_id'] for item in list_plans(50, db_path=db_path)}
    assert remaining == {'p1', 'p3'}
