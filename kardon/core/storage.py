"""Хранение результатов анализа (отдельно от памяти разработки).

Единый источник — payload_json с FrameAnalysis. Индексируемые колонки нужны
только для фильтрации и таблиц. Старые базы мигрируются без потери данных.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path

from kardon.core.schemas import (
    ANALYSIS_CATEGORIES,
    ANALYSIS_STATUSES,
    LOCALIZATION_MODES,
    MODEL_TASKS,
    FrameAnalysis,
    ModelInfo,
)

ROOT = Path(__file__).resolve().parents[2]


def results_path() -> Path:
    explicit = os.environ.get("KARDON_RESULTS_DB") or os.environ.get("SIBERIA_RESULTS_DB")
    if explicit:
        return Path(explicit)
    return Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "results.db"


DEFAULT_DB = results_path()

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id                  TEXT PRIMARY KEY,
    created_at          TEXT NOT NULL,
    source_id           TEXT NOT NULL DEFAULT '',
    image_path          TEXT NOT NULL,
    image_sha256        TEXT NOT NULL,
    width               INTEGER,
    height              INTEGER,
    category            TEXT NOT NULL DEFAULT 'unavailable',
    confidence          REAL,
    status              TEXT NOT NULL DEFAULT 'partial',
    model_id            TEXT,
    model_task          TEXT NOT NULL DEFAULT 'none',
    localization        TEXT NOT NULL DEFAULT 'none',
    origin              TEXT NOT NULL DEFAULT 'inference',
    annotation_path     TEXT,
    detections_count    INTEGER NOT NULL DEFAULT 0,
    payload_json        TEXT NOT NULL DEFAULT '{}',
    -- legacy-колонки bootstrap-схемы, поддерживаются при чтении старых строк
    model               TEXT,
    model_available     INTEGER NOT NULL DEFAULT 0,
    classification_json TEXT NOT NULL DEFAULT '{}',
    detections          INTEGER NOT NULL DEFAULT 0,
    max_confidence      REAL,
    vegetation_json     TEXT NOT NULL DEFAULT '{}',
    quality_json        TEXT NOT NULL DEFAULT '{}',
    limitations_json    TEXT NOT NULL DEFAULT '[]',
    warnings_json       TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS detections (
    id          INTEGER PRIMARY KEY,
    analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    class_name  TEXT NOT NULL,
    confidence  REAL NOT NULL,
    x1 REAL, y1 REAL, x2 REAL, y2 REAL
);
CREATE INDEX IF NOT EXISTS idx_det_analysis ON detections(analysis_id);
CREATE INDEX IF NOT EXISTS idx_analyses_created ON analyses(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_analyses_sha ON analyses(image_sha256);
"""

_READY_DATABASES: set[str] = set()
_READY_LOCK = threading.Lock()

COLUMNS_AFTER_MIGRATION = {
    "width": "INTEGER",
    "height": "INTEGER",
    "category": "TEXT NOT NULL DEFAULT 'unavailable'",
    "confidence": "REAL",
    "status": "TEXT NOT NULL DEFAULT 'partial'",
    "model_id": "TEXT",
    "model_task": "TEXT NOT NULL DEFAULT 'none'",
    "localization": "TEXT NOT NULL DEFAULT 'none'",
    "origin": "TEXT NOT NULL DEFAULT 'inference'",
    "annotation_path": "TEXT",
    "detections_count": "INTEGER NOT NULL DEFAULT 0",
    "payload_json": "TEXT NOT NULL DEFAULT '{}'",
    "model_available": "INTEGER NOT NULL DEFAULT 0",
}


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB)
    key = str(path.resolve())
    if key not in _READY_DATABASES:
        with _READY_LOCK:
            if key not in _READY_DATABASES:
                _prepare(path)
                _READY_DATABASES.add(key)
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout = 5000")
    db.execute("PRAGMA foreign_keys = ON")
    return db


def _prepare(path: Path) -> None:
    """Создаёт схему и выполняет миграции один раз на процесс.

    Раньше `connect()` запускал `executescript` и бэкфилл payload на каждом
    запросе к архиву. Для FastAPI это заметная постоянная нагрузка на диск.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        db.execute("PRAGMA busy_timeout = 5000")
        db.executescript(SCHEMA)
        _migrate(db)
        db.execute(
            "CREATE INDEX IF NOT EXISTS idx_analyses_sha ON analyses(image_sha256)"
        )
        db.commit()
    finally:
        db.close()


def _migrate(db: sqlite3.Connection) -> None:
    cols = {r["name"] for r in db.execute("PRAGMA table_info(analyses)")}
    for name, ddl in COLUMNS_AFTER_MIGRATION.items():
        if name not in cols:
            db.execute(f"ALTER TABLE analyses ADD COLUMN {name} {ddl}")
    if "detector_available" in cols:
        db.execute(
            "UPDATE analyses SET model_available = detector_available "
            "WHERE model_available = 0 AND detector_available = 1"
        )
    db.execute("CREATE INDEX IF NOT EXISTS idx_analyses_category ON analyses(category)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_analyses_status ON analyses(status)")
    _backfill_payloads(db)
    db.commit()


def _backfill_payloads(db: sqlite3.Connection) -> None:
    """Один раз переносит legacy-строки bootstrap-схемы в FrameAnalysis payload."""
    rows = db.execute(
        "SELECT * FROM analyses WHERE payload_json IS NULL OR payload_json IN ('', '{}')"
    ).fetchall()
    for row in rows:
        try:
            item = _row_to_analysis(db, row)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            continue
        db.execute(
            "UPDATE analyses SET payload_json = ?, category = ?, confidence = ?, status = ?, "
            "model_id = ?, model_task = ?, localization = ?, detections_count = ?, "
            "width = COALESCE(width, ?), height = COALESCE(height, ?) WHERE id = ?",
            (
                item.to_json(),
                item.category,
                item.confidence,
                item.status,
                item.model.model_id,
                item.model.task,
                item.model.localization,
                len(item.detections),
                item.width,
                item.height,
                item.analysis_id,
            ),
        )


def save(analysis: FrameAnalysis | dict, db_path: str | Path | None = None) -> str:
    item = analysis if isinstance(analysis, FrameAnalysis) else FrameAnalysis.from_dict(analysis)
    db = connect(db_path)
    try:
        db.execute(
            "INSERT OR REPLACE INTO analyses("
            "id, created_at, source_id, image_path, image_sha256, width, height, category, "
            "confidence, status, model_id, model_task, localization, origin, annotation_path, "
            "detections_count, payload_json, model, model_available, max_confidence, "
            "classification_json, vegetation_json, quality_json, limitations_json, warnings_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item.analysis_id,
                item.created_at,
                item.source_id,
                item.image_path,
                item.image_sha256,
                item.width,
                item.height,
                item.category,
                item.confidence,
                item.status,
                item.model.model_id,
                item.model.task,
                "bbox" if item.detections else item.model.localization,
                item.origin,
                item.annotation_path,
                len(item.detections),
                item.to_json(),
                item.model.model_id,
                1 if item.status == "complete" else 0,
                item.confidence,
                json.dumps(
                    {
                        "label": item.category,
                        "probability": item.confidence,
                        "threshold": item.model.threshold,
                        "model_id": item.model.model_id,
                    },
                    ensure_ascii=False,
                )
                if item.model.task == "classification"
                else "{}",
                json.dumps(item.vegetation, ensure_ascii=False),
                json.dumps(item.quality, ensure_ascii=False),
                json.dumps(item.limitations, ensure_ascii=False),
                json.dumps(item.warnings, ensure_ascii=False),
            ),
        )
        db.execute("DELETE FROM detections WHERE analysis_id = ?", (item.analysis_id,))
        for det in item.detections:
            db.execute(
                "INSERT INTO detections(analysis_id, class_name, confidence, x1, y1, x2, y2) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    item.analysis_id,
                    det.class_name,
                    det.confidence,
                    det.x1,
                    det.y1,
                    det.x2,
                    det.y2,
                ),
            )
        db.commit()
        return item.analysis_id
    finally:
        db.close()


def get(analysis_id: str, db_path: str | Path | None = None) -> FrameAnalysis | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        if row is None:
            return None
        return _row_to_analysis(db, row)
    finally:
        db.close()


def get_many(
    analysis_ids: list[str] | tuple[str, ...],
    db_path: str | Path | None = None,
) -> dict[str, FrameAnalysis]:
    """Прочитать анализы одним соединением и небольшими пакетами.

    Нужен для проектов с тысячами кадров: вместо N соединений SQLite
    выполняется несколько запросов `IN (...)` и один раз разбирается JSON.
    """
    ids = list(dict.fromkeys(str(value) for value in analysis_ids if value))
    if not ids:
        return {}
    result: dict[str, FrameAnalysis] = {}
    db = connect(db_path)
    try:
        for start in range(0, len(ids), 800):
            chunk = ids[start : start + 800]
            placeholders = ",".join("?" for _ in chunk)
            rows = db.execute(
                f"SELECT * FROM analyses WHERE id IN ({placeholders})", chunk
            ).fetchall()
            for row in rows:
                result[row["id"]] = _row_to_analysis(db, row)
        return result
    finally:
        db.close()


def query(
    *,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
    sort: str = "newest",
    limit: int = 200,
    origin: str | None = None,
    db_path: str | Path | None = None,
) -> list[FrameAnalysis]:
    if category is not None and category not in ANALYSIS_CATEGORIES:
        raise ValueError(f"unknown category: {category}")
    if status is not None and status not in ANALYSIS_STATUSES:
        raise ValueError(f"unknown status: {status}")
    clauses: list[str] = []
    params: list = []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if origin:
        clauses.append("origin = ?")
        params.append(origin)
    if search:
        clauses.append("(id LIKE ? OR image_path LIKE ? OR source_id LIKE ?)")
        like = f"%{search}%"
        params.extend([like, like, like])
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    order = {
        "newest": "created_at DESC, id DESC",
        "oldest": "created_at ASC, id ASC",
        "confidence": "confidence DESC NULLS LAST",
        "source": "source_id ASC, created_at DESC",
    }.get(sort)
    if order is None:
        raise ValueError(f"unknown sort: {sort}")
    db = connect(db_path)
    try:
        rows = db.execute(
            f"SELECT * FROM analyses{where} ORDER BY {order} LIMIT ?",
            [*params, max(1, min(int(limit), 1000))],
        ).fetchall()
        return [_row_to_analysis(db, r) for r in rows]
    finally:
        db.close()


def find_by_sha(
    image_sha256: str,
    *,
    model_id: str | None = None,
    model_fingerprint: str | None = None,
    threshold: float | None = None,
    analysis_key: str | None = None,
    db_path: str | Path | None = None,
) -> FrameAnalysis | None:
    """Найти анализ того же кадра для той же модели, весов и порога.

    `analysis_key` — SHA-256 конфигурации (baseline + fire/smoke + пороги).
    Если он запрошен, а у старой записи отсутствует, запись не переиспользуется.
    """
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT * FROM analyses WHERE image_sha256 = ? ORDER BY created_at DESC LIMIT 20",
            (image_sha256,),
        ).fetchall()
        for row in rows:
            item = _row_to_analysis(db, row)
            if analysis_key is not None and item.meta.get("analysis_key") != analysis_key:
                continue
            if model_id and item.model.model_id != model_id:
                continue
            if model_fingerprint is not None and item.model.fingerprint != model_fingerprint:
                continue
            if threshold is not None:
                if item.model.threshold is None or abs(item.model.threshold - threshold) >= 1e-9:
                    continue
            return item
        return None
    finally:
        db.close()


def stats(db_path: str | Path | None = None) -> dict:
    db = connect(db_path)
    try:
        total = db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        by_category = {
            r["category"]: r["n"]
            for r in db.execute(
                "SELECT category, COUNT(*) AS n FROM analyses GROUP BY category"
            )
        }
        by_status = {
            r["status"]: r["n"]
            for r in db.execute("SELECT status, COUNT(*) AS n FROM analyses GROUP BY status")
        }
        avg = db.execute("SELECT AVG(confidence) FROM analyses WHERE confidence IS NOT NULL").fetchone()[0]
        last = db.execute("SELECT MAX(created_at) FROM analyses").fetchone()[0]
        return {
            "analyses": total,
            "by_category": by_category,
            "by_status": by_status,
            "wildfire": by_category.get("wildfire", 0),
            "clear": by_category.get("clear", 0),
            "unavailable": by_category.get("unavailable", 0),
            "avg_confidence": round(float(avg), 4) if avg is not None else None,
            "last_at": last,
        }
    finally:
        db.close()


def detections_for(analysis_id: str, db_path: str | Path | None = None) -> list[dict]:
    db = connect(db_path)
    try:
        return [
            dict(r)
            for r in db.execute(
                "SELECT class_name, confidence, x1, y1, x2, y2 FROM detections "
                "WHERE analysis_id = ? ORDER BY confidence DESC",
                (analysis_id,),
            )
        ]
    finally:
        db.close()


def _row_to_analysis(db: sqlite3.Connection, row: sqlite3.Row) -> FrameAnalysis:
    payload = row["payload_json"] if "payload_json" in row.keys() else None
    if payload and payload not in ("", "{}"):
        try:
            return FrameAnalysis.from_json(payload)
        except (ValueError, KeyError, json.JSONDecodeError):
            pass  # повреждённый payload — восстанавливаем из legacy-колонок

    classification = json.loads(row["classification_json"] or "{}") if "classification_json" in row.keys() else {}
    detections = [
        {
            "class_name": d["class_name"],
            "confidence": d["confidence"],
            "x1": d["x1"],
            "y1": d["y1"],
            "x2": d["x2"],
            "y2": d["y2"],
        }
        for d in db.execute(
            "SELECT class_name, confidence, x1, y1, x2, y2 FROM detections "
            "WHERE analysis_id = ? ORDER BY confidence DESC",
            (row["id"],),
        )
    ]
    col_category = row["category"] if "category" in row.keys() else None
    category = classification.get("label")
    if category not in ANALYSIS_CATEGORIES:
        category = col_category if col_category in ANALYSIS_CATEGORIES else None
    if category is None:
        category = "wildfire" if detections else "unavailable"
    model_id = (row["model_id"] if "model_id" in row.keys() else None) or row["model"] or "unavailable"
    is_legacy = not bool((row["model_id"] if "model_id" in row.keys() else None) or "")
    model_available = bool(row["model_available"]) if "model_available" in row.keys() else False
    model_task = row["model_task"] if "model_task" in row.keys() else None
    if is_legacy or model_task not in MODEL_TASKS or model_task == "none":
        model_task = "detection" if detections else ("classification" if model_available else "none")
    localization = row["localization"] if "localization" in row.keys() else None
    if is_legacy or localization not in LOCALIZATION_MODES:
        localization = "bbox" if detections else "none"
    license_name = "Apache-2.0" if "pyronear" in model_id.lower() else "unknown"
    confidence = classification.get("probability")
    if confidence is None and "confidence" in row.keys():
        confidence = row["confidence"]
    if confidence is None:
        confidence = row["max_confidence"]
    status = None if is_legacy else (row["status"] if "status" in row.keys() else None)
    if status not in ANALYSIS_STATUSES:
        if category == "unavailable":
            status = "partial"
        else:
            status = "complete" if model_available else "partial"
    data = {
        "analysis_id": row["id"],
        "created_at": row["created_at"],
        "source_id": row["source_id"] or "",
        "image_path": row["image_path"],
        "image_sha256": row["image_sha256"],
        "width": row["width"] if "width" in row.keys() else 0,
        "height": row["height"] if "height" in row.keys() else 0,
        "category": category,
        "confidence": confidence,
        "status": status,
        "model": ModelInfo(
            model_id=model_id,
            license=license_name,
            task=model_task,
            localization=localization,
        ).to_dict(),
        "detections": detections,
        "vegetation": json.loads(row["vegetation_json"] or "{}"),
        "quality": json.loads(row["quality_json"] or "{}"),
        "annotation_path": row["annotation_path"],
        "limitations": json.loads(row["limitations_json"] or "[]"),
        "warnings": json.loads(row["warnings_json"] or "[]"),
        "origin": "inference",
    }
    return FrameAnalysis.from_dict(data)
