"""KARDON web API and static host for the independent photo analyzer.

The existing Streamlit application is not imported or modified here. The API
reuses the same local vision pipeline, SQLite archive and PDF report builder.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
import sys

for candidate in (str(APP), str(ROOT)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

import storage  # noqa: E402
from lab.objects import (  # noqa: E402
    DEFAULT_THRESHOLD as OBJECTS_THRESHOLD,
    MODEL_ID as OBJECTS_MODEL_ID,
    ObjectsModelUnavailable,
    analyze_objects,
    demo_source as objects_demo_source,
)
from vision.pipeline import ALLOWED_SUFFIXES, analyze_image  # noqa: E402
from web.swarm_api import router as swarm_router  # noqa: E402

APP_VERSION = "1.1.0"
LOGGER = logging.getLogger("kardon.web")
STATIC = ROOT / "web" / "static"
UPLOADS = ROOT / "data" / "uploads"
ANNOTATED = ROOT / "data" / "annotated"
REPORTS = ROOT / "data" / "reports"
MAX_BYTES = 20 * 1024 * 1024
DEMO_CANDIDATES = (
    STATIC / "media" / "sample-smoke.webp",
    ROOT / "frontend" / "public" / "media" / "sample-smoke.webp",
    ROOT / "data" / "dfire_det" / "images" / "test_public" / "PublicDataset01092.jpg",
)
MEDIA_ROOTS = (UPLOADS, ANNOTATED, ROOT / "data" / "masks", ROOT / "data" / "samples")
MODEL_FILES = (
    ROOT / "models" / "pyro_rexnet1_0x.onnx",
    ROOT / "models" / "vit_fire_smoke.onnx",
    ROOT / "models" / "fire_smoke_retinanet.onnx",
)
OBJECTS_MODEL_FILE = ROOT / "models" / "yolos_tiny.onnx"
_analyze_lock = threading.Lock()
_objects_lock = threading.Lock()

for folder in (UPLOADS, ANNOTATED, REPORTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="KARDON", version=APP_VERSION, docs_url=None, redoc_url=None)
@app.middleware("http")
async def cache_headers(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/fonts/") or path.startswith("/media/"):
        response.headers["Cache-Control"] = "public, max-age=2592000"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(swarm_router)

def _resolve(value: str | Path | None) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def _inside(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return False
    return any(
        resolved == root.resolve() or resolved.is_relative_to(root.resolve())
        for root in MEDIA_ROOTS
    )


def _payload(item) -> dict:
    data = item.to_dict()
    base = f"/api/analysis/{item.analysis_id}"
    data["image_url"] = f"{base}/image"
    annotation = _resolve(item.annotation_path)
    data["annotation_url"] = f"{base}/annotation" if annotation and annotation.exists() else None
    mask_path = _resolve((item.vegetation or {}).get("mask_path"))
    data["mask_url"] = f"{base}/mask" if mask_path and mask_path.exists() else None
    data["pdf_url"] = f"{base}/pdf"
    data["json_url"] = f"{base}/json"
    return data


def _summary(item) -> dict:
    annotation = _resolve(item.annotation_path)
    return {
        "analysis_id": item.analysis_id,
        "created_at": item.created_at,
        "source_id": item.source_id,
        "category": item.category,
        "confidence": item.confidence,
        "status": item.status,
        "image_url": f"/api/analysis/{item.analysis_id}/image",
        "annotation_url": (
            f"/api/analysis/{item.analysis_id}/annotation"
            if annotation and annotation.exists()
            else None
        ),
    }


def _analyze(path: Path, source_id: str):
    with _analyze_lock:
        return analyze_image(path, source_id=source_id, persist=True)


def _analyze_objects(path: Path, source_id: str, origin: str = "inference"):
    with _objects_lock:
        return analyze_objects(path, source_id=source_id, origin=origin, persist=True)


async def _save_upload(file: UploadFile) -> Path:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail="Формат не поддерживается. Нужен JPG, PNG, WEBP, BMP или TIFF.",
        )
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Файл пустой.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Файл больше 20 МБ.")
    target = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(content)
    return target


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "app": "KARDON",
        "version": APP_VERSION,
        "db": str(storage.DEFAULT_DB),
        "models_present": all(path.exists() for path in MODEL_FILES),
        "demo_available": any(path.exists() for path in DEMO_CANDIDATES),
        "objects_model_present": OBJECTS_MODEL_FILE.exists(),
        "objects_demo_available": objects_demo_source() is not None,
    }


@app.get("/api/archive")
def archive(
    search: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=60, ge=1, le=200),
) -> dict:
    try:
        items = storage.query(category=category, search=search, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"items": [_summary(item) for item in items], "total": len(items)}


@app.get("/api/analysis/{analysis_id}")
def analysis(analysis_id: str) -> dict:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    return _payload(item)


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)) -> dict:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="Формат не поддерживается. Нужен JPG, PNG, WEBP, BMP или TIFF.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Файл пустой.")
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Файл больше 20 МБ.")
    target = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(content)
    try:
        item = await run_in_threadpool(_analyze, target, file.filename or target.name)
    except ValueError as exc:
        target.unlink(missing_ok=True)
        if "cannot read image" in str(exc):
            raise HTTPException(
                status_code=422,
                detail="Не удалось открыть изображение. Выберите другой файл.",
            ) from exc
        LOGGER.exception("analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Анализ не выполнен. Попробуйте другой файл.",
        ) from exc
    except Exception as exc:
        target.unlink(missing_ok=True)
        LOGGER.exception("analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Анализ не выполнен. Попробуйте другой файл.",
        ) from exc
    return _payload(item)


@app.post("/api/analyze/demo")
async def analyze_demo() -> dict:
    source = next((path for path in DEMO_CANDIDATES if path.exists()), None)
    if source is None:
        raise HTTPException(status_code=404, detail="Демонстрационный кадр не найден.")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    existing = storage.find_by_sha(digest)
    if existing is not None:
        return _payload(existing)
    target = UPLOADS / f"demo-{uuid.uuid4().hex}{source.suffix.lower()}"
    shutil.copyfile(source, target)
    try:
        item = await run_in_threadpool(_analyze, target, "demo · D-Fire PublicDataset01276")
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Анализ не выполнен: {exc}") from exc
    return _payload(item)


@app.post("/api/analyze/objects")
async def analyze_objects_upload(file: UploadFile = File(...)) -> dict:
    target = await _save_upload(file)
    try:
        item = await run_in_threadpool(
            _analyze_objects, target, file.filename or target.name
        )
    except ObjectsModelUnavailable as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(
            status_code=503,
            detail="Детектор объектов недоступен: не найдены веса yolos_tiny.onnx.",
        ) from exc
    except ValueError as exc:
        target.unlink(missing_ok=True)
        if "cannot read image" in str(exc):
            raise HTTPException(
                status_code=422,
                detail="Не удалось открыть изображение. Выберите другой файл.",
            ) from exc
        LOGGER.exception("object analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Анализ объектов не выполнен. Попробуйте другой файл.",
        ) from exc
    except Exception as exc:
        target.unlink(missing_ok=True)
        LOGGER.exception("object analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Анализ объектов не выполнен. Попробуйте другой файл.",
        ) from exc
    return _payload(item)


@app.post("/api/analyze/objects/demo")
async def analyze_objects_demo() -> dict:
    if not OBJECTS_MODEL_FILE.exists():
        raise HTTPException(
            status_code=503,
            detail="Детектор объектов недоступен: не найдены веса yolos_tiny.onnx.",
        )
    source = objects_demo_source()
    if source is None:
        raise HTTPException(
            status_code=404,
            detail="Демонстрационный кадр с людьми и транспортом не найден.",
        )
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    existing = storage.find_by_sha(
        digest, model_id=OBJECTS_MODEL_ID, threshold=OBJECTS_THRESHOLD
    )
    if existing is not None:
        return _payload(existing)
    target = UPLOADS / f"demo-objects-{uuid.uuid4().hex}{source.suffix.lower()}"
    shutil.copyfile(source, target)
    try:
        item = await run_in_threadpool(
            _analyze_objects,
            target,
            "Пример · Porlamar, Venezuela · Wikimedia CC0",
            "demo",
        )
    except ObjectsModelUnavailable as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(
            status_code=503,
            detail="Детектор объектов недоступен: не найдены веса yolos_tiny.onnx.",
        ) from exc
    except Exception as exc:
        target.unlink(missing_ok=True)
        LOGGER.exception("object demo analysis failed")
        raise HTTPException(
            status_code=500,
            detail=f"Анализ объектов не выполнен: {exc}",
        ) from exc
    return _payload(item)


def _file_for(analysis_id: str, kind: str) -> FileResponse:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    raw = {
        "image": item.image_path,
        "annotation": item.annotation_path,
        "mask": (item.vegetation or {}).get("mask_path"),
    }.get(kind)
    path = _resolve(raw)
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="Файл не найден.")
    if not _inside(path):
        raise HTTPException(status_code=403, detail="Файл вне разрешённого каталога.")
    return FileResponse(path)


@app.get("/api/analysis/{analysis_id}/image")
def image(analysis_id: str) -> FileResponse:
    return _file_for(analysis_id, "image")


@app.get("/api/analysis/{analysis_id}/annotation")
def annotation(analysis_id: str) -> FileResponse:
    return _file_for(analysis_id, "annotation")


@app.get("/api/analysis/{analysis_id}/mask")
def mask(analysis_id: str) -> FileResponse:
    return _file_for(analysis_id, "mask")


@app.get("/api/analysis/{analysis_id}/json")
def analysis_json(analysis_id: str) -> Response:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    return Response(
        content=item.to_json(),
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="KARDON-{analysis_id}.json"'},
    )


@app.get("/api/analysis/{analysis_id}/pdf")
def analysis_pdf(analysis_id: str) -> FileResponse:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    from reports.pdf import build_report

    target = REPORTS / f"{analysis_id}.pdf"
    if not target.exists():
        try:
            build_report(item, target)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"PDF не сформирован: {exc}") from exc
    return FileResponse(
        target,
        media_type="application/pdf",
        filename=f"KARDON-{analysis_id}.pdf",
    )


@app.exception_handler(404)
async def not_found(_request, _exc):
    return JSONResponse({"detail": "Не найдено."}, status_code=404)


if (STATIC / "index.html").exists():
    if (STATIC / "assets").exists():
        app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
    for folder in ("fonts", "media"):
        if (STATIC / folder).exists():
            app.mount(f"/{folder}", StaticFiles(directory=STATIC / folder), name=folder)

    @app.get("/{full_path:path}")
    async def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Не найдено.")
        candidate = (STATIC / full_path).resolve()
        if candidate.is_file() and candidate.is_relative_to(STATIC.resolve()):
            return FileResponse(candidate)
        return FileResponse(STATIC / "index.html")
else:

    @app.get("/", response_class=HTMLResponse)
    async def missing_frontend() -> str:
        return (
            "<h1>KARDON frontend is not built</h1>"
            "<p>Run <code>npm install && npm run build</code> in <code>frontend/</code>, "
            "then copy <code>frontend/dist</code> to <code>web/static</code>.</p>"
        )
