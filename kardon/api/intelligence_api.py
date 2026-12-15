"""API документов, гибридного поиска, обмена разметкой, отчётов и моделей."""

from __future__ import annotations

import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from kardon.core import annotation_io
from kardon.core import documents
from kardon.core import fts
from kardon.core import hybrid_search
from kardon.core import model_manager
from kardon.core import model_pack
from kardon.core import model_registry
from kardon.core import onboarding
from kardon.core import report_templates
from kardon.core import storage
from kardon.core import workspace

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("KARDON_DATA_DIR") or ROOT / "data")
MODELS = Path(os.environ.get("KARDON_MODELS_DIR") or ROOT / "models")
MAX_UPLOAD = 60 * 1024 * 1024
DOC_ID = re.compile(r"^DOC-[A-Za-z0-9\-]{6,64}$")

router = APIRouter(prefix="/api", tags=["intelligence"])


class OcrIn(BaseModel):
    pages: list[int] | None = None
    limit: int = Field(default=3, ge=1, le=20)
    engine: str = "auto"


class InteropImportIn(BaseModel):
    format: str
    data: str
    width: int = 0
    height: int = 0


class RenderIn(BaseModel):
    template_id: str
    context: dict = Field(default_factory=dict)
    document_id: str = ""


class VerifyIn(BaseModel):
    model_id: str


class ReindexIn(BaseModel):
    limit: int = Field(default=200, ge=1, le=500)


def _document_or_404(doc_id: str) -> dict:
    if not DOC_ID.match(doc_id):
        raise HTTPException(status_code=400, detail="Некорректный идентификатор документа.")
    document = documents.get_document(DATA, doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Документ не найден.")
    return document


@router.post("/documents")
async def document_upload(
    file: UploadFile = File(...),
    title: str = Form(default=""),
    ocr: bool = Form(default=False),
    limit: int = Form(default=3),
) -> dict:
    suffix = Path(file.filename or "scan").suffix.lower()
    if suffix not in documents.PDF_SUFFIXES | documents.IMAGE_SUFFIXES:
        raise HTTPException(status_code=415, detail="Поддерживаются PDF и изображения сканов.")
    payload = await file.read()
    if len(payload) > MAX_UPLOAD:
        raise HTTPException(status_code=413, detail="Файл больше 60 МБ.")
    inbox = documents.folder(DATA) / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(suffix=suffix, dir=inbox)
    os.close(handle)
    temp_path = Path(temp_name)
    try:
        temp_path.write_bytes(payload)
        return documents.ingest(
            DATA, temp_path, title=title or Path(file.filename or "").stem,
            run_ocr=ocr, ocr_limit=max(1, min(limit, 20)),
            filename=file.filename or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)


@router.get("/documents")
def document_list(limit: int = Query(default=100, ge=1, le=500)) -> dict:
    return {"documents": documents.list_documents(DATA, limit=limit)}


@router.get("/documents/{doc_id}")
def document_detail(doc_id: str) -> dict:
    return _document_or_404(doc_id)


@router.delete("/documents/{doc_id}")
def document_delete(doc_id: str) -> dict:
    if not documents.delete_document(DATA, doc_id):
        raise HTTPException(status_code=404, detail="Документ не найден.")
    return {"deleted": doc_id}


@router.post("/documents/{doc_id}/ocr")
def document_ocr(doc_id: str, body: OcrIn) -> dict:
    _document_or_404(doc_id)
    try:
        return documents.ocr_pages(DATA, doc_id, pages=body.pages, limit=body.limit, engine=body.engine)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Документ не найден.") from exc


@router.get("/documents/{doc_id}/pages/{page}")
def document_page(doc_id: str, page: int) -> FileResponse:
    _document_or_404(doc_id)
    path = documents.page_image(DATA, doc_id, page)
    if path is None:
        raise HTTPException(status_code=404, detail="Страница не отрисована.")
    return FileResponse(path, media_type="image/png")


@router.get("/documents/{doc_id}/text")
def document_text(doc_id: str) -> FileResponse:
    document = _document_or_404(doc_id)
    handle, temp_name = tempfile.mkstemp(suffix=".txt", dir=documents.folder(DATA))
    os.close(handle)
    path = Path(temp_name)
    path.write_text(document.get("text") or "", encoding="utf-8")
    return FileResponse(
        path,
        media_type="text/plain; charset=utf-8",
        filename=f"{document['id']}.txt",
        background=None,
    )


@router.post("/documents/{doc_id}/report")
def document_report(doc_id: str, template_id: str = Query(default="doc-standard")) -> dict:
    document = _document_or_404(doc_id)
    context = report_templates.context_from_document(document)
    result = report_templates.render(template_id, context, DATA / "reports" / "engine")
    return {
        "id": result["id"],
        "engine": result["engine"],
        "bytes": result["bytes"],
        "pdf": f"/api/report-engine/renders/{result['id']}/pdf",
        "typst": f"/api/report-engine/renders/{result['id']}/typst",
    }


@router.get("/search/semantic")
def semantic_search(q: str = Query(..., min_length=1, max_length=300), limit: int = Query(default=15, ge=1, le=50)) -> dict:
    return hybrid_search.search(DATA, q, limit=limit)


@router.get("/search/hybrid")
def hybrid_query(q: str = Query(..., min_length=1, max_length=300), limit: int = Query(default=20, ge=1, le=50)) -> dict:
    lexical = fts.search(DATA, q, limit=limit)
    lexical.extend(documents.search_documents(DATA, q, limit=limit))
    return hybrid_search.combine(DATA, q, lexical, limit=limit)


@router.post("/search/semantic/reindex")
def semantic_reindex(body: ReindexIn) -> dict:
    items = fts.all_documents(DATA)
    items.extend(documents.index_documents(DATA))
    return hybrid_search.index(DATA, items, limit=body.limit)


@router.get("/search/semantic/status")
def semantic_status() -> dict:
    return {**hybrid_search.status(), "index": hybrid_search.stats(DATA)}


@router.get("/interop/formats")
def interop_formats() -> dict:
    return {
        "formats": [
            {"id": "coco", "name": "COCO JSON", "export": True, "import": True},
            {"id": "yolo", "name": "YOLO TXT", "export": True, "import": True},
            {"id": "cvat", "name": "CVAT XML", "export": True, "import": True},
            {"id": "label-studio", "name": "Label Studio JSON", "export": True, "import": True},
        ]
    }


@router.get("/interop/export/{analysis_id}", response_model=None)
def interop_export(
    analysis_id: str,
    fmt: str = Query(default="coco"),
    download: bool = Query(default=False),
) -> JSONResponse | FileResponse:
    item = storage.get(analysis_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Анализ не найден.")
    saved = workspace.get_annotation(analysis_id)
    payload = (saved or {}).get("payload") or {"version": 1, "width": 0, "height": 0, "shapes": []}
    width = int(getattr(item, "width", 0) or payload.get("width") or 0)
    height = int(getattr(item, "height", 0) or payload.get("height") or 0)
    image_name = Path(getattr(item, "image_path", "") or "image.jpg").name
    if not payload.get("shapes") and getattr(item, "detections", None) and width and height:
        payload = {
            "version": 1,
            "width": width,
            "height": height,
            "shapes": [
                {
                    "type": "rect",
                    "x": detection.x1 / width,
                    "y": detection.y1 / height,
                    "w": max(0.0, (detection.x2 - detection.x1) / width),
                    "h": max(0.0, (detection.y2 - detection.y1) / height),
                    "label": detection.class_name or "object",
                }
                for detection in item.detections
                if getattr(detection, "x2", 0) > getattr(detection, "x1", 0)
            ],
        }
    try:
        files = annotation_io.export_payload(fmt, payload, image_name=image_name, width=width, height=height)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    summary = annotation_io.summarize(payload)
    if not download:
        return JSONResponse({"format": fmt, "files": files, "summary": summary, "image": image_name})
    target = DATA / "exports" / f"{analysis_id}-{fmt}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return FileResponse(target, media_type="application/zip", filename=f"{analysis_id}-{fmt}.zip")


@router.post("/interop/import")
def interop_import(body: InteropImportIn) -> dict:
    try:
        return annotation_io.import_payload(body.format, body.data, width=body.width, height=body.height)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail=f"Не удалось разобрать разметку: {exc}") from exc


@router.get("/report-engine/templates")
def report_engine_templates() -> dict:
    builtin = report_templates.templates()
    try:
        saved = [
            {
                "id": item["id"],
                "name": item.get("name", ""),
                "description": item.get("description", ""),
                "blocks": (item.get("payload") or {}).get("sections", []),
                "source": "workspace",
            }
            for item in workspace.list_report_templates()
        ]
    except Exception:
        saved = []
    return {"templates": builtin + saved, "typst": bool(report_templates.typst_binary())}


@router.post("/report-engine/render")
def report_engine_render(body: RenderIn) -> dict:
    context = dict(body.context)
    if body.document_id:
        document = _document_or_404(body.document_id)
        base = report_templates.context_from_document(document)
        base.update(context)
        context = base
    if not context.get("title"):
        raise HTTPException(status_code=400, detail="Нужен заголовок отчёта.")
    try:
        result = report_templates.render(body.template_id, context, DATA / "reports" / "engine")
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Шаблон не найден.") from exc
    return {
        "id": result["id"],
        "engine": result["engine"],
        "bytes": result["bytes"],
        "pdf": f"/api/report-engine/renders/{result['id']}/pdf",
        "typst": f"/api/report-engine/renders/{result['id']}/typst",
    }


@router.get("/report-engine/renders/{render_id}/{kind}")
def report_engine_file(render_id: str, kind: str) -> FileResponse:
    if not re.match(r"^RPT-[A-Za-z0-9\-]{6,80}$", render_id):
        raise HTTPException(status_code=400, detail="Некорректный идентификатор отчёта.")
    if kind not in {"pdf", "typst"}:
        raise HTTPException(status_code=404, detail="Неизвестный файл.")
    name = "report.pdf" if kind == "pdf" else "report.typ"
    path = DATA / "reports" / "engine" / render_id / name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Отчёт не найден.")
    media = "application/pdf" if kind == "pdf" else "text/plain; charset=utf-8"
    return FileResponse(path, media_type=media, filename=name)


@router.get("/models/catalog")
def models_catalog(verify: bool = Query(default=False)) -> dict:
    data = model_registry.catalog(MODELS, data_dir=DATA, verify=verify)
    data["system"] = model_manager.system_info(MODELS)
    data["kits"] = model_manager.kits(data, MODELS)
    return data


@router.post("/models/verify")
def models_verify(body: VerifyIn) -> dict:
    return model_registry.verify(MODELS, body.model_id, data_dir=DATA)


@router.get("/models/plan")
def models_plan(model_id: str = Query(..., min_length=1), vram_mb: int = Query(default=0, ge=0)) -> dict:
    try:
        return model_registry.plan(MODELS, model_id, vram_mb=vram_mb or None)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Модель не найдена.") from exc


class ModelIdIn(BaseModel):
    model_id: str = Field(min_length=1)


@router.post("/models/download")
def models_download(body: ModelIdIn) -> dict:
    try:
        return model_manager.start_download(MODELS, body.model_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Модель не найдена в реестре.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/models/download/{model_id:path}")
def models_download_status(model_id: str) -> dict:
    return model_manager.job_status(model_id)


@router.delete("/models/download/{model_id:path}")
def models_download_cancel(model_id: str) -> dict:
    return model_manager.cancel_download(model_id)


@router.post("/models/import")
async def models_import(model_id: str = Form(...), file: UploadFile = File(...)) -> dict:
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".bin")
    temp_path = Path(handle.name)
    try:
        with handle:
            while chunk := await file.read(1024 * 1024):
                handle.write(chunk)
        return model_manager.import_file(MODELS, model_id, temp_path)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Модель не найдена в реестре.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        temp_path.unlink(missing_ok=True)


@router.post("/models/delete")
def models_delete(body: ModelIdIn) -> dict:
    try:
        model_manager.delete_model(MODELS, body.model_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Модель не найдена в реестре.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


class SetupCompleteIn(BaseModel):
    skipped: bool = False


@router.get("/models/release")
def models_release(verify: bool = Query(default=True)) -> dict:
    manifest = model_pack.load_manifest(MODELS)
    result = model_pack.verify_pack(MODELS, verify_hashes=verify)
    result["manifest_data"] = manifest
    return result


@router.get("/setup/state")
def setup_state() -> dict:
    catalog = model_registry.catalog(MODELS, data_dir=DATA)
    state = onboarding.read_state(DATA)
    counts = catalog["counts"]
    missing = max(0, int(counts["tracked"]) - int(counts["present"]))
    has_pack = model_pack.manifest_path(MODELS).is_file()
    if has_pack:
        bundle = onboarding.bundle_readiness(DATA, MODELS)
        if bundle["ready"]:
            return {
                **state,
                "counts": counts,
                "missing": missing,
                "needs_setup": not state["completed"],
                "mode": "ready",
                "bundle": bundle,
            }
        return {
            **state,
            "counts": counts,
            "missing": missing,
            "needs_setup": (missing > 0 or counts.get("mismatch", 0) > 0) and not state["completed"],
            "mode": "wizard",
            "bundle": bundle,
        }
    return {
        **state,
        "counts": counts,
        "missing": missing,
        "needs_setup": missing > 0 and not state["completed"],
        "mode": "wizard",
        "bundle": None,
    }


@router.post("/setup/complete")
def setup_complete(body: SetupCompleteIn | None = None) -> dict:
    state = onboarding.write_state(DATA, skipped=bool(body.skipped) if body else False)
    return {**state, "needs_setup": False}


@router.post("/setup/reset")
def setup_reset() -> dict:
    onboarding.reset_state(DATA)
    return {"ok": True}


@router.get("/capabilities")
def capabilities() -> dict:
    engine, model = documents.ocr_engine("auto")
    surface = hybrid_search.status()
    catalog = model_registry.catalog(MODELS)
    return {
        "documents": len(documents.list_documents(DATA, limit=500)),
        "ocr": {"engine": engine, "model": model, "available": engine != "none"},
        "search": {
            "ollama": surface["ollama"],
            "model": surface["model"],
            "model_present": surface["model_present"],
            "sqlite_vec": surface["sqlite_vec"],
        },
        "models": catalog["counts"],
        "interop": list(annotation_io.SUPPORTED),
        "report_engine": {
            "typst": bool(report_templates.typst_binary()),
            "templates": len(report_templates.templates()),
        },
        "hardware": catalog["hardware"],
    }
