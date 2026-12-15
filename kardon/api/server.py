"""KARDON web API and static host for the independent photo analyzer.

The existing Streamlit application is not imported or modified here. The API
reuses the same local vision pipeline, SQLite archive and PDF report builder.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import sys
import threading
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kardon.core import evidence, fts, imaging, jobs, organization, storage, workspace  # noqa: E402
from kardon.lab.objects import (  # noqa: E402
    DEFAULT_THRESHOLD as OBJECTS_THRESHOLD,
    MODEL_ID as OBJECTS_MODEL_ID,
    ObjectsModelUnavailable,
    analyze_objects,
    demo_source as objects_demo_source,
)
from kardon.core.schemas import FrameAnalysis  # noqa: E402
from kardon.version import __version__  # noqa: E402
from kardon.vision.pipeline import (  # noqa: E402
    ALLOWED_SUFFIXES,
    analysis_config_key,
    analyze_image,
)
from kardon.api.swarm_api import router as swarm_router  # noqa: E402
from kardon.api.studio_api import router as studio_router  # noqa: E402
from kardon.api.product_api import router as product_router  # noqa: E402
from kardon.api.intelligence_api import router as intelligence_router  # noqa: E402
from kardon.api.agro_api import router as agro_router  # noqa: E402
from kardon.api.core_api import router as core_router, tasks_router  # noqa: E402
from kardon.api.biolab_api import router as biolab_router  # noqa: E402
from kardon.api.demo_api import router as demo_router  # noqa: E402
from kardon.api.platform_api import router as platform_router  # noqa: E402

APP_VERSION = __version__
LOGGER = logging.getLogger("kardon.web")
STATIC = ROOT / "static"
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
MODELS = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
UPLOADS = DATA / "uploads"
ANNOTATED = DATA / "annotated"
REPORTS = DATA / "reports"
THUMBS = DATA / "thumbs"
MAX_BYTES = 20 * 1024 * 1024
DEMO_CANDIDATES = (
    STATIC / "media" / "sample-smoke.webp",
    ROOT / "frontend" / "public" / "media" / "sample-smoke.webp",
    ROOT / "data" / "dfire_det" / "images" / "test_public" / "PublicDataset01092.jpg",
)
MEDIA_ROOTS = (UPLOADS, ANNOTATED, DATA / "masks", DATA / "samples")
MODEL_FILES = (
    MODELS / "pyro_rexnet1_0x.onnx",
    MODELS / "vit_fire_smoke.onnx",
    MODELS / "fire_smoke_retinanet.onnx",
)
OBJECTS_MODEL_FILE = MODELS / "yolos_tiny.onnx"
VEGETATION_CANDIDATE = MODELS / "candidates" / "vegetation_deeplabv3.onnx"
_analyze_lock = threading.Lock()
_objects_lock = threading.Lock()
_pdf_lock = threading.Lock()
_thumb_lock = threading.Lock()
_demo_digest: tuple[tuple[str, int, int], str] | None = None
LAN_TOKEN = os.environ.get("KARDON_LAN_TOKEN", "")

for folder in (UPLOADS, ANNOTATED, REPORTS, THUMBS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="KARDON", version=APP_VERSION, docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)

ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    410: "gone",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    503: "service_unavailable",
}
ERROR_HINTS = {
    400: "Проверьте входные данные запроса.",
    401: "Укажите LAN-токен KARDON в заголовке x-kardon-token.",
    404: "Объект не найден: возможно, он удалён или идентификатор неверен.",
    410: "Файл кадра отсутствует на диске. Переимпортируйте серию.",
    413: "Файл больше допустимого размера.",
    500: "Откройте Health Center и лог desktop-server.log.",
    503: "Компонент недоступен: проверьте модели в Health Center.",
}


@app.exception_handler(HTTPException)
async def _structured_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Ошибка запроса."
    return JSONResponse(
        {
            "detail": detail,
            "code": ERROR_CODES.get(exc.status_code, "http_error"),
            "hint": ERROR_HINTS.get(exc.status_code, ""),
            "path": request.url.path,
        },
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def _unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    LOGGER.exception("Unhandled error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        {
            "detail": "Внутренняя ошибка сервера.",
            "code": "internal_error",
            "hint": "Откройте Health Center и лог desktop-server.log.",
            "path": request.url.path,
        },
        status_code=500,
    )


@app.on_event("startup")
def _start_import_queue() -> None:
    from kardon.core import demo_experience

    demo_experience.start_parent_watchdog()
    jobs.QUEUE.start()


class ProjectIn(BaseModel):
    name: str
    description: str = ""


class SeriesIn(BaseModel):
    name: str
    captured_at: str = ""
    mode: str = "objects"
    location: str = ""
    source: str = ""


class ReviewIn(BaseModel):
    index: int
    decision: str
    note: str = ""


class ReportIn(BaseModel):
    analysis_ids: list[str]
    title: str = "Отчёт по осмотру"
    project_id: str | None = None
    note: str = ""
    template_id: str | None = None
    sections: list[str] = Field(default_factory=list)
    frame_order: list[str] = Field(default_factory=list)
    comparisons: list[list[str]] = Field(default_factory=list)


class FilterIn(BaseModel):
    name: str
    payload: dict = Field(default_factory=dict)


class DemoCopyIn(BaseModel):
    key: str


class ModelSelectIn(BaseModel):
    model_key: str


@app.middleware("http")
async def cache_headers(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/fonts/") or path.startswith("/media/"):
        response.headers["Cache-Control"] = "public, max-age=2592000"
    elif path == "/" or path.endswith(".html"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.middleware("http")
async def lan_guard(request, call_next):
    path = request.url.path
    if (
        LAN_TOKEN
        and path.startswith("/api/")
        and path not in ("/api/health",)
        and request.headers.get("x-kardon-token") != LAN_TOKEN
    ):
        return JSONResponse({"detail": "Нужен LAN-токен."}, status_code=401)
    return await call_next(request)


@app.middleware("http")
async def corporate_guard(request, call_next):
    path = request.url.path
    if (
        path.startswith("/api/platform")
        and not path.startswith("/api/platform/auth/")
        and path not in ("/api/platform/boot",)
    ):
        try:
            from kardon.core import platform as _pf

            enabled = bool(_pf.load_config().get("corporate_auth", False))
        except Exception:  # noqa: BLE001
            enabled = False
        if enabled:
            from kardon.core import platform_users as _users

            token = request.headers.get("authorization", "")
            if token.lower().startswith("bearer "):
                token = token[7:].strip()
            token = token or request.cookies.get("kardon_session", "")
            try:
                session = _users.authorize(request.method, path, token)
            except PermissionError as exc:
                return JSONResponse({"detail": str(exc), "code": "forbidden"}, status_code=403)
            if not session:
                return JSONResponse({"detail": "Требуется вход в корпоративном режиме.", "code": "unauthorized"}, status_code=401)
            request.state.user = session["user"]
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(swarm_router)
app.include_router(studio_router)
app.include_router(product_router)
app.include_router(intelligence_router)
app.include_router(agro_router)
app.include_router(core_router)
app.include_router(tasks_router)
app.include_router(biolab_router)
app.include_router(demo_router)
app.include_router(platform_router)

def _resolve(value: str | Path | None) -> Path | None:
    if not value:
        return None
    path = Path(value)
    if path.is_absolute():
        return path
    if path.parts and path.parts[0] == "data":
        return DATA.joinpath(*path.parts[1:])
    return ROOT / path


def _inside(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        return False
    return any(
        resolved == root.resolve() or resolved.is_relative_to(root.resolve())
        for root in MEDIA_ROOTS
    )


@lru_cache(maxsize=512)
def _get_analysis(analysis_id: str):
    return storage.get(analysis_id)


def _thumb_for(item) -> Path | None:
    target = THUMBS / f"{item.analysis_id}.webp"
    if target.exists():
        return target
    source = _resolve(item.image_path)
    if source is None or not source.exists() or not _inside(source):
        return None
    from PIL import Image, ImageOps

    with _thumb_lock:
        if target.exists():
            return target
        try:
            with Image.open(source) as image:
                image.draft("RGB", (360, 360))
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((360, 360), Image.Resampling.LANCZOS)
                temp = target.with_suffix(".tmp")
                image.save(temp, "WEBP", quality=78, method=4)
                temp.replace(target)
        except (OSError, ValueError):
            return None
    return target


def _has_payload_files(item) -> bool:
    paths = [_resolve(item.image_path)]
    if item.annotation_path:
        paths.append(_resolve(item.annotation_path))
    return all(path is not None and path.exists() for path in paths)


def _file_response(
    path: Path,
    request: Request,
    *,
    max_age: int,
    immutable: bool = False,
    public: bool = False,
    media_type: str | None = None,
    filename: str | None = None,
) -> Response:
    """Файл с ETag/304 и явным кэшем вместо повторной отдачи каждого кадра."""
    stat = path.stat()
    etag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
    cache = f"{'public' if public else 'private'}, max-age={max_age}"
    if immutable:
        cache += ", immutable"
    headers = {"ETag": etag, "Cache-Control": cache}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return FileResponse(
        path,
        media_type=media_type,
        filename=filename,
        headers=headers,
    )


def _payload(item) -> dict:
    data = item.to_dict()
    base = f"/api/analysis/{item.analysis_id}"
    data["image_url"] = f"{base}/image"
    annotation = _resolve(item.annotation_path)
    data["annotation_url"] = f"{base}/annotation" if annotation and annotation.exists() else None
    mask_path = _resolve((item.vegetation or {}).get("mask_path"))
    data["mask_url"] = f"{base}/mask" if mask_path and mask_path.exists() else None
    data["thumb_url"] = f"{base}/thumb"
    data["pdf_url"] = f"{base}/pdf"
    data["json_url"] = f"{base}/json"
    data["reviews"] = workspace.reviews(item.analysis_id)
    return data


def _summary(item) -> dict:
    annotation = _resolve(item.annotation_path)
    classes: dict[str, int] = {}
    for detection in item.detections:
        classes[detection.class_name] = classes.get(detection.class_name, 0) + 1
    return {
        "analysis_id": item.analysis_id,
        "created_at": item.created_at,
        "source_id": item.source_id,
        "category": item.category,
        "confidence": item.confidence,
        "status": item.status,
        "image_url": f"/api/analysis/{item.analysis_id}/image",
        "thumb_url": f"/api/analysis/{item.analysis_id}/thumb",
        "findings": len(item.detections),
        "classes": classes,
        "annotation_url": (
            f"/api/analysis/{item.analysis_id}/annotation"
            if annotation and annotation.exists()
            else None
        ),
    }


def _vegetation_choice() -> tuple[bool, Path | None]:
    selected = workspace.get_setting("vegetation_model", "rgb")
    if selected == "rgb":
        return False, None
    folder = MODELS / "candidates"
    for sidecar in sorted(folder.glob("*.json")):
        try:
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if meta.get("key") != selected or not meta.get("file"):
            continue
        target = (MODELS / str(meta["file"])).resolve()
        if folder.resolve() in target.parents and target.exists():
            return True, target
    return False, None


def _analyze(path: Path, source_id: str):
    semantic, model_path = _vegetation_choice()
    with _analyze_lock:
        return analyze_image(
            path,
            source_id=source_id,
            use_semantic_vegetation=semantic,
            segmentation_model=model_path,
            persist=True,
        )


def _analyze_objects(path: Path, source_id: str, origin: str = "inference"):
    with _objects_lock:
        return analyze_objects(path, source_id=source_id, origin=origin, persist=True)


def _digest_for(path: Path) -> str:
    global _demo_digest
    stat = path.stat()
    signature = (str(path.resolve()), stat.st_mtime_ns, stat.st_size)
    if _demo_digest is not None and _demo_digest[0] == signature:
        return _demo_digest[1]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    _demo_digest = (signature, digest)
    return digest


def _analyze_demo_objects(path: Path, source_id: str, asset: str) -> FrameAnalysis:
    if OBJECTS_MODEL_FILE.exists():
        return _analyze_objects(path, source_id, "demo")
    filename = {
        "objects-street.webp": "objects-result.json",
        "objects-avenue.webp": "objects-avenue-result.json",
    }.get(asset)
    if filename is None:
        raise ObjectsModelUnavailable("Для этого кадра нет сохранённого примера.")
    try:
        prepared = json.loads((STATIC / "media" / filename).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ObjectsModelUnavailable("Сохранённый пример недоступен.") from exc
    if hashlib.sha256(path.read_bytes()).hexdigest() != prepared.get("image_sha256"):
        raise ObjectsModelUnavailable("Сохранённый пример относится к другому снимку.")

    created = datetime.now(timezone.utc)
    analysis = FrameAnalysis.from_dict({
        **prepared,
        "analysis_id": f"SBN-{created:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4].upper()}",
        "created_at": created.isoformat(timespec="seconds"),
        "image_path": str(path),
        "source_id": source_id,
        "origin": "demo",
    })
    storage.save(analysis)
    return analysis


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


@app.get("/api/models")
def model_catalog() -> dict:
    from kardon.lab.detector import MODELS as DETECTOR_MODELS, ONNX_META, ONNX_PATH, TARGET_CLASSES

    selected = workspace.get_setting("objects_model", "yolos-tiny")
    selected_vegetation = workspace.get_setting("vegetation_model", "rgb")
    meta = {}
    if ONNX_META.exists():
        try:
            meta = json.loads(ONNX_META.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
    entries = [{
        "key": "yolos-tiny",
        "task": "detection",
        "title": "YOLOS-tiny · COCO",
        "model_id": DETECTOR_MODELS.get("yolos-tiny", "hustvl/yolos-tiny"),
        "license": "Apache-2.0",
        "classes": list(TARGET_CLASSES),
        "present": ONNX_PATH.exists(),
        "verified": True,
        "runtime": "ONNX Runtime · CPU",
        "device": "cpu",
        "threshold": meta.get("threshold", 0.85),
        "latency_ms": meta.get("latency_ms"),
        "sha256": meta.get("sha256", ""),
        "note": "Основная версия. Результаты прошлых анализов сохраняют свой паспорт модели.",
    }, {
        "key": "rgb",
        "task": "vegetation",
        "title": "RGB · ExG / VARI / GLI",
        "model_id": "kardon-rgb-vegetation",
        "license": "—",
        "classes": ["vegetation"],
        "present": True,
        "verified": True,
        "runtime": "NumPy · CPU",
        "device": "cpu",
        "threshold": None,
        "latency_ms": None,
        "sha256": "",
        "note": "Текущая основная версия растительности: индексы по RGB без отдельной модели.",
    }]
    candidate_dir = MODELS / "candidates"
    if candidate_dir.exists():
        for meta_path in sorted(candidate_dir.glob("*.json")):
            try:
                payload = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            onnx = MODELS / payload.get("file", "")
            entries.append({
                "key": payload.get("key", meta_path.stem),
                "task": payload.get("task", "detection"),
                "title": payload.get("title", meta_path.stem),
                "model_id": payload.get("model_id", ""),
                "license": payload.get("license", ""),
                "classes": payload.get("classes", []),
                "present": onnx.exists(),
                "verified": bool(payload.get("verified")),
                "runtime": payload.get("runtime", "ONNX Runtime · CPU"),
                "device": payload.get("device", "cpu"),
                "threshold": payload.get("threshold", 0.5),
                "latency_ms": payload.get("latency_ms"),
                "sha256": payload.get("sha256", ""),
                "note": payload.get("note", ""),
            })
    return {"selected": selected, "selected_vegetation": selected_vegetation, "items": entries}


@app.post("/api/models/select")
def model_select(payload: ModelSelectIn) -> dict:
    catalog = model_catalog()["items"]
    entry = next((item for item in catalog if item["key"] == payload.model_key), None)
    if entry is None:
        raise HTTPException(status_code=404, detail="Модель не установлена.")
    if not entry["present"]:
        raise HTTPException(status_code=409, detail="Веса модели не найдены.")
    if not entry["verified"]:
        raise HTTPException(status_code=409, detail="Кандидат ещё не прошёл проверку и не может быть выбран.")
    workspace.set_setting(
        "objects_model" if entry.get("task", "detection") == "detection" else "vegetation_model",
        entry["key"],
    )
    return {"selected": entry["key"], "task": entry.get("task", "detection"), "model": entry}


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
        # KARDON 3.0 no longer ships universal object/fire models; their absence is not degradation.
        "degraded": [],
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
    items = [item for item in items if item.image_path and Path(item.image_path).exists()]
    return {"items": [_summary(item) for item in items], "total": len(items)}


@app.get("/api/analysis/{analysis_id}")
def analysis(analysis_id: str) -> dict:
    item = _get_analysis(analysis_id)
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
    digest = hashlib.sha256(content).hexdigest()
    semantic, _ = _vegetation_choice()
    existing = None
    if not semantic:
        try:
            config_key = analysis_config_key()
        except Exception:  # noqa: BLE001 - registry may be incomplete in a fresh checkout
            config_key = None
        if config_key is not None:
            existing = storage.find_by_sha(digest, analysis_key=config_key)
    if existing is not None and _has_payload_files(existing):
        return _payload(existing)
    target = UPLOADS / f"{digest[:16]}-{uuid.uuid4().hex[:8]}{suffix}"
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
    _thumb_for(item)
    workspace.audit_append(
        "analysis", f"analysis:{item.analysis_id}",
        {"sha256": item.image_sha256, "category": item.category, "model": item.model.model_id},
    )
    return _payload(item)


@app.post("/api/analyze/demo")
async def analyze_demo() -> dict:
    source = next((path for path in DEMO_CANDIDATES if path.exists()), None)
    if source is None:
        raise HTTPException(status_code=404, detail="Демонстрационный кадр не найден.")
    digest = _digest_for(source)
    semantic, _ = _vegetation_choice()
    existing = None if semantic else storage.find_by_sha(digest)
    if existing is not None and _has_payload_files(existing):
        return _payload(existing)
    target = UPLOADS / f"demo-{uuid.uuid4().hex}{source.suffix.lower()}"
    shutil.copyfile(source, target)
    try:
        item = await run_in_threadpool(_analyze, target, "demo · D-Fire PublicDataset01276")
    except Exception as exc:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Анализ не выполнен: {exc}") from exc
    _thumb_for(item)
    return _payload(item)


@app.post("/api/analyze/objects")
async def analyze_objects_upload(file: UploadFile = File(...)) -> dict:
    target = await _save_upload(file)
    try:
        item = await run_in_threadpool(
            _analyze_objects, target, file.filename or target.name
        )
    except ObjectsModelUnavailable:
        # Мягкая деградация: объектный детектор не установлен — выполняем
        # обычный анализ огня/дыма и честно помечаем результат.
        try:
            item = await run_in_threadpool(
                _analyze, target, file.filename or target.name
            )
        except Exception as fallback_exc:  # noqa: BLE001
            target.unlink(missing_ok=True)
            raise HTTPException(
                status_code=500,
                detail=f"Анализ не выполнен: {fallback_exc}",
            ) from fallback_exc
        _thumb_for(item)
        payload = _payload(item)
        payload["degraded"] = "objects_model_unavailable"
        payload["degraded_note"] = "Веса объектного детектора не найдены; выполнен анализ огня/дыма."
        return payload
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
            _analyze_demo_objects,
            target,
            "Пример · Porlamar, Venezuela · Wikimedia CC0",
            source.name,
        )
    except ObjectsModelUnavailable:
        try:
            item = await run_in_threadpool(
                _analyze, target, "Пример · Порламар · объекты недоступны"
            )
        except Exception as fallback_exc:  # noqa: BLE001
            target.unlink(missing_ok=True)
            raise HTTPException(
                status_code=500,
                detail=f"Анализ объектов не выполнен: {fallback_exc}",
            ) from fallback_exc
        payload = _payload(item)
        payload["degraded"] = "objects_model_unavailable"
        payload["degraded_note"] = "Веса объектного детектора не найдены; выполнен анализ огня/дыма."
        return payload
    except Exception as exc:
        target.unlink(missing_ok=True)
        LOGGER.exception("object demo analysis failed")
        raise HTTPException(
            status_code=500,
            detail=f"Анализ объектов не выполнен: {exc}",
        ) from exc
    return _payload(item)


def _enrich_series(series: dict) -> dict:
    for entry in series.get("items", []):
        if entry.get("analysis_id"):
            analysis = storage.get(entry["analysis_id"])
            entry["summary"] = _summary(analysis) if analysis else None
            entry["reviews"] = workspace.reviews(entry["analysis_id"])
        else:
            entry["summary"] = None
            entry["reviews"] = {}
    return series


def _enrich_series_many(series_list: list[dict]) -> list[dict]:
    """Обогатить все серии проекта пакетными запросами, а не N+1."""
    ids = [
        entry["analysis_id"]
        for series in series_list
        for entry in series.get("items", [])
        if entry.get("analysis_id")
    ]
    analyses = storage.get_many(ids)
    reviews = workspace.reviews_many(ids)
    for series in series_list:
        for entry in series.get("items", []):
            analysis_id = entry.get("analysis_id")
            if analysis_id:
                analysis = analyses.get(analysis_id)
                entry["summary"] = _summary(analysis) if analysis else None
                entry["reviews"] = reviews.get(analysis_id, {})
            else:
                entry["summary"] = None
                entry["reviews"] = {}
    return series_list


def _process_workspace_item(item_id: str, path: Path, source_name: str) -> None:
    workspace.mark_processing(item_id)
    try:
        item = _analyze_objects(path, source_name, "inference")
    except ObjectsModelUnavailable:
        workspace.mark_error(item_id, "Детектор объектов недоступен: нет весов yolos_tiny.onnx.")
        return
    except Exception as exc:  # noqa: BLE001 - ошибка сохраняется в состоянии файла
        LOGGER.exception("workspace item failed")
        workspace.mark_error(item_id, f"Анализ не выполнен: {exc}")
        return
    workspace.mark_ready(item_id, item.analysis_id)


@app.get("/api/projects")
def projects() -> dict:
    return {"items": workspace.list_projects()}


@app.post("/api/projects")
def create_project(payload: ProjectIn) -> dict:
    return workspace.create_project(payload.name, payload.description)


def _project_payload(project_id: str) -> dict:
    project = workspace.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Проект не найден.")
    project["series"] = _enrich_series_many(
        [workspace.get_series(series["id"]) for series in project["series"]]
    )
    project["is_demo"] = project["name"] in {
        _DEMO_PROJECT_NAME, _VEG_DEMO_PROJECT_NAME,
    }
    project["is_copy"] = any(
        project["name"].startswith(f"{name} · рабочая копия")
        for name in (_DEMO_PROJECT_NAME, _VEG_DEMO_PROJECT_NAME)
    )
    return project


@app.get("/api/projects/{project_id}")
def project_detail(project_id: str) -> dict:
    return _project_payload(project_id)


_DEMO_PROJECT_NAME = "Демонстрационный осмотр: Порламар"
_VEG_DEMO_PROJECT_NAME = "Экологический осмотр: растительность"
_DEMO_SERIES = (
    ("Осмотр в мае", "2026-05-14", "objects-street.webp"),
    ("Повторный осмотр в июне", "2026-06-18", "objects-avenue.webp"),
)
_demo_project_lock = threading.Lock()
_veg_demo_lock = threading.Lock()


def _demo_point(index: int) -> tuple[float, float]:
    return 10.950 + index * 0.010, -63.850 + index * 0.010


def _seed_demo_geo(project_id: str) -> None:
    project = workspace.get_project(project_id)
    if not project:
        return
    for index, series in enumerate(project.get("series", [])):
        lat, lon = _demo_point(index)
        workspace.set_series_location(series["id"], lat, lon, "Порламар", force=True)


def _seed_demo_quality(project_id: str) -> None:
    project = workspace.get_project(project_id)
    if not project:
        return
    for series in project.get("series", []):
        for item in workspace.series_items(series["id"]):
            if item.get("quality_json") not in ("", "{}", None):
                continue
            try:
                meta = imaging.inspect(item["source_path"])
                workspace.update_item_meta(item["id"], meta)
            except Exception:  # noqa: BLE001
                continue


def _ensure_demo_project() -> str:
    existing = next(
        (entry for entry in workspace.list_projects() if entry["name"] == _DEMO_PROJECT_NAME),
        None,
    )
    if existing is not None:
        _seed_demo_geo(existing["id"])
        _seed_demo_quality(existing["id"])
        return existing["id"]
    with _demo_project_lock:
        existing = next(
            (entry for entry in workspace.list_projects() if entry["name"] == _DEMO_PROJECT_NAME),
            None,
        )
        if existing is not None:
            _seed_demo_geo(existing["id"])
            _seed_demo_quality(existing["id"])
            return existing["id"]
        project = workspace.create_project(
            _DEMO_PROJECT_NAME,
            "Публичный пример: две серии уличных снимков, проверка находок, сравнение и отчёт.",
        )
        for index, (name, captured_at, asset) in enumerate(_DEMO_SERIES):
            source = ROOT / "static" / "media" / asset
            if not source.exists():
                continue
            lat, lon = _demo_point(index)
            series = workspace.create_series(
                project["id"], name, captured_at, "objects", "Порламар", "Wikimedia CC0"
            )
            target = UPLOADS / f"demo-project-{uuid.uuid4().hex}{source.suffix.lower()}"
            shutil.copyfile(source, target)
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            item = workspace.add_pending(
                series["id"], asset, str(target), digest,
                meta={"lat": lat, "lon": lon, "taken_at": captured_at, "meta": {"place": "Порламар"}},
            )
            workspace.mark_processing(item["id"])
            try:
                analysis = _analyze_demo_objects(
                    target,
                    f"Пример · {asset} · Wikimedia CC0",
                    asset,
                )
            except Exception as exc:  # noqa: BLE001 - демо не должно ломать сервер
                LOGGER.exception("demo project analysis failed")
                workspace.mark_error(item["id"], f"Анализ не выполнен: {exc}")
                continue
            workspace.mark_ready(item["id"], analysis.analysis_id)
            workspace.set_review(
                analysis.analysis_id, 0, "confirm",
                "Проверено вручную в демонстрационном проекте",
            )
            if len(analysis.detections) > 1:
                workspace.set_review(
                    analysis.analysis_id, 1, "defer",
                    "Проверить по оригиналу",
                )
        _seed_demo_quality(project["id"])
        return project["id"]


def _ensure_vegetation_demo() -> str:
    existing = next(
        (
            entry
            for entry in workspace.list_projects()
            if entry["name"] == _VEG_DEMO_PROJECT_NAME
        ),
        None,
    )
    if existing is not None:
        return existing["id"]
    with _veg_demo_lock:
        existing = next(
            (
                entry
                for entry in workspace.list_projects()
                if entry["name"] == _VEG_DEMO_PROJECT_NAME
            ),
            None,
        )
        if existing is not None:
            return existing["id"]
        project = workspace.create_project(
            _VEG_DEMO_PROJECT_NAME,
            "Публичный пример: RGB-анализ растительности, маска и отчёт по одному выезду.",
        )
        source = ROOT / "static" / "media" / "sample-smoke.webp"
        if source.exists():
            series = workspace.create_series(
                project["id"], "Осмотр растительности", "2026-05-21"
            )
            target = UPLOADS / f"demo-veg-{uuid.uuid4().hex}{source.suffix.lower()}"
            shutil.copyfile(source, target)
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            item = workspace.add_pending(series["id"], source.name, str(target), digest)
            workspace.mark_processing(item["id"])
            try:
                analysis = _analyze(target, "Пример · растительность · D-Fire PublicDataset")
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("vegetation demo analysis failed")
                workspace.mark_error(item["id"], f"Анализ не выполнен: {exc}")
            else:
                workspace.mark_ready(item["id"], analysis.analysis_id)
        return project["id"]


@app.get("/api/demo-project")
def demo_project() -> dict:
    return _project_payload(_ensure_demo_project())


@app.get("/api/demo-project/preview")
def demo_project_preview() -> dict:
    project = _project_payload(_ensure_demo_project())
    return {**project, "is_copy": False}


@app.get("/api/demo-project/vegetation/preview")
def vegetation_demo_preview() -> dict:
    project = _project_payload(_ensure_vegetation_demo())
    return {**project, "is_copy": False}


@app.post("/api/demo-project/vegetation/copy")
def vegetation_demo_copy(payload: DemoCopyIn) -> dict:
    key = (payload.key or "").strip()[:120]
    if not key:
        raise HTTPException(status_code=422, detail="Не указан ключ рабочей копии.")
    tag = f"veg:{key}"
    existing = workspace.get_demo_copy(tag)
    if existing:
        try:
            return {**_project_payload(existing), "is_copy": True}
        except HTTPException:
            pass
    source = _ensure_vegetation_demo()
    project = workspace.copy_project(
        source, f"{_VEG_DEMO_PROJECT_NAME} · рабочая копия"
    )
    workspace.set_demo_copy(tag, project["id"])
    return {**_project_payload(project["id"]), "is_copy": True}


@app.post("/api/demo-project/copy")
def demo_project_copy(payload: DemoCopyIn) -> dict:
    key = (payload.key or "").strip()[:120]
    if not key:
        raise HTTPException(status_code=422, detail="Не указан ключ рабочей копии.")
    existing = workspace.get_demo_copy(key)
    if existing:
        try:
            project = _project_payload(existing)
            return {**project, "is_copy": True}
        except HTTPException:
            pass
    source = _ensure_demo_project()
    project = workspace.copy_project(source, f"{_DEMO_PROJECT_NAME} · рабочая копия")
    workspace.set_demo_copy(key, project["id"])
    return {**_project_payload(project["id"]), "is_copy": True}


@app.get("/api/projects/{project_id}/filters")
def project_filters(project_id: str) -> dict:
    return {"items": workspace.list_filters(project_id)}


@app.post("/api/projects/{project_id}/filters")
def project_filter_save(project_id: str, payload: FilterIn) -> dict:
    if workspace.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Проект не найден.")
    return workspace.save_filter(project_id, payload.name, payload.payload)


@app.delete("/api/filters/{filter_id}")
def project_filter_delete(filter_id: str) -> dict:
    return {"deleted": workspace.delete_filter(filter_id)}


@app.get("/api/report-templates")
def report_templates() -> dict:
    return {"items": workspace.list_report_templates()}


@app.post("/api/projects/{project_id}/series")
def create_series(project_id: str, payload: SeriesIn) -> dict:
    try:
        return workspace.create_series(
            project_id,
            payload.name,
            payload.captured_at,
            payload.mode,
            payload.location,
            payload.source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/series/{series_id}")
def series_detail(series_id: str) -> dict:
    series = workspace.get_series(series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Серия не найдена.")
    return _enrich_series(series)


@app.post("/api/series/{series_id}/batch")
async def series_batch(
    series_id: str,
    files: list[UploadFile] = File(...),
    background: bool = Query(default=False),
) -> dict:
    series = workspace.get_series(series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Серия не найдена.")
    accepted = 0
    item_ids: list[str] = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(
                status_code=400,
                detail=f"{file.filename}: формат не поддерживается (JPG, PNG, WEBP, BMP, TIFF).",
            )
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail=f"{file.filename}: файл пустой.")
        if len(content) > MAX_BYTES:
            raise HTTPException(status_code=413, detail=f"{file.filename}: файл больше 20 МБ.")
        digest = hashlib.sha256(content).hexdigest()
        target = UPLOADS / f"{uuid.uuid4().hex}{suffix}"
        target.write_bytes(content)
        try:
            meta = imaging.inspect(target)
        except Exception:  # noqa: BLE001 - a broken frame becomes a queue error, not a 500
            meta = {"sha256": digest, "quality": {}, "meta": {}}
        entry = workspace.add_pending(
            series_id, file.filename or target.name, str(target), digest, meta=meta
        )
        if entry["status"] == "pending" and entry["source_path"] == str(target):
            accepted += 1
            item_ids.append(entry["id"])
        else:
            target.unlink(missing_ok=True)
    job = (
        jobs.enqueue_items(series_id, item_ids, mode=series.get("mode", "objects"))
        if background and item_ids
        else jobs.process_sync(series_id, item_ids, mode=series.get("mode", "objects")) if item_ids else None
    )
    workspace.audit_append("import", f"series:{series_id}", {"accepted": accepted, "files": len(files)})
    return {
        "series": _enrich_series(workspace.get_series(series_id)),
        "accepted": accepted,
        "job": job,
    }


@app.post("/api/series/items/{item_id}/retry")
def retry_item(item_id: str) -> dict:
    entry = workspace.get_item(item_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="Файл не найден.")
    if entry["status"] in ("pending", "processing", "ready"):
        return {"item": entry, "queued": False}
    path = Path(entry["source_path"])
    if not path.exists():
        raise HTTPException(
            status_code=409,
            detail="Исходный файл не найден. Загрузите его в серию заново.",
        )
    series = workspace.get_series(entry["series_id"])
    queued = jobs.enqueue_items(
        entry["series_id"], [item_id], mode=(series or {}).get("mode", "objects"), source="retry"
    )
    return {"item": entry, "queued": True, "job": queued}


@app.get("/api/queue")
def queue(project_id: str | None = Query(default=None, max_length=80)) -> dict:
    items = workspace.queue(project_id)
    for entry in items:
        if entry.get("analysis_id"):
            entry["reviews"] = workspace.reviews(entry["analysis_id"])
    return {"items": items}


@app.get("/api/analysis/{analysis_id}/reviews")
def analysis_reviews(analysis_id: str) -> dict:
    if storage.get(analysis_id) is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    return {"items": workspace.reviews(analysis_id)}


@app.put("/api/analysis/{analysis_id}/reviews")
def save_review(analysis_id: str, payload: ReviewIn) -> dict:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    if payload.index >= len(item.detections):
        raise HTTPException(status_code=400, detail="Индекс находки вне результата.")
    try:
        result = workspace.set_review(analysis_id, payload.index, payload.decision, payload.note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workspace.audit_append(
        "review", f"analysis:{analysis_id}",
        {"index": payload.index, "decision": payload.decision, "note": payload.note[:300]},
    )
    return result


@app.delete("/api/analysis/{analysis_id}/reviews/{index}")
def undo_analysis_review(analysis_id: str, index: int) -> dict:
    if storage.get(analysis_id) is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    result = workspace.undo_review(analysis_id, index)
    if result is None:
        raise HTTPException(status_code=404, detail="Для этой находки нет решения, которое можно отменить.")
    return result


@app.post("/api/reports")
def create_report(payload: ReportIn) -> dict:
    from kardon.reports.bundle import build_bundle

    unique = list(dict.fromkeys(payload.analysis_ids))
    if not unique:
        raise HTTPException(status_code=400, detail="Не выбрано ни одного кадра.")
    if payload.frame_order:
        ordered = [entry for entry in payload.frame_order if entry in unique]
        unique = ordered + [entry for entry in unique if entry not in ordered]
    sections = list(payload.sections)
    template = None
    if payload.template_id:
        template = workspace.get_report_template(payload.template_id)
        if template is None:
            raise HTTPException(status_code=404, detail="Шаблон отчёта не найден.")
        if not sections:
            sections = list(template["payload"].get("sections") or [])
    items = []
    for analysis_id in unique:
        analysis = storage.get(analysis_id)
        if analysis is None:
            raise HTTPException(status_code=404, detail=f"Анализ {analysis_id} не найден.")
        items.append({"analysis": analysis, "reviews": workspace.reviews(analysis_id)})
    project_name = ""
    if payload.project_id:
        project = workspace.get_project(payload.project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Проект не найден.")
        project_name = project["name"]
    report_id = f"RPT-{uuid.uuid4().hex[:12].upper()}"
    org_profile = organization.load(DATA)
    logo = organization.logo_path(DATA)
    try:
        result = build_bundle(
            items,
            REPORTS / report_id,
            title=payload.title.strip()[:160] or "Отчёт по осмотру",
            project=project_name,
            note=payload.note.strip()[:1000],
            comparisons=payload.comparisons,
            sections=sections or None,
            organization=org_profile,
            logo=logo if logo.exists() else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("report failed")
        raise HTTPException(status_code=500, detail=f"Отчёт не сформирован: {exc}") from exc
    signature = None
    try:
        signature = evidence.sign_report(report_id, REPORTS / report_id)
        import zipfile
        with zipfile.ZipFile(REPORTS / report_id / "kardon-report.zip", "a", zipfile.ZIP_DEFLATED) as archive:
            for name in ("kardon-report.sig", "kardon-public-key.pem", "kardon-signature.json"):
                path = REPORTS / report_id / name
                if path.exists():
                    archive.write(path, name)
    except Exception:  # noqa: BLE001 - report is still usable without a local key
        LOGGER.exception("report signing failed")
    workspace.audit_append("report", f"report:{report_id}",
                           {"frames": result["frames"], "findings": result["findings"]})
    try:
        fts.index_report(DATA, report_id)
    except Exception:  # noqa: BLE001 - отчёт уже сохранён
        LOGGER.exception("report search indexing failed")
    return {
        "report_id": report_id,
        "title": result["title"],
        "frames": result["frames"],
        "findings": result["findings"],
        "pdf_url": f"/api/reports/{report_id}/pdf",
        "csv_url": f"/api/reports/{report_id}/csv",
        "json_url": f"/api/reports/{report_id}/json",
        "zip_url": f"/api/reports/{report_id}/zip",
        "signature_url": f"/api/reports/{report_id}/signature" if signature else None,
        "verify_url": f"/api/reports/{report_id}/verify",
    }


@app.get("/api/reports/{report_id}/{kind}")
def report_file(report_id: str, kind: str, inline: int = 0) -> FileResponse:
    suffixes = {"pdf": ".pdf", "csv": ".csv", "json": ".json", "zip": ".zip"}
    if kind not in suffixes or not report_id.startswith("RPT-"):
        raise HTTPException(status_code=404, detail="Отчёт не найден.")
    path = REPORTS / report_id / f"kardon-report{suffixes[kind]}"
    if not path.exists() or not path.resolve().is_relative_to(REPORTS.resolve()):
        raise HTTPException(status_code=404, detail="Отчёт не найден.")
    media = {
        "pdf": "application/pdf",
        "csv": "text/csv; charset=utf-8",
        "json": "application/json; charset=utf-8",
        "zip": "application/zip",
    }[kind]
    headers = {"Content-Disposition": f'{"inline" if inline else "attachment"}; filename="KARDON-{report_id}{suffixes[kind]}"'}
    return FileResponse(path, media_type=media, headers=headers)


def _file_for(analysis_id: str, kind: str) -> tuple[Path, str | None]:
    item = _get_analysis(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    if kind == "thumb":
        thumb = _thumb_for(item)
        if thumb is None:
            raise HTTPException(status_code=404, detail="Превью не создано.")
        return thumb, "image/webp"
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
    return path, None


@app.get("/api/analysis/{analysis_id}/image")
def image(analysis_id: str, request: Request) -> Response:
    path, media = _file_for(analysis_id, "image")
    return _file_response(path, request, max_age=86400, media_type=media)


@app.get("/api/analysis/{analysis_id}/annotation")
def annotation(analysis_id: str, request: Request) -> Response:
    path, media = _file_for(analysis_id, "annotation")
    return _file_response(path, request, max_age=86400, media_type=media)


@app.get("/api/analysis/{analysis_id}/mask")
def mask(analysis_id: str, request: Request) -> Response:
    path, media = _file_for(analysis_id, "mask")
    return _file_response(path, request, max_age=86400, media_type=media)


@app.get("/api/analysis/{analysis_id}/thumb")
def thumb(analysis_id: str, request: Request) -> Response:
    path, media = _file_for(analysis_id, "thumb")
    return _file_response(
        path,
        request,
        max_age=604800,
        immutable=True,
        public=True,
        media_type=media,
    )


@app.get("/api/analysis/{analysis_id}/json")
def analysis_json(analysis_id: str) -> Response:
    import json as _json

    item = _get_analysis(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    data = item.to_dict()
    data["reviews"] = workspace.reviews(analysis_id)
    return Response(
        content=_json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="KARDON-{analysis_id}.json"',
            "Cache-Control": "private, max-age=86400",
        },
    )


@app.get("/api/analysis/{analysis_id}/pdf")
def analysis_pdf(analysis_id: str, request: Request) -> Response:
    item = _get_analysis(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    from kardon.reports.pdf import build_report

    target = REPORTS / f"{analysis_id}.pdf"
    if not target.exists():
        with _pdf_lock:
            if not target.exists():
                try:
                    build_report(item, target)
                except Exception as exc:
                    raise HTTPException(status_code=500, detail=f"PDF не сформирован: {exc}") from exc
    return _file_response(
        target,
        request,
        max_age=86400,
        media_type="application/pdf",
        filename=f"KARDON-{analysis_id}.pdf",
    )


@app.exception_handler(404)
async def not_found(_request, _exc):
    return JSONResponse(
        {"detail": "Не найдено.", "code": "not_found", "hint": "Проверьте адрес и идентификатор."},
        status_code=404,
    )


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
        # HTML оболочки не кэшируем: иначе после обновления браузер держит
        # старые ссылки на хэшированные бандлы и приложение не открывается.
        return FileResponse(
            STATIC / "index.html",
            headers={"Cache-Control": "no-cache"},
        )
else:

    @app.get("/", response_class=HTMLResponse)
    async def missing_frontend() -> str:
        return (
            "<h1>KARDON frontend is not built</h1>"
            "<p>Run <code>npm install && npm run build</code> in <code>frontend/</code>, "
            "then copy <code>frontend/dist</code> to <code>static</code>.</p>"
        )
