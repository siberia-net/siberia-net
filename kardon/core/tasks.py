"""Field follow-up tasks created from reviews or by the agronomist.

Small SQLite domain on the shared KARDON database. A task is a human action
("check the field", "request a re-survey"), not a model output.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from kardon.core.storage import connect

TaskStatus = Literal["open", "done"]
TaskKind = Literal["review", "survey", "treatment", "other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS field_tasks (
  id TEXT PRIMARY KEY,
  field_id TEXT NOT NULL DEFAULT '',
  project_id TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  kind TEXT NOT NULL DEFAULT 'review',
  status TEXT NOT NULL DEFAULT 'open',
  priority INTEGER NOT NULL DEFAULT 2,
  source_kind TEXT NOT NULL DEFAULT '',
  source_id TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_field_tasks_status
  ON field_tasks(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_field_tasks_field
  ON field_tasks(field_id, status);
CREATE INDEX IF NOT EXISTS idx_field_tasks_source
  ON field_tasks(source_kind, source_id);
"""

_READY: set[str] = set()


def _db(db_path: str | Path | None = None):
    db = connect(db_path)
    key = str(Path(db_path).resolve()) if db_path else "default"
    if key not in _READY:
        db.executescript(SCHEMA)
        db.commit()
        _READY.add(key)
    return db


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def create_task(
    *,
    title: str,
    description: str = "",
    kind: TaskKind = "review",
    field_id: str = "",
    project_id: str = "",
    priority: int = 2,
    source_kind: str = "",
    source_id: str = "",
    db_path: str | Path | None = None,
) -> dict[str, object]:
    if not title.strip():
        raise ValueError("У задачи должно быть название.")
    if kind not in ("review", "survey", "treatment", "other"):
        raise ValueError("Неизвестный тип задачи.")
    task_id = f"task-{uuid.uuid4().hex[:10]}"
    now = _now()
    db = _db(db_path)
    try:
        db.execute(
            "INSERT INTO field_tasks (id, field_id, project_id, title, description, kind, "
            "status, priority, source_kind, source_id, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?)",
            (
                task_id,
                field_id.strip(),
                project_id.strip(),
                title.strip()[:240],
                description.strip()[:2000],
                kind,
                max(1, min(3, int(priority))),
                source_kind.strip(),
                source_id.strip(),
                now,
                now,
            ),
        )
        db.commit()
    finally:
        db.close()
    item = get_task(task_id, db_path)
    assert item is not None
    return item


def get_task(task_id: str, db_path: str | Path | None = None) -> dict[str, object] | None:
    db = _db(db_path)
    try:
        row = db.execute("SELECT * FROM field_tasks WHERE id = ?", (task_id,)).fetchone()
    finally:
        db.close()
    return dict(row) if row else None


def list_tasks(
    *,
    status: str | None = None,
    field_id: str | None = None,
    project_id: str | None = None,
    limit: int = 200,
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    clauses: list[str] = []
    params: list[object] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if field_id:
        clauses.append("field_id = ?")
        params.append(field_id)
    if project_id:
        clauses.append("project_id = ?")
        params.append(project_id)
    where = f"WHERE {' AND '.join(clauses)} " if clauses else ""
    db = _db(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM field_tasks "
            + where
            + "ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END, "
            "priority DESC, created_at DESC LIMIT ?",
            (*params, max(1, min(500, limit))),
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def update_task(
    task_id: str,
    *,
    status: str | None = None,
    title: str | None = None,
    description: str | None = None,
    priority: int | None = None,
    db_path: str | Path | None = None,
) -> dict[str, object] | None:
    current = get_task(task_id, db_path)
    if current is None:
        return None
    if status is not None and status not in ("open", "done"):
        raise ValueError("Недопустимый статус задачи.")
    now = _now()
    next_status = status or str(current["status"])
    db = _db(db_path)
    try:
        db.execute(
            "UPDATE field_tasks SET status = ?, title = ?, description = ?, priority = ?, "
            "updated_at = ?, completed_at = ? WHERE id = ?",
            (
                next_status,
                (title if title is not None else str(current["title"])).strip()[:240],
                (description if description is not None else str(current["description"])).strip()[:2000],
                max(1, min(3, int(priority if priority is not None else current["priority"]))),
                now,
                now if next_status == "done" else "",
                task_id,
            ),
        )
        db.commit()
    finally:
        db.close()
    return get_task(task_id, db_path)


def delete_task(task_id: str, db_path: str | Path | None = None) -> bool:
    db = _db(db_path)
    try:
        cursor = db.execute("DELETE FROM field_tasks WHERE id = ?", (task_id,))
        db.commit()
        return cursor.rowcount > 0
    finally:
        db.close()
