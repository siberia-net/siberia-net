"""Рабочее пространство: проекты, серии, очередь и ручная проверка.

Отдельные таблицы в той же SQLite-базе, что и архив анализов. Старые
записи архива не меняются; элемент серии лишь ссылается на analysis_id.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import storage

ROOT = Path(__file__).resolve().parents[1]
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
CREATE INDEX IF NOT EXISTS idx_series_project ON series(project_id);
CREATE INDEX IF NOT EXISTS idx_items_series ON series_items(series_id);
CREATE INDEX IF NOT EXISTS idx_items_status ON series_items(status);
"""

STATUSES = ("pending", "processing", "ready", "error")
DECISIONS = ("confirm", "error", "defer")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _id(prefix: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    suffix = __import__("uuid").uuid4().hex[:4].upper()
    return f"{prefix}-{stamp}-{suffix}"


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    db = storage.connect(db_path)
    db.executescript(SCHEMA)
    db.commit()
    return db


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


def create_series(project_id: str, name: str, captured_at: str = "", db_path=None) -> dict:
    db = connect(db_path)
    try:
        if db.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise ValueError("Проект не найден.")
        series_id = _id("SER")
        db.execute(
            "INSERT INTO series(id, project_id, name, captured_at, created_at) VALUES (?, ?, ?, ?, ?)",
            (series_id, project_id, _clean_name(name, "Новая серия"), (captured_at or "")[:40], _now()),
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
            "SELECT * FROM series_items WHERE series_id = ? ORDER BY created_at, id",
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
        item_id = _id("ITM")
        now = _now()
        db.execute(
            "INSERT INTO series_items(id, series_id, source_name, source_path, image_sha256, "
            "status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
            (item_id, series_id, source_name[:200], source_path, image_sha256, now, now),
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
        db.execute(
            "INSERT INTO finding_reviews(analysis_id, finding_index, decision, note, updated_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT(analysis_id, finding_index) DO UPDATE SET "
            "decision = excluded.decision, note = excluded.note, updated_at = excluded.updated_at",
            (analysis_id, finding_index, decision, (note or "")[:300], now),
        )
        db.commit()
        return {"analysis_id": analysis_id, "finding_index": finding_index,
                "decision": decision, "note": note[:300], "updated_at": now}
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
