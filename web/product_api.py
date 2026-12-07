"""Продуктовые API: диагностика, бэкапы, поиск, culling и сравнение моделей."""

from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

import culling
import diagnostics
import search
import storage
import workspace
from lab.objects import ObjectsModelUnavailable, analyze_objects
from vision.pipeline import analyze_image

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
MODELS = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
APP_VERSION = "1.1.0"
router = APIRouter(prefix="/api", tags=["product"])


class BackupIn(BaseModel):
    note: str = ""
    include_reports: bool = True


class RestoreIn(BaseModel):
    name: str


class CompareIn(BaseModel):
    analysis_id: str
    thresholds: list[float] = Field(default_factory=lambda: [0.5, 0.85])


@router.get("/diagnostics")
def diagnostics_snapshot(deep: bool = Query(default=False)) -> dict:
    return diagnostics.snapshot(
        version=APP_VERSION,
        data_dir=DATA,
        models_dir=MODELS,
        db_path=storage.DEFAULT_DB,
        deep=deep,
    )


@router.get("/backups")
def backups() -> dict:
    return {"items": diagnostics._list_backups(DATA), "dir": str(DATA / "backups")}


@router.post("/backup")
def create_backup(payload: BackupIn) -> dict:
    try:
        result = diagnostics.backup(
            data_dir=DATA,
            db_path=storage.DEFAULT_DB,
            note=payload.note,
            include_reports=payload.include_reports,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_create", "database", {"name": result["name"], "note": payload.note})
    return result


@router.post("/restore")
def restore_backup(payload: RestoreIn) -> dict:
    name = Path(payload.name).name
    if name != payload.name or not name.endswith(".zip"):
        raise HTTPException(status_code=400, detail="Укажите имя ZIP-файла из папки backups.")
    folder = (DATA / "backups").resolve()
    candidate = (folder / name).resolve()
    if folder not in candidate.parents:
        raise HTTPException(status_code=400, detail="Бэкап должен лежать в папке backups.")
    if not candidate.exists():
        raise HTTPException(status_code=404, detail="Бэкап не найден.")
    try:
        result = diagnostics.restore(
            archive_path=candidate,
            data_dir=DATA,
            db_path=storage.DEFAULT_DB,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("backup_restore", "database", {"name": payload.name})
    return result


@router.get("/search")
def search_everything(q: str = Query(..., min_length=1, max_length=300), limit: int = Query(default=40, ge=1, le=200)) -> dict:
    return search.search(q, limit=limit)


@router.get("/series/{series_id}/culling")
def series_culling(series_id: str) -> dict:
    try:
        return culling.series_culling(series_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/projects/{project_id}/culling")
def project_culling(project_id: str) -> dict:
    try:
        return culling.project_culling(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _describe(item) -> dict:
    detections = []
    for detection in getattr(item, "detections", []) or []:
        detections.append(
            {
                "class_name": detection.class_name,
                "confidence": detection.confidence,
                "x1": detection.x1,
                "y1": detection.y1,
                "x2": detection.x2,
                "y2": detection.y2,
            }
        )
    return {
        "category": getattr(item, "category", ""),
        "confidence": getattr(item, "confidence", None),
        "detections": detections,
        "model_id": getattr(getattr(item, "model", None), "model_id", ""),
        "status": getattr(item, "status", ""),
        "degraded": (getattr(item, "meta", {}) or {}).get("degraded", ""),
    }


@router.post("/models/compare")
def compare_models(payload: CompareIn) -> dict:
    item = storage.get(payload.analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    path = Path(item.image_path)
    if not path.exists():
        raise HTTPException(status_code=410, detail="Файл кадра отсутствует на диске.")

    runs = []
    started = time.perf_counter()
    try:
        fire = analyze_image(path, source_id=item.source_id, persist=False)
        runs.append(
            {
                "key": "fire-smoke",
                "title": "Огонь и дым",
                "ok": True,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                **_describe(fire),
            }
        )
    except Exception as exc:  # noqa: BLE001
        runs.append({"key": "fire-smoke", "title": "Огонь и дым", "ok": False, "reason": str(exc)[:240]})

    started = time.perf_counter()
    try:
        objects = analyze_objects(path, source_id=item.source_id, persist=False)
        runs.append(
            {
                "key": "objects",
                "title": "Объекты",
                "ok": True,
                "ms": round((time.perf_counter() - started) * 1000, 1),
                **_describe(objects),
            }
        )
    except ObjectsModelUnavailable as exc:
        runs.append(
            {
                "key": "objects",
                "title": "Объекты",
                "ok": False,
                "degraded": "objects_model_unavailable",
                "reason": str(exc)[:240],
            }
        )
    except Exception as exc:  # noqa: BLE001
        runs.append({"key": "objects", "title": "Объекты", "ok": False, "reason": str(exc)[:240]})

    return {
        "analysis_id": payload.analysis_id,
        "source_id": item.source_id,
        "thumb_url": f"/api/analysis/{payload.analysis_id}/thumb",
        "runs": runs,
        "note": "Сравнение выполняется на одном кадре; результаты не сохраняются в архив.",
    }
