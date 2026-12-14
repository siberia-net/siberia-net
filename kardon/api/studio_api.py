"""Extended studio API: import queue, geo, quality, evidence, learning, models."""

from __future__ import annotations

import json
import os
import socket
import time
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from kardon.core import assistant
from kardon.core import evidence
from kardon.core import geo
from kardon.core import imagery
from kardon.core import imaging
from kardon.core import jobs
from kardon.core import learning
from kardon.core import plugins
from kardon.core import storage
from kardon.core import terrain
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
REPORTS = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "reports"
DATASETS = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data") / "datasets"
router = APIRouter(prefix="/api", tags=["studio"])
_PHASH_CACHE: dict[str, tuple[int, int, str]] = {}


def _phash(path: str | Path) -> str:
    stat = Path(path).stat()
    key = str(path)
    cached = _PHASH_CACHE.get(key)
    if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        return cached[2]
    value = imaging.inspect(path)["phash"]
    _PHASH_CACHE[key] = (stat.st_mtime_ns, stat.st_size, value)
    return value



class ScanIn(BaseModel):
    series_id: str
    folder: str | None = None
    paths: list[str] = Field(default_factory=list)
    mode: str = "objects"


class DatasetIn(BaseModel):
    project_id: str
    format: str = "coco"
    name: str = "dataset"
    include_unreviewed: bool = False


class AskIn(BaseModel):
    question: str
    context: str = ""
    model: str | None = None


class BenchmarkIn(BaseModel):
    analysis_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=5, ge=1, le=30)
    thresholds: list[float] = Field(default_factory=lambda: [0.5, 0.85])


class LocationIn(BaseModel):
    lat: float | None = None
    lon: float | None = None
    location: str = ""


class TemplateIn(BaseModel):
    name: str
    description: str = ""
    payload: dict = Field(default_factory=dict)
    template_id: str = ""


@router.post("/report-templates")
def create_template(payload: TemplateIn) -> dict:
    return workspace.save_report_template(payload.name, payload.description, payload.payload, payload.template_id)


@router.delete("/report-templates/{template_id}")
def remove_template(template_id: str) -> dict:
    return {"removed": workspace.delete_report_template(template_id)}


@router.post("/series/{series_id}/location")
def series_location(series_id: str, payload: LocationIn) -> dict:
    try:
        return workspace.set_series_location(series_id, payload.lat, payload.lon, payload.location)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/import/scan")
def import_scan(payload: ScanIn) -> dict:
    if workspace.get_series(payload.series_id) is None:
        raise HTTPException(status_code=404, detail="Серия не найдена.")
    paths = list(payload.paths)
    if payload.folder:
        paths.extend(imaging.scan_folder(payload.folder))
    paths = list(dict.fromkeys(paths))[:2000]
    if not paths:
        raise HTTPException(status_code=400, detail="В папке нет поддерживаемых изображений.")
    result = jobs.enqueue_paths(payload.series_id, paths, mode=payload.mode, source="folder")
    workspace.audit_append(
        "import_scan",
        f"series:{payload.series_id}",
        {"folder": payload.folder, "files": len(paths), "job": result["job"]["id"]},
    )
    return result


@router.get("/import/jobs")
def import_jobs(series_id: str | None = Query(default=None)) -> dict:
    return {"items": workspace.list_jobs(series_id)}


@router.get("/import/jobs/{job_id}")
def import_job(job_id: str) -> dict:
    job = workspace.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    return {"job": job, **workspace.job_counts(job_id)}


@router.post("/import/jobs/{job_id}/{action}")
def import_job_action(job_id: str, action: str) -> dict:
    if action not in ("pause", "resume", "cancel"):
        raise HTTPException(status_code=400, detail="Неизвестное действие.")
    control = {"pause": "pause", "resume": "run", "cancel": "cancel"}[action]
    job = workspace.set_job_control(job_id, control)
    if job is None:
        raise HTTPException(status_code=404, detail="Задача не найдена.")
    jobs.QUEUE.wake()
    workspace.audit_append(f"import_{action}", f"job:{job_id}", {})
    return {"job": job, **workspace.job_counts(job_id)}


@router.get("/series/{series_id}/quality")
def series_quality(series_id: str) -> dict:
    series = workspace.get_series(series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Серия не найдена.")
    items = workspace.series_items(series_id)
    summary = imaging.series_quality(items)
    return {
        "series_id": series_id,
        "summary": summary,
        "items": [
            {
                "id": item["id"],
                "source_name": item["source_name"],
                "status": item["status"],
                "width": item.get("width"),
                "height": item.get("height"),
                "taken_at": item.get("taken_at"),
                "lat": item.get("lat"),
                "lon": item.get("lon"),
                "quality": json.loads(item.get("quality_json") or "{}"),
            }
            for item in items
        ],
    }


@router.get("/projects/{project_id}/geojson")
def project_geojson(project_id: str) -> dict:
    try:
        return geo.project_geojson(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/series/{series_id}/geojson")
def series_geojson(series_id: str) -> dict:
    try:
        return geo.series_geojson(series_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/projects/{project_id}/coverage")
def project_coverage(project_id: str) -> dict:
    try:
        return geo.coverage(project_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/map-packs")
def map_packs() -> dict:
    return {"items": geo.map_packs(), "offline": True}


class ImageryPatch(BaseModel):
    name: str | None = None
    bounds: list[float] | None = None


def _parse_bounds(south: str, west: str, north: str, east: str) -> list[float] | None:
    parts = [south.strip(), west.strip(), north.strip(), east.strip()]
    if not any(parts):
        return None
    if not all(parts):
        raise HTTPException(status_code=400, detail="Заполните все четыре координаты углов или оставьте поля пустыми.")
    try:
        values = [float(part.replace(",", ".")) for part in parts]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Координаты углов должны быть числами.") from exc
    try:
        return imagery.validate_bounds(values)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/projects/{project_id}/imagery")
def project_imagery(project_id: str) -> dict:
    if workspace.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Проект не найден.")
    return {"items": imagery.list_images(project_id)}


@router.post("/imagery")
async def imagery_upload(
    file: UploadFile = File(...),
    project_id: str = Form(...),
    name: str = Form(""),
    source: str = Form(""),
    south: str = Form(""),
    west: str = Form(""),
    north: str = Form(""),
    east: str = Form(""),
) -> dict:
    bounds = _parse_bounds(south, west, north, east)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in imagery.FORMATS:
        raise HTTPException(status_code=400, detail="Поддерживаются локальные снимки JPG, PNG и WebP.")
    incoming = imagery.incoming_path(suffix)
    total = 0
    try:
        with incoming.open("wb") as handle:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > imagery.MAX_BYTES:
                    raise HTTPException(status_code=413, detail=f"Файл больше {imagery.MAX_MB} МБ.")
                handle.write(chunk)
        return imagery.import_file(incoming, file.filename or f"image{suffix}", project_id=project_id, name=name, source=source, bounds=bounds)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        incoming.unlink(missing_ok=True)


@router.get("/imagery/{image_id}/file")
def imagery_file(image_id: str) -> FileResponse:
    try:
        path, filename, media_type = imagery.image_file(image_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, filename=filename, media_type=media_type, content_disposition_type="inline", headers={"Cache-Control": "private, max-age=3600"})


@router.patch("/imagery/{image_id}")
def imagery_update(image_id: str, body: ImageryPatch) -> dict:
    try:
        return imagery.update_image(
            image_id,
            name=body.name,
            bounds=body.bounds,
            change_bounds="bounds" in body.model_fields_set,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/imagery/{image_id}")
def imagery_delete(image_id: str) -> dict:
    if not imagery.delete_image(image_id):
        raise HTTPException(status_code=404, detail="Снимок не найден.")
    return {"ok": True}


@router.get("/terrain/models")
def terrain_models() -> dict:
    return {
        "items": terrain.list_models(),
        "formats": list(terrain.FORMATS.values()),
        "max_mb": terrain.MAX_MB,
        "max_points": terrain.PREVIEW_POINTS,
    }


@router.post("/terrain/models")
async def terrain_upload(
    file: UploadFile = File(...),
    name: str = Form(""),
    source: str = Form(""),
) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in terrain.FORMATS:
        raise HTTPException(status_code=400, detail="Поддерживаются форматы LAS, LAZ, PLY, OBJ, GLB и GLTF.")
    incoming = terrain.incoming_path(suffix)
    total = 0
    try:
        with incoming.open("wb") as handle:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > terrain.MAX_BYTES:
                    raise HTTPException(status_code=413, detail=f"Файл больше {terrain.MAX_MB} МБ.")
                handle.write(chunk)
        return terrain.import_file(incoming, file.filename or f"model{suffix}", name=name, source=source)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        incoming.unlink(missing_ok=True)


@router.get("/terrain/models/{model_id}/file")
def terrain_file(model_id: str) -> FileResponse:
    try:
        path, filename = terrain.model_file(model_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, filename=filename, media_type="application/octet-stream")


@router.get("/terrain/models/{model_id}/preview")
def terrain_preview(model_id: str) -> FileResponse:
    try:
        path, count = terrain.preview_file(model_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Не удалось подготовить облако точек: {exc}") from exc
    return FileResponse(
        path,
        media_type="application/octet-stream",
        headers={"X-Point-Count": str(count), "Cache-Control": "private, max-age=3600"},
    )


@router.delete("/terrain/models/{model_id}")
def terrain_delete(model_id: str) -> dict:
    if not terrain.delete_model(model_id):
        raise HTTPException(status_code=404, detail="Модель не найдена.")
    return {"ok": True}


@router.get("/analysis/{analysis_id}/passport")
def analysis_passport(analysis_id: str) -> dict:
    data = evidence.passport(analysis_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    return data


@router.get("/analysis/{analysis_id}/similar")
def similar_analysis(analysis_id: str, limit: int = Query(default=6, ge=1, le=24)) -> dict:
    hashes: dict[str, str] = {}
    for item in workspace.queue():
        if item.get("analysis_id") and item.get("phash"):
            hashes[item["analysis_id"]] = item["phash"]
    target = storage.get(analysis_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    target_hash = hashes.get(analysis_id) or _phash(target.image_path)
    scored = []
    for row in storage.query(limit=400):
        if row.analysis_id == analysis_id:
            continue
        phash = hashes.get(row.analysis_id, "")
        if not phash:
            try:
                phash = _phash(row.image_path)
            except Exception:  # noqa: BLE001
                continue
        distance = imaging.hamming(target_hash, phash)
        if distance <= 16:
            scored.append({
                "analysis_id": row.analysis_id,
                "distance": distance,
                "source_id": row.source_id,
                "category": row.category,
                "confidence": row.confidence,
                "thumb_url": f"/api/analysis/{row.analysis_id}/thumb",
            })
    scored.sort(key=lambda item: item["distance"])
    return {"analysis_id": analysis_id, "phash": target_hash, "items": scored[:limit]}


@router.get("/audit")
def audit(entity: str | None = Query(default=None), limit: int = Query(default=200, ge=1, le=1000)) -> dict:
    return {"items": workspace.audit_list(entity, limit), "verify": workspace.audit_verify()}


@router.post("/reports/{report_id}/sign")
def sign_report(report_id: str) -> dict:
    try:
        return evidence.sign_report(report_id, REPORTS / report_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/reports/{report_id}/verify")
def verify_report(report_id: str) -> dict:
    return evidence.verify_report(report_id, REPORTS / report_id)


@router.get("/reports/{report_id}/signature")
def report_signature(report_id: str) -> FileResponse:
    path = REPORTS / report_id / "kardon-report.sig"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Подпись не найдена.")
    return FileResponse(path, media_type="application/octet-stream",
                        filename=f"KARDON-{report_id}.sig")


@router.post("/learning/datasets")
def create_dataset(payload: DatasetIn) -> dict:
    try:
        result = learning.export_dataset(
            payload.project_id, payload.format, payload.name, payload.include_unreviewed
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append("dataset_export", f"project:{payload.project_id}", result)
    return result


@router.get("/learning/datasets")
def list_datasets(project_id: str = Query(...)) -> dict:
    return {"items": workspace.list_dataset_versions(project_id)}


@router.get("/learning/datasets/{version_id}/download")
def download_dataset(version_id: str) -> FileResponse:
    path = DATASETS / f"{version_id}.zip"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Датасет не найден.")
    return FileResponse(path, media_type="application/zip", filename=f"KARDON-{version_id}.zip")


@router.get("/models/benchmark")
def benchmark_info() -> dict:
    from kardon.lab.detector import ONNX_META, ONNX_PATH, load_detector

    meta = {}
    if ONNX_META.exists():
        try:
            meta = json.loads(ONNX_META.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
    try:
        detector = load_detector("yolos-tiny")
        info = detector.info()
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": str(exc)[:200], "meta": meta}
    return {"available": ONNX_PATH.exists(), "info": info, "meta": meta}


@router.post("/models/benchmark")
def benchmark_model(payload: BenchmarkIn) -> dict:
    from kardon.lab.detector import load_detector

    ids = payload.analysis_ids[: payload.limit]
    if not ids:
        ids = [item.analysis_id for item in storage.query(limit=payload.limit)]
    samples = []
    for analysis_id in ids:
        item = storage.get(analysis_id)
        if item is None or not Path(item.image_path).exists():
            continue
        samples.append(item)
    if not samples:
        raise HTTPException(status_code=400, detail="Нет доступных кадров для бенчмарка.")
    from PIL import Image, ImageOps

    runs = []
    for threshold in payload.thresholds[:3]:
        try:
            detector = load_detector("yolos-tiny", threshold=float(threshold))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=f"Модель недоступна: {exc}") from exc
        latencies = []
        detections = 0
        for item in samples:
            with Image.open(item.image_path) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
            frame_started = time.perf_counter()
            result = detector.predict(image)
            latencies.append((time.perf_counter() - frame_started) * 1000)
            detections += len(result.get("detections") or []) if isinstance(result, dict) else 0
        runs.append({
            "threshold": float(threshold),
            "frames": len(samples),
            "avg_ms": round(sum(latencies) / len(latencies), 1),
            "detections": detections,
        })
    first = runs[0]
    return {
        "model_key": "yolos-tiny",
        **first,
        "runs": runs,
        "runtime": ["CPU"],
    }


@router.get("/assistant/status")
def assistant_status() -> dict:
    return assistant.status()


@router.post("/assistant/ask")
def assistant_ask(payload: AskIn) -> dict:
    return assistant.ask(payload.question, payload.context, payload.model)


@router.get("/analysis/{analysis_id}/explain")
def assistant_explain(analysis_id: str) -> dict:
    return assistant.explain_analysis(analysis_id)


@router.get("/plugins")
def plugin_list() -> dict:
    plugins.ensure_examples()
    return {"items": plugins.list_plugins()}


@router.get("/lan/info")
def lan_info(request: Request) -> dict:
    token = os.environ.get("KARDON_LAN_TOKEN", "")
    enabled = os.environ.get("KARDON_LAN", "0") == "1"
    if not enabled:
        return {"enabled": False, "reason": "Запустите с KARDON_LAN=1 для локальной сети."}
    host = request.client.host if request.client else ""
    local = host in ("127.0.0.1", "::1", "localhost")
    try:
        ip = socket.gethostbyname(socket.gethostname())
    except OSError:
        ip = "127.0.0.1"
    port = request.url.port or 8000
    return {
        "enabled": True,
        "url": f"http://{ip}:{port}/?lan_token={token}" if local else "",
        "token": token if local else "",
        "readonly": False,
        "note": "Откройте ссылку на телефоне в той же Wi-Fi сети. Токен хранится только в вашем профиле.",
    }
