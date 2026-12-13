"""SQLite persistence for agro observations.

Uses the application's existing KARDON database, so a farm keeps one file.
Plans stay in the planner; observations become the field memory.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from app.storage import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS agro_observations (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  sector_id TEXT NOT NULL,
  crop TEXT NOT NULL,
  disease TEXT NOT NULL,
  confidence REAL NOT NULL,
  needs_review INTEGER NOT NULL,
  model TEXT NOT NULL,
  source TEXT NOT NULL,
  image_sha256 TEXT NOT NULL,
  payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_observations_created
  ON agro_observations(created_at DESC);
CREATE TABLE IF NOT EXISTS agro_plans (
  plan_id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  state TEXT NOT NULL,
  approved_by TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_plans_created
  ON agro_plans(created_at DESC);
"""

_READY: set[str] = set()
_LOCK = threading.Lock()


def _db(db_path: str | Path | None = None) -> sqlite3.Connection:
    db = connect(db_path)
    key = str(Path(db_path).resolve()) if db_path else 'default'
    if key not in _READY:
        with _LOCK:
            if key not in _READY:
                db.executescript(SCHEMA)
                db.commit()
                _READY.add(key)
    return db


def save_observation(
    *,
    sector_id: str,
    crop: str,
    disease: str,
    confidence: float,
    needs_review: bool,
    model: str,
    source: str,
    image_sha256: str,
    payload: dict[str, object],
    db_path: str | Path | None = None,
) -> str:
    observation_id = f'obs-{uuid.uuid4().hex[:12]}'
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_observations (id, created_at, sector_id, crop, disease, '
            'confidence, needs_review, model, source, image_sha256, payload_json) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                observation_id,
                datetime.now(UTC).isoformat(timespec='seconds'),
                sector_id,
                crop,
                disease,
                confidence,
                int(needs_review),
                model,
                source,
                image_sha256,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        db.commit()
    finally:
        db.close()
    return observation_id


def list_observations(
    limit: int = 50, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT id, created_at, sector_id, crop, disease, confidence, '
            'needs_review, model, source, image_sha256 '
            'FROM agro_observations ORDER BY created_at DESC LIMIT ?',
            (limit,),
        ).fetchall()
    finally:
        db.close()
    return [
        {
            'id': row['id'],
            'created_at': row['created_at'],
            'sector_id': row['sector_id'],
            'crop': row['crop'],
            'disease': row['disease'],
            'confidence': row['confidence'],
            'needs_review': bool(row['needs_review']),
            'model': row['model'],
            'source': row['source'],
            'image_sha256': row['image_sha256'],
        }
        for row in rows
    ]


def save_plan(
    plan_id: str,
    state: str,
    approved_by: str,
    payload: dict[str, object],
    db_path: str | Path | None = None,
) -> None:
    db = _db(db_path)
    try:
        stored = {
            **payload,
            'plan_id': plan_id,
            'state': state,
            'approved_by': approved_by,
        }
        db.execute(
            'INSERT INTO agro_plans (plan_id, created_at, state, approved_by, payload_json) '
            'VALUES (?, ?, ?, ?, ?) '
            'ON CONFLICT(plan_id) DO UPDATE SET state = excluded.state, '
            'approved_by = excluded.approved_by, payload_json = excluded.payload_json',
            (
                plan_id,
                datetime.now(UTC).isoformat(timespec='seconds'),
                state,
                approved_by,
                json.dumps(stored, ensure_ascii=False),
            ),
        )
        db.commit()
    finally:
        db.close()


def get_plan(
    plan_id: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT payload_json FROM agro_plans WHERE plan_id = ?', (plan_id,)
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    return json.loads(row['payload_json'])


def list_plans(
    limit: int = 10, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT plan_id, created_at, state, approved_by, payload_json '
            'FROM agro_plans ORDER BY created_at DESC LIMIT ?',
            (limit,),
        ).fetchall()
    finally:
        db.close()
    items: list[dict[str, object]] = []
    for row in rows:
        payload = json.loads(row['payload_json'])
        tasks = payload.get('tasks', [])
        treat = [task for task in tasks if task.get('kind') == 'treat']
        items.append(
            {
                'plan_id': row['plan_id'],
                'created_at': row['created_at'],
                'state': row['state'],
                'approved_by': row['approved_by'],
                'treat_count': len(treat),
                'liters': round(sum(float(task.get('volume_l', 0)) for task in treat), 2),
            }
        )
    return items
