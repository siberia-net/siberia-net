"""SQLite persistence for agro observations.

Uses the application's existing KARDON database, so a farm keeps one file.
Plans stay in the planner; observations become the field memory.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from kardon.core.storage import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS agro_fields (
  field_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  crop TEXT NOT NULL,
  season TEXT NOT NULL,
  area_ha REAL NOT NULL,
  soil TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  project_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agro_observations (
  id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  sector_id TEXT NOT NULL,
  field_id TEXT NOT NULL DEFAULT '',
  crop TEXT NOT NULL,
  disease TEXT NOT NULL,
  confidence REAL NOT NULL,
  needs_review INTEGER NOT NULL,
  model TEXT NOT NULL,
  source TEXT NOT NULL,
  image_sha256 TEXT NOT NULL,
  image_path TEXT NOT NULL DEFAULT '',
  review_status TEXT NOT NULL DEFAULT 'pending',
  corrected_crop TEXT NOT NULL DEFAULT '',
  corrected_disease TEXT NOT NULL DEFAULT '',
  reviewer TEXT NOT NULL DEFAULT '',
  reviewed_at TEXT NOT NULL DEFAULT '',
  review_note TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agro_review_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  observation_id TEXT NOT NULL,
  decision TEXT NOT NULL,
  crop TEXT NOT NULL DEFAULT '',
  disease TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  reviewer TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_review_history_obs
  ON agro_review_history(observation_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_agro_observations_created
  ON agro_observations(created_at DESC);
CREATE VIRTUAL TABLE IF NOT EXISTS agro_observations_fts USING fts5(
  observation_id UNINDEXED,
  crop,
  disease,
  sector_id,
  model,
  tokenize = 'unicode61'
);
CREATE TABLE IF NOT EXISTS agro_plans (
  plan_id TEXT PRIMARY KEY,
  created_at TEXT NOT NULL,
  state TEXT NOT NULL,
  approved_by TEXT NOT NULL DEFAULT '',
  payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_plans_created
  ON agro_plans(created_at DESC);
CREATE TABLE IF NOT EXISTS agro_exchanges (
  id TEXT PRIMARY KEY,
  plan_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  format TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  rows INTEGER NOT NULL,
  liters REAL NOT NULL,
  status TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_agro_exchanges_plan
  ON agro_exchanges(plan_id, sha256);
CREATE TABLE IF NOT EXISTS agro_equipment (
  equipment_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  serial TEXT NOT NULL DEFAULT '',
  year INTEGER NOT NULL DEFAULT 0,
  hours REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'OK',
  next_service TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agro_measurements (
  id TEXT PRIMARY KEY,
  equipment_id TEXT NOT NULL,
  metric TEXT NOT NULL,
  value REAL NOT NULL,
  recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_measurements_equipment
  ON agro_measurements(equipment_id, metric, recorded_at);
CREATE TABLE IF NOT EXISTS agro_settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agro_service (
  id TEXT PRIMARY KEY,
  equipment_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  description TEXT NOT NULL,
  hours REAL NOT NULL DEFAULT 0,
  cost REAL NOT NULL DEFAULT 0,
  performed_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_agro_service_equipment
  ON agro_service(equipment_id, performed_at DESC);
"""

_READY: set[str] = set()
_LOCK = threading.Lock()


def _migrate(db: sqlite3.Connection) -> None:
    columns = {
        row['name'] for row in db.execute('PRAGMA table_info(agro_observations)')
    }
    if columns and 'field_id' not in columns:
        db.execute(
            "ALTER TABLE agro_observations ADD COLUMN field_id TEXT NOT NULL DEFAULT ''"
        )
    for name, ddl in (
        ('image_path', "TEXT NOT NULL DEFAULT ''"),
        ('review_status', "TEXT NOT NULL DEFAULT 'pending'"),
        ('corrected_crop', "TEXT NOT NULL DEFAULT ''"),
        ('corrected_disease', "TEXT NOT NULL DEFAULT ''"),
        ('reviewer', "TEXT NOT NULL DEFAULT ''"),
        ('reviewed_at', "TEXT NOT NULL DEFAULT ''"),
        ('review_note', "TEXT NOT NULL DEFAULT ''"),
    ):
        if name not in columns:
            db.execute(f'ALTER TABLE agro_observations ADD COLUMN {name} {ddl}')
    field_columns = {
        row['name'] for row in db.execute('PRAGMA table_info(agro_fields)')
    }
    if field_columns and 'project_id' not in field_columns:
        db.execute(
            "ALTER TABLE agro_fields ADD COLUMN project_id TEXT NOT NULL DEFAULT ''"
        )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_agro_observations_field '
        'ON agro_observations(field_id)'
    )
    db.execute(
        'CREATE TABLE IF NOT EXISTS agro_review_history ('
        'id INTEGER PRIMARY KEY AUTOINCREMENT, observation_id TEXT NOT NULL, '
        "decision TEXT NOT NULL, crop TEXT NOT NULL DEFAULT '', "
        "disease TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', "
        "reviewer TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL)"
    )
    db.execute(
        'CREATE INDEX IF NOT EXISTS idx_agro_review_history_obs '
        'ON agro_review_history(observation_id, id DESC)'
    )
    db.execute(
        'INSERT INTO agro_observations_fts (observation_id, crop, disease, sector_id, model) '
        'SELECT id, crop, disease, sector_id, model FROM agro_observations '
        'WHERE id NOT IN (SELECT observation_id FROM agro_observations_fts)'
    )


def _db(db_path: str | Path | None = None) -> sqlite3.Connection:
    db = connect(db_path)
    key = str(Path(db_path).resolve()) if db_path else 'default'
    if key not in _READY:
        with _LOCK:
            if key not in _READY:
                db.executescript(SCHEMA)
                _migrate(db)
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
    field_id: str = '',
    image_path: str = '',
    db_path: str | Path | None = None,
) -> str:
    observation_id = f'obs-{uuid.uuid4().hex[:12]}'
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_observations (id, created_at, sector_id, field_id, crop, '
            'disease, confidence, needs_review, model, source, image_sha256, image_path, '
            'payload_json) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                observation_id,
                datetime.now(UTC).isoformat(timespec='seconds'),
                sector_id,
                field_id,
                crop,
                disease,
                confidence,
                int(needs_review),
                model,
                source,
                image_sha256,
                image_path,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        db.execute(
            'INSERT INTO agro_observations_fts (observation_id, crop, disease, sector_id, model) '
            'VALUES (?, ?, ?, ?, ?)',
            (observation_id, crop, disease, sector_id, model),
        )
        db.commit()
    finally:
        db.close()
    return observation_id


def list_observations(
    limit: int = 50,
    field_id: str | None = None,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        base = (
            'SELECT id, created_at, sector_id, field_id, crop, disease, confidence, '
            'needs_review, model, source, image_sha256, image_path, review_status, '
            'corrected_crop, corrected_disease, reviewer, reviewed_at, review_note '
            'FROM agro_observations '
        )
        if field_id:
            rows = db.execute(
                base + 'WHERE field_id = ? ORDER BY created_at DESC LIMIT ?',
                (field_id, limit),
            ).fetchall()
        else:
            rows = db.execute(
                base + 'ORDER BY created_at DESC LIMIT ?', (limit,)
            ).fetchall()
    finally:
        db.close()
    return [
        {
            'id': row['id'],
            'created_at': row['created_at'],
            'sector_id': row['sector_id'],
            'field_id': row['field_id'],
            'crop': row['crop'],
            'disease': row['disease'],
            'confidence': row['confidence'],
            'needs_review': bool(row['needs_review']),
            'model': row['model'],
            'source': row['source'],
            'image_sha256': row['image_sha256'],
            'image_path': row['image_path'],
            'review_status': row['review_status'],
            'corrected_crop': row['corrected_crop'],
            'corrected_disease': row['corrected_disease'],
            'reviewer': row['reviewer'],
            'reviewed_at': row['reviewed_at'],
            'review_note': row['review_note'],
        }
        for row in rows
    ]


def search_observations(
    query: str,
    limit: int = 20,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    tokens = [token for token in query.replace('"', ' ').split() if token]
    if not tokens:
        return []
    match = ' '.join(f'"{token}"' for token in tokens)
    db = _db(db_path)
    try:
        try:
            rows = db.execute(
                'SELECT o.id, o.created_at, o.sector_id, o.field_id, o.crop, '
                'o.disease, o.confidence, o.needs_review, o.model, o.source, '
                'o.image_sha256, o.image_path, o.review_status, o.corrected_crop, '
                'o.corrected_disease, o.reviewer, o.reviewed_at, o.review_note '
                'FROM agro_observations_fts f '
                'JOIN agro_observations o ON o.id = f.observation_id '
                'WHERE agro_observations_fts MATCH ? '
                'ORDER BY bm25(agro_observations_fts) LIMIT ?',
                (match, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            pattern = f'%{query}%'
            rows = db.execute(
                'SELECT id, created_at, sector_id, field_id, crop, disease, confidence, '
                'needs_review, model, source, image_sha256 FROM agro_observations '
                'WHERE crop LIKE ? OR disease LIKE ? OR sector_id LIKE ? '
                'ORDER BY created_at DESC LIMIT ?',
                (pattern, pattern, pattern, limit),
            ).fetchall()
    finally:
        db.close()
    return [
        {
            'id': row['id'],
            'created_at': row['created_at'],
            'sector_id': row['sector_id'],
            'field_id': row['field_id'],
            'crop': row['crop'],
            'disease': row['disease'],
            'confidence': row['confidence'],
            'needs_review': bool(row['needs_review']),
            'model': row['model'],
            'source': row['source'],
            'image_sha256': row['image_sha256'],
            'image_path': row['image_path'],
            'review_status': row['review_status'],
            'corrected_crop': row['corrected_crop'],
            'corrected_disease': row['corrected_disease'],
            'reviewer': row['reviewer'],
            'reviewed_at': row['reviewed_at'],
            'review_note': row['review_note'],
        }
        for row in rows
    ]


def get_observation(
    observation_id: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT id, created_at, sector_id, field_id, crop, disease, confidence, '
            'needs_review, model, source, image_sha256, image_path, review_status, '
            'corrected_crop, corrected_disease, reviewer, reviewed_at, review_note '
            'FROM agro_observations WHERE id = ?',
            (observation_id,),
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    return dict(row)


def observation_detail(
    observation_id: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT id, created_at, sector_id, field_id, crop, disease, confidence, '
            'needs_review, model, source, image_sha256, image_path, review_status, '
            'corrected_crop, corrected_disease, reviewer, reviewed_at, review_note, '
            'payload_json FROM agro_observations WHERE id = ?',
            (observation_id,),
        ).fetchone()
    finally:
        db.close()
    if row is None:
        return None
    item = dict(row)
    try:
        item['payload'] = json.loads(item.pop('payload_json') or '{}')
    except json.JSONDecodeError:
        item['payload'] = {}
    item['needs_review'] = bool(item['needs_review'])
    item['history'] = observation_history(observation_id, db_path)
    return item


def observation_history(
    observation_id: str, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT id, observation_id, decision, crop, disease, note, reviewer, '
            'created_at FROM agro_review_history WHERE observation_id = ? '
            'ORDER BY id DESC LIMIT 50',
            (observation_id,),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def review_observation(
    observation_id: str,
    decision: str,
    *,
    crop: str = '',
    disease: str = '',
    reviewer: str = '',
    note: str = '',
    db_path: str | Path | None = None,
) -> dict[str, object] | None:
    if decision not in ('confirm', 'correct', 'reject', 'defer', 'needs_survey'):
        raise ValueError('Invalid decision')
    if decision == 'correct' and not (crop.strip() or disease.strip()):
        raise ValueError('Correction needs crop or disease')
    if get_observation(observation_id, db_path) is None:
        return None
    status = {
        'confirm': 'confirmed',
        'correct': 'corrected',
        'reject': 'rejected',
        'defer': 'deferred',
        'needs_survey': 'needs_survey',
    }[decision]
    now = datetime.now(UTC).isoformat(timespec='seconds')
    db = _db(db_path)
    try:
        if decision in ('defer', 'needs_survey'):
            # Keep any earlier correction, only update the workflow state/comment.
            db.execute(
                'UPDATE agro_observations SET review_status = ?, reviewer = ?, '
                'reviewed_at = ?, review_note = ? WHERE id = ?',
                (status, reviewer.strip(), now, note.strip(), observation_id),
            )
        else:
            db.execute(
                'UPDATE agro_observations SET review_status = ?, corrected_crop = ?, '
                'corrected_disease = ?, reviewer = ?, reviewed_at = ?, review_note = ? '
                'WHERE id = ?',
                (
                    status,
                    crop.strip() if decision == 'correct' else '',
                    disease.strip() if decision == 'correct' else '',
                    reviewer.strip(),
                    now,
                    note.strip(),
                    observation_id,
                ),
            )
        db.execute(
            'INSERT INTO agro_review_history '
            '(observation_id, decision, crop, disease, note, reviewer, created_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (
                observation_id,
                decision,
                crop.strip(),
                disease.strip(),
                note.strip(),
                reviewer.strip(),
                now,
            ),
        )
        db.commit()
    finally:
        db.close()
    return get_observation(observation_id, db_path)


def save_service(
    *,
    equipment_id: str,
    kind: str,
    description: str,
    hours: float = 0,
    cost: float = 0,
    performed_at: str = '',
    db_path: str | Path | None = None,
) -> str:
    if kind not in ('maintenance', 'repair', 'inspection'):
        raise ValueError('Invalid service kind')
    if not description.strip():
        raise ValueError('Empty service description')
    if get_equipment(equipment_id, db_path) is None:
        raise ValueError('Equipment not found')
    identifier = f'srv-{uuid.uuid4().hex[:10]}'
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_service (id, equipment_id, kind, description, hours, '
            'cost, performed_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (
                identifier,
                equipment_id,
                kind,
                description.strip(),
                hours,
                cost,
                performed_at or datetime.now(UTC).date().isoformat(),
                datetime.now(UTC).isoformat(timespec='seconds'),
            ),
        )
        db.commit()
    finally:
        db.close()
    return identifier


def list_service(
    equipment_id: str, limit: int = 100, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT id, equipment_id, kind, description, hours, cost, performed_at, '
            'created_at FROM agro_service WHERE equipment_id = ? '
            'ORDER BY performed_at DESC, created_at DESC LIMIT ?',
            (equipment_id, limit),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def list_confirmed_observations(
    limit: int = 200, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT id, created_at, sector_id, field_id, crop, disease, confidence, '
            'needs_review, model, source, image_sha256, image_path, review_status, '
            'corrected_crop, corrected_disease, reviewer, reviewed_at, review_note '
            'FROM agro_observations WHERE review_status IN (?, ?) '
            'ORDER BY reviewed_at DESC LIMIT ?',
            ('confirmed', 'corrected', limit),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def save_field(
    *,
    name: str,
    crop: str,
    season: str,
    area_ha: float,
    soil: str = '',
    notes: str = '',
    field_id: str | None = None,
    project_id: str = '',
    db_path: str | Path | None = None,
) -> str:
    if not name.strip():
        raise ValueError('Empty field name')
    if area_ha <= 0:
        raise ValueError('Field area must be positive')
    identifier = field_id or f'field-{uuid.uuid4().hex[:8]}'
    now = datetime.now(UTC).isoformat(timespec='seconds')
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_fields (field_id, name, crop, season, area_ha, soil, '
            'notes, project_id, created_at, updated_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) '
            'ON CONFLICT(field_id) DO UPDATE SET name = excluded.name, '
            'crop = excluded.crop, season = excluded.season, area_ha = excluded.area_ha, '
            'soil = excluded.soil, notes = excluded.notes, project_id = excluded.project_id, '
            'updated_at = excluded.updated_at',
            (identifier, name.strip(), crop.strip(), season.strip(), area_ha,
             soil.strip(), notes.strip(), project_id.strip(), now, now),
        )
        db.commit()
    finally:
        db.close()
    return identifier


def list_fields(db_path: str | Path | None = None) -> list[dict[str, object]]:
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT field_id, name, crop, season, area_ha, soil, notes, project_id, '
            'created_at, updated_at FROM agro_fields ORDER BY created_at DESC'
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def get_field(
    field_id: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT field_id, name, crop, season, area_ha, soil, notes, project_id, '
            'created_at, updated_at FROM agro_fields WHERE field_id = ?',
            (field_id,),
        ).fetchone()
    finally:
        db.close()
    return dict(row) if row else None


def ensure_demo_field(db_path: str | Path | None = None) -> dict[str, object]:
    fields = list_fields(db_path)
    if fields:
        return fields[0]
    save_field(
        field_id='demo-field',
        name='Демо-поле · 100 секторов',
        crop='смешанные',
        season='2026',
        area_ha=158.57,
        soil='синтетика',
        notes='Демонстрационные данные KARDON Agro. Не является полем клиента.',
        db_path=db_path,
    )
    field = get_field('demo-field', db_path)
    assert field is not None
    return field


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
            'FROM agro_plans ORDER BY created_at DESC, plan_id DESC LIMIT ?',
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


def find_exchange(
    plan_id: str, sha256: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT id, plan_id, created_at, format, sha256, rows, liters, status, message '
            'FROM agro_exchanges WHERE plan_id = ? AND sha256 = ? '
            'ORDER BY created_at DESC LIMIT 1',
            (plan_id, sha256),
        ).fetchone()
    finally:
        db.close()
    return dict(row) if row else None


def save_exchange(
    *,
    plan_id: str,
    fmt: str,
    sha256: str,
    rows: int,
    liters: float,
    status: str = 'ok',
    message: str = '',
    db_path: str | Path | None = None,
) -> str:
    identifier = f'exc-{uuid.uuid4().hex[:10]}'
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_exchanges (id, plan_id, created_at, format, sha256, rows, '
            'liters, status, message) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                identifier,
                plan_id,
                datetime.now(UTC).isoformat(timespec='seconds'),
                fmt,
                sha256,
                rows,
                round(liters, 3),
                status,
                message,
            ),
        )
        db.commit()
    finally:
        db.close()
    return identifier


def list_exchanges(
    limit: int = 20, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT id, plan_id, created_at, format, sha256, rows, liters, status, message '
            'FROM agro_exchanges ORDER BY created_at DESC, id DESC LIMIT ?',
            (limit,),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def save_equipment(
    *,
    name: str,
    kind: str,
    serial: str = '',
    year: int = 0,
    hours: float = 0,
    status: str = 'OK',
    next_service: str = '',
    notes: str = '',
    equipment_id: str | None = None,
    db_path: str | Path | None = None,
) -> str:
    if not name.strip() or not kind.strip():
        raise ValueError('Empty equipment name or kind')
    if status not in ('OK', 'WARN', 'CRITICAL'):
        raise ValueError('Invalid equipment status')
    if not 0 <= year <= 2100:
        raise ValueError('Year out of range')
    if hours < 0:
        raise ValueError('Hours must be non-negative')
    identifier = equipment_id or f'eq-{uuid.uuid4().hex[:8]}'
    now = datetime.now(UTC).isoformat(timespec='seconds')
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_equipment (equipment_id, name, kind, serial, year, hours, '
            'status, next_service, notes, created_at, updated_at) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) '
            'ON CONFLICT(equipment_id) DO UPDATE SET name = excluded.name, '
            'kind = excluded.kind, serial = excluded.serial, year = excluded.year, '
            'hours = excluded.hours, status = excluded.status, '
            'next_service = excluded.next_service, notes = excluded.notes, '
            'updated_at = excluded.updated_at',
            (
                identifier, name.strip(), kind.strip(), serial.strip(), year, hours,
                status, next_service.strip(), notes.strip(), now, now,
            ),
        )
        db.commit()
    finally:
        db.close()
    return identifier


def list_equipment(db_path: str | Path | None = None) -> list[dict[str, object]]:
    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT equipment_id, name, kind, serial, year, hours, status, '
            'next_service, notes, created_at, updated_at FROM agro_equipment '
            'ORDER BY created_at DESC, equipment_id DESC'
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def get_equipment(
    equipment_id: str, db_path: str | Path | None = None
) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT equipment_id, name, kind, serial, year, hours, status, '
            'next_service, notes, created_at, updated_at FROM agro_equipment '
            'WHERE equipment_id = ?',
            (equipment_id,),
        ).fetchone()
    finally:
        db.close()
    return dict(row) if row else None


def _seed_demo_measurements(db_path: str | Path | None = None) -> None:
    if list_measurements('eq-demo-pump', db_path=db_path):
        return
    for days, value in ((6, 68.0), (5, 69.0), (4, 70.0), (3, 69.0), (2, 71.0), (1, 92.0)):
        save_measurement(
            equipment_id='eq-demo-pump',
            metric='temperature',
            value=value,
            recorded_at=(datetime.now(UTC) - timedelta(days=days)).isoformat(timespec='seconds'),
            db_path=db_path,
        )


def ensure_demo_equipment(
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    items = list_equipment(db_path)
    if items:
        _seed_demo_measurements(db_path)
        return items
    save_equipment(
        equipment_id='eq-demo-tractor',
        name='Трактор МТЗ-82',
        kind='трактор',
        serial='MTZ-0082',
        year=2019,
        hours=4200,
        status='OK',
        next_service='2027-03-01',
        notes='Демонстрационная карточка.',
        db_path=db_path,
    )
    save_equipment(
        equipment_id='eq-demo-pump',
        name='Насосная станция №1',
        kind='насос',
        serial='PUMP-114',
        year=2021,
        hours=1800,
        status='WARN',
        next_service='2026-12-20',
        notes='Плановое ТО на этой неделе.',
        db_path=db_path,
    )
    save_equipment(
        equipment_id='eq-demo-sprayer',
        name='Опрыскиватель AGR-200',
        kind='машина',
        serial='AGR-200-07',
        year=2022,
        hours=960,
        status='OK',
        next_service='2027-04-15',
        notes='Демонстрационная карточка.',
        db_path=db_path,
    )
    if not list_measurements('eq-demo-pump', db_path=db_path):
        _seed_demo_measurements(db_path)
    return list_equipment(db_path)


MEASUREMENT_METRICS = {'temperature', 'vibration', 'pressure', 'current'}


def save_measurement(
    *,
    equipment_id: str,
    metric: str,
    value: float,
    recorded_at: str = '',
    db_path: str | Path | None = None,
) -> str:
    if metric not in MEASUREMENT_METRICS:
        raise ValueError(f'Unknown metric: {metric}')
    if not equipment_id.strip():
        raise ValueError('Empty equipment id')
    identifier = f'meas-{uuid.uuid4().hex[:10]}'
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_measurements (id, equipment_id, metric, value, recorded_at) '
            'VALUES (?, ?, ?, ?, ?)',
            (
                identifier,
                equipment_id,
                metric,
                value,
                recorded_at or datetime.now(UTC).isoformat(timespec='seconds'),
            ),
        )
        db.commit()
    finally:
        db.close()
    return identifier


def list_measurements(
    equipment_id: str,
    metric: str | None = None,
    limit: int = 100,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError('limit must be positive')
    db = _db(db_path)
    try:
        if metric:
            rows = db.execute(
                'SELECT id, equipment_id, metric, value, recorded_at FROM agro_measurements '
                'WHERE equipment_id = ? AND metric = ? ORDER BY recorded_at DESC LIMIT ?',
                (equipment_id, metric, limit),
            ).fetchall()
        else:
            rows = db.execute(
                'SELECT id, equipment_id, metric, value, recorded_at FROM agro_measurements '
                'WHERE equipment_id = ? ORDER BY recorded_at DESC LIMIT ?',
                (equipment_id, limit),
            ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def get_setting(
    key: str, default: str = '', db_path: str | Path | None = None
) -> str:
    db = _db(db_path)
    try:
        row = db.execute(
            'SELECT value FROM agro_settings WHERE key = ?', (key,)
        ).fetchone()
    finally:
        db.close()
    return str(row['value']) if row else default


def set_setting(
    key: str, value: str, db_path: str | Path | None = None
) -> None:
    db = _db(db_path)
    try:
        db.execute(
            'INSERT INTO agro_settings (key, value) VALUES (?, ?) '
            'ON CONFLICT(key) DO UPDATE SET value = excluded.value',
            (key, value),
        )
        db.commit()
    finally:
        db.close()


def equipment_anomalies(
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    """Robust modified z-score over the latest measurement per metric.

    Needs at least five points; MAD must be positive. This is a retrospective
    statistical signal, not a diagnosis of a fault.
    """

    db = _db(db_path)
    try:
        rows = db.execute(
            'SELECT equipment_id, metric, value, recorded_at FROM agro_measurements '
            'ORDER BY recorded_at'
        ).fetchall()
    finally:
        db.close()
    groups: dict[tuple[str, str], list[float]] = {}
    for row in rows:
        groups.setdefault((row['equipment_id'], row['metric']), []).append(float(row['value']))
    findings: list[dict[str, object]] = []
    for (equipment_id, metric), values in groups.items():
        if len(values) < 5:
            continue
        baseline = sorted(values[:-1])
        middle = len(baseline) // 2
        median = (
            baseline[middle]
            if len(baseline) % 2
            else (baseline[middle - 1] + baseline[middle]) / 2
        )
        deviations = sorted(abs(value - median) for value in baseline)
        mad = (
            deviations[middle]
            if len(deviations) % 2
            else (deviations[middle - 1] + deviations[middle]) / 2
        )
        if mad <= 0:
            continue
        score = 0.6745 * (values[-1] - median) / mad
        if abs(score) >= 3.5:
            findings.append(
                {
                    'equipment_id': equipment_id,
                    'metric': metric,
                    'value': values[-1],
                    'median': round(median, 3),
                    'score': round(score, 2),
                    'is_anomaly': True,
                }
            )
    return findings
