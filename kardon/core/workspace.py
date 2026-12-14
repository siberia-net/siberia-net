"""Рабочее пространство: проекты, серии, очередь и ручная проверка.

Отдельные таблицы в той же SQLite-базе, что и архив анализов. Старые
записи архива не меняются; элемент серии лишь ссылается на analysis_id.
"""

from __future__ import annotations

import sqlite3
import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from kardon.core import storage
from kardon.core.schemas import FrameAnalysis

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS series (
    id          TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    captured_at TEXT NOT NULL DEFAULT '',
    mode        TEXT NOT NULL DEFAULT 'objects',
    location    TEXT NOT NULL DEFAULT '',
    source      TEXT NOT NULL DEFAULT '',
    quality_summary TEXT NOT NULL DEFAULT '{}',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS series_items (
    id           TEXT PRIMARY KEY,
    series_id    TEXT NOT NULL REFERENCES series(id) ON DELETE CASCADE,
    analysis_id  TEXT,
    source_name  TEXT NOT NULL,
    source_path  TEXT NOT NULL,
    image_sha256 TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL DEFAULT 'pending',
    error        TEXT NOT NULL DEFAULT '',
    job_id       TEXT NOT NULL DEFAULT '',
    width        INTEGER,
    height       INTEGER,
    taken_at     TEXT NOT NULL DEFAULT '',
    lat          REAL,
    lon          REAL,
    quality_json TEXT NOT NULL DEFAULT '{}',
    phash        TEXT NOT NULL DEFAULT '',
    meta_json    TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS finding_reviews (
    analysis_id   TEXT NOT NULL,
    finding_index INTEGER NOT NULL,
    decision      TEXT NOT NULL,
    note          TEXT NOT NULL DEFAULT '',
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (analysis_id, finding_index)
);
CREATE TABLE IF NOT EXISTS review_history (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id       TEXT NOT NULL,
    finding_index     INTEGER NOT NULL,
    previous_decision TEXT,
    previous_note     TEXT,
    new_decision      TEXT NOT NULL,
    new_note          TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_filters (
    id          TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL,
    name        TEXT NOT NULL,
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS report_templates (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    payload     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS demo_copies (
    copy_key   TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS import_jobs (
    id          TEXT PRIMARY KEY,
    series_id   TEXT NOT NULL,
    mode        TEXT NOT NULL DEFAULT 'objects',
    source      TEXT NOT NULL DEFAULT '',
    status      TEXT NOT NULL DEFAULT 'running',
    control     TEXT NOT NULL DEFAULT 'run',
    total       INTEGER NOT NULL DEFAULT 0,
    done        INTEGER NOT NULL DEFAULT 0,
    failed      INTEGER NOT NULL DEFAULT 0,
    message     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    actor      TEXT NOT NULL DEFAULT '',
    action     TEXT NOT NULL,
    entity     TEXT NOT NULL DEFAULT '',
    payload    TEXT NOT NULL DEFAULT '{}',
    prev_hash  TEXT NOT NULL DEFAULT '',
    hash       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dataset_versions (
    id          TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL,
    name        TEXT NOT NULL,
    format      TEXT NOT NULL,
    count_images INTEGER NOT NULL DEFAULT 0,
    count_findings INTEGER NOT NULL DEFAULT 0,
    path        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS annotations (
    analysis_id TEXT PRIMARY KEY,
    name        TEXT NOT NULL DEFAULT '',
    payload     TEXT NOT NULL,
    width       INTEGER NOT NULL DEFAULT 0,
    height      INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS annotation_versions (
    id          TEXT PRIMARY KEY,
    analysis_id TEXT NOT NULL,
    name        TEXT NOT NULL DEFAULT '',
    payload     TEXT NOT NULL,
    note        TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_series ON import_jobs(series_id);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity);
CREATE INDEX IF NOT EXISTS idx_datasets_project ON dataset_versions(project_id);
CREATE INDEX IF NOT EXISTS idx_series_project ON series(project_id);
CREATE INDEX IF NOT EXISTS idx_items_series ON series_items(series_id);
CREATE INDEX IF NOT EXISTS idx_items_status ON series_items(status);
CREATE INDEX IF NOT EXISTS idx_filters_project ON saved_filters(project_id);
CREATE INDEX IF NOT EXISTS idx_history_review ON review_history(analysis_id, finding_index);
CREATE INDEX IF NOT EXISTS idx_annotation_versions ON annotation_versions(analysis_id, created_at);
"""

STATUSES = ("pending", "processing", "ready", "error")
DECISIONS = ("confirm", "error", "defer")
BUILTIN_TEMPLATES = (
    (
        "template-object-inspection",
        "Осмотр объекта",
        "Титул, кадры, находки и подпись. Базовый шаблон для передачи заказчику.",
        {"title": "Осмотр объекта", "sections": ["summary", "frames", "findings", "passport"], "comparison": False},
    ),
    (
        "template-brief",
        "Краткий отчёт",
        "Один титул, находки и паспорт без полного фотоальбома.",
        {"title": "Краткий отчёт", "sections": ["summary", "findings", "passport"], "comparison": False},
    ),
    (
        "template-full",
        "Полный отчёт",
        "Титул, все кадры, находки, паспорт и решения проверки.",
        {"title": "Полный отчёт", "sections": ["summary", "frames", "findings", "passport"], "comparison": True},
    ),
    (
        "template-expert",
        "Экспертный отчёт",
        "Кадры, паспорт, ограничения, сравнение и полная таблица находок.",
        {"title": "Экспертный отчёт", "sections": ["summary", "comparison", "frames", "findings", "passport"], "comparison": True},
    ),
    (
        "template-two-visits",
        "Два выезда",
        "Сравнение двух серий: контекст, пара кадров и находки.",
        {"title": "Сравнение двух выездов", "sections": ["summary", "comparison", "findings", "passport"], "comparison": True},
    ),
)


def _seed_templates(db: sqlite3.Connection) -> None:
    now = _now()
    for template_id, name, description, payload in BUILTIN_TEMPLATES:
        db.execute(
            "INSERT OR IGNORE INTO report_templates(id, name, description, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (template_id, name, description, json.dumps(payload, ensure_ascii=False), now),
        )
    db.commit()


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _id(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    suffix = __import__("uuid").uuid4().hex[:4].upper()
    return f"{prefix}-{stamp}-{suffix}"


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    db = storage.connect(db_path)
    db.executescript(SCHEMA)
    _migrate_workspace(db)
    db.commit()
    _seed_templates(db)
    return db


def _migrate_workspace(db: sqlite3.Connection) -> None:
    columns = {
        "series": {
            "mode": "TEXT NOT NULL DEFAULT 'objects'",
            "location": "TEXT NOT NULL DEFAULT ''",
            "source": "TEXT NOT NULL DEFAULT ''",
            "quality_summary": "TEXT NOT NULL DEFAULT '{}'",
        },
        "series_items": {
            "job_id": "TEXT NOT NULL DEFAULT ''",
            "width": "INTEGER",
            "height": "INTEGER",
            "taken_at": "TEXT NOT NULL DEFAULT ''",
            "lat": "REAL",
            "lon": "REAL",
            "quality_json": "TEXT NOT NULL DEFAULT '{}'",
            "phash": "TEXT NOT NULL DEFAULT ''",
            "meta_json": "TEXT NOT NULL DEFAULT '{}'",
        },
    }
    for table, additions in columns.items():
        existing = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        for name, ddl in additions.items():
            if name not in existing:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    db.execute("CREATE INDEX IF NOT EXISTS idx_items_job ON series_items(job_id)")


def _clean_name(value: str, fallback: str) -> str:
    name = " ".join((value or "").split())
    if not name:
        name = fallback
    return name[:120]


def create_project(name: str, description: str = "", db_path=None) -> dict:
    db = connect(db_path)
    try:
        project_id = _id("PRJ")
        now = _now()
        db.execute(
            "INSERT INTO projects(id, name, description, created_at) VALUES (?, ?, ?, ?)",
            (project_id, _clean_name(name, "Новый проект"), (description or "")[:600], now),
        )
        db.commit()
    finally:
        db.close()
    return get_project(project_id, db_path=db_path)


def _stats(db: sqlite3.Connection, project_id: str) -> dict:
    row = db.execute(
        """
        SELECT
            COUNT(i.id) AS photos,
            SUM(CASE WHEN i.status = 'ready' THEN 1 ELSE 0 END) AS ready,
            SUM(CASE WHEN i.status IN ('pending', 'processing') THEN 1 ELSE 0 END) AS waiting,
            SUM(CASE WHEN i.status = 'error' THEN 1 ELSE 0 END) AS errors,
            COALESCE(SUM(a.detections_count), 0) AS findings
        FROM series s
        LEFT JOIN series_items i ON i.series_id = s.id
        LEFT JOIN analyses a ON a.id = i.analysis_id
        WHERE s.project_id = ?
        """,
        (project_id,),
    ).fetchone()
    reviewed = db.execute(
        """
        SELECT COUNT(*) FROM finding_reviews r
        JOIN series_items i ON i.analysis_id = r.analysis_id
        JOIN series s ON s.id = i.series_id
        WHERE s.project_id = ?
        """,
        (project_id,),
    ).fetchone()[0]
    findings = int(row["findings"] or 0)
    return {
        "photos": int(row["photos"] or 0),
        "ready": int(row["ready"] or 0),
        "waiting": int(row["waiting"] or 0),
        "errors": int(row["errors"] or 0),
        "findings": findings,
        "reviewed": int(reviewed),
        "pending_review": max(0, findings - int(reviewed)),
    }


def list_projects(db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
        projects = []
        for row in rows:
            project = dict(row)
            project["stats"] = _stats(db, project["id"])
            project["series_count"] = db.execute(
                "SELECT COUNT(*) FROM series WHERE project_id = ?", (project["id"],)
            ).fetchone()[0]
            projects.append(project)
        return projects
    finally:
        db.close()


def get_project(project_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            return None
        project = dict(row)
        project["stats"] = _stats(db, project_id)
        project["series"] = [_series_row(db, r) for r in db.execute(
            "SELECT * FROM series WHERE project_id = ? ORDER BY captured_at DESC, created_at DESC",
            (project_id,),
        )]
        return project
    finally:
        db.close()


def create_series(
    project_id: str,
    name: str,
    captured_at: str = "",
    mode: str = "objects",
    location: str = "",
    source: str = "",
    db_path=None,
) -> dict:
    db = connect(db_path)
    try:
        if db.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise ValueError("Проект не найден.")
        series_id = _id("SER")
        db.execute(
            "INSERT INTO series(id, project_id, name, captured_at, mode, location, source, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                series_id,
                project_id,
                _clean_name(name, "Новая серия"),
                (captured_at or "")[:40],
                mode if mode in ("objects", "fire", "vegetation") else "objects",
                (location or "")[:160],
                (source or "")[:160],
                _now(),
            ),
        )
        db.commit()
        row = db.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
        return _series_row(db, row)
    finally:
        db.close()


def _series_row(db: sqlite3.Connection, row: sqlite3.Row) -> dict:
    count = db.execute(
        "SELECT COUNT(*), SUM(status = 'ready'), SUM(status IN ('pending','processing')), "
        "SUM(status = 'error') FROM series_items WHERE series_id = ?",
        (row["id"],),
    ).fetchone()
    return {
        **dict(row),
        "photos": int(count[0] or 0),
        "ready": int(count[1] or 0),
        "waiting": int(count[2] or 0),
        "errors": int(count[3] or 0),
    }


def get_series(series_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
        if row is None:
            return None
        series = _series_row(db, row)
        series["items"] = [dict(r) for r in db.execute(
            "SELECT * FROM series_items WHERE series_id = ? ORDER BY created_at, rowid",
            (series_id,),
        )]
        return series
    finally:
        db.close()


def get_item(item_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM series_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row) if row else None
    finally:
        db.close()


def add_pending(
    series_id: str,
    source_name: str,
    source_path: str,
    image_sha256: str = "",
    job_id: str = "",
    meta: dict | None = None,
    db_path=None,
) -> dict:
    """Добавляет файл в серию. Повторный sha в этой серии не дублируется."""
    db = connect(db_path)
    try:
        if db.execute("SELECT 1 FROM series WHERE id = ?", (series_id,)).fetchone() is None:
            raise ValueError("Серия не найдена.")
        if image_sha256:
            existing = db.execute(
                "SELECT * FROM series_items WHERE series_id = ? AND image_sha256 = ?",
                (series_id, image_sha256),
            ).fetchone()
            if existing is not None:
                return dict(existing)
        poster = meta or {}
        item_id = _id("ITM")
        now = _now()
        db.execute(
            "INSERT INTO series_items(id, series_id, source_name, source_path, image_sha256, "
            "status, job_id, width, height, taken_at, lat, lon, quality_json, phash, meta_json, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item_id,
                series_id,
                source_name[:200],
                source_path,
                image_sha256,
                job_id,
                poster.get("width"),
                poster.get("height"),
                str(poster.get("taken_at") or "")[:40],
                poster.get("lat"),
                poster.get("lon"),
                json.dumps(poster.get("quality") or {}, ensure_ascii=False),
                str(poster.get("phash") or ""),
                json.dumps(poster.get("meta") or {}, ensure_ascii=False),
                now,
                now,
            ),
        )
        db.commit()
        row = db.execute("SELECT * FROM series_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row)
    finally:
        db.close()


def mark_processing(item_id: str, db_path=None) -> None:
    _update_item(item_id, "processing", None, "", db_path)


def mark_ready(item_id: str, analysis_id: str, db_path=None) -> None:
    _update_item(item_id, "ready", analysis_id, "", db_path)


def mark_error(item_id: str, error: str, db_path=None) -> None:
    _update_item(item_id, "error", None, error[:500], db_path)


def _update_item(item_id: str, status: str, analysis_id: str | None, error: str, db_path=None) -> None:
    db = connect(db_path)
    try:
        db.execute(
            "UPDATE series_items SET status = ?, analysis_id = COALESCE(?, analysis_id), "
            "error = ?, updated_at = ? WHERE id = ?",
            (status, analysis_id, error, _now(), item_id),
        )
        db.commit()
    finally:
        db.close()


def queue(project_id: str | None = None, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        sql = (
            "SELECT i.*, s.name AS series_name, s.project_id, p.name AS project_name "
            "FROM series_items i JOIN series s ON s.id = i.series_id "
            "JOIN projects p ON p.id = s.project_id"
        )
        args: tuple = ()
        if project_id:
            sql += " WHERE s.project_id = ?"
            args = (project_id,)
        sql += " ORDER BY i.updated_at DESC LIMIT 200"
        return [dict(r) for r in db.execute(sql, args)]
    finally:
        db.close()


def set_review(analysis_id: str, finding_index: int, decision: str, note: str = "", db_path=None) -> dict:
    if decision not in DECISIONS:
        raise ValueError("Неизвестное решение проверки.")
    if finding_index < 0:
        raise ValueError("Индекс находки должен быть неотрицательным.")
    db = connect(db_path)
    try:
        now = _now()
        previous = db.execute(
            "SELECT decision, note FROM finding_reviews WHERE analysis_id = ? AND finding_index = ?",
            (analysis_id, finding_index),
        ).fetchone()
        db.execute(
            "INSERT INTO review_history(analysis_id, finding_index, previous_decision, previous_note, "
            "new_decision, new_note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                analysis_id,
                finding_index,
                previous["decision"] if previous else None,
                previous["note"] if previous else None,
                decision,
                (note or "")[:300],
                now,
            ),
        )
        db.execute(
            "INSERT INTO finding_reviews(analysis_id, finding_index, decision, note, updated_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(analysis_id, finding_index) DO UPDATE SET "
            "decision = excluded.decision, note = excluded.note, updated_at = excluded.updated_at",
            (analysis_id, finding_index, decision, (note or "")[:300], now),
        )
        db.commit()
        return {"analysis_id": analysis_id, "finding_index": finding_index,
                "decision": decision, "note": (note or "")[:300], "updated_at": now,
                "can_undo": True}
    finally:
        db.close()


def undo_review(analysis_id: str, finding_index: int, db_path=None) -> dict | None:
    """Отменяет последнее решение по находке, возвращая предыдущее состояние."""
    db = connect(db_path)
    try:
        row = db.execute(
            "SELECT * FROM review_history WHERE analysis_id = ? AND finding_index = ? "
            "ORDER BY id DESC LIMIT 1",
            (analysis_id, finding_index),
        ).fetchone()
        if row is None:
            return None
        if row["previous_decision"] is None:
            db.execute(
                "DELETE FROM finding_reviews WHERE analysis_id = ? AND finding_index = ?",
                (analysis_id, finding_index),
            )
            review = None
        else:
            db.execute(
                "INSERT INTO finding_reviews(analysis_id, finding_index, decision, note, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(analysis_id, finding_index) DO UPDATE SET "
                "decision = excluded.decision, note = excluded.note, updated_at = excluded.updated_at",
                (analysis_id, finding_index, row["previous_decision"], row["previous_note"], _now()),
            )
            review = {
                "analysis_id": analysis_id,
                "finding_index": finding_index,
                "decision": row["previous_decision"],
                "note": row["previous_note"],
                "updated_at": _now(),
            }
        db.execute("DELETE FROM review_history WHERE id = ?", (row["id"],))
        db.commit()
        return {"restored": review, "history_left": db.execute(
            "SELECT COUNT(*) FROM review_history WHERE analysis_id = ? AND finding_index = ?",
            (analysis_id, finding_index),
        ).fetchone()[0]}
    finally:
        db.close()


def save_filter(project_id: str, name: str, payload: dict, db_path=None) -> dict:
    db = connect(db_path)
    try:
        filter_id = _id("FLT")
        db.execute(
            "INSERT INTO saved_filters(id, project_id, name, payload, created_at) VALUES (?, ?, ?, ?, ?)",
            (filter_id, project_id, _clean_name(name, "Фильтр"), json.dumps(payload, ensure_ascii=False), _now()),
        )
        db.commit()
        return {"id": filter_id, "project_id": project_id, "name": name,
                "payload": payload, "created_at": _now()}
    finally:
        db.close()


def list_filters(project_id: str, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM saved_filters WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]
    finally:
        db.close()


def delete_filter(filter_id: str, db_path=None) -> bool:
    db = connect(db_path)
    try:
        changed = db.execute("DELETE FROM saved_filters WHERE id = ?", (filter_id,)).rowcount
        db.commit()
        return bool(changed)
    finally:
        db.close()


def list_report_templates(db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute("SELECT * FROM report_templates ORDER BY created_at, name").fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"])} for row in rows]
    finally:
        db.close()


def get_report_template(template_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM report_templates WHERE id = ?", (template_id,)).fetchone()
        return {**dict(row), "payload": json.loads(row["payload"])} if row else None
    finally:
        db.close()


def get_setting(key: str, default: str = "", db_path=None) -> str:
    db = connect(db_path)
    try:
        row = db.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default
    finally:
        db.close()


def set_setting(key: str, value: str, db_path=None) -> str:
    db = connect(db_path)
    try:
        db.execute(
            "INSERT INTO app_settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
        db.commit()
        return value
    finally:
        db.close()


def _annotation_row(row: sqlite3.Row | None) -> dict | None:
    if row is None:
        return None
    try:
        payload = json.loads(row["payload"])
    except (TypeError, ValueError):
        payload = {"version": 1, "width": 0, "height": 0, "shapes": []}
    return {
        "analysis_id": row["analysis_id"],
        "name": row["name"],
        "width": row["width"],
        "height": row["height"],
        "payload": payload,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_annotation(analysis_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        return _annotation_row(
            db.execute("SELECT * FROM annotations WHERE analysis_id = ?", (analysis_id,)).fetchone()
        )
    finally:
        db.close()


def save_annotation(
    analysis_id: str,
    payload: dict,
    *,
    name: str = "",
    note: str = "",
    db_path=None,
) -> dict:
    """Сохранить текущую ручную разметку и неизменяемую версию для истории."""
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if len(encoded.encode("utf-8")) > 768 * 1024:
        raise ValueError("Разметка слишком большая. Уменьшите число пометок.")
    shapes = payload.get("shapes") if isinstance(payload, dict) else None
    if not isinstance(shapes, list) or len(shapes) > 600:
        raise ValueError("Некорректный список пометок.")
    now = _now()
    db = connect(db_path)
    try:
        existing = db.execute(
            "SELECT created_at FROM annotations WHERE analysis_id = ?", (analysis_id,)
        ).fetchone()
        db.execute(
            "INSERT INTO annotations(analysis_id, name, payload, width, height, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(analysis_id) DO UPDATE SET name = excluded.name, payload = excluded.payload, "
            "width = excluded.width, height = excluded.height, updated_at = excluded.updated_at",
            (
                analysis_id,
                (name or "")[:160],
                encoded,
                int(payload.get("width") or 0),
                int(payload.get("height") or 0),
                existing["created_at"] if existing else now,
                now,
            ),
        )
        version_id = _id("ANN")
        db.execute(
            "INSERT INTO annotation_versions(id, analysis_id, name, payload, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (version_id, analysis_id, (name or "")[:160], encoded, (note or "")[:300], now),
        )
        db.commit()
    finally:
        db.close()
    result = get_annotation(analysis_id, db_path=db_path) or {}
    result["version_id"] = version_id
    return result


def list_annotation_versions(analysis_id: str, *, limit: int = 40, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT id, analysis_id, name, payload, note, created_at FROM annotation_versions "
            "WHERE analysis_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (analysis_id, max(1, min(int(limit), 200))),
        ).fetchall()
        result = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError):
                payload = {}
            shapes = payload.get("shapes") if isinstance(payload, dict) else []
            texts = [
                str(shape.get("text", "")).strip()
                for shape in (shapes or [])
                if isinstance(shape, dict) and shape.get("type") == "text" and str(shape.get("text", "")).strip()
            ]
            result.append(
                {
                    "id": row["id"],
                    "analysis_id": row["analysis_id"],
                    "name": row["name"],
                    "note": row["note"],
                    "created_at": row["created_at"],
                    "shapes": len(shapes or []),
                    "texts": texts[:80],
                }
            )
        return result
    finally:
        db.close()


def get_annotation_version(version_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute(
            "SELECT * FROM annotation_versions WHERE id = ?", (version_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "analysis_id": row["analysis_id"],
            "name": row["name"],
            "note": row["note"],
            "created_at": row["created_at"],
            "payload": json.loads(row["payload"]),
        }
    finally:
        db.close()


def restore_annotation_version(version_id: str, db_path=None) -> dict:
    version = get_annotation_version(version_id, db_path=db_path)
    if version is None:
        raise ValueError("Версия разметки не найдена.")
    result = save_annotation(
        version["analysis_id"],
        version["payload"],
        name=version["name"],
        note=f"Восстановлена версия {version_id}",
        db_path=db_path,
    )
    audit_append(
        "annotation_restore",
        f"analysis:{version['analysis_id']}",
        {"version_id": version_id},
        db_path=db_path,
    )
    return result


def get_demo_copy(copy_key: str, db_path=None) -> str | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT project_id FROM demo_copies WHERE copy_key = ?", (copy_key,)).fetchone()
        return row["project_id"] if row else None
    finally:
        db.close()


def set_demo_copy(copy_key: str, project_id: str, db_path=None) -> None:
    db = connect(db_path)
    try:
        db.execute(
            "INSERT INTO demo_copies(copy_key, project_id, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(copy_key) DO UPDATE SET project_id = excluded.project_id",
            (copy_key, project_id, _now()),
        )
        db.commit()
    finally:
        db.close()


def _clone_analysis(analysis_id: str, db_path=None) -> str | None:
    """Создаёт независимую копию анализа: свой id, файл и решения проверки."""
    item = storage.get(analysis_id, db_path=db_path)
    if item is None:
        return None
    source = Path(item.image_path)
    if not source.exists():
        return None
    suffix = source.suffix.lower() or ".jpg"
    uploads = ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    target = uploads / f"copy-{uuid.uuid4().hex}{suffix}"
    shutil.copyfile(source, target)
    data = item.to_dict()
    data["analysis_id"] = _id("CPY")
    data["created_at"] = _now()
    data["source_id"] = f"Рабочая копия · {item.source_id}"
    data["image_path"] = str(target)
    data["annotation_path"] = None
    data["origin"] = item.origin
    data["warnings"] = list(item.warnings) + [
        "Рабочая копия демонстрационного проекта: решения проверки не меняют общий пример."
    ]
    cloned = FrameAnalysis.from_dict(data)
    storage.save(cloned, db_path=db_path)
    return cloned.analysis_id


def copy_project(project_id: str, name: str, db_path=None) -> dict:
    """Копия проекта с сериями, кадрами и отдельными копиями анализов."""
    probe = connect(db_path)
    try:
        source_rows = probe.execute(
            "SELECT DISTINCT i.analysis_id FROM series_items i "
            "JOIN series s ON s.id = i.series_id WHERE s.project_id = ?",
            (project_id,),
        ).fetchall()
    finally:
        probe.close()
    clones = {
        row["analysis_id"]: _clone_analysis(row["analysis_id"], db_path=db_path)
        for row in source_rows
        if row["analysis_id"]
    }
    db = connect(db_path)
    try:
        source = db.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if source is None:
            raise ValueError("Проект не найден.")
        new_id = _id("PRJ")
        now = _now()
        db.execute(
            "INSERT INTO projects(id, name, description, created_at) VALUES (?, ?, ?, ?)",
            (new_id, _clean_name(name, "Копия проекта"), source["description"], now),
        )
        for series in db.execute("SELECT * FROM series WHERE project_id = ?", (project_id,)):
            new_series = _id("SER")
            db.execute(
                "INSERT INTO series(id, project_id, name, captured_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (new_series, new_id, series["name"], series["captured_at"], now),
            )
            for item in db.execute("SELECT * FROM series_items WHERE series_id = ?", (series["id"],)):
                old_analysis = item["analysis_id"]
                new_analysis = clones.get(old_analysis) if old_analysis else None
                new_item = _id("ITM")
                db.execute(
                    "INSERT INTO series_items(id, series_id, analysis_id, source_name, source_path, "
                    "image_sha256, status, error, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (new_item, new_series, new_analysis or old_analysis, item["source_name"],
                     item["source_path"], item["image_sha256"], item["status"], item["error"],
                     now, now),
                )
                if new_analysis:
                    for review in db.execute(
                        "SELECT * FROM finding_reviews WHERE analysis_id = ?", (old_analysis,)
                    ):
                        db.execute(
                            "INSERT INTO finding_reviews(analysis_id, finding_index, decision, note, updated_at) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (new_analysis, review["finding_index"], review["decision"],
                             review["note"], review["updated_at"]),
                        )
                        db.execute(
                            "INSERT INTO review_history(analysis_id, finding_index, previous_decision, "
                            "previous_note, new_decision, new_note, created_at) "
                            "VALUES (?, ?, NULL, NULL, ?, ?, ?)",
                            (new_analysis, review["finding_index"], review["decision"],
                             review["note"], now),
                        )
        db.commit()
        return get_project(new_id, db_path=db_path)
    finally:
        db.close()


def reviews(analysis_id: str, db_path=None) -> dict[str, dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM finding_reviews WHERE analysis_id = ? ORDER BY finding_index",
            (analysis_id,),
        ).fetchall()
        return {str(r["finding_index"]): dict(r) for r in rows}
    finally:
        db.close()


def reviews_many(
    analysis_ids: list[str] | tuple[str, ...],
    db_path=None,
) -> dict[str, dict[str, dict]]:
    """Решения проверки для набора кадров одним соединением."""
    ids = list(dict.fromkeys(str(value) for value in analysis_ids if value))
    if not ids:
        return {}
    result: dict[str, dict[str, dict]] = {analysis_id: {} for analysis_id in ids}
    db = connect(db_path)
    try:
        for start in range(0, len(ids), 800):
            chunk = ids[start : start + 800]
            placeholders = ",".join("?" for _ in chunk)
            rows = db.execute(
                f"SELECT * FROM finding_reviews WHERE analysis_id IN ({placeholders}) "
                "ORDER BY analysis_id, finding_index",
                chunk,
            ).fetchall()
            for row in rows:
                result.setdefault(row["analysis_id"], {})[str(row["finding_index"])] = dict(row)
        return result
    finally:
        db.close()

# --- import jobs ---------------------------------------------------------


def create_job(series_id: str, mode: str, source: str, total: int, db_path=None) -> dict:
    db = connect(db_path)
    try:
        job_id = _id("IMP")
        now = _now()
        db.execute(
            "INSERT INTO import_jobs(id, series_id, mode, source, status, control, total, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, 'preparing', 'pause', ?, ?, ?)",
            (job_id, series_id, mode, source[:200], int(total), now, now),
        )
        db.commit()
        return dict(db.execute("SELECT * FROM import_jobs WHERE id = ?", (job_id,)).fetchone())
    finally:
        db.close()


def get_job(job_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM import_jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None
    finally:
        db.close()


def list_jobs(series_id: str | None = None, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        if series_id:
            rows = db.execute(
                "SELECT * FROM import_jobs WHERE series_id = ? ORDER BY created_at DESC LIMIT 50",
                (series_id,),
            ).fetchall()
        else:
            rows = db.execute("SELECT * FROM import_jobs ORDER BY created_at DESC LIMIT 50").fetchall()
        return [dict(row) for row in rows]
    finally:
        db.close()


def set_job_control(job_id: str, control: str, db_path=None) -> dict | None:
    if control not in ("run", "pause", "cancel"):
        raise ValueError("Неизвестное управление очередью.")
    db = connect(db_path)
    try:
        status = "running" if control == "run" else ("paused" if control == "pause" else "cancelled")
        db.execute(
            "UPDATE import_jobs SET control = ?, status = ?, updated_at = ? WHERE id = ?",
            (control, status, _now(), job_id),
        )
        if control == "cancel":
            db.execute(
                "UPDATE series_items SET status = 'error', error = 'Отменено', updated_at = ? "
                "WHERE job_id = ? AND status = 'pending'",
                (_now(), job_id),
            )
        db.commit()
        row = db.execute("SELECT * FROM import_jobs WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None
    finally:
        db.close()


def claim_next(job_id: str, db_path=None) -> dict | None:
    db = connect(db_path)
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM series_items WHERE job_id = ? AND status = 'pending' "
            "ORDER BY created_at, rowid LIMIT 1",
            (job_id,),
        ).fetchone()
        if row is None:
            db.commit()
            return None
        db.execute(
            "UPDATE series_items SET status = 'processing', updated_at = ? WHERE id = ?",
            (_now(), row["id"]),
        )
        db.commit()
        item = dict(row)
        item["status"] = "processing"
        return item
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def job_counts(job_id: str, db_path=None) -> dict:
    db = connect(db_path)
    try:
        row = db.execute(
            "SELECT SUM(status = 'ready') AS ready, SUM(status = 'error') AS failed, "
            "SUM(status IN ('pending','processing')) AS waiting, COUNT(*) AS total "
            "FROM series_items WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        data = dict(row or {})
        return {key: int(value or 0) for key, value in data.items()}
    finally:
        db.close()


def finish_job(job_id: str, message: str = "", db_path=None) -> None:
    db = connect(db_path)
    try:
        counts = job_counts(job_id, db_path)
        status = "cancelled" if db.execute(
            "SELECT control FROM import_jobs WHERE id = ?", (job_id,)
        ).fetchone()[0] == "cancel" else (
            "done" if counts.get("waiting", 0) == 0 else "running"
        )
        db.execute(
            "UPDATE import_jobs SET status = ?, done = ?, failed = ?, message = ?, updated_at = ? "
            "WHERE id = ?",
            (status, counts.get("ready", 0), counts.get("failed", 0), message[:300], _now(), job_id),
        )
        db.commit()
    finally:
        db.close()


def recover_jobs(db_path=None) -> int:
    db = connect(db_path)
    try:
        db.execute(
            "UPDATE series_items SET status = 'pending', updated_at = ? "
            "WHERE status = 'processing'",
            (_now(),),
        )
        db.execute(
            "UPDATE import_jobs SET status = 'running', control = 'run', updated_at = ? "
            "WHERE status IN ('running','paused')",
            (_now(),),
        )
        db.commit()
        return int(db.execute("SELECT COUNT(*) FROM import_jobs WHERE status = 'running'").fetchone()[0])
    finally:
        db.close()


def update_item_meta(item_id: str, meta: dict, db_path=None) -> None:
    db = connect(db_path)
    try:
        db.execute(
            "UPDATE series_items SET width = COALESCE(?, width), height = COALESCE(?, height), "
            "taken_at = COALESCE(?, taken_at), lat = COALESCE(?, lat), lon = COALESCE(?, lon), "
            "quality_json = COALESCE(?, quality_json), phash = COALESCE(?, phash), "
            "meta_json = COALESCE(?, meta_json), updated_at = ? WHERE id = ?",
            (
                meta.get("width"),
                meta.get("height"),
                meta.get("taken_at"),
                meta.get("lat"),
                meta.get("lon"),
                json.dumps(meta["quality"], ensure_ascii=False) if meta.get("quality") else None,
                meta.get("phash"),
                json.dumps(meta["meta"], ensure_ascii=False) if meta.get("meta") else None,
                _now(),
                item_id,
            ),
        )
        db.commit()
    finally:
        db.close()


def series_items(series_id: str, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM series_items WHERE series_id = ? ORDER BY created_at, rowid",
            (series_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        db.close()


# --- evidence / audit ----------------------------------------------------


def audit_append(action: str, entity: str, payload: dict | None = None, actor: str = "local", db_path=None) -> dict:
    import hashlib

    db = connect(db_path)
    try:
        previous = db.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = previous["hash"] if previous else ""
        created = _now()
        body = json.dumps(payload or {}, ensure_ascii=False, sort_keys=True)
        digest = hashlib.sha256(
            f"{prev_hash}|{created}|{actor}|{action}|{entity}|{body}".encode("utf-8")
        ).hexdigest()
        db.execute(
            "INSERT INTO audit_log(created_at, actor, action, entity, payload, prev_hash, hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (created, actor[:80], action[:80], entity[:200], body, prev_hash, digest),
        )
        db.commit()
        return {"created_at": created, "actor": actor, "action": action, "entity": entity,
                "payload": payload or {}, "prev_hash": prev_hash, "hash": digest}
    finally:
        db.close()


def audit_list(entity: str | None = None, limit: int = 200, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        if entity:
            rows = db.execute(
                "SELECT * FROM audit_log WHERE entity = ? ORDER BY id DESC LIMIT ?",
                (entity, max(1, min(int(limit), 1000))),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                (max(1, min(int(limit), 1000)),),
            ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(item.get("payload") or "{}")
            items.append(item)
        return items
    finally:
        db.close()


def audit_verify(db_path=None) -> dict:
    import hashlib

    db = connect(db_path)
    try:
        rows = db.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
        prev = ""
        for row in rows:
            body = row["payload"] or "{}"
            expected = hashlib.sha256(
                f"{prev}|{row['created_at']}|{row['actor']}|{row['action']}|{row['entity']}|{body}".encode("utf-8")
            ).hexdigest()
            if row["prev_hash"] != prev or row["hash"] != expected:
                return {"ok": False, "broken_at": row["id"], "entries": len(rows)}
            prev = row["hash"]
        return {"ok": True, "entries": len(rows), "tail": prev}
    finally:
        db.close()


# --- datasets ------------------------------------------------------------


def create_dataset_version(project_id: str, name: str, fmt: str, images: int, findings: int,
                           path: str = "", db_path=None) -> dict:
    db = connect(db_path)
    try:
        version_id = _id("DS")
        db.execute(
            "INSERT INTO dataset_versions(id, project_id, name, format, count_images, "
            "count_findings, path, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (version_id, project_id, name[:120], fmt, int(images), int(findings), path, _now()),
        )
        db.commit()
        return dict(db.execute("SELECT * FROM dataset_versions WHERE id = ?", (version_id,)).fetchone())
    finally:
        db.close()


def list_dataset_versions(project_id: str, db_path=None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM dataset_versions WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        db.close()

def assign_items_job(item_ids: list[str], job_id: str, db_path=None) -> int:
    if not item_ids:
        return 0
    db = connect(db_path)
    try:
        updated = 0
        for item_id in item_ids:
            cursor = db.execute(
                "UPDATE series_items SET job_id = ?, status = 'pending', error = '', updated_at = ? "
                "WHERE id = ? AND status IN ('pending','error')",
                (job_id, _now(), item_id),
            )
            updated += cursor.rowcount
        db.commit()
        return updated
    finally:
        db.close()

def set_job_message(job_id: str, message: str, db_path=None) -> None:
    db = connect(db_path)
    try:
        db.execute(
            "UPDATE import_jobs SET message = ?, updated_at = ? WHERE id = ?",
            (message[:300], _now(), job_id),
        )
        db.commit()
    finally:
        db.close()


def append_job_message(job_id: str, message: str, db_path=None) -> None:
    set_job_message(job_id, message, db_path=db_path)

def set_series_location(series_id: str, lat: float | None, lon: float | None, location: str = "", force: bool = False, db_path=None) -> dict:
    db = connect(db_path)
    try:
        db.execute(
            "UPDATE series SET location = ? WHERE id = ?",
            ((location or "")[:160], series_id),
        )
        if lat is not None and lon is not None:
            if force:
                db.execute(
                    "UPDATE series_items SET lat = ?, lon = ?, updated_at = ? WHERE series_id = ?",
                    (float(lat), float(lon), _now(), series_id),
                )
            else:
                db.execute(
                    "UPDATE series_items SET lat = COALESCE(lat, ?), lon = COALESCE(lon, ?), updated_at = ? "
                    "WHERE series_id = ?",
                    (float(lat), float(lon), _now(), series_id),
                )
        db.commit()
        row = db.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
        return _series_row(db, row) if row else {}
    finally:
        db.close()

def save_report_template(name: str, description: str, payload: dict, template_id: str = "", db_path=None) -> dict:
    db = connect(db_path)
    try:
        tid = template_id or _id("TPL")
        db.execute(
            "INSERT OR REPLACE INTO report_templates(id, name, description, payload, created_at) "
            "VALUES (?, ?, ?, ?, COALESCE((SELECT created_at FROM report_templates WHERE id = ?), ?))",
            (tid, name[:120], description[:300], json.dumps(payload, ensure_ascii=False), tid, _now()),
        )
        db.commit()
        row = db.execute("SELECT * FROM report_templates WHERE id = ?", (tid,)).fetchone()
        item = dict(row)
        item["payload"] = json.loads(item["payload"])
        return item
    finally:
        db.close()


def delete_report_template(template_id: str, db_path=None) -> bool:
    db = connect(db_path)
    try:
        cursor = db.execute("DELETE FROM report_templates WHERE id = ?", (template_id,))
        db.commit()
        return cursor.rowcount > 0
    finally:
        db.close()
