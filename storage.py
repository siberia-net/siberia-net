"""Storage for offline analysis results (separate from the memory index)."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = Path(os.environ.get("SIBERIA_RESULTS_DB", ROOT / "data" / "results.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id                  TEXT PRIMARY KEY,
    created_at          TEXT NOT NULL,
    image_path          TEXT NOT NULL,
    image_sha256        TEXT NOT NULL,
    width               INTEGER,
    height              INTEGER,
    source_id           TEXT NOT NULL DEFAULT '',
    lat                 REAL,
    lon                 REAL,
    model               TEXT,
    model_available     INTEGER NOT NULL DEFAULT 0,
    classification_json TEXT NOT NULL DEFAULT '{}',
    detections          INTEGER NOT NULL DEFAULT 0,
    max_confidence      REAL,
    annotation_path     TEXT,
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
"""


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=15)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    _migrate(db)
    return db


def _migrate(db: sqlite3.Connection) -> None:
    cols = {r["name"] for r in db.execute("PRAGMA table_info(analyses)")}
    if "model_available" not in cols:
        db.execute("ALTER TABLE analyses ADD COLUMN model_available INTEGER NOT NULL DEFAULT 0")
    if "classification_json" not in cols:
        db.execute("ALTER TABLE analyses ADD COLUMN classification_json TEXT NOT NULL DEFAULT '{}'")
    if "width" not in cols:
        db.execute("ALTER TABLE analyses ADD COLUMN width INTEGER")
    if "height" not in cols:
        db.execute("ALTER TABLE analyses ADD COLUMN height INTEGER")
    if "detector_available" in cols:
        # Legacy column from the first bootstrap schema; keep it populated for old readers.
        db.execute(
            "UPDATE analyses SET model_available = detector_available "
            "WHERE model_available = 0 AND detector_available = 1"
        )
    db.commit()


def save(result: dict, db_path: str | Path | None = None) -> str:
    db = connect(db_path)
    try:
        db.execute(
            "INSERT OR REPLACE INTO analyses(id, created_at, image_path, image_sha256, "
            "width, height, source_id, lat, lon, model, model_available, classification_json, "
            "detections, max_confidence, annotation_path, vegetation_json, quality_json, "
            "limitations_json, warnings_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                result["analysis_id"],
                result["created_at"],
                result["image_path"],
                result["image_sha256"],
                result.get("width"),
                result.get("height"),
                result.get("source_id", ""),
                result.get("lat"),
                result.get("lon"),
                result.get("model"),
                1 if result.get("model_available") else 0,
                json.dumps(result.get("classification") or {}, ensure_ascii=False),
                len(result.get("detections") or []),
                result.get("max_confidence"),
                result.get("annotation_path"),
                json.dumps(result.get("vegetation") or {}, ensure_ascii=False),
                json.dumps(result.get("quality") or {}, ensure_ascii=False),
                json.dumps(result.get("limitations") or [], ensure_ascii=False),
                json.dumps(result.get("warnings") or [], ensure_ascii=False),
            ),
        )
        db.execute("DELETE FROM detections WHERE analysis_id = ?", (result["analysis_id"],))
        for det in result.get("detections") or []:
            db.execute(
                "INSERT INTO detections(analysis_id, class_name, confidence, x1, y1, x2, y2) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    result["analysis_id"],
                    det["class_name"],
                    det["confidence"],
                    det["x1"],
                    det["y1"],
                    det["x2"],
                    det["y2"],
                ),
            )
        db.commit()
        return result["analysis_id"]
    finally:
        db.close()


def list_analyses(limit: int = 50, db_path: str | Path | None = None) -> list[dict]:
    db = connect(db_path)
    try:
        rows = db.execute(
            "SELECT id, created_at, image_path, source_id, detections, max_confidence, "
            "model_available, classification_json FROM analyses "
            "ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            classification = json.loads(item.pop("classification_json") or "{}")
            item["prediction"] = classification.get("label")
            item["probability"] = classification.get("probability")
            out.append(item)
        return out
    finally:
        db.close()


def get(analysis_id: str, db_path: str | Path | None = None) -> dict | None:
    db = connect(db_path)
    try:
        row = db.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
        if row is None:
            return None
        data = dict(row)
        for key in (
            "vegetation_json",
            "quality_json",
            "limitations_json",
            "warnings_json",
            "classification_json",
        ):
            data[key] = json.loads(data[key] or "null")
        data["detection_rows"] = [
            dict(r)
            for r in db.execute(
                "SELECT class_name, confidence, x1, y1, x2, y2 FROM detections "
                "WHERE analysis_id = ? ORDER BY confidence DESC",
                (analysis_id,),
            )
        ]
        return data
    finally:
        db.close()


def stats(db_path: str | Path | None = None) -> dict:
    db = connect(db_path)
    try:
        total = db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        flagged = db.execute(
            "SELECT COUNT(*) FROM analyses WHERE classification_json LIKE '%\"label\": \"wildfire\"%'"
        ).fetchone()[0]
        by_class = {
            r["class_name"]: r["n"]
            for r in db.execute(
                "SELECT class_name, COUNT(*) AS n FROM detections GROUP BY class_name"
            )
        }
        return {
            "analyses": total,
            "with_detections": flagged,
            "bbox_detections": sum(by_class.values()),
            "by_class": by_class,
        }
    finally:
        db.close()
