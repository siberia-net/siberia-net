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

import storage
from schemas import FrameAnalysis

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
CREATE INDEX IF NOT EXISTS idx_series_project ON series(project_id);
CREATE INDEX IF NOT EXISTS idx_items_series ON series_items(series_id);
CREATE INDEX IF NOT EXISTS idx_items_status ON series_items(status);
CREATE INDEX IF NOT EXISTS idx_filters_project ON saved_filters(project_id);
CREATE INDEX IF NOT EXISTS idx_history_review ON review_history(analysis_id, finding_index);
"""

STATUSES = ("pending", "processing", "ready", "error")
DECISIONS = ("confirm", "error", "defer")
BUILTIN_TEMPLATES = (
    (
        "template-object-inspection",
        "Осмотр объекта",
        "Титул, кадры, находки и подпись. Базовый шаблон для передачи заказчику.",
        {"title": "Осмотр объекта", "sections": ["summary", "frames", "findings"], "comparison": False},
    ),
    (
        "template-two-visits",
        "Два выезда",
        "Сравнение двух серий: контекст, пара кадров и находки.",
        {"title": "Сравнение двух выездов", "sections": ["summary", "comparison", "findings"], "comparison": True},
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
    db.commit()
    _seed_templates(db)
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
